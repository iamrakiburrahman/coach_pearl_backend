# Main Endpoints

Back to index: [ENDPOINT_LIST.md](../ENDPOINT_LIST.md)

## Endpoint Inventory

- `GET /.well-known/assetlinks.json` — Android Digital Asset Links statement list (public)
- `GET /.well-known/apple-app-site-association` — Apple App Site Association (AASA) for iOS Universal Links (public)
- `GET /api/v1/main/policies/` — List all platform policies
- `GET /api/v1/main/policies/<str:policy_type>/` — Retrieve a specific policy by type
- `POST /api/v1/main/reports/` — Report a user to the admin
- `GET /api/v1/main/notifications/` — List notifications for the authenticated user/coach (paginated, with search & filters)
- `GET /api/v1/main/notifications/unread-count/` — Get unread notifications count
- `GET /api/v1/main/notifications/<uuid:pk>/` — Get a notification detail
- `PATCH /api/v1/main/notifications/<uuid:pk>/read/` — Mark a single notification as read
- `POST /api/v1/main/notifications/mark-read/` — Mark notifications as read in bulk (by IDs or mark_all=true)
- `DELETE /api/v1/main/notifications/<uuid:pk>/` — Delete a specific notification
- `POST /api/v1/main/notifications/bulk-delete/` — Delete multiple notifications in bulk

---

## `GET /.well-known/assetlinks.json`

### Description

Serves the Digital Asset Links statement list for Android App Links domain verification. The contents are dynamically served from active `AppVerification` model entries configured via the Django admin panel (or defaults if none are active).

### Auth

- None (Publicly accessible)

### Headers

- Content-Type: `application/json`

### Response Payload Reference

Success example (200 OK):
```json
[
  {
    "relation": [
      "delegate_permission/common.handle_all_urls"
    ],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.newproject",
      "sha256_cert_fingerprints": [
        "C0:7B:6F:93:BD:E7:B9:8F:1F:56:FF:A5:DD:87:82:4A:D2:C5:ED:EC:0B:47:D0:56:51:34:48:1B:04:01:DE:2E"
      ]
    }
  }
]
```

---

## `GET /.well-known/apple-app-site-association`

### Description

Serves the Apple App Site Association (AASA) JSON file for iOS Universal Links domain verification. The contents are dynamically served from active `AppVerification` model entries configured via the Django admin panel (or defaults if none are active).

### Auth

- None (Publicly accessible)

### Headers

- Content-Type: `application/json`

### Response Payload Reference

Success example (200 OK):
```json
{
  "applinks": {
    "apps": [],
    "details": [
      {
        "appID": "TEAMID.com.example.newproject",
        "paths": [
          "*"
        ]
      }
    ]
  },
  "webcredentials": {
    "apps": [
      "TEAMID.com.example.newproject"
    ]
  }
}
```

---

## `GET /api/v1/main/policies/`

### Description

Lists all platform policies. This endpoint is completely public.

### Auth

- None (Publicly accessible)

### Response Payload Reference

Success example (200 OK):
```json
[
  {
    "id": "e8a93b2a-1c66-4e55-89b5-99ee84be39fb",
    "type": "PRIVACY",
    "content": "Our Privacy Policy content...",
    "created_at": "2026-08-14T06:17:00Z",
    "updated_at": "2026-08-14T06:17:00Z"
  },
  {
    "id": "f9b83b2a-2c77-4f66-90c6-00ee84be40ac",
    "type": "TERMS",
    "content": "Our Terms and Conditions content...",
    "created_at": "2026-08-14T06:17:00Z",
    "updated_at": "2026-08-14T06:17:00Z"
  }
]
```

---

## `GET /api/v1/main/policies/<str:policy_type>/`

### Description

Retrieves the text and details of a specific policy by type (e.g. `TERMS`, `HELP`, `PRIVACY`, `PAYMENT`, `MEDICAL`). This endpoint is completely public and case-insensitive.

### Auth

- None (Publicly accessible)

### URL Parameters

- `policy_type`: The code of the policy type. Supported choices are: `TERMS`, `HELP`, `PRIVACY`, `PAYMENT`, `MEDICAL`.

### Response Payload Reference

Success example (200 OK):
```json
{
  "id": "e8a93b2a-1c66-4e55-89b5-99ee84be39fb",
  "type": "PRIVACY",
  "content": "Our Privacy Policy",
  "created_at": "2026-08-14T06:17:00Z",
  "updated_at": "2026-08-14T06:17:00Z"
}
```

