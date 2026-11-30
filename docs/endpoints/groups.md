# Groups Endpoints

Back to index: [ENDPOINT_LIST.md](../ENDPOINT_LIST.md)

## Endpoint Inventory

- GET `/api/v1/groups/`
- POST `/api/v1/groups/`
- GET `/api/v1/groups/<uuid:pk>/`
- PUT `/api/v1/groups/<uuid:pk>/`
- PATCH `/api/v1/groups/<uuid:pk>/`
- DELETE `/api/v1/groups/<uuid:pk>/`
- POST `/api/v1/groups/<uuid:pk>/join/`
- POST `/api/v1/groups/<uuid:pk>/leave/`
- GET `/api/v1/groups/<uuid:pk>/members/`
- POST `/api/v1/groups/<uuid:group_id>/members/<uuid:user_id>/remove/`
- GET `/api/v1/groups/<uuid:group_id>/admins/`
- POST `/api/v1/groups/<uuid:group_id>/admins/`
- POST `/api/v1/groups/<uuid:group_id>/admins/<uuid:user_id>/`
- DELETE `/api/v1/groups/<uuid:group_id>/admins/<uuid:user_id>/`
- GET `/api/v1/groups/<uuid:group_id>/join-requests/`
- POST `/api/v1/groups/<uuid:group_id>/join-requests/<uuid:pk>/accept/`
- POST `/api/v1/groups/<uuid:group_id>/join-requests/<uuid:pk>/decline/`
- GET `/api/v1/groups/<uuid:group_id>/posts/`

- POST `/api/v1/groups/<uuid:group_id>/posts/`
- GET `/api/v1/groups/posts/<uuid:pk>/`
- PUT `/api/v1/groups/posts/<uuid:pk>/`
- PATCH `/api/v1/groups/posts/<uuid:pk>/`
- DELETE `/api/v1/groups/posts/<uuid:pk>/`
- POST `/api/v1/groups/<uuid:group_id>/reports/`
- GET `/api/v1/groups/<uuid:group_id>/reports/`
- POST `/api/v1/groups/reports/<uuid:pk>/resolve/`
- GET `/api/v1/groups/<uuid:group_id>/friends-to-invite/`
- POST `/api/v1/groups/<uuid:group_id>/invite/`
- GET `/api/v1/groups/invitations/`
- POST `/api/v1/groups/invitations/<uuid:pk>/accept/`
- POST `/api/v1/groups/invitations/<uuid:pk>/decline/`

---

## GET /api/v1/groups/

### Description

Retrieves a paginated list of groups. By default, it excludes groups that the authenticated user is already a member of. Filters can be applied via query parameters.

### Auth

- `Required` (Bearer token in authorization header)

### Query Parameters

- `my_groups` (string, optional): Set to `'true'` to list only the groups the authenticated user belongs to. Otherwise (if omitted or not `'true'`), lists only the groups the authenticated user does NOT belong to.
- `search` (string, optional): Filter groups by name or description containing the search query (case-insensitive).
- `page` (optional): Page number (default: 1).
- `page_size` (optional): Number of records per page (default: 10, max: 100).

### Response Payload Reference

Success example (200 OK):

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
      "owner": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
      "cover_image": "http://localhost:8000/media/group_covers/anxiety_group.png",
      "name": "Anxiety Support Group",
      "description": "A support group for those dealing with anxiety.",
      "privacy": "PUBLIC",
      "created_at": "2026-08-09T10:15:30Z"
    }
  ]
}
```

---

## POST /api/v1/groups/

### Description

Creates a new group. The authenticated user automatically becomes the owner and is added as an `OWNER` membership in the group.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

Use `multipart/form-data` or `application/json` with:

- `name` (string, required): The name of the group.
- `description` (string, optional): The description of the group.
- `privacy` (string, optional): Privacy level of the group (`PUBLIC`, `PRIVATE`, `SECRET`). Default is `PUBLIC`.
- `cover_image` (file, optional): An image to use as the group's cover image.

### Response Payload Reference

Success example (201 Created):

```json
{
  "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
  "owner": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
  "cover_image": null,
  "name": "Anxiety Support Group",
  "description": "A support group for those dealing with anxiety.",
  "privacy": "PUBLIC",
  "created_at": "2026-08-09T10:15:30Z"
}
```

---

## GET /api/v1/groups/<uuid:pk>/

### Description

Retrieves the details of a specific group.

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
  "owner": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
  "cover_image": "http://localhost:8000/media/group_covers/anxiety_group.png",
  "name": "Anxiety Support Group",
  "description": "A support group for those dealing with anxiety.",
  "privacy": "PUBLIC",
  "created_at": "2026-08-09T10:15:30Z"
}
```

