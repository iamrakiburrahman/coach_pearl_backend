from rest_framework import generics, permissions, status, exceptions
from rest_framework.response import Response
from django.db.models import Q, Prefetch
from apps.user.paginations import DefaultPagination
from apps.accounts.models import User
from apps.accounts.serializers import SimpleUserSerializer
from .models import (
    Group, GroupMembership, GroupPost, GroupReport, GroupInvite,
    MembershipRole, AnonymousIdentity, GroupJoinRequest
)
from .serializers import (
    GroupSerializer, GroupMembershipSerializer, GroupPostSerializer,
    GroupReportSerializer, GroupInviteSerializer, AddGroupAdminSerializer,
    GroupJoinRequestSerializer
)
from .permissions import IsGroupOwner, IsGroupAdminOrOwner, IsGroupMember
from .services.groups import (
    filter_group_search_results, create_group_post, update_group_post,
    delete_group_post, report_user_to_admin, resolve_group_report,
    get_friends_to_invite, invite_friend_to_group, accept_group_invite,
    decline_group_invite, add_group_admin, remove_group_admin, get_group_admins,
    remove_group_member, handle_group_join, get_group_join_requests,
    accept_group_join_request, decline_group_join_request
)



class GroupListCreateView(generics.ListCreateAPIView):
    serializer_class = GroupSerializer
    pagination_class = DefaultPagination
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        is_my_groups = self.request.query_params.get('my_groups', None)
        search_query = self.request.query_params.get('search', None)
        queryset = Group.objects.all()
        user = self.request.user
        if is_my_groups == 'true':
            queryset = Group.objects.filter(memberships__user=user)
        else:
            queryset = Group.objects.exclude(memberships__user=user)
        if search_query:
            queryset = filter_group_search_results(queryset, search_query)
        return queryset

    def perform_create(self, serializer):
        user = self.request.user
        group = serializer.save()
        group.owner = user
        group.member_count = 1
        group.save(update_fields=['owner', 'member_count'])
        GroupMembership.objects.create(group=group, user=self.request.user, role=MembershipRole.OWNER)


class GroupRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = GroupSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        if self.request.method in ['PUT', 'PATCH']:
            return [permissions.IsAuthenticated(), IsGroupAdminOrOwner()]
        if self.request.method == "DELETE":
            return [permissions.IsAuthenticated(), IsGroupOwner()]
        return super().get_permissions()

    def get_queryset(self):
        return Group.objects.all()


class JoinGroupView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        group_id = self.kwargs.get('pk')
        group = generics.get_object_or_404(Group, pk=group_id)
        result = handle_group_join(user=request.user, group=group)

        if result["status"] == "JOINED":
            serializer = GroupMembershipSerializer(result["membership"], context={'request': request})
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        else:
            serializer = GroupJoinRequestSerializer(result["join_request"], context={'request': request})
            return Response({
                "detail": result["detail"],
                "status": "PENDING",
                "join_request": serializer.data
            }, status=status.HTTP_200_OK)



class LeaveGroupView(generics.DestroyAPIView):
    serializer_class = GroupMembershipSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        group_id = self.kwargs.get('pk')
        group = generics.get_object_or_404(Group, pk=group_id)
        membership = generics.get_object_or_404(GroupMembership, group=group, user=self.request.user)
        return membership

    def post(self, request, *args, **kwargs):
        membership = self.get_object()
        membership.delete()
        group = membership.group
        group.member_count = GroupMembership.objects.filter(group=group).count()
        group.save()
        return Response({"detail": "You have left the group."}, status=status.HTTP_204_NO_CONTENT)


class GroupMembersListView(generics.ListAPIView):
    serializer_class = GroupMembershipSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = DefaultPagination

    def get_queryset(self):
        group_id = self.kwargs.get('pk')
        group = generics.get_object_or_404(Group, pk=group_id)
        privacy = str(group.privacy or 'PUBLIC').strip().upper()
        if privacy != 'PUBLIC':
            user = self.request.user
            is_member = group.memberships.filter(user=user).exists()
            is_owner = group.owner_id == user.id
            if not (is_member or is_owner):
                raise exceptions.PermissionDenied("You must be a member of this group to view members.")
        return GroupMembership.objects.filter(group=group).select_related('user', 'user__profile').order_by('joined_at')


