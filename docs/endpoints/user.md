# User Endpoints

Back to index: [ENDPOINT_LIST.md](../ENDPOINT_LIST.md)

## Endpoint Inventory

- GET `/api/v1/user/profile/`
- PUT `/api/v1/user/profile/`
- PATCH `/api/v1/user/profile/`
- GET `/api/v1/user/onboarding/`
- PATCH `/api/v1/user/onboarding/`
- GET `/api/v1/user/home/`
- POST `/api/v1/user/reset-timer/`
- GET `/api/v1/user/journals/`
- POST `/api/v1/user/journals/`
- GET `/api/v1/user/journals/<uuid:id>/`
- PUT `/api/v1/user/journals/<uuid:id>/`
- PATCH `/api/v1/user/journals/<uuid:id>/`
- DELETE `/api/v1/user/journals/<uuid:id>/`
- GET `/api/v1/user/sessions/`
- GET `/api/v1/user/sessions/upcoming/`
- POST `/api/v1/user/sessions/<uuid:id>/cancel/`
- POST `/api/v1/user/sessions/<uuid:id>/join-session/`

---

## GET /api/v1/user/profile/

### Description

Retrieve the authenticated user's profile details.

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
  "user_id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
  "email": "user@example.com",
  "full_name": "Jane Example",
  "avatar": "https://example.com/avatar.jpg",
  "bio": "Working on healing and personal growth.",
  "gender": "female",
  "age_group": "25-34",
  "profile_completed": true,
  "status": "active",
  "created_at": "2026-08-01T10:00:00Z",
  "updated_at": "2026-08-01T10:30:00Z"
}
```

---

## PUT /api/v1/user/profile/ & PATCH /api/v1/user/profile/

### Description

Full (`PUT`) or partial (`PATCH`) update of the authenticated user's profile information.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "full_name": "Jane Updated",
  "avatar": "https://example.com/new_avatar.jpg",
  "bio": "New bio summary",
  "gender": "female",
  "age_group": "25-34"
}
```

#### Choice Field References

- **gender**:
  - `male` (Male)
  - `female` (Female)
  - `other` (Other)
- **age_group**:
  - `under_18` (Under 18)
  - `18-24` (18-24)
  - `25-34` (25-34)
  - `35-44` (35-44)
  - `45+` (45+)

### Response Payload Reference

Success response (200 OK):

```json
{
  "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
  "user_id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
  "email": "user@example.com",
  "full_name": "Jane Updated",
  "avatar": "https://example.com/new_avatar.jpg",
  "bio": "New bio summary",
  "gender": "female",
  "age_group": "25-34",
  "profile_completed": true,
  "status": "active",
  "created_at": "2026-08-01T10:00:00Z",
  "updated_at": "2026-08-01T11:00:00Z"
}
```

Error response (400 Bad Request):

```json
{
  "gender": [
    "\"unknown\" is not a valid choice."
  ]
}
```

---

## GET /api/v1/user/onboarding/

### Description

Retrieve the onboarding configuration and nested user profile details for the authenticated user.

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (200 OK):

```json
{
  "user_profile": {
    "full_name": "Jane Example",
    "gender": "female",
    "age_group": "18-24"
  },
  "support_goal": "heal",
  "thoughts": "Need help moving on",
  "relationship_duration": "1_to_3_years",
  "breakup_duration": "1_to_3_months",
  "contact_status": "total_silence",
  "main_struggle": "letting_go",
  "emotional_state": "sad"
}
```

Error example (404 Not Found - if onboarding details are not found):

```json
{
  "detail": "Onboarding data not found."
}
```

---

## PATCH /api/v1/user/onboarding/

### Description

Create or update onboarding configurations and the associated user profile details. 