Error example (404 Not Found):

```json
{
  "detail": "Not found."
}
```

---

## PUT /api/v1/groups/<uuid:pk>/

### Description

Updates all fields of an existing group.

### Auth

- `Required` (Bearer token in authorization header)
- **Permissions**: The authenticated user must be a group Owner or Admin (`IsGroupAdminOrOwner`).

### Request Payload Reference

```json
{
  "name": "Updated Anxiety Support Group",
  "description": "An updated description for the anxiety support group.",
  "privacy": "PRIVATE"
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
  "owner": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
  "cover_image": "http://localhost:8000/media/group_covers/anxiety_group.png",
  "name": "Updated Anxiety Support Group",
  "description": "An updated description for the anxiety support group.",
  "privacy": "PRIVATE",
  "created_at": "2026-08-09T10:15:30Z"
}
```

---

## PATCH /api/v1/groups/<uuid:pk>/

### Description

Partially updates an existing group.

### Auth

- `Required` (Bearer token in authorization header)
- **Permissions**: The authenticated user must be a group Owner or Admin (`IsGroupAdminOrOwner`).

### Request Payload Reference

```json
{
  "privacy": "PRIVATE"
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
  "owner": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
  "cover_image": "http://localhost:8000/media/group_covers/anxiety_group.png",
  "name": "Anxiety Support Group",
  "description": "A support group for those dealing with anxiety.",
  "privacy": "PRIVATE",
  "created_at": "2026-08-09T10:15:30Z"
}
```

---

## DELETE /api/v1/groups/<uuid:pk>/

### Description

Deletes a specific group.

### Auth

- `Required` (Bearer token in authorization header)
- **Permissions**: The authenticated user must be the group Owner (`IsGroupOwner`).

### Response Payload Reference

Success example (204 No Content):

(No response body)

---

## POST /api/v1/groups/<uuid:pk>/join/

### Description

Attempts to join a specific group based on its privacy setting:
- **`PUBLIC` groups**: Immediately creates a membership record with role `MEMBER` and increments the member count. Returns `201 Created`.
- **`PRIVATE` groups**: Creates a `GroupJoinRequest` in `PENDING` status and dispatches a notification to the group owner and admins. Does not create a membership until approved. Returns `200 OK`.
- **`SECRET` groups**: Rejects the request with `403 Forbidden` ("Secret groups can only be joined via direct invitation.").

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example for **PUBLIC** group (201 Created):

```json
{
  "id": "7fa85f64-5717-4562-b3fc-2c963f66aba7",
  "group": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
  "user": {
    "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
    "email": "jane@example.com",
    "role": "user",
    "profile_data": {
      "full_name": "Jane Doe",
      "avatar": "avatar_jane.png",
      "bio": "Fresh air lover!"
    }
  },
  "role": "MEMBER",
  "joined_at": "2026-08-09T11:00:00Z"
}
```

Success example for **PRIVATE** group (200 OK):

```json
{
  "detail": "Join request submitted. Awaiting approval from group admin.",
  "status": "PENDING",
  "join_request": {
    "id": "c1f7a2d4-1189-42b7-a3f1-7f9b889d1234",
    "group": {
      "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
      "name": "Mindful Warriors",
      "cover_image": null,
      "description": "Private support space"
    },
    "user": {
      "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
      "email": "jane@example.com",
      "role": "user"
    },
    "status": "PENDING",
    "created_at": "2026-08-09T11:05:00Z",
    "responded_at": null,
    "responded_by": null
  }
}
```

