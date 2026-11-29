# Social Endpoints

Back to index: [ENDPOINT_LIST.md](../ENDPOINT_LIST.md)

## Endpoint Inventory

- GET `/api/v1/social/posts/`
- POST `/api/v1/social/posts/`
- GET `/api/v1/social/posts/<uuid:pk>/`
- PUT `/api/v1/social/posts/<uuid:pk>/`
- PATCH `/api/v1/social/posts/<uuid:pk>/`
- DELETE `/api/v1/social/posts/<uuid:pk>/`
- POST `/api/v1/social/posts/<uuid:pk>/like/`
- GET `/api/v1/social/posts/<uuid:pk>/comment/`
- POST `/api/v1/social/posts/<uuid:pk>/comment/`
- GET `/api/v1/social/comments/<uuid:pk>/`
- DELETE `/api/v1/social/comments/<uuid:pk>/`
- GET `/api/v1/social/comments/<uuid:pk>/reply/`
- POST `/api/v1/social/comments/<uuid:pk>/reply/`
- GET `/api/v1/social/stories/`
- POST `/api/v1/social/stories/`
- GET `/api/v1/social/stories/<uuid:pk>/`
- DELETE `/api/v1/social/stories/<uuid:pk>/`

---

## GET /api/v1/social/posts/

### Description

Retrieves a paginated list of posts. Filters can be applied via query parameters to retrieve the current user's posts, their friends' posts, or a global feed. Group posts are excluded from this endpoint (they are only retrieved via the specific group posts endpoint `/api/v1/groups/<group_id>/posts/`).

### Auth

- `Required` (Bearer token in authorization header)

### Query Parameters

- `is_self` (optional): Set to `true` to retrieve only the authenticated user's posts.
- `is_friend` (optional): Set to `true` to retrieve posts from the user's friends.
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
      "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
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
      "caption": "Enjoying the fresh air today!",
      "media": [
        {
          "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
          "post": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
          "file": "http://localhost:8000/media/post_media/sunny_day.jpg",
          "media_type": "image/jpeg",
          "sort_order": 0
        }
      ],
      "like_count": 5,
      "comment_count": 2,
      "is_anonymous": false,
      "is_owner": true,
      "created_at": "2026-08-01T10:15:30Z"
    }
  ]
}
```

---

## POST /api/v1/social/posts/

### Description

Creates a new post. Supports multipart/form-data for uploading media files along with the post.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

Use `multipart/form-data` with:

- `caption` (string): The text content of the post.
- `visibility` (string, optional): One of `PUBLIC`, `FRIENDS`, or `PRIVATE` (default: `PUBLIC`).
- `media` (file, optional, multiple): One or more image/video files to attach to the post.

*Note: Supported media extensions are `.jpg`, `.jpeg`, `.png`, `.gif`, `.mp4`, `.mov`, `.avi`. Uploading unsupported file types returns a 400 Bad Request error.*

Choice values for `visibility`:
- `PUBLIC` (Public)
- `FRIENDS` (Friends)
- `PRIVATE` (Private)

### Response Payload Reference

Success example (201 Created):

```json
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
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
  "caption": "Enjoying the fresh air today!",
  "media": [
    {
      "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
      "post": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "file": "http://localhost:8000/media/post_media/sunny_day.jpg",
      "media_type": "image/jpeg",
      "sort_order": 0
    }
  ],
  "like_count": 0,
  "comment_count": 0,
  "created_at": "2026-08-01T10:15:30Z"
}
```

Error example (400 Bad Request - unsupported file type):

```json
{
  "error": "File not supported."
}
```

---

## GET /api/v1/social/posts/<uuid:pk>/

### Description

Retrieves the details of a specific post.

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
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
  "caption": "Enjoying the fresh air today!",
  "media": [
    {
      "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
      "post": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "file": "http://localhost:8000/media/post_media/sunny_day.jpg",
      "media_type": "image/jpeg",
      "sort_order": 0
    }
  ],
  "like_count": 5,
  "comment_count": 2,
  "created_at": "2026-08-01T10:15:30Z"
}
```

Error example (404 Not Found):

```json
{
  "detail": "Not found."
}
```

---

## PUT /api/v1/social/posts/<uuid:pk>/

### Description