When updating onboarding data, an optional/write-only `no_contact_days` parameter can be provided to seed/create an initial no-contact timer (which shifts the start of the timer by that many days into the future).

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "user_profile": {
    "full_name": "Jane Newname",
    "gender": "female",
    "age_group": "25-34",
    "avatar": "avatar_new.png"
  },
  "support_goal": "stay_no_contact",
  "thoughts": "Trying to maintain distance",
  "relationship_duration": "3_to_10_years",
  "breakup_duration": "0_to_30_days",
  "contact_status": "total_silence",
  "main_struggle": "urge_to_reach_out",
  "emotional_state": "fragile",
  "no_contact_days": 5
}
```

#### Choice Field References

- **user_profile.gender**:
  - `male` (Male)
  - `female` (Female)
  - `other` (Other)
- **user_profile.age_group**:
  - `under_18` (Under 18)
  - `18-24` (18-24)
  - `25-34` (25-34)
  - `35-44` (35-44)
  - `45+` (45+)
- **support_goal**:
  - `stay_no_contact` (I need help staying in No Contact)
  - `get_ex_back` (I want to get my soulmate back)
  - `move_on` (I want to move on)
  - `complicated` (My situation is complicated)
- **relationship_duration**:
  - `under_3_months` (Under 3 Months)
  - `3_to_12_months` (3 to 12 Months)
  - `1_to_3_years` (1 to 3 Years)
  - `3_to_10_years` (3 to 10 Years)
  - `10_plus_years` (10+ Years)
- **breakup_duration**:
  - `0_to_30_days` (0–30 Days)
  - `1_to_3_months` (1–3 Months)
  - `4_to_6_months` (4–6 Months)
  - `7_to_12_months` (7–12 Months)
  - `1_to_2_years` (1–2 Years)
  - `2_plus_years` (2+ Years)
- **contact_status**:
  - `total_silence` (Total Silence)
  - `breadcrumbs` (Occasional Breadcrumbs)
  - `active_contact` (Active Contact)
  - `necessary_contact` (Necessary Contact)
  - `blocked` (I'm Blocked)
- **main_struggle**:
  - `urge_to_reach_out` (The urge to reach out)
  - `intense_overthinking` (Intense overthinking)
  - `checking_socials` (Checking their socials)
  - `feeling_lost` (Feeling lost / Not knowing how to move on)
- **emotional_state**:
  - `crisis` (I'm in crisis mode)
  - `fragile` (I'm fragile but holding)
  - `ready_to_level_up` (I'm ready to level up)
  - `stuck` (I'm just... stuck)

### Response Payload Reference

Success response (200 OK):

```json
{
  "user_profile": {
    "full_name": "Jane Newname",
    "gender": "female",
    "age_group": "25-34"
  },
  "support_goal": "stay_no_contact",
  "thoughts": "Trying to maintain distance",
  "relationship_duration": "3_to_10_years",
  "breakup_duration": "0_to_30_days",
  "contact_status": "total_silence",
  "main_struggle": "urge_to_reach_out",
  "emotional_state": "fragile"
}
```

Error response (400 Bad Request):

```json
{
  "support_goal": [
    "\"invalid_choice\" is not a valid choice."
  ]
}
```
---

## GET /api/v1/user/home/

### Description

Retrieves the home dashboard data for the authenticated user, which includes the user's full name, the start time of the active running no-contact timer, and a random daily wisdom message.

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (200 OK):

```json
{
  "full_name": "Jane Example",
  "start_time": "2026-08-01T05:54:48.000Z",
  "daily_wisdom": "One day at a time. You are stronger than you think."
}
```

*Note: `daily_wisdom` will be `null` if no active DailyWisdom entries exist in the database.*

---

## POST /api/v1/user/reset-timer/

### Description

Resets the active no-contact timer. This stops all currently running timers for the user (setting them to completed and recording the end time) and initializes a brand-new active timer starting from the current timestamp.

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (200 OK):

```json
{
  "detail": "Timer reset successfully."
}
```

---

## GET /api/v1/user/journals/

### Description

Lists all journal entries created by the authenticated user in reverse chronological order (newest first). The endpoint supports cursor/page-number pagination.

### Auth

- `Required` (Bearer token in authorization header)

### Query Parameters

- `page` (optional): Page number (default: 1)
- `page_size` (optional): Number of records per page (default: 10, max: 100)

### Response Payload Reference

Success example (200 OK):

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "e69071a6-f7c0-ddc0-a1e9-9566d773c777",
      "user_profile": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
      "content": "Today was a tough day, but I stayed strong.",
      "created_at": "2026-08-01T11:54:48.000Z",
      "updated_at": "2026-08-01T11:55:10.000Z"
    }
  ]
}
```

---

## POST /api/v1/user/journals/

### Description

