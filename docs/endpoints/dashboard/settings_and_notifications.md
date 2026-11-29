# Admin Dashboard - Settings & Notifications

Back to [Admin Dashboard Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## `GET /api/v1/dashboard/settings/`

### Description
Retrieves admin site settings, returning the current session commission percentage (from `SiteSetting` model) and subscription plans with statistics for active subscriptions and total revenue in the last 30 days.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "session_commission": "15.00",
  "call_commission_percentage": "10.00",
  "text_commission_percentage": "5.00",
  "subscription_plans": [
    {
      "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
      "plan_name": "Basic User Plan",
      "type": "USER",
      "price": "19.99",
      "currency": "USD",
      "billing_cycle": "MONTHLY",
      "active_subscriptions_last_30_days": 12,
      "revenue_last_30_days": "239.88"
    },
    {
      "id": "a9a33b2a-1c66-4e55-89b5-99ee84be39fb",
      "plan_name": "Premium Coach Plan",
      "type": "COACH",
      "price": "99.99",
      "currency": "USD",
      "billing_cycle": "YEARLY",
      "active_subscriptions_last_30_days": 5,
      "revenue_last_30_days": "499.95"
    }
  ]
}
```

---

## `PATCH /api/v1/dashboard/settings/`

### Description
Updates site commission settings in `SiteSetting` (`session_commission`, `call_commission_percentage`, and `text_commission_percentage`). Returns updated dashboard settings.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Request Payload Reference
```json
{
  "session_commission": 20.00,
  "call_commission_percentage": 10.00,
  "text_commission_percentage": 5.00
}
```

### Response Payload Reference
Success example (200 OK):
```json
{
  "session_commission": "20.00",
  "call_commission_percentage": "10.00",
  "text_commission_percentage": "5.00",
  "subscription_plans": [
    {
      "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
      "plan_name": "Basic User Plan",
      "type": "USER",
      "price": "19.99",
      "currency": "USD",
      "billing_cycle": "MONTHLY",
      "active_subscriptions_last_30_days": 12,
      "revenue_last_30_days": "239.88"
    }
  ]
}
```

Error example (400 Bad Request - if commission out of bounds):
```json
{
  "session_commission": [
    "Ensure this value is less than or equal to 100.00."
  ]
}
```

---

## `GET /api/v1/dashboard/notifications/settings/`

### Description
Retrieves active push notification rules settings (toggles for coach message received, daily wisdom drop, missed session alert, coach bidding alerts).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "coach_message_received": true,
  "daily_wisdom_drop": true,
  "missed_session_alert": true,
  "coach_bidding_alerts": true,
  "updated_at": "2026-08-17T12:00:00Z"
}
```

---

## `PATCH /api/v1/dashboard/notifications/settings/`

### Description
Partially updates active push notification rule toggles.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Request Payload Reference
```json
{
  "coach_message_received": false,
  "daily_wisdom_drop": true
}
```

### Response Payload Reference
Success example (200 OK):
```json
{
  "coach_message_received": false,
  "daily_wisdom_drop": true,
  "missed_session_alert": true,
  "coach_bidding_alerts": true,
  "updated_at": "2026-08-17T12:05:00Z"
}
```

---

## `POST /api/v1/dashboard/notifications/push/`

### Description
Creates and prepares a broadcast push notification entry. Supports uploading an optional poster image alongside title and description.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Content-Type
- `multipart/form-data` or `application/json`

### Request Payload Reference
```json
{
  "title": "Special Push Notification",
  "description": "We believe this offer will provide you with the best value and meet your expectations.",
  "poster": "(binary file upload, optional)"
}
```

### Response Payload Reference
Success example (201 Created):
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "title": "Special Push Notification",
  "description": "We believe this offer will provide you with the best value and meet your expectations.",
  "poster": "http://localhost:8000/media/notification_posters/poster.png",
  "type": "PUSH",
  "created_at": "2026-08-17T12:10:00Z"
}
```

---

## `GET /api/v1/dashboard/notifications/push/`

### Description
Retrieves a paginated list of created broadcast push notifications.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
      "title": "Special Push Notification",
      "description": "We believe this offer will provide you with the best value and meet your expectations.",
      "poster": "http://localhost:8000/media/notification_posters/poster.png",
      "type": "PUSH",
      "created_at": "2026-08-17T12:10:00Z"
    }
  ]
}
```