Error example - Already a member (400 Bad Request):

```json
{
  "detail": "You are already a member of this group."
}
```

Error example - Duplicate pending join request (400 Bad Request):

```json
{
  "detail": "A join request is already pending for this group."
}
```

Error example - Secret group (403 Forbidden):

```json
{
  "detail": "Secret groups can only be joined via direct invitation."
}
```

---


## POST /api/v1/groups/<uuid:pk>/leave/

### Description

Leaves a specific group. Deletes the membership record of the authenticated user in the group.

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (204 No Content):

(No response body)

---

## GET /api/v1/groups/<uuid:pk>/members/

### Description

Retrieves a paginated list of members (memberships) for a specific group.

### Auth

- `Required` (Bearer token in authorization header)
- **Permissions**: The authenticated user must be a member of the group (`IsGroupMember`).

### Query Parameters

- `page` (optional): Page number (default: 1).
- `page_size` (optional): Number of records per page (default: 10, max: 100).

### Response Payload Reference

Success example (200 OK):

```json
{
  "count": 2,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "7fa85f64-5717-4562-b3fc-2c963f66aba7",
      "group": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
      "user": {
        "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
        "email": "jane@example.com",
        "role": "user",
        "profile_data": {
          "full_name": "Jane Doe",
          "avatar": "avatar_jane.png",
          "bio": "Fresh air lover!"
        }
      },
      "role": "OWNER",
      "joined_at": "2026-08-09T10:15:30Z"
    },
    {
      "id": "8fa85f64-5717-4562-b3fc-2c963f66aba8",
      "group": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
      "user": {
        "id": "f5e4d3c2-b1a0-9e8d-7c6b-5a4f3e2d1c0b",
        "email": "john@example.com",
        "role": "user",
        "profile_data": {
          "full_name": "John Smith",
          "avatar": "avatar_john.png",
          "bio": "Hello world!"
        }
      },
      "role": "MEMBER",
      "joined_at": "2026-08-09T11:00:00Z"
    }
  ]
}
```

---

## POST /api/v1/groups/<uuid:group_id>/members/<uuid:user_id>/remove/

### Description

Removes a member from the group (also accepts `DELETE`).
- **Group owners** can remove any regular member or admin (except themselves).
- **Group admins** can remove regular members, but cannot remove the group owner or another admin.
- Recomputes `member_count` and sends an in-app `GROUP_MEMBER_REMOVED` notification to the removed user.

### Auth

- `Required` (Bearer token in authorization header, group owner or admin)

### Response Payload Reference

Success example (200 OK):

```json
{
  "detail": "Member removed from the group."
}
```

Error examples:
- Non-admin caller / admin trying to remove another admin (`403 Forbidden`):
```json
{
  "detail": "Only group admins or owners can remove members."
}
```
- Removing owner or self or non-member (`400 Bad Request`):
```json
{
  "detail": "Group owner cannot be removed from the group."
}
```

---

## GET /api/v1/groups/<uuid:group_id>/admins/

### Description

Retrieves the list of all administrators (including members with role `ADMIN` and the `OWNER`) for a specific group.

### Auth

- `Required` (Bearer token in authorization header)
- **Permissions**: The authenticated user must be a member or owner of the group.

### Response Payload Reference

Success example (200 OK):

```json
[
  {
    "id": "7fa85f64-5717-4562-b3fc-2c963f66aba7",
    "group": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
    "user": {
      "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
      "email": "jane@example.com",
      "role": "user",
      "profile_data": {
        "full_name": "Jane Doe",
        "avatar": "avatar_jane.png",
        "bio": "Fresh air lover!"
      }
    },
    "role": "OWNER",
    "joined_at": "2026-08-09T10:15:30Z"
  },
  {
    "id": "8fa85f64-5717-4562-b3fc-2c963f66aba8",
    "group": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
    "user": {
      "id": "f5e4d3c2-b1a0-9e8d-7c6b-5a4f3e2d1c0b",
      "email": "john@example.com",
      "role": "user",
      "profile_data": {
        "full_name": "John Smith",
        "avatar": "avatar_john.png",
        "bio": "Hello world!"
      }
    },
    "role": "ADMIN",
    "joined_at": "2026-08-09T11:00:00Z"
  }
]
```

