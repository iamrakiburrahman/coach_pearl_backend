# Friends Endpoints

Back to index: [ENDPOINT_LIST.md](../ENDPOINT_LIST.md)

## Endpoint Inventory

- GET `/api/v1/friends/`
- GET `/api/v1/friends/suggestions/`
- GET `/api/v1/friends/requests/`
- POST `/api/v1/friends/request/`
- POST `/api/v1/friends/request/<uuid:pk>/accept/`
- POST `/api/v1/friends/request/<uuid:pk>/decline/`
- GET `/api/v1/friends/followers/`
- GET `/api/v1/friends/following/`
- POST `/api/v1/friends/follow/`
- POST `/api/v1/friends/unfollow/`
- POST `/api/v1/friends/remove-follower/`
- POST `/api/v1/friends/unfriend/`
- POST `/api/v1/friends/block/`
- POST `/api/v1/friends/unblock/`
- GET `/api/v1/friends/blocked/`

---

## GET /api/v1/friends/

### Description

Retrieves a list of accepted friendships for the authenticated user. Results are paginated and ordered by `created_at` descending (newest first).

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
      "friend_user": {
        "id": "22855ba5-9beb-4038-a7ca-5ff582718360",
        "email": "suggested@example.com",
        "full_name": "Suggested User",
        "avatar": null
      },
      "status": "ACCEPTED",
      "created_at": "2026-08-03T16:51:18.000Z",
      "accepted_at": "2026-08-03T16:51:18.000Z"
    }
  ]
}
```

---

## GET /api/v1/friends/suggestions/

### Description

Retrieves a list of friend suggestions for the authenticated user. Excludes the user themselves, admin users, and their current friends. Results are paginated and sorted by ID.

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
      "id": "22855ba5-9beb-4038-a7ca-5ff582718360",
      "email": "suggested@example.com",
      "full_name": "Suggested User",
      "avatar": null
    }
  ]
}
```

---

## GET /api/v1/friends/requests/

### Description

Retrieves a list of pending friend requests received by the authenticated user. Results are paginated and ordered by `created_at` descending (newest first).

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
      "friend_user": {
        "id": "11111111-2222-3333-4444-555555555555",
        "email": "requester@example.com",
        "full_name": "Requester User",
        "avatar": null
      },
      "status": "PENDING",
      "created_at": "2026-08-03T16:51:18.000Z",
      "accepted_at": null
    }
  ]
}
```

---

## POST /api/v1/friends/request/

### Description

Sends a friend request to another user. If a pending friend request already exists between the users, the friend request is removed (cancelled/toggled) and the follower relationship is cleaned up.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "receiver_id": "22855ba5-9beb-4038-a7ca-5ff582718360"
}
```

### Response Payload Reference

Success example when request is sent (201 Created):

```json
{
  "message": "Friend request sent successfully."
}
```

Success example when existing request is removed (200 OK):

```json
{
  "message": "Friend request removed successfully."
}
```

Error examples:

- Self request (400 Bad Request):
```json
{
  "message": "Cannot send a friend request to yourself."
}
```

- Already friends (400 Bad Request):
```json
{
  "message": "You are already friends."
}
```

- User blocked (400 Bad Request):
```json
{
  "message": "User is blocked."
}
```

- Missing `receiver_id` (400 Bad Request):
```json
{
  "error": "Receiver ID is required."
}
```

- Receiver not found (404 Not Found):
```json
{
  "error": "Receiver not found."
}
```

---

## POST /api/v1/friends/request/<uuid:pk>/decline/

### Description

Declines a pending friend request received by the authenticated user.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

None (friendship request ID is specified as a URL path parameter `pk`).

### Response Payload Reference

Success example (200 OK):

```json
{
  "message": "Friend request declined successfully."
}
```

Error example (404 Not Found):

```json
{
  "error": "Friend request not found."
}
```

---

## GET /api/v1/friends/followers/

### Description

