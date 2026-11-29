# Admin Dashboard - Coach Management

Back to [Admin Dashboard Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## `GET /api/v1/dashboard/coaches/`

### Description
Retrieves a paginated list of coach profiles, including name, email, avatar, primary specialty, specialties list, monthly sessions count, earnings, rating, and review count.
Supports search by name or email (via `search` parameter) and filtering by status (via `status` parameter).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Query Parameters
- `page` (integer, optional): Page number (defaults to `1`).
- `page_size` (integer, optional): Results per page (defaults to `10`).
- `search` (string, optional): Case-insensitive match on coach `name` or account `email`.
- `status` (string, optional): Filter by status: `approved`, `pending`, `rejected`, `blocked`.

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
      "name": "Coach Pearl",
      "email": "coach.pearl@example.com",
      "avatar": "http://localhost:8000/media/avatars/coach.png",
      "status": "Approved",
      "specialties": [
        "Relationship Coaching",
        "Life Coaching"
      ],
      "specialty": "Relationship Coaching",
      "sessions_count": 14,
      "earnings": "$2,100",
      "rating": "4.9",
      "total_reviews": 32
    }
  ]
}
```

---

## `GET /api/v1/dashboard/coaches/performance/`

### Description
Retrieves a paginated list of coach performance records designed for the dashboard table view. Returns coach identification (avatar, name, email), primary specialty, active subscription plan, total completed sessions, ratings summary, and total earnings.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Query Parameters
- `page` (integer, optional): Page number (defaults to `1`).
- `page_size` (integer, optional): Results per page (defaults to `10`, max `100`).
- `search` (string, optional): Case-insensitive search on coach `name` or account `email`.
- `plan` (string, optional): Filter by active plan name (e.g. `Elite`, `Professional`, `Essential`, `Free`).
- `ordering` (string, optional): Ordering field (`sessions`, `-sessions`, `earnings`, `-earnings`, `rating`, `-rating`, `name`, `-name`, `created_at`, `-created_at`).

### Response Payload Reference
Success example (200 OK):
```json
{
  "count": 7,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
      "name": "Michael Dunphy",
      "avatar": "http://localhost:8000/media/avatars/michael.png",
      "email": "michael.dunphy@example.com",
      "specialty": "Relationship Coaching",
      "specialties": ["Relationship Coaching"],
      "plan": "Elite",
      "sessions": 450,
      "ratings": "4.9 (120 Reviews)",
      "rating": 4.9,
      "total_reviews": 120,
      "earnings": "$12,250",
      "total_earnings": 12250.0
    }
  ]
}
```

---

## `GET /api/v1/dashboard/coaches/<uuid:pk>/`

### Description
Retrieves full profile details for a coach, including bio, specialties, certifications, availabilities, rates, and cancellation policies.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "name": "Coach Pearl",
  "email": "coach.pearl@example.com",
  "avatar": "http://localhost:8000/media/avatars/coach.png",
  "status": "Approved",
  "location": "New York, USA",
  "years_of_experience": 5,
  "specialties": [
    "Relationship Coaching",
    "Life Coaching"
  ],
  "bio": "Certified relationship counselor with 5+ years experience.",
  "elevator_pitch": "I help you overcome heartbreak.",
  "certifications": [
    {
      "id": "c88c7f3e-4b47-494b-a25e-3990cfb1e428",
      "file": "http://localhost:8000/media/certifications/cert.pdf",
      "name": "Life Coaching Certificate",
      "created_at": "2026-08-05T10:00:00Z"
    }
  ],
  "availabilities": [
    {
      "id": "d1c8846c-c9de-4b68-80f0-c6517be6783d",
      "day_of_week": "MONDAY",
      "start_time": "09:00:00",
      "end_time": "17:00:00"
    }
  ],
  "per_minute_rate": "2.50",
  "per_text_rate": "1.00",
  "cancellation_policy": "Full refund if cancelled 24 hours prior.",
  "cancellation_prior": "24 hours",
  "phone_number": "+1234567890"
}
```

---

## `GET /api/v1/dashboard/coaches/stats/`

### Description
Retrieves aggregated statistics for coach management: total coaches, pending approval, featured slots count, and average rating.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "total_coaches": 25,
  "pending_approval": 3,
  "featured_slots": 5,
  "average_rating": 4.85
}
```

---

## `PATCH /api/v1/dashboard/coaches/<uuid:pk>/status/`

### Description
Updates the coach's profile status (`approved`, `pending`, `rejected`, `blocked`). The `<uuid:pk>` parameter accepts either the **Coach Profile ID** or the associated **User ID** (if not found by profile ID, it automatically matches and uses the coach profile belonging to that User ID).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### URL Parameters
- `pk` (UUID, required): Coach Profile ID or User ID.

### Query Parameters
- `source` (string, optional): Set to `ai_reports` to automatically mark unresolved AI reports for this coach user as `is_blocked=True` (when status is `blocked`) or `is_warned=True`.

### Request Payload Reference
```json
{
  "status": "blocked"
}
```

#### Status Choices
- `approved` — Approved coach profile
- `pending` — Pending approval coach profile
- `rejected` — Rejected coach profile
- `blocked` — Blocked coach profile

### Response Payload Reference
Success example (200 OK):
```json
{
  "message": "Coach status updated successfully.",
  "status": "Blocked"
}
```

---

## `POST /api/v1/dashboard/coaches/<uuid:pk>/reject/`

### Description
Rejects a pending coach application and records a rejection reason.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Request Payload Reference
```json
{
  "reason": "Missing required relationship coaching certification documents."
}
```

### Response Payload Reference
Success example (200 OK):
```json
{
  "message": "Coach application rejected successfully.",
  "status": "Rejected"
}
```

---

## `POST /api/v1/dashboard/coaches/<uuid:pk>/approve/`

### Description
Approves a pending coach application and marks the coach profile as approved and verified.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "message": "Coach application approved successfully.",
  "status": "Approved"
}
```