---

## POST /api/v1/groups/<uuid:group_id>/admins/ (and /api/v1/groups/<uuid:group_id>/admins/<uuid:user_id>/)

### Description

Promote a group member to `ADMIN`.
- Only the **group owner** can add or promote admins.
- The target user must already be an existing member of the group.
- Can be invoked either via `POST /api/v1/groups/<uuid:group_id>/admins/` with body `{"user_id": "<uuid>"}` or directly via `POST /api/v1/groups/<uuid:group_id>/admins/<uuid:user_id>/`.
- Dispatches an in-app `Notification` to the target user.

### Auth

- `Required` (Bearer token in authorization header, group owner only)

### Request Payload (when using `/admins/`)

```json
{
  "user_id": "f5e4d3c2-b1a0-9e8d-7c6b-5a4f3e2d1c0b"
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "8fa85f64-5717-4562-b3fc-2c963f66aba8",
  "group": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
  "user": {
    "id": "f5e4d3c2-b1a0-9e8d-7c6b-5a4f3e2d1c0b",
    "email": "john@example.com",
    "role": "user",
    "profile_data": {
      "full_name": "John Smith",
      "avatar": "avatar_john.png",
      "bio": "Hello world!"
    }
  },
  "role": "ADMIN",
  "joined_at": "2026-08-09T11:00:00Z"
}
```

Error example - Non-owner (403 Forbidden):

```json
{
  "detail": "Only the group owner can add group admins."
}
```

Error example - User not a member (400 Bad Request):

```json
{
  "detail": "User must be a member of the group to be made an admin."
}
```

---

## DELETE /api/v1/groups/<uuid:group_id>/admins/<uuid:user_id>/

### Description

Remove a group admin and demote their role back to regular `MEMBER`.
- Only the **group owner** can remove or demote admins.
- The target user must currently have the role `ADMIN`.
- Dispatches an in-app `Notification` to the demoted user.

### Auth

- `Required` (Bearer token in authorization header, group owner only)

### Response Payload Reference

Success example (200 OK):

```json
{
  "detail": "john@example.com is no longer an admin of this group.",
  "membership": {
    "id": "8fa85f64-5717-4562-b3fc-2c963f66aba8",
    "group": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
    "user": {
      "id": "f5e4d3c2-b1a0-9e8d-7c6b-5a4f3e2d1c0b",
      "email": "john@example.com",
      "role": "user"
    },
    "role": "MEMBER",
    "joined_at": "2026-08-09T11:00:00Z"
  }
}
```

Error example - Target user is not an admin (400 Bad Request):

```json
{
  "detail": "User is not an admin of this group."
}
```

---

## GET /api/v1/groups/<uuid:group_id>/join-requests/

### Description

Retrieves a paginated list of membership join requests for a group. Only the group owner or group admins can access this endpoint.

### Auth

- `Required` (Bearer token in authorization header)
- **Permissions**: The authenticated user must be the group owner or a group admin (`IsGroupAdminOrOwner`).

### Query Parameters

- `status` (string, optional): Filter by request status: `PENDING` (default), `ACCEPTED`, `DECLINED`, or `ALL` to return all statuses.
- `page` (integer, optional): Page number.
- `page_size` (integer, optional): Number of results per page.

### Response Payload Reference