Creates a new journal entry for the authenticated user.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "content": "Writing down my thoughts today instead of sending a message."
}
```

### Response Payload Reference

Success example (201 Created):

```json
{
  "id": "e69071a6-f7c0-ddc0-a1e9-9566d773c777",
  "user_profile": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
  "content": "Writing down my thoughts today instead of sending a message.",
  "created_at": "2026-08-01T11:54:48.000Z",
  "updated_at": "2026-08-01T11:54:48.000Z"
}
```

Error example (400 Bad Request - e.g. blank content):

```json
{
  "content": [
    "This field may not be blank."
  ]
}
```

---

## GET /api/v1/user/journals/<uuid:id>/

### Description

Retrieves the details of a specific journal entry by its UUID.

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "e69071a6-f7c0-ddc0-a1e9-9566d773c777",
  "user_profile": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
  "content": "Writing down my thoughts today instead of sending a message.",
  "created_at": "2026-08-01T11:54:48.000Z",
  "updated_at": "2026-08-01T11:54:48.000Z"
}
```

Error example (404 Not Found):

```json
{
  "detail": "Not found."
}
```

---

## PUT /api/v1/user/journals/<uuid:id>/

### Description

Updates all fields of an existing journal entry. Since the `user_profile` field is read-only, only `content` can be updated.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "content": "Fully updated journal entry content."
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "e69071a6-f7c0-ddc0-a1e9-9566d773c777",
  "user_profile": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
  "content": "Fully updated journal entry content.",
  "created_at": "2026-08-01T11:54:48.000Z",
  "updated_at": "2026-08-01T11:59:15.000Z"
}
```

---

## PATCH /api/v1/user/journals/<uuid:id>/

### Description

Partially updates an existing journal entry.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference

```json
{
  "content": "Partially updated journal entry content."
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "e69071a6-f7c0-ddc0-a1e9-9566d773c777",
  "user_profile": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
  "content": "Partially updated journal entry content.",
  "created_at": "2026-08-01T11:54:48.000Z",
  "updated_at": "2026-08-01T11:59:30.000Z"
}
```

---

## DELETE /api/v1/user/journals/<uuid:id>/

### Description

Deletes a specific journal entry.

### Auth

- `Required` (Bearer token in authorization header)

### Response Payload Reference

Success example (204 No Content):

(No response body)

---

## GET /api/v1/user/sessions/

### Description

Retrieve the authenticated user's booked sessions. Supports filtering, search, and ordering.

### Auth

- `Required` (Bearer token in authorization header)

### Query Parameters

| Parameter | Type   | Required | Description |
|-----------|--------|----------|-------------|
| `filter`  | string | No       | Filter sessions: `upcoming`, `completed`, `past`, or `cancelled` (defaults to all). |
| `search`  | string | No       | Search by coach name or coach email (case-insensitive). |
| `ordering`| string | No       | Sort by date: `date` (ascending) or `-date` (descending). Defaults to ascending by schedule start time. |
| `page`    | int    | No       | Page number for pagination. |
| `page_size` | int  | No       | Number of results per page (max 100). |

### Response Payload Reference

Success example (200 OK):

```json
{
  "count": 2,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "b9d71c69-fbc8-43d9-9528-97cba41eeb09",
      "coach_id": "e9e73f4e-2895-4f32-84db-7f3747192a01",
      "coach_name": "Coach Pearl",
      "coach_avatar": "http://localhost:8000/media/avatars/coach.png",
      "coach": {
        "id": "e9e73f4e-2895-4f32-84db-7f3747192a01",
        "name": "Coach Pearl",
        "avatar": "http://localhost:8000/media/avatars/coach.png",
        "cancellation_prior": "72h"
      },
      "title": "1-on-1 Coaching Session",
      "start_time": "2026-10-15T10:00:00Z",
      "end_time": "2026-10-15T10:45:00Z",
      "duration": 45,
      "price": "75.00",
      "status": "CONFIRMED",
      "meeting_link": "https://meet.example.com/session",
      "booked_at": "2026-10-01T11:54:48.000Z",
      "cancellation_prior": "72h",
      "cancellation_prior_hours": 72,
      "can_cancel": true,
      "cancellation_reason": null,
      "cancelled_at": null
    }
  ]
}
```

---

## POST /api/v1/user/sessions/<uuid:id>/cancel/ (and /api/v1/users/sessions/<uuid:id>/cancel/)

### Description

Cancel a booked session.
- Enforces the coach's `cancellation_prior` window server-side.
- If the coach requires e.g. 72 hours notice and the session starts in less than 72 hours, returns HTTP 400 with details.
- When cancellation succeeds:
  - Session status is marked as `CANCELLED`.
  - `cancelled_at` is set to the current timestamp.
  - Optional `cancellation_reason` / `reason` provided in the body is persisted.
  - The booked slot is released transactionally and immediately available via `/api/v1/coaches/services/available-slots/`.
  - Any pending `ServicePayment` is set to `CANCELED`.

### Auth

- `Required` (Bearer token in authorization header)
- Only the user who booked the session, the session coach, or staff can cancel.

### Request Body (Optional)

```json
{
  "cancellation_reason": "Scheduling conflict"
}
```

Or:

```json
{
  "reason": "Scheduling conflict"
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "b9d71c69-fbc8-43d9-9528-97cba41eeb09",
  "status": "CANCELLED",
  "cancelled_at": "2026-10-10T10:20:00.000000Z",
  "released_slot": {
    "start_time": "2026-10-15T10:00:00Z",
    "end_time": "2026-10-15T10:45:00Z"
  },
  "cancellation_reason": "Scheduling conflict"
}
```

Failure example - Cancellation window passed (400 Bad Request):

```json
{
  "detail": "This session can only be cancelled at least 72 hours before it begins.",
  "cancellation_prior_hours": 72,
  "can_cancel": false
}
```

Failure example - Already cancelled (400 Bad Request):

```json
{
  "detail": "Session is already cancelled."
}
```

Failure example - Session has already started or passed (400 Bad Request):

```json
{
  "detail": "Cannot cancel a session that has already started or passed.",
  "cancellation_prior_hours": 72,
  "can_cancel": false
}
```

Failure example - Forbidden (403 Forbidden):

```json
{
  "detail": "You do not have permission to cancel this session."
}
```

---

## POST /api/v1/user/sessions/<uuid:id>/reschedule/ (and /api/v1/users/sessions/<uuid:id>/reschedule/)

### Description

Submit a reschedule request for an upcoming booking session.
- The session must have status `CONFIRMED` or `PENDING` and must not have started yet (`start_time > now()`).
- Users can request a reschedule at any time prior to session start.
- The proposed new slot (`date` and `start_time`) must fit the coach's weekly availability, must not overlap with coach unavailabilities, and must not overlap with existing bookings.
- Dispatches an in-app `Notification` to the coach.
- Only one `PENDING` reschedule request can exist per booking session at any time.

### Auth

- `Required` (Bearer token in authorization header, booking client or staff)

### Request Payload Reference

```json
{
  "date": "2026-11-05",
  "start_time": "14:00:00",
  "reason": "Unexpected meeting conflict"
}
```

### Response Payload Reference

Success example (201 Created):

```json
{
  "id": "73c6b245-c32f-410c-9d62-1163273e5123",
  "booking_id": "b9d71c69-fbc8-43d9-9528-97cba41eeb09",
  "status": "PENDING",
  "original_start_time": "2026-10-15T10:00:00Z",
  "original_end_time": "2026-10-15T10:45:00Z",
  "desired_start_time": "2026-11-05T14:00:00Z",
  "desired_end_time": "2026-11-05T14:45:00Z",
  "reason": "Unexpected meeting conflict",
  "reject_reason": null,
  "created_at": "2026-10-26T10:00:00Z",
  "updated_at": "2026-10-26T10:00:00Z",
  "responded_at": null,
  "client": {
    "id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
    "name": "Jane Doe",
    "email": "jane@example.com",
    "avatar": "http://localhost:8000/media/avatars/jane.png"
  },
  "coach": {
    "id": "e9e73f4e-2895-4f32-84db-7f3747192a01",
    "name": "Coach Sarah",
    "avatar": "http://localhost:8000/media/avatars/coach.png"
  },
  "service": {
    "id": "77fe3b2a-1c66-4e55-89b5-77ee84be39cb",
    "title": "Mindset Mentorship",
    "duration": 45,
    "price": "150.00"
  }
}
```

Error example - Already pending (400 Bad Request):

```json
{
  "detail": "A reschedule request is already pending for this session."
}
```

Error example - Slot conflict (400 Bad Request):

```json
{
  "detail": "The selected slot overlaps with an existing booking."
}
```

---

## GET /api/v1/user/sessions/reschedule-requests/ (and /api/v1/users/sessions/reschedule-requests/)

### Description

List reschedule requests created by the authenticated user.
Supports optional `status` filter (`PENDING`, `ACCEPTED`, `REJECTED`, `CANCELLED`, `all`).

### Auth

- `Required` (Bearer token in authorization header)

### Query Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `status` | string | No | Filter by request status: `PENDING`, `ACCEPTED`, `REJECTED`, `CANCELLED`, or `all`. |
| `page` | int | No | Page number for pagination. |
| `page_size` | int | No | Number of items per page. |

### Response Payload Reference

Success example (200 OK):

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "73c6b245-c32f-410c-9d62-1163273e5123",
      "booking_id": "b9d71c69-fbc8-43d9-9528-97cba41eeb09",
      "status": "PENDING",
      "original_start_time": "2026-10-15T10:00:00Z",
      "original_end_time": "2026-10-15T10:45:00Z",
      "desired_start_time": "2026-11-05T14:00:00Z",
      "desired_end_time": "2026-11-05T14:45:00Z",
      "reason": "Unexpected meeting conflict",
      "reject_reason": null,
      "created_at": "2026-10-26T10:00:00Z",
      "updated_at": "2026-10-26T10:00:00Z",
      "responded_at": null,
      "client": { ... },
      "coach": { ... },
      "service": { ... }
    }
  ]
}
```

