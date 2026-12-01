from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.generics import GenericAPIView
from django.db import transaction
from django.conf import settings
from apps.user.models import UserProfile
from apps.coaches.models import CoachProfile
from .serializers import (
    CustomTokenObtainPairSerializer, 
    ResetPasswordConfirmSerializer,
    RegisterSerializer,
    UserSerializer, 
    VerifyEmailSerializer,
    ChangePasswordSerializer,
    SelectRoleSerializer,
    GoogleLoginSerializer,
)
from .services.logout import handle_logout
from .services.social_auth import authenticate_or_create_google_user
from rest_framework import status
from .utils import send_otp_email, check_otp, use_otp
from .models import User

class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


class GoogleLoginView(GenericAPIView):
    """
    POST /api/v1/accounts/google-login/
    Authenticate or register a user via Google Sign-In id_token / access_token.
    """
    serializer_class = GoogleLoginSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tokens = authenticate_or_create_google_user(
            id_token=serializer.validated_data.get("id_token"),
            access_token=serializer.validated_data.get("access_token"),
        )
        return Response(tokens, status=status.HTTP_200_OK)

class RegisterView(GenericAPIView):
    serializer_class = RegisterSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()

            otp_send = send_otp_email(user)
            if otp_send:
                resp_data = {"message": "Otp sent to your email"}
                if getattr(settings, 'DEBUG', False):
                    latest_otp = user.otps.order_by('-created_at').first()
                    if latest_otp:
                        resp_data["dev_otp"] = latest_otp.code
                        resp_data["dev_bypass_otp"] = "1234"
                return Response(resp_data)
            return Response({"error": "Otp sent failed"})
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class VerifyEmailView(GenericAPIView):
    serializer_class = VerifyEmailSerializer

    def post(self, request):
        try:
            serializer = self.get_serializer(data=request.data)
            if not serializer.is_valid():
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            email = serializer.validated_data.get('email')
            user= User.objects.filter(email=email).first()
            if not user:
                return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

            if user.is_active:
                return Response({"message": f"Email {email} is already verified"}, status=status.HTTP_200_OK)

            input_otp = serializer.validated_data.get('otp')
            otp_use = use_otp(user, input_otp)
            if otp_use:
                user.is_active = True
                user.save()
                return Response({"message": f"Email {email} successfully verified"}, status=status.HTTP_200_OK)
            else:
                return Response({"error": "OTP is expired or already used"}, status=status.HTTP_400_BAD_REQUEST)
            
        except Exception as e:
            return Response({
                "error": "Failed to verify email.",
                "detail": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    
class PasswordResetConfirmView(GenericAPIView):
    serializer_class = ResetPasswordConfirmSerializer

    def post(self, request):
        try:
            serializer = self.get_serializer(data=request.data)
            if not serializer.is_valid():
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

            email = serializer.validated_data.get('email')
            input_otp = serializer.validated_data.get('otp')
            new_password = serializer.validated_data.get('new_password')

            user= User.objects.filter(email=email).first()
            if not user:
                return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

            otp_use = use_otp(user, input_otp)
            if otp_use:
                user.set_password(new_password)
                user.save()
                return Response({"message": f"Password for {email} successfully reset"}, status=status.HTTP_200_OK)
            else:
                return Response({"error": "OTP is expired or already used"}, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({
                "error": "Failed to reset password.",
                "detail": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class SendOTPView(GenericAPIView):
    def post(self, request):
        email = request.data.get('email')

        if not email:
            return Response({"error": "Email is required"}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.filter(email=email).first()
        if not user:
            return Response({"error": "User with this email does not exist"}, status=status.HTTP_400_BAD_REQUEST)

        otp_send = send_otp_email(user)
        if otp_send:
            resp_data = {"message": "OTP sent to your email"}
            if getattr(settings, 'DEBUG', False):
                latest_otp = user.otps.order_by('-created_at').first()
                if latest_otp:
                    resp_data["dev_otp"] = latest_otp.code
                    resp_data["dev_bypass_otp"] = "1234"
            return Response(resp_data, status=status.HTTP_200_OK)
        return Response({"error": "Failed to send OTP"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class CheckOTPView(GenericAPIView):
    def post(self, request):
        email = request.data.get('email')
        otp = request.data.get('otp')

        if not email or not otp:
            return Response({"error": "Email and OTP are required"}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.filter(email=email).first()
        if not user:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

        if check_otp(user, otp):
            return Response({"message": "OTP is valid"}, status=status.HTTP_200_OK)
        else:
            return Response({"error": "OTP is invalid or expired"}, status=status.HTTP_400_BAD_REQUEST)

class ProfileView(GenericAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]
    def get(self, request):
        user = request.user
        serializer = self.get_serializer(user)
        return Response(serializer.data, status=status.HTTP_200_OK)

class UserProfileView(GenericAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            user = User.objects.get(id=pk)
        except User.DoesNotExist:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

        from apps.friends.services.friends import is_blocked_bidirectional
        if is_blocked_bidirectional(request.user, user):
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

        serializer = self.get_serializer(user)
        return Response(serializer.data, status=status.HTTP_200_OK)

class UpdateProfileView(GenericAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def patch(self, request):
        user = request.user
        requested_email = request.data.get('email') if isinstance(request.data, dict) else None
        if requested_email is not None and str(requested_email).strip().lower() != (user.email or '').strip().lower():
            return Response(
                {
                    "email": ["Email address cannot be changed."],
                    "detail": "Email address cannot be changed.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = self.get_serializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ChangePasswordView(GenericAPIView):
    serializer_class = ChangePasswordSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            user = request.user
            if not user:
                return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)
            if not user.check_password(serializer.validated_data.get('old_password')):
                return Response({"error": "Old password is incorrect"}, status=status.HTTP_400_BAD_REQUEST)

            user.set_password(serializer.validated_data.get('new_password'))
            user.save()
            return Response({"message": "Password changed successfully"}, status=status.HTTP_200_OK)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LogoutView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        try:
            handle_logout(request)
            return Response(
                {"message": "Successfully logged out"},
                status=status.HTTP_205_RESET_CONTENT
            )
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class SelectRoleView(GenericAPIView):
    serializer_class = SelectRoleSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        user = request.user
        if user.role is not None:
            return Response({"detail": "Role has already been set."}, status=status.HTTP_400_BAD_REQUEST)
        
        role = serializer.validated_data.get('role')
        
        try:
            with transaction.atomic():
                user.role = role
                user.save(update_fields=['role'])
                
                if role == User.Roles.USER:
                    user_profile, created = UserProfile.objects.get_or_create(user=user)
                    if created:
                        try:
                            from apps.dashboard.services.admin_notification_service import create_admin_notification
                            from apps.main.models import AdminNotification
                            create_admin_notification(
                                title=f"New User Joined: {user.email}",
                                message=f"A new user with email {user.email} has registered.",
                                notification_type=AdminNotification.NotificationType.USER,
                                target_id=str(user.id),
                                metadata={"user_id": str(user.id)}
                            )
                        except Exception:
                            pass
                elif role == User.Roles.COACH:
                    coach_profile, created = CoachProfile.objects.get_or_create(user=user)
                    if created:
                        try:
                            from apps.dashboard.services.admin_notification_service import create_admin_notification
                            from apps.main.models import AdminNotification
                            create_admin_notification(
                                title=f"New Coach Registered: {user.email}",
                                message=f"Coach {user.email} has registered as a coach.",
                                notification_type=AdminNotification.NotificationType.COACH_APPLICATION,
                                target_id=str(coach_profile.id),
                                metadata={"coach_id": str(coach_profile.id), "user_id": str(user.id)}
                            )
                        except Exception:
                            pass
                else:
                    return Response({"detail": "Invalid role selected."}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({
                "detail": "Failed to set role and create profile.",
                "error": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response({
            "message": f"Role '{role}' selected successfully.",
            "role": user.role
        }, status=status.HTTP_200_OK)