Success example (200 OK):

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "c1f7a2d4-1189-42b7-a3f1-7f9b889d1234",
      "group": {
        "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
        "name": "Mindful Warriors",
        "cover_image": null,
        "description": "Private support space"
      },
      "user": {
        "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
        "email": "jane@example.com",
        "role": "user",
        "profile_data": {
          "full_name": "Jane Doe",
          "avatar": "avatar_jane.png",
          "bio": "Fresh air lover!"
        }
      },
      "status": "PENDING",
      "created_at": "2026-08-09T11:05:00Z",
      "responded_at": null,
      "responded_by": null
    }
  ]
}
```

Error example - Forbidden for non-admins (403 Forbidden):

```json
{
  "detail": "Only group admins or owners can view join requests."
}
```

---

## POST /api/v1/groups/<uuid:group_id>/join-requests/<uuid:pk>/accept/

### Description

Accepts a pending join request. Promotes the requesting user to a group `MEMBER`, increments the group's `member_count`, marks the request `ACCEPTED` with responder details and timestamp, and sends a notification to the applicant.

### Auth

- `Required` (Bearer token in authorization header)
- **Permissions**: The authenticated user must be the group owner or a group admin (`IsGroupAdminOrOwner`).

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "c1f7a2d4-1189-42b7-a3f1-7f9b889d1234",
  "group": {
    "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
    "name": "Mindful Warriors",
    "cover_image": null,
    "description": "Private support space"
  },
  "user": {
    "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
    "email": "jane@example.com",
    "role": "user"
  },
  "status": "ACCEPTED",
  "created_at": "2026-08-09T11:05:00Z",
  "responded_at": "2026-08-09T11:15:30Z",
  "responded_by": {
    "id": "f5e4d3c2-b1a0-9e8d-7c6b-5a4f3e2d1c0b",
    "email": "owner@example.com",
    "role": "coach"
  }
}
```

Error example - Not pending (400 Bad Request):

```json
{
  "detail": "Only pending join requests can be accepted."
}
```

---

## POST /api/v1/groups/<uuid:group_id>/join-requests/<uuid:pk>/decline/

### Description

Declines a pending join request. Marks the request `DECLINED` with responder details and timestamp, and sends a notification to the applicant. No group membership is created.

### Auth

- `Required` (Bearer token in authorization header)
- **Permissions**: The authenticated user must be the group owner or a group admin (`IsGroupAdminOrOwner`).

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "c1f7a2d4-1189-42b7-a3f1-7f9b889d1234",
  "group": {
    "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
    "name": "Mindful Warriors",
    "cover_image": null,
    "description": "Private support space"
  },
  "user": {
    "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
    "email": "jane@example.com",
    "role": "user"
  },
  "status": "DECLINED",
  "created_at": "2026-08-09T11:05:00Z",
  "responded_at": "2026-08-09T11:16:10Z",
  "responded_by": {
    "id": "f5e4d3c2-b1a0-9e8d-7c6b-5a4f3e2d1c0b",
    "email": "owner@example.com",
    "role": "coach"
  }
}
```

Error example - Not pending (400 Bad Request):

```json
{
  "detail": "Only pending join requests can be declined."
}
```

---

## GET /api/v1/groups/<uuid:group_id>/posts/


### Description

Retrieves a paginated list of posts for a specific group. Members/owners of the group can retrieve all approved posts, plus their own unapproved posts. Group admins/owners can see all posts including unapproved ones.

### Auth

- `Required` (Bearer token)

### Response Payload Reference

Success example (200 OK):

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
      "post_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "group": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
      "user": {
        "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
        "email": "jane@example.com",
        "role": "user",
        "profile_data": {
          "full_name": "Jane Doe",
          "avatar": "avatar_jane.png",
          "bio": "Fresh air lover!"
        }
      },
      "author": {
        "display_name": "Jane Doe",
        "is_anonymous": false
      },
      "caption": "Hey group!",
      "media": [],
      "like_count": 0,
      "comment_count": 0,
      "is_approved": true,
      "is_anonymous": false,
      "is_owner": true,
      "created_at": "2026-08-09T10:15:30Z"
    }
  ]
}
```

---

## POST /api/v1/groups/<uuid:group_id>/posts/

### Description

Creates a new group post. Optional media and anonymous options are supported. If `is_anonymous` is `True`, the author data is stored in the database but masked (`user: null`) in the API responses, and an `author` object is returned with a persistent group-scoped participant name (e.g. `Anonymous participant 129`). The `is_owner` boolean flag is always returned to indicate if the requesting user is the post owner.

### Auth

- `Required` (Bearer token)

### Request Payload Reference

Use `multipart/form-data` with:

- `caption` (string, required): Post content.
- `is_anonymous` (boolean, optional): Set to `true` to post anonymously.
- `media` (file, optional, multiple): Images or videos to attach.