class RemoveGroupMemberView(generics.GenericAPIView):
    """
    POST   /api/v1/groups/<uuid:group_id>/members/<uuid:user_id>/remove/
    DELETE /api/v1/groups/<uuid:group_id>/members/<uuid:user_id>/remove/
    Remove a member from the group (owner/admin only).
    """
    permission_classes = [permissions.IsAuthenticated]

    def _handle_remove(self, request, group_id, user_id):
        group = generics.get_object_or_404(Group, pk=group_id)
        target_user = generics.get_object_or_404(User, pk=user_id)
        remove_group_member(actor_user=request.user, group=group, target_user=target_user)
        return Response(
            {"detail": "Member removed from the group."},
            status=status.HTTP_200_OK,
        )

    def post(self, request, group_id, user_id):
        return self._handle_remove(request, group_id, user_id)

    def delete(self, request, group_id, user_id):
        return self._handle_remove(request, group_id, user_id)


class GroupPostListCreateView(generics.ListCreateAPIView):
    serializer_class = GroupPostSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = DefaultPagination

    def get_group(self):
        group_id = self.kwargs.get('group_id')
        group = generics.get_object_or_404(Group, pk=group_id)
        # Check membership/ownership
        is_member = group.memberships.filter(user=self.request.user).exists()
        is_owner = group.owner == self.request.user
        if not (is_member or is_owner):
            raise exceptions.PermissionDenied("You must be a member of this group.")
        return group

    def get_queryset(self):
        group = self.get_group()
        # If group owner or admin, can view all posts.
        # Otherwise, regular member can only view approved posts or their own posts.
        is_owner = group.owner == self.request.user
        is_admin = group.memberships.filter(user=self.request.user, role__in=[MembershipRole.OWNER, MembershipRole.ADMIN]).exists()

        identity_prefetch = Prefetch(
            'post__user__anonymous_identities',
            queryset=AnonymousIdentity.objects.filter(group=group),
            to_attr='group_identities'
        )
        if is_owner or is_admin:
            return GroupPost.objects.filter(group=group).select_related(
                'post__user', 'group'
            ).prefetch_related(
                'post__media', identity_prefetch
            ).order_by('-post__created_at')
        else:
            return GroupPost.objects.filter(
                Q(group=group) & (Q(is_approved=True) | Q(post__user=self.request.user))
            ).select_related(
                'post__user', 'group'
            ).prefetch_related(
                'post__media', identity_prefetch
            ).order_by('-post__created_at')

    def perform_create(self, serializer):
        group = self.get_group()
        caption = self.request.data.get('caption')
        if not caption:
            raise exceptions.ValidationError({"caption": "This field is required."})
        is_anonymous = self.request.data.get('is_anonymous', 'false').lower() == 'true'
        media_files = self.request.FILES.getlist('media')

        group_post = create_group_post(
            user=self.request.user,
            group=group,
            caption=caption,
            is_anonymous=is_anonymous,
            media_files=media_files
        )
        serializer.instance = group_post


class GroupPostRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = GroupPostSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return GroupPost.objects.all()

    def get_object(self):
        from django.http import Http404
        lookup_val = self.kwargs.get(self.lookup_field)
        obj = (
            GroupPost.objects.select_related('group', 'post', 'post__user')
            .filter(pk=lookup_val)
            .first()
        )
        if not obj:
            obj = (
                GroupPost.objects.select_related('group', 'post', 'post__user')
                .filter(group__reports__post_id=lookup_val)
                .first()
                or GroupPost.objects.select_related('group', 'post', 'post__user')
                .filter(post_id=lookup_val)
                .first()
            )
        if not obj:
            raise Http404("No GroupPost matches the given query.")
        group = obj.group
        # User must be member of the group
        is_member = group.memberships.filter(user=self.request.user).exists()
        is_owner = group.owner == self.request.user
        if not (is_member or is_owner):
            raise exceptions.PermissionDenied("You must be a member of this group.")
        return obj

    def check_object_permissions(self, request, obj):
        super().check_object_permissions(request, obj)
        if request.method in ['PUT', 'PATCH']:
            # Only the creator of the post can edit it
            if obj.post.user != request.user:
                raise exceptions.PermissionDenied("You can only edit your own posts.")
        elif request.method == 'DELETE':
            # Creator, group owner, or group admin can delete
            is_creator = obj.post.user == request.user
            is_group_owner = obj.group.owner == request.user
            is_group_admin = obj.group.memberships.filter(user=request.user, role__in=[MembershipRole.OWNER, MembershipRole.ADMIN]).exists()
            if not (is_creator or is_group_owner or is_group_admin):
                raise exceptions.PermissionDenied("You do not have permission to delete this post.")

    def perform_update(self, serializer):
        caption = self.request.data.get('caption')
        is_anonymous_val = self.request.data.get('is_anonymous')
        is_anonymous = None
        if is_anonymous_val is not None:
            is_anonymous = str(is_anonymous_val).lower() == 'true'

        group_post = update_group_post(
            group_post=self.get_object(),
            caption=caption,
            is_anonymous=is_anonymous
        )
        serializer.instance = group_post

    def perform_destroy(self, instance):
        delete_group_post(instance)