---

## POST /api/v1/user/sessions/reschedule-requests/<uuid:id>/cancel/ (and /api/v1/users/sessions/reschedule-requests/<uuid:id>/cancel/)

### Description

Cancel a pending reschedule request before the coach takes action.

### Auth

- `Required` (Bearer token in authorization header, request creator)

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "73c6b245-c32f-410c-9d62-1163273e5123",
  "booking_id": "b9d71c69-fbc8-43d9-9528-97cba41eeb09",
  "status": "CANCELLED",
  "updated_at": "2026-10-26T10:15:00Z"
}
```

---

## POST /api/v1/user/sessions/reschedule-requests/<uuid:id>/accept/ (and /api/v1/users/...)

### Description

Approve a pending coach-initiated reschedule request. Atomically updates the booking schedule to the proposed slot, sets status to `ACCEPTED`, and notifies the coach.

### Auth

- `Required` (Bearer token in authorization header, booking owner user)

---

## POST /api/v1/user/sessions/reschedule-requests/<uuid:id>/reject/ (and /api/v1/users/...)

### Description

Decline a pending coach-initiated reschedule request with an optional `reason`. Keeps the existing session schedule unchanged and notifies the coach.

---

## POST /api/v1/user/sessions/<uuid:id>/join-session/

### Description

Join an Agora RTC audio/video session for a booking.
- Accessible to the client user (and coach).
- Allowed starting **5 minutes before the scheduled start time** until the scheduled end time.
- Generates an Agora RTC token valid until the session end time.
- Accepts optional `uid` (positive integer) in request payload or query parameters.

### Auth

- `Required` (Bearer token in authorization header)

### Request Payload Reference (Optional)

```json
{
  "uid": 123456
}
```

### Response Payload Reference

Success example (200 OK):

```json
{
  "session_id": "b9d71c69-fbc8-43d9-9528-97cba41eeb09",
  "channel_name": "session_b9d71c69-fbc8-43d9-9528-97cba41eeb09",
  "agora_app_id": "b21b078b7df04df9ba472fe954bf37c7",
  "token": "007eJxTYGDKd/gZl3v0d1jL...",
  "uid": 724819203,
  "account": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
  "role": "publisher",
  "session_start_time": "2026-08-31T09:30:00Z",
  "session_end_time": "2026-08-31T10:15:00Z",
  "token_expires_at": "2026-08-31T10:15:00Z",
  "remaining_seconds": 2700,
  "is_coach": false,
  "participant_role": "user",
  "coach": {
    "id": "e9e73f4e-2895-4f32-84db-7f3747192a01",
    "user_id": "84883f32-2895-4f32-84db-7f3747192a01",
    "name": "Coach Pearl",
    "avatar": "http://localhost:8000/media/avatars/coach.png"
  },
  "user": {
    "id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
    "email": "client@example.com",
    "full_name": "Michael Dunphy",
    "avatar": null
  },
  "service": {
    "id": "77fe3b2a-1c66-4e55-89b5-77ee84be39cb",
    "title": "1-on-1 Coaching Session",
    "duration": 45
  }
}
```

---

### Related Tests

- `apps/user/tests.py`
- `apps/coaches/tests.py`