Retrieves a list of followers for the authenticated user. Results are paginated.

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
      "id": "22855ba5-9beb-4038-a7ca-5ff582718360",
      "email": "follower@example.com",
      "full_name": "Follower User",
      "avatar": null
    }
  ]
}
```

---

## GET /api/v1/friends/following/

### Description

Retrieves a list of users the authenticated user is following. Results are paginated.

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
      "id": "22855ba5-9beb-4038-a7ca-5ff582718360",
      "email": "following@example.com",
      "full_name": "Following User",
      "avatar": null
    }
  ]
}
```

---

## POST /api/v1/friends/request/<uuid:pk>/accept/

### Description

Accepts a pending friend request received by the authenticated user. Automatically adds both users to each other's followers lists.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

None (friendship request ID is specified as a URL path parameter `pk`).

### Response Payload Reference

Success example (200 OK):

```json
{
  "message": "Friend request accepted successfully."
}
```

Error example (404 Not Found):

```json
{
  "error": "Friend request not found."
}
```

---

## POST /api/v1/friends/follow/

### Description

Follows another user.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "following_id": "22855ba5-9beb-4038-a7ca-5ff582718360"
}
```

### Response Payload Reference

Success example (201 Created):

```json
{
  "message": "Follow relationship added successfully."
}
```

Error example (400 Bad Request):

```json
{
  "message": "Follow relationship already exists."
}
```

---

## POST /api/v1/friends/unfollow/

### Description

Unfollows a user.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "following_id": "22855ba5-9beb-4038-a7ca-5ff582718360"
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "message": "Follow relationship removed successfully."
}
```

Error example (400 Bad Request):

```json
{
  "message": "Follow relationship does not exist."
}
```

---

## POST /api/v1/friends/remove-follower/

### Description

Removes a user from the authenticated user's followers list.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "follower_id": "22855ba5-9beb-4038-a7ca-5ff582718360"
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "message": "Follow relationship removed successfully."
}
```

Error example (400 Bad Request):

```json
{
  "message": "Follow relationship does not exist."
}
```

---

## POST /api/v1/friends/unfriend/

### Description

Removes a friend relationship and unfollows them.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "friend_id": "22855ba5-9beb-4038-a7ca-5ff582718360"
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "message": "Friendship removed successfully."
}
```

Error example (400 Bad Request):

```json
{
  "message": "Friendship does not exist or is not accepted."
}
```

---

## POST /api/v1/friends/block/

### Description

Blocks another user with **total bidirectional mutual isolation**:
- Both users become completely invisible to each other across the entire platform (feed posts, stories, comments, comment replies, user/coach profile detail lookups, online friends, direct message conversations, audio/video calls, friend requests, and group invites).
- Automatically and atomically deletes all mutual `Follow` records in both directions and marks any existing friendships as blocked.
- Only the blocker can view the blocked user in their personal blocked list (`GET /api/v1/friends/blocked/`).

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "block_user_id": "22855ba5-9beb-4038-a7ca-5ff582718360"
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "message": "User blocked successfully."
}
```

Error example (400 Bad Request):

```json
{
  "error": "Cannot block yourself."
}
```

---

## POST /api/v1/friends/unblock/

### Description

Unblocks a user. Only the user who initiated the block (`sender` of the block record) is permitted to unblock the target user.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "unblock_user_id": "22855ba5-9beb-4038-a7ca-5ff582718360"
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "message": "User unblocked successfully."
}
```

Error example when non-blocker attempts unblock (400 Bad Request):

```json
{
  "error": "Friendship does not exist or is not blocked."
}
```

---

## GET /api/v1/friends/blocked/

### Description

Retrieves the list of users explicitly blocked **by the authenticated user**. 
*Note:* The blocked user will receive an empty list (`[]`) because they did not initiate the block. Results are paginated.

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
      "id": "22855ba5-9beb-4038-a7ca-5ff582718360",
      "email": "blockeduser@example.com",
      "full_name": "Blocked User",
      "avatar": null
    }
  ]
}
```

---

### Related Tests

- `apps/friends/tests.py`