class GroupReportListCreateView(generics.ListCreateAPIView):
    serializer_class = GroupReportSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = DefaultPagination

    def get_queryset(self):
        group_id = self.kwargs.get('group_id')
        group = generics.get_object_or_404(Group, pk=group_id)
        # Check if user is group owner or admin
        is_owner = group.owner == self.request.user
        membership = group.memberships.filter(user=self.request.user).first()
        is_admin = membership and membership.role in [MembershipRole.OWNER, MembershipRole.ADMIN]
        if not (is_owner or is_admin):
            raise exceptions.PermissionDenied("Only group admins or owners can view reports.")

        queryset = GroupReport.objects.filter(group=group).select_related(
            'reporter', 'reported_user', 'post'
        )
        status_filter = self.request.query_params.get('status', 'PENDING')
        if status_filter and status_filter.upper() != 'ALL':
            queryset = queryset.filter(status__iexact=status_filter.strip())

        return queryset.order_by('-created_at')

    def perform_create(self, serializer):
        group_id = self.kwargs.get('group_id')
        group = generics.get_object_or_404(Group, pk=group_id)
        reported_user_id = self.request.data.get('reported_user')
        post_ref = self.request.data.get('post') or self.request.data.get('post_id')

        post_obj = None
        if post_ref:
            from apps.social.models import Post
            post_obj = Post.objects.filter(id=post_ref).select_related('user').first()
            if not post_obj:
                gp = GroupPost.objects.filter(id=post_ref, group=group).select_related('post', 'post__user').first()
                if gp:
                    post_obj = gp.post
            if not post_obj:
                raise exceptions.ValidationError({"post": "Post not found."})

        reported_user = None
        if reported_user_id:
            reported_user = generics.get_object_or_404(User, pk=reported_user_id)
        elif post_obj and post_obj.user:
            reported_user = post_obj.user
        else:
            raise exceptions.ValidationError({"reported_user": "This field is required."})

        reason = self.request.data.get('reason')
        if not reason:
            raise exceptions.ValidationError({"reason": "This field is required."})
        details = self.request.data.get('details')

        report = report_user_to_admin(
            reporter=self.request.user,
            group=group,
            reported_user=reported_user,
            reason=reason,
            details=details,
            post=post_obj
        )
        serializer.instance = report


class ResolveGroupReportView(generics.GenericAPIView):
    serializer_class = GroupReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        report_id = self.kwargs.get('pk')
        report = generics.get_object_or_404(GroupReport, pk=report_id)
        resolution_message = (request.data.get('resolution_message') or '').strip() or "Resolved by group admin."

        report = resolve_group_report(
            report=report,
            admin_user=request.user,
            resolution_message=resolution_message
        )
        serializer = self.get_serializer(report)
        return Response(serializer.data, status=status.HTTP_200_OK)


class FriendsToInviteListView(generics.ListAPIView):
    serializer_class = SimpleUserSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = DefaultPagination

    def get_queryset(self):
        group_id = self.kwargs.get('group_id')
        group = generics.get_object_or_404(Group, pk=group_id)
        # Check membership/ownership
        if not (group.memberships.filter(user=self.request.user).exists() or group.owner == self.request.user):
            raise exceptions.PermissionDenied("You must be a member of the group.")

        return get_friends_to_invite(self.request.user, group)


class InviteFriendToGroupView(generics.CreateAPIView):
    serializer_class = GroupInviteSerializer
    permission_classes = [permissions.IsAuthenticated]

    def create(self, request, *args, **kwargs):
        group_id = self.kwargs.get('group_id')
        group = generics.get_object_or_404(Group, pk=group_id)
        receiver_id = request.data.get('user_id')
        if not receiver_id:
            raise exceptions.ValidationError({"user_id": "This field is required."})
        receiver = generics.get_object_or_404(User, pk=receiver_id)

        invite = invite_friend_to_group(
            sender=request.user,
            group=group,
            receiver=receiver
        )
        serializer = self.get_serializer(invite)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class GroupInviteListView(generics.ListAPIView):
    serializer_class = GroupInviteSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = DefaultPagination

    def get_queryset(self):
        return GroupInvite.objects.filter(
            receiver=self.request.user,
            status='PENDING'
        ).select_related('group', 'sender', 'receiver').order_by('-created_at')


class AcceptGroupInviteView(generics.GenericAPIView):
    serializer_class = GroupInviteSerializer
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        invite_id = self.kwargs.get('pk')
        invite = generics.get_object_or_404(GroupInvite, pk=invite_id)
        invite = accept_group_invite(invite, request.user)
        serializer = self.get_serializer(invite)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DeclineGroupInviteView(generics.GenericAPIView):
    serializer_class = GroupInviteSerializer
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        invite_id = self.kwargs.get('pk')
        invite = generics.get_object_or_404(GroupInvite, pk=invite_id)
        invite = decline_group_invite(invite, request.user)
        serializer = self.get_serializer(invite)
        return Response(serializer.data, status=status.HTTP_200_OK)