Updates all fields of an existing post.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "caption": "Updated caption for my post"
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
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
  "caption": "Updated caption for my post",
  "media": [],
  "like_count": 5,
  "comment_count": 2,
  "created_at": "2026-08-01T10:15:30Z"
}
```

---

## PATCH /api/v1/social/posts/<uuid:pk>/

### Description

Partially updates an existing post.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "caption": "Partially updated caption"
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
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
  "caption": "Partially updated caption",
  "media": [],
  "like_count": 5,
  "comment_count": 2,
  "created_at": "2026-08-01T10:15:30Z"
}
```

---

## DELETE /api/v1/social/posts/<uuid:pk>/

### Description

Deletes a specific post.

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (204 No Content):

(No response body)

---

## POST /api/v1/social/posts/<uuid:pk>/like/

### Description

Toggles the like status on a post for the authenticated user. If the post is already liked by the user, this action will unlike it. If it is not liked, this action will like it.

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (200 OK - when liked):

```json
{
  "message": "Post liked."
}
```

Success example (200 OK - when unliked):

```json
{
  "message": "Post unliked."
}
```

---

## GET /api/v1/social/posts/<uuid:pk>/comment/

### Description

Retrieves comments for a specific post. Results are paginated and ordered by `created_at` descending (newest first).

### Auth

- `Required` (Bearer token in authorization header)

### Query Parameters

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
      "id": "7fa85f64-5717-4562-b3fc-2c963f66aba7",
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
      "parent": null,
      "post": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "content": "This is a great post!",
      "is_anonymous": false,
      "is_owner": true,
      "created_at": "2026-08-01T11:00:00Z"
    }
  ]
}
```

---

## POST /api/v1/social/posts/<uuid:pk>/comment/

### Description

Creates a comment on a specific post. Supports anonymous comment creation in group posts by passing `is_anonymous: true`. When anonymous, the real user is stored internally in the database, `user` is returned as `null` in the API response, and an `author` object containing the persistent group-scoped anonymous participant name (e.g. `Anonymous participant 129`) is returned. The `is_owner` boolean flag indicates if the requesting user is the creator of the comment.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "content": "This is a new comment.",
  "is_anonymous": false
}
```

- `content` (string, required): Comment text content.
- `is_anonymous` (boolean, optional): Set to `true` to post comment anonymously (supported for group posts where authenticated user is a group member/owner).

### Response Payload Reference

Success example (201 Created - Standard):

```json
{
  "id": "7fa85f64-5717-4562-b3fc-2c963f66aba7",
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
  "parent": null,
  "post": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "content": "This is a new comment.",
  "is_anonymous": false,
  "is_owner": true,
  "created_at": "2026-08-01T11:00:00Z"
}
```

Success example (201 Created - Anonymous in Group Post):

```json
{
  "id": "7fa85f64-5717-4562-b3fc-2c963f66aba7",
  "user": null,
  "author": {
    "display_name": "Anonymous participant 129",
    "is_anonymous": true
  },
  "parent": null,
  "post": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "content": "This is an anonymous comment in a group.",
  "is_anonymous": true,
  "is_owner": true,
  "created_at": "2026-08-01T11:00:00Z"
}
```

---

## GET /api/v1/social/comments/<uuid:pk>/

### Description

Retrieves the details of a specific comment or reply.

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "7fa85f64-5717-4562-b3fc-2c963f66aba7",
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
  "parent": null,
  "post": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "content": "This is a comment.",
  "is_anonymous": false,
  "is_owner": true,
  "created_at": "2026-08-01T11:00:00Z"
}
```

---

## DELETE /api/v1/social/comments/<uuid:pk>/

### Description

Deletes a specific comment (or reply). Any child replies are automatically cascade-deleted, and the post's `comment_count` is recalculated.

Permission is granted if the requesting user is:
- The author of the comment (including anonymous comments)
- The author of the post
- The owner or admin of the group (if the comment belongs to a group post)

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (204 No Content):

(No response body)

---

## GET /api/v1/social/comments/<uuid:pk>/reply/

### Description

Retrieves replies to a specific comment (using the comment's UUID). Results are paginated and ordered by `created_at` descending (newest first).

### Auth

- `Required` (Bearer token in authorization header)

### Query Parameters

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
      "id": "9fa85f64-5717-4562-b3fc-2c963f66aba9",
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
      "author": {
        "display_name": "John Smith",
        "is_anonymous": false
      },
      "parent": "7fa85f64-5717-4562-b3fc-2c963f66aba7",
      "post": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "content": "I agree with your comment!",
      "is_anonymous": false,
      "is_owner": false,
      "created_at": "2026-08-01T11:05:00Z"
    }
  ]
}
```