---

## `GET /api/v1/dashboard/notifications/`

### Description
Lists in-app notifications intended for the admin with pagination, search, and filtering. The returned payload includes summary badge counters (`total_count`, `unread_count`, `read_count`).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Query Parameters
| Parameter | Type | Required | Description |
|---|---|---|---|
| `search` | string | No | Search query matching across `title`, `message`, `notification_type`, and `target_id` |
| `is_read` | string | No | Filter by read status: `'true'`, `'false'`, or `'all'` |
| `type` / `notification_type` | string | No | Filter by notification type (e.g. `COACH_APPLICATION`, `PAYOUT_REQUEST`, `REPORT`, `PAYMENT`, `SYSTEM`, `USER`, `SESSION`) |
| `date_from` | string (YYYY-MM-DD) | No | Filter notifications created on or after date |
| `date_to` | string (YYYY-MM-DD) | No | Filter notifications created on or before date |
| `page` | integer | No | Page number (default: 1) |
| `page_size` | integer | No | Items per page (default: 10, max: 100) |

### Response Payload Reference
Success example (200 OK):
```json
{
  "count": 2,
  "next": null,
  "previous": null,
  "total_count": 2,
  "unread_count": 1,
  "read_count": 1,
  "results": [
    {
      "id": "7f8b9a10-2345-4cde-8901-23456789abcd",
      "recipient": null,
      "recipient_email": null,
      "title": "New Coach Registered",
      "message": "Coach Alice has registered and submitted credentials.",
      "notification_type": "COACH_APPLICATION",
      "target_id": "3c9b1d62-1c23-4e89-a2f0-1d89e27341bc",
      "metadata": {
        "specialty": "Fitness"
      },
      "is_read": false,
      "read_at": null,
      "created_at": "2026-10-10T12:00:00Z",
      "updated_at": "2026-10-10T12:00:00Z"
    },
    {
      "id": "8a9b0c11-3456-4def-9012-34567890bcde",
      "recipient": null,
      "recipient_email": null,
      "title": "System Maintenance Complete",
      "message": "Routine maintenance completed successfully.",
      "notification_type": "SYSTEM",
      "target_id": null,
      "metadata": {},
      "is_read": true,
      "read_at": "2026-10-10T12:15:00Z",
      "created_at": "2026-10-10T12:10:00Z",
      "updated_at": "2026-10-10T12:15:00Z"
    }
  ]
}
```

---

## `GET /api/v1/dashboard/notifications/<uuid:pk>/`

### Description
Retrieves details of a single admin notification by its UUID.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only`

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "7f8b9a10-2345-4cde-8901-23456789abcd",
  "recipient": null,
  "recipient_email": null,
  "title": "New Coach Registered",
  "message": "Coach Alice has registered and submitted credentials.",
  "notification_type": "COACH_APPLICATION",
  "target_id": "3c9b1d62-1c23-4e89-a2f0-1d89e27341bc",
  "metadata": {
    "specialty": "Fitness"
  },
  "is_read": false,
  "read_at": null,
  "created_at": "2026-10-10T12:00:00Z",
  "updated_at": "2026-10-10T12:00:00Z"
}
```

---

## `PATCH /api/v1/dashboard/notifications/<uuid:pk>/read/`

### Description
Marks a single admin notification as read and sets `read_at` to the current timestamp.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only`

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "7f8b9a10-2345-4cde-8901-23456789abcd",
  "recipient": null,
  "recipient_email": null,
  "title": "New Coach Registered",
  "message": "Coach Alice has registered and submitted credentials.",
  "notification_type": "COACH_APPLICATION",
  "target_id": "3c9b1d62-1c23-4e89-a2f0-1d89e27341bc",
  "metadata": {
    "specialty": "Fitness"
  },
  "is_read": true,
  "read_at": "2026-10-10T12:30:00Z",
  "created_at": "2026-10-10T12:00:00Z",
  "updated_at": "2026-10-10T12:30:00Z"
}
```