Error example (404 Not Found - Policy doesn't exist yet):
```json
{
  "error": "Policy not found."
}
```

Error example (400 Bad Request - Invalid policy type):
```json
{
  "error": "Invalid policy type. Supported types are: TERMS, HELP, PRIVACY, PAYMENT, MEDICAL."
}
```

---

## `POST /api/v1/main/reports/`

### Description

Submit a report to the administration. Users can report a user, coach, post, comment, or other entities by specifying `target_source` and `target_id` (or direct `reported_user_id`). If reporting a post or comment, the reported author is automatically resolved where possible. Self-reporting is not allowed.

### Auth

- Required (User must be authenticated)

### Request Payload Reference

Reporting a post/comment:
```json
{
  "target_source": "POST",
  "target_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "reason": "Harassment",
  "details": "Post contains inappropriate content."
}
```

Supported `target_source` values: `USER`, `COACH`, `POST`, `COMMENT`, `GROUP`, `OTHER`.

Reporting a user directly:
```json
{
  "reported_user_id": "c8b417e2-cfde-4a68-90f0-c6517be6784d",
  "target_source": "USER",
  "target_id": "c8b417e2-cfde-4a68-90f0-c6517be6784d",
  "reason": "Harassment",
  "details": "Sent inappropriate messages."
}
```

### Response Payload Reference

Success example (201 Created):
```json
{
  "id": "a9a83b2a-1c66-4e55-89b5-99ee84be39fb",
  "reported_user": {
    "id": "c8b417e2-cfde-4a68-90f0-c6517be6784d",
    "email": "reported@example.com"
  },
  "target_source": "POST",
  "target_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "reason": "Harassment",
  "details": "Post contains inappropriate content.",
  "status": "PENDING",
  "created_at": "2026-08-07T10:05:00Z"
}
```

Error example (400 Bad Request - Reporting self):
```json
{
  "non_field_errors": [
    "You cannot report yourself."
  ]
}
```

### Related Tests

- [apps/main/tests.py](file:///home/mahmud/Projects/coach_pearl/apps/main/tests.py)

---

# User & Coach Notification Endpoints

These endpoints are accessible to both regular users and coaches (via `/api/v1/main/notifications/`, `/api/v1/user/notifications/`, or `/api/v1/coaches/notifications/`).

## `GET /api/v1/main/notifications/`

### Description
List all notifications for the authenticated user or coach. Automatically isolated so users only receive their own notifications.

### Auth
- Required (`Bearer` token)

### Query Parameters
- `is_read` (`boolean`, optional): Filter by read status (`true` or `false`).
- `type` (`string`, optional): Filter by notification type (`PUSH`, `ADMIN_MESSAGE`, `SESSION`, etc.).
- `search` (`string`, optional): Search title and body.
- `page` (`integer`, optional, default: 1): Page number.
- `page_size` (`integer`, optional, default: 10): Items per page.

### Response (200 OK)
```json
{
  "count": 2,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
      "title": "Special Offer",
      "body": "Check out our new coaching plans!",
      "message": "Check out our new coaching plans!",
      "poster": "http://example.com/media/notification_posters/banner.jpg",
      "type": "PUSH",
      "is_read": false,
      "attachments": [],
      "created_at": "2026-10-17T10:00:00Z"
    }
  ]
}
```

---

## `GET /api/v1/main/notifications/unread-count/`

### Description
Fast lightweight endpoint to retrieve unread notification count (ideal for badge icons).

### Auth
- Required (`Bearer` token)

### Response (200 OK)
```json
{
  "unread_count": 3
}
```

---

## `GET /api/v1/main/notifications/<uuid:pk>/`

### Description
Retrieve detail of a specific notification belonging to the authenticated user.

### Auth
- Required (`Bearer` token)

### Response (200 OK)
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "title": "Welcome to Pearl",
  "body": "Thanks for joining Coach Pearl!",
  "message": "Thanks for joining Coach Pearl!",
  "poster": null,
  "type": "PUSH",
  "is_read": true,
  "attachments": [],
  "created_at": "2026-10-17T10:00:00Z"
}
```

---

## `PATCH /api/v1/main/notifications/<uuid:pk>/read/` (also `POST`)

### Description
Mark a single notification as read.

### Auth
- Required (`Bearer` token)

### Response (200 OK)
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "title": "Welcome to Pearl",
  "body": "Thanks for joining Coach Pearl!",
  "message": "Thanks for joining Coach Pearl!",
  "poster": null,
  "type": "PUSH",
  "is_read": true,
  "attachments": [],
  "created_at": "2026-10-17T10:00:00Z"
}
```

---

## `POST /api/v1/main/notifications/mark-read/`

### Description
Bulk mark notifications as read. Accepts either `mark_all: true` to mark all unread notifications, or a list of `notification_ids`.

### Auth
- Required (`Bearer` token)

### Request Payload
```json
{
  "mark_all": true
}
```
Or:
```json
{
  "notification_ids": [
    "e2c8846c-c9de-4b68-80f0-c6517be6783d",
    "b45b1c92-e727-47e2-9b04-62d2ec4e7326"
  ]
}
```

### Response (200 OK)
```json
{
  "message": "2 notification(s) marked as read.",
  "marked_read_count": 2,
  "unread_count": 0
}
```

---

## `DELETE /api/v1/main/notifications/<uuid:pk>/`

### Description
Delete a specific notification belonging to the authenticated user.

### Auth
- Required (`Bearer` token)

### Response (204 No Content)

---

## `POST /api/v1/main/notifications/bulk-delete/`

### Description
Delete multiple notifications by IDs.

### Auth
- Required (`Bearer` token)

### Request Payload
```json
{
  "notification_ids": [
    "e2c8846c-c9de-4b68-80f0-c6517be6783d",
    "b45b1c92-e727-47e2-9b04-62d2ec4e7326"
  ]
}
```

### Response (200 OK)
```json
{
  "message": "2 notification(s) deleted.",
  "deleted_count": 2
}
```