---

## POST /api/v1/social/comments/<uuid:pk>/reply/

### Description

Creates a reply to a specific comment. Supports `is_anonymous: true` for group posts, which reuses the authenticated user's persistent anonymous identity in that group. Returns `is_owner: true` for the requesting user.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "content": "Replying to the comment.",
  "is_anonymous": false
}
```

### Response Payload Reference

Success example (201 Created):

```json
{
  "id": "9fa85f64-5717-4562-b3fc-2c963f66aba9",
  "user": null,
  "author": {
    "display_name": "Anonymous participant 129",
    "is_anonymous": true
  },
  "parent": "7fa85f64-5717-4562-b3fc-2c963f66aba7",
  "post": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "content": "Replying to the comment anonymously.",
  "is_anonymous": true,
  "is_owner": true,
  "created_at": "2026-08-01T11:05:00Z"
}
```

---

## GET /api/v1/social/stories/

### Description

Retrieves a paginated list of active stories for the authenticated user, ordered by `created_at` descending (newest first).

### Auth

- `Required` (Bearer token in authorization header)

### Query Parameters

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
      "media": "http://localhost:8000/media/story_media/test_story.png",
      "media_type": "image/png",
      "expires_at": "2026-08-04T17:00:00Z",
      "view_count": 0,
      "created_at": "2026-08-03T17:00:00Z"
    }
  ]
}
```

---

## GET /api/v1/social/stories/friends/

### Description

Retrieves a paginated list of active stories posted by the authenticated user's accepted friends, ordered by `created_at` descending (newest first). Stories from blocked users or accounts are automatically excluded. By default, only unexpired stories (`expires_at > now`) are returned.

### Auth

- `Required` (Bearer token in authorization header)

### Query Parameters

- `page` (optional): Page number (default: 1).
- `page_size` (optional): Number of records per page (default: 10, max: 100).
- `include_expired` (optional): Set to `true` to include expired stories (default: `false`).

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
      "user": {
        "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
        "email": "friend@example.com",
        "role": "user",
        "profile_data": {
          "full_name": "Friend User",
          "avatar": "avatar_friend.png",
          "bio": "Hello there!"
        }
      },
      "media": "http://localhost:8000/media/story_media/test_story.png",
      "media_type": "image/png",
      "expires_at": "2026-10-15T10:00:00Z",
      "view_count": 0,
      "created_at": "2026-10-14T10:00:00Z"
    }
  ]
}
```

Error example (401 Unauthorized):

```json
{
  "detail": "Authentication credentials were not provided."
}
```

---

## POST /api/v1/social/stories/

### Description

Creates/uploads a new story. Supports multipart/form-data. Stories expire automatically 24 hours after creation.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

Use `multipart/form-data` with:

- `media` (file): The image/video file to post as a story.
- `media_type` (string): The MIME type of the file.

*Note: Supported media extensions are `.jpg`, `.jpeg`, `.png`, `.gif`, `.mp4`, `.mov`, `.avi`. Uploading unsupported file types returns a 400 Bad Request error.*

### Response Payload Reference

Success example (201 Created):

```json
{
  "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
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
  "media": "http://localhost:8000/media/story_media/test_story.png",
  "media_type": "image/png",
  "expires_at": "2026-08-04T17:00:00Z",
  "view_count": 0,
  "created_at": "2026-08-03T17:00:00Z"
}
```

Error example (400 Bad Request - unsupported file type):

```json
{
  "media": [
    "File type not supported."
  ]
}
```

---

## GET /api/v1/social/stories/<uuid:pk>/

### Description

Retrieves the details of a specific story.

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "e44d5c90-951c-4b36-a36c-2f9f1b4028fa",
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
  "media": "http://localhost:8000/media/story_media/test_story.png",
  "media_type": "image/png",
  "expires_at": "2026-08-04T17:00:00Z",
  "view_count": 0,
  "created_at": "2026-08-03T17:00:00Z"
}
```

Error example (404 Not Found):

```json
{
  "detail": "Not found."
}
```

---

## DELETE /api/v1/social/stories/<uuid:pk>/

### Description

Deletes a specific story.

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (204 No Content):

(No response body)

---

### Related Tests

- `apps/social/tests.py`