---

## `POST /api/v1/dashboard/notifications/mark-read/`

### Description
Marks notifications as read in bulk. Accepts either a list of specific UUIDs (`notification_ids`) or `mark_all: true` to mark all unread notifications for this admin as read.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only`

### Request Payload Reference
Option 1: Specific IDs
```json
{
  "notification_ids": [
    "7f8b9a10-2345-4cde-8901-23456789abcd",
    "9b0c1d22-4567-4ef0-0123-45678901cdef"
  ]
}
```

Option 2: Mark All As Read
```json
{
  "mark_all": true
}
```

### Response Payload Reference
Success example (200 OK):
```json
{
  "message": "Successfully marked 2 notification(s) as read.",
  "updated_count": 2,
  "unread_count": 0,
  "total_count": 5
}
```

---

## `DELETE /api/v1/dashboard/notifications/<uuid:pk>/`

### Description
Deletes a single admin notification by ID. Also supported via alias route `POST /api/v1/dashboard/notifications/<uuid:pk>/delete/`.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only`

### Response Payload Reference
Success example (204 No Content).

---

## `POST /api/v1/dashboard/notifications/bulk-delete/`

### Description
Deletes multiple notifications by a list of UUIDs.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only`

### Request Payload Reference
```json
{
  "notification_ids": [
    "7f8b9a10-2345-4cde-8901-23456789abcd",
    "9b0c1d22-4567-4ef0-0123-45678901cdef"
  ]
}
```

### Response Payload Reference
Success example (200 OK):
```json
{
  "message": "Successfully deleted 2 notification(s).",
  "deleted_count": 2,
  "unread_count": 0,
  "total_count": 3
}
```

---

## `POST /api/v1/dashboard/send-message/`

*(Also accessible via alias route `POST /api/v1/dashboard/messages/send/`)*

### Description
Sends an email message (with optional file attachment) from the admin dashboard to a target user or coach. The endpoint identifies the recipient via their ID (as returned by the user details API or coach details API) and dispatches an email directly to the user's or coach's email address. It also records an in-app notification entry for the recipient.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Content-Type
- `multipart/form-data` (when uploading attachment) or `application/json`

### Request Payload Reference
| Field | Type | Required | Description |
|---|---|---|---|
| `user_type` | string | Yes | Recipient type: `"user"` or `"coach"` (case-insensitive) |
| `id` | UUID string | Yes | Target recipient ID (User ID from User Details API, or Coach ID / CoachProfile ID from Coach Details API) |
| `message_title` | string | Yes | Subject or title of the email message (aliases: `title`) |
| `message_body` | string | Yes | Body/content of the email message (aliases: `body`) |
| `attachment` | file | No | Optional binary file attachment |

Example JSON Request:
```json
{
  "user_type": "user",
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "message_title": "Account Review Notification",
  "message_body": "Hello, this is an important message from Coach Pearl administration regarding your account."
}
```

Example Multipart Form-Data Request:
```
user_type: coach
id: 3c9b1d62-1c23-4e89-a2f0-1d89e27341bc
message_title: Updated Coaching Guidelines
message_body: Attached is the revised guidelines document.
attachment: (binary file upload)
```

### Response Payload Reference
Success example (200 OK):
```json
{
  "message": "Message sent successfully.",
  "recipient_email": "coach.bob@example.com",
  "recipient_name": "Coach Bob",
  "user_type": "coach",
  "message_title": "Updated Coaching Guidelines",
  "has_attachment": true
}
```

Error examples:
- 400 Bad Request (Invalid recipient type):
```json
{
  "user_type": [
    "user_type must be either 'user' or 'coach'."
  ]
}
```
- 404 Not Found (User or Coach not found):
```json
{
  "detail": "Coach with ID '3c9b1d62-1c23-4e89-a2f0-1d89e27341bc' not found."
}
```
- 403 Forbidden (Non-admin token):
```json
{
  "detail": "You do not have permission to perform this action."
}
```