class GroupAdminListCreateView(generics.GenericAPIView):
    """
    GET  /api/v1/groups/<uuid:group_id>/admins/ - List all admins of the group
    POST /api/v1/groups/<uuid:group_id>/admins/ - Add an admin (owner only, accepts user_id in body)
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = AddGroupAdminSerializer

    def get_group(self):
        group_id = self.kwargs.get('group_id')
        group = generics.get_object_or_404(Group, pk=group_id)
        if not (group.memberships.filter(user=self.request.user).exists() or group.owner == self.request.user):
            raise exceptions.PermissionDenied("You must be a member of this group to view admins.")
        return group

    def get(self, request, group_id):
        group = self.get_group()
        admins = get_group_admins(group)
        serializer = GroupMembershipSerializer(admins, many=True, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request, group_id):
        group = generics.get_object_or_404(Group, pk=group_id)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user_id = serializer.validated_data['user_id']
        target_user = generics.get_object_or_404(User, pk=user_id)

        membership = add_group_admin(owner_user=request.user, group=group, target_user=target_user)
        resp_serializer = GroupMembershipSerializer(membership, context={'request': request})
        return Response(resp_serializer.data, status=status.HTTP_200_OK)


class GroupAdminDetailView(generics.GenericAPIView):
    """
    POST   /api/v1/groups/<uuid:group_id>/admins/<uuid:user_id>/ - Add admin (owner only)
    DELETE /api/v1/groups/<uuid:group_id>/admins/<uuid:user_id>/ - Remove admin (owner only)
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, group_id, user_id):
        group = generics.get_object_or_404(Group, pk=group_id)
        target_user = generics.get_object_or_404(User, pk=user_id)

        membership = add_group_admin(owner_user=request.user, group=group, target_user=target_user)
        resp_serializer = GroupMembershipSerializer(membership, context={'request': request})
        return Response(resp_serializer.data, status=status.HTTP_200_OK)

    def delete(self, request, group_id, user_id):
        group = generics.get_object_or_404(Group, pk=group_id)
        target_user = generics.get_object_or_404(User, pk=user_id)

        membership = remove_group_admin(owner_user=request.user, group=group, target_user=target_user)
        resp_serializer = GroupMembershipSerializer(membership, context={'request': request})
        return Response({
            "detail": f"{target_user.email} is no longer an admin of this group.",
            "membership": resp_serializer.data
        }, status=status.HTTP_200_OK)


class GroupJoinRequestListView(generics.ListAPIView):
    """
    GET /api/v1/groups/<uuid:group_id>/join-requests/
    List join requests for a group. Accessible by group owner and group admins.
    Supports ?status=PENDING (default), ACCEPTED, DECLINED, or ALL.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = GroupJoinRequestSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        group_id = self.kwargs.get('group_id')
        group = generics.get_object_or_404(Group, pk=group_id)
        status_filter = self.request.query_params.get('status', 'PENDING')
        if status_filter and status_filter.upper() == 'ALL':
            status_filter = None
        return get_group_join_requests(admin_user=self.request.user, group=group, status_filter=status_filter)


class AcceptGroupJoinRequestView(generics.GenericAPIView):
    """
    POST /api/v1/groups/<uuid:group_id>/join-requests/<uuid:pk>/accept/
    Approves a pending join request. Accessible by group owner and group admins.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = GroupJoinRequestSerializer

    def post(self, request, group_id, pk):
        group = generics.get_object_or_404(Group, pk=group_id)
        join_request = generics.get_object_or_404(GroupJoinRequest, pk=pk, group=group)
        accepted_request = accept_group_join_request(admin_user=request.user, join_request=join_request)
        serializer = self.get_serializer(accepted_request)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DeclineGroupJoinRequestView(generics.GenericAPIView):
    """
    POST /api/v1/groups/<uuid:group_id>/join-requests/<uuid:pk>/decline/
    Declines a pending join request. Accessible by group owner and group admins.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = GroupJoinRequestSerializer

    def post(self, request, group_id, pk):
        group = generics.get_object_or_404(Group, pk=group_id)
        join_request = generics.get_object_or_404(GroupJoinRequest, pk=pk, group=group)
        declined_request = decline_group_join_request(admin_user=request.user, join_request=join_request)
        serializer = self.get_serializer(declined_request)
        return Response(serializer.data, status=status.HTTP_200_OK)


