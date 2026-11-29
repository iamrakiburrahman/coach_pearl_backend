# Admin Dashboard - Authentication & User Management

Back to [Admin Dashboard Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## `POST /api/v1/dashboard/login/`

### Description
Logs in an admin user and returns JSON Web Tokens (JWT) `access` and `refresh` tokens. Regular user or coach accounts are not allowed to log in via this endpoint.

### Auth
- `None` (Publicly accessible)

### Request Payload Reference
```json
{
  "email": "admin@example.com",
  "password": "Password@123"
}
```

### Response Payload Reference
Success example (200 OK):
```json
{
  "refresh": "eyJhbGciOi...",
  "access": "eyJhbGciOi...",
  "role": "admin",
  "email": "admin@example.com"
}
```

Error example (400 Bad Request - if user has a non-admin role):
```json
{
  "detail": [
    "Admin users only are allowed to login through this endpoint."
  ]
}
```

Error example (401 Unauthorized - if credentials are incorrect):
```json
{
  "detail": "No active account found with the given credentials"
}
```

---

## `GET /api/v1/dashboard/users/`

### Description
Retrieves a paginated list of users (only accounts with role `user`), showing their full name, email, avatar, profile status, elapsed no contact days, join date, and last active time.
Supports searching by full name or email (via the `search` query parameter) and filtering by profile status (via the `status` query parameter).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have the role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Query Parameters
- `page` (integer, optional): Page number (defaults to `1`).
- `page_size` (integer, optional): Results per page (defaults to `10`).
- `search` (string, optional): Case-insensitive match on user's `full_name` or `email`.
- `status` (string, optional): Filter by profile status: `active`, `flagged`, `blocked`, or `all`.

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
      "full_name": "Michael Dunphy",
      "email": "michael.dunphy@gmail.com",
      "avatar": "http://localhost:8000/media/avatars/user.png",
      "join_date": "1 August 2026",
      "no_contact_days": 12,
      "last_active": "2 Hours Ago",
      "status": "Active"
    }
  ]
}
```

---

## `PATCH /api/v1/dashboard/users/<uuid:pk>/status/`

### Description
Updates the profile status of a specific user. Available choices for status: `active`, `flagged`, `blocked`.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Query Parameters
- `source` (string, optional): Set to `ai_reports` to automatically mark unresolved AI reports for this user as `is_blocked=True` (when status is `blocked`) or `is_warned=True` (when status is `flagged`).

### Request Payload Reference
```json
{
  "status": "flagged"
}
```

#### Status Choices
- `active` — Active user profile
- `flagged` — Flagged user profile
- `blocked` — Blocked user profile

### Response Payload Reference
Success example (200 OK):
```json
{
  "message": "User status updated successfully.",
  "status": "Flagged"
}
```

Error example (400 Bad Request - invalid status choice):
```json
{
  "status": [
    "\"suspended\" is not a valid choice."
  ]
}
```

Error example (404 Not Found - user does not exist or is not a regular user):
```json
{
  "detail": "No User matches the given query."
}
```

---

## `GET /api/v1/dashboard/users/stats/`

### Description
Retrieves high-level counts/statistics for user management: total users, active today (logged in within last 24h), flagged, and blocked.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "total_users": 150,
  "active_today": 32,
  "flagged": 4,
  "blocked": 2
}
```

---

## `GET /api/v1/dashboard/users/<uuid:pk>/`

### Description
Retrieves an in-depth profile overview for a single user (KPI cards and Activity Overview breakdown).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "full_name": "Michael Dunphy",
  "email": "michael.dunphy@gmail.com",
  "avatar": "http://localhost:8000/media/avatars/user.png",
  "status": "Active",
  "join_date": "1 August 2026",
  "no_contact_days": 12,
  "total_sessions": 5,
  "total_spent": "$450.00",
  "last_active": "2 hr ago",
  "activity_overview": {
    "journal_entries": {
      "count": 8,
      "label": "Total Entries"
    },
    "total_text_with_coaches": {
      "count": 24,
      "label": "Total Message"
    },
    "total_call_with_coaches": {
      "count": 3,
      "label": "Total Entries"
    },
    "time_relapsed": {
      "count": 1,
      "label": "Last on 3 days ago"
    }
  }
}
```

---

## `GET /api/v1/dashboard/users/<uuid:pk>/sessions/completed/`

### Description
Retrieves a paginated list of completed coaching sessions booked by the user.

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
      "id": "b1b2b3b4-b5b6-b7b8-b9b0-b1b2b3b4b5b6",
      "coach_name": "Coach Pearl",
      "date_info": "10 aug 2026, 45 Mins (1-on-1 Deep Session)",
      "price": "$100.00",
      "status": "Complete"
    }
  ]
}
```

---

## `GET /api/v1/dashboard/users/<uuid:pk>/sessions/upcoming/`

### Description
Retrieves a paginated list of upcoming coaching sessions booked by the user.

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
      "id": "b2b3b4b5-b6b7-b8b9-c0c1-b2b3b4b5b6b7",
      "coach_name": "Coach Pearl",
      "date_info": "28 aug 2026, 45 Mins (Follow-up Coaching)",
      "price": "$80.00",
      "status": "Confirmed"
    }
  ]
}
```

---

## `GET /api/v1/dashboard/users/<uuid:pk>/payments/`

### Description
Retrieves a paginated list of payment history records made by the user.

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
      "id": "p1p2p3p4-p5p6-p7p8-p9p0-p1p2p3p4p5p6",
      "coach_name": "Coach Pearl",
      "date_info": "10 aug 2026, 45 Mins (1-on-1 Deep Session) - via Stripe",
      "price": "$100.00",
      "status": "Complete"
    }
  ]
}
```