### Response Payload Reference

Success example (201 Created - Anonymous):

```json
{
  "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
  "post_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "group": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
  "user": null,
  "author": {
    "display_name": "Anonymous participant 129",
    "is_anonymous": true
  },
  "caption": "A secret message!",
  "media": [],
  "like_count": 0,
  "comment_count": 0,
  "is_approved": true,
  "is_anonymous": true,
  "is_owner": true,
  "created_at": "2026-08-09T10:15:30Z"
}
```

---

## GET /api/v1/groups/posts/<uuid:pk>/

### Description

Retrieves the details of a specific group post.

---

## PUT/PATCH /api/v1/groups/posts/<uuid:pk>/

### Description

Updates a specific group post. Only the creator of the post can update it.

---

## DELETE /api/v1/groups/posts/<uuid:pk>/

### Description

Deletes a specific group post. Can be performed by the post creator, group owner, or group admins.

---

## POST /api/v1/groups/<uuid:group_id>/reports/

### Description

Reports a user in the group to the group admin/owner.

### Request Payload Reference

```json
{
  "reported_user": "reported-user-uuid",
  "reason": "Harassment",
  "details": "Inappropriate posts."
}
```

### Response Payload Reference

Success example (201 Created):

```json
{
  "id": "9a8b7c6d-5e4f-3a2b-1c0d-e9f8a7b6c5d4",
  "group": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
  "reporter": {
    "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
    "email": "jane@example.com",
    "role": "user"
  },
  "reported_user": "reported-user-uuid",
  "reported_user_info": {
    "id": "reported-user-uuid",
    "email": "bad_user@example.com",
    "role": "user"
  },
  "reason": "Harassment",
  "details": "Inappropriate posts.",
  "status": "PENDING",
  "resolution_message": null,
  "created_at": "2026-08-09T10:15:30Z",
  "resolved_at": null
}
```

---

## GET /api/v1/groups/<uuid:group_id>/reports/

### Description

Retrieves a paginated list of reports submitted in this group. Accessible only to group admins/owners. Defaults to pending reports so resolved reports clear from the active queue.

### Query Parameters

- `status` (string, optional): Filter by status (`PENDING` default, `RESOLVED`, or `ALL`).

---

## POST /api/v1/groups/reports/<uuid:pk>/resolve/

### Description

Resolves a report with an optional resolution message (defaults to `"Resolved by group admin."` if omitted). Accessible only to group admins/owners.

### Request Payload Reference

```json
{
  "resolution_message": "User has been warned and posts removed."
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "9a8b7c6d-5e4f-3a2b-1c0d-e9f8a7b6c5d4",
  "group": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
  "reporter": {
    "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
    "email": "jane@example.com",
    "role": "user"
  },
  "reported_user": "reported-user-uuid",
  "reported_user_info": {
    "id": "reported-user-uuid",
    "email": "bad_user@example.com",
    "role": "user"
  },
  "reason": "Harassment",
  "details": "Inappropriate posts.",
  "status": "RESOLVED",
  "resolution_message": "User has been warned and posts removed.",
  "created_at": "2026-08-09T10:15:30Z",
  "resolved_at": "2026-08-09T10:20:00Z"
}
```

---

## GET /api/v1/groups/<uuid:group_id>/friends-to-invite/

### Description

Retrieves a list of the user's friends who are NOT currently in the group and do not have pending invitations.

---

## POST /api/v1/groups/<uuid:group_id>/invite/

### Description

Invites a friend to the group.

### Request Payload Reference

```json
{
  "user_id": "friend-user-uuid"
}
```

---

## GET /api/v1/groups/invitations/

### Description

Retrieves a list of pending group invitations for the authenticated user.

---

## POST /api/v1/groups/invitations/<uuid:pk>/accept/

### Description

Accepts a group invitation. The user automatically joins the group as a `MEMBER`.

---

## POST /api/v1/groups/invitations/<uuid:pk>/decline/

### Description

Declines a group invitation.

---


### Related Tests

- `apps/groups/tests.py`
