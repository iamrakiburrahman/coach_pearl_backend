# Coaches - Services & Bookings Endpoints

Back to [Coaches Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## `GET /api/v1/coaches/services/`

### Description
List coaching services.
* If authenticated user has role `'coach'`, returns the coach's own services.
* If authenticated user has role `'user'`, returns all active services, and can filter by a coach's user ID via `coach_id` query parameter.

### Auth
* Required (User must be authenticated)

### Query Parameters
* `coach_id` (UUID, optional): Filter services belonging to a specific coach.

### Response Payload Reference
Success example (200 OK):
```json
[
  {
    "id": "77fe3b2a-1c66-4e55-89b5-77ee84be39cb",
    "title": "Initial 45-min Consultation",
    "duration": 45,
    "price": "100.00",
    "is_active": true
  }
]
```

---

## `POST /api/v1/coaches/services/`

### Description
Create a new coaching service option.

### Auth
* Required (User must have the role `'coach'`)

### Request Payload Reference
```json
{
  "title": "Deep Dive 60-min Session",
  "duration": 60,
  "price": "150.00",
  "is_active": true
}
```

### Response Payload Reference
Success example (201 Created):
```json
{
  "id": "77fe3b2a-1c66-4e55-89b5-77ee84be39cb",
  "title": "Deep Dive 60-min Session",
  "duration": 60,
  "price": "150.00",
  "is_active": true
}
```

---

## `POST /api/v1/coaches/services/bulk/`

### Description
Bulk update/sync the coach's service offerings in a single API call. Existing services not present in the payload list will be removed, services with IDs will be updated, and items without IDs will be created.

### Auth
* Required (User must have the role `'coach'`)

### Request Payload Reference
```json
[
  {
    "id": "77fe3b2a-1c66-4e55-89b5-77ee84be39cb",
    "title": "Updated 45-min Session",
    "duration": 45,
    "price": "120.00",
    "is_active": true
  },
  {
    "title": "Brand New 90-min Intensive",
    "duration": 90,
    "price": "250.00",
    "is_active": true
  }
]
```

### Response Payload Reference
Success example (200 OK):
```json
[
  {
    "id": "77fe3b2a-1c66-4e55-89b5-77ee84be39cb",
    "title": "Updated 45-min Session",
    "duration": 45,
    "price": "120.00",
    "is_active": true
  },
  {
    "id": "88fe3b2a-1c66-4e55-89b5-88ee84be39cb",
    "title": "Brand New 90-min Intensive",
    "duration": 90,
    "price": "250.00",
    "is_active": true
  }
]
```

---

## `DELETE /api/v1/coaches/services/<uuid:id>/`

### Description
Delete a service offering.

### Auth
* Required (User must have the role `'coach'`)

### Response Payload Reference
Status: `204 No Content`

---

## `GET /api/v1/coaches/services/available-slots/`

### Description
Calculate and return all available time slot intervals for a given service on a specified date.
* Takes into account the coach's weekly `Availability`, exclusions in `Unavailability`, and existing confirmed/pending `BookingSession`s.
* Filters out slots that have already passed in the current day.

### Auth
* Required (User must be authenticated)

### Query Parameters
* `service_id` (UUID, required): The ID of the service to check duration for.
* `date` (YYYY-MM-DD, required): The target calendar date.

### Response Payload Reference
Success example (200 OK):
```json
[
  {
    "start_time": "2026-08-31T09:30:00Z",
    "end_time": "2026-08-31T10:15:00Z"
  },
  {
    "start_time": "2026-08-31T10:45:00Z",
    "end_time": "2026-08-31T11:30:00Z"
  }
]
```

---

## `POST /api/v1/coaches/services/book/`

### Description
Book a slot for a coach's service and initiate payment. 
* Validates that the requested slot is available (fits weekly availability, does not overlap unavailability or existing booking sessions, and starts in the future).
* Automatically creates a `Schedule` (representing the session timing), a `BookingSession` (with status `PENDING`), and a `ServicePayment` (with status `PENDING`).
* Creates a real Stripe Checkout Session and returns the `payment_link`.

### Auth
* Required (User must have the role `'user'`)

### Request Payload Reference
```json
{
  "service_id": "77fe3b2a-1c66-4e55-89b5-77ee84be39cb",
  "date": "2026-08-31",
  "start_time": "09:30:00"
}
```

### Response Payload Reference
Success example (201 Created):
```json
{
  "booking_id": "a1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6",
  "amount": "150.00",
  "currency": "USD",
  "payment_status": "PENDING",
  "payment_link": "https://checkout.stripe.com/c/pay/cs_test_a1b2c3d4e5f6g7h8i9j0"
}
```

---

## `GET /api/v1/coaches/sessions/upcoming/`

### Description
Retrieve a list of upcoming booked sessions for the authenticated coach.
* Filters `BookingSession` where `schedule.start_time` is in the future and status is `CONFIRMED` or `PENDING`.
* Returns client information, service details, and exact timing.

### Auth
* Required (User must have the role `'coach'`)

### Response Payload Reference
Success example (200 OK):
```json
[
  {
    "id": "b1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6",
    "user": {
      "id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
      "full_name": "Michael Dunphy",
      "avatar": "http://localhost:8000/media/avatars/user.png"
    },
    "service": {
      "id": "77fe3b2a-1c66-4e55-89b5-77ee84be39cb",
      "title": "1-on-1 Coaching Session",
      "duration": 45,
      "price": "100.00"
    },
    "start_time": "2026-08-31T09:30:00Z",
    "end_time": "2026-08-31T10:15:00Z",
    "status": "CONFIRMED"
  }
]
```

---

## `POST /api/v1/coaches/sessions/<uuid:id>/complete/`

### Description
Mark a booking session as completed.
* Updates booking session status to `COMPLETED`.
* Automatically releases net session earnings from `pending_balance` to `withdrawable_balance` in the coach's `CoachWallet`.
* Logs a `SESSION_AVAILABLE_RELEASE` transaction in `WalletTransaction`.

### Auth
* Required (Authenticated session coach, client user, or admin)

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "b9d71c69-fbc8-43d9-9528-97cba41eeb09",
  "status": "COMPLETED",
  "detail": "Booking session marked as completed. Funds released to coach withdrawable balance."
}
```

---

## `POST /api/v1/coaches/sessions/<uuid:id>/join-session/`

### Description
Join an Agora RTC audio/video session for a booking.
* Accessible to the coach (and client user).
* Allowed starting **5 minutes before the scheduled start time** until the scheduled end time.
* Generates an Agora RTC token that is valid until the session ending time set in the booking schedule.
* Accepts optional `uid` in request payload or query parameters (defaults to a deterministic positive integer derived from user ID).

### Auth
* Required (User must be authenticated and be the coach or client participant of the booking session)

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

### Error Responses
* `400 Bad Request` (Too early):
```json
{
  "detail": "Session cannot be joined yet. You can join starting 5 minutes before the session starts.",
  "can_join_at": "2026-08-31T09:25:00Z",
  "session_start_time": "2026-08-31T09:30:00Z",
  "starts_in_seconds": 1200,
  "can_join_in_seconds": 900
}
```
* `400 Bad Request` (Session ended):
```json
{
  "detail": "This session has already ended.",
  "session_end_time": "2026-08-31T10:15:00Z"
}
```
* `403 Forbidden`:
```json
{
  "detail": "You do not have permission to join this booking session."
}
```

---

## `GET /api/v1/coaches/sessions/reschedule-requests/`

### Description
List incoming session reschedule requests for the authenticated coach.
Supports filtering by status (`PENDING`, `ACCEPTED`, `REJECTED`, `CANCELLED`, or `all`).

### Auth
* Required (User must have the role `'coach'`)

### Query Parameters
* `status` (string, optional): Filter by status (`PENDING`, `ACCEPTED`, `REJECTED`, `CANCELLED`, or `all`). Defaults to returning all ordered by newest first.
* `page` (int, optional): Page number.
* `page_size` (int, optional): Items per page.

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
      "reason": "Unexpected conflict",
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
  ]
}
```

---

## `POST /api/v1/coaches/sessions/reschedule-requests/<uuid:id>/accept/`

### Description
Accept a pending session reschedule request.
* Re-verifies that the requested slot is still valid and not booked by someone else.
* Atomically updates `booking.schedule.start_time` and `end_time` to the requested time.
* Sets reschedule request status to `ACCEPTED` and records `responded_at`.
* Dispatches an in-app `Notification` to the client user.

### Auth
* Required (User must have the role `'coach'` and own the session)

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "73c6b245-c32f-410c-9d62-1163273e5123",
  "booking_id": "b9d71c69-fbc8-43d9-9528-97cba41eeb09",
  "status": "ACCEPTED",
  "original_start_time": "2026-10-15T10:00:00Z",
  "original_end_time": "2026-10-15T10:45:00Z",
  "desired_start_time": "2026-11-05T14:00:00Z",
  "desired_end_time": "2026-11-05T14:45:00Z",
  "reason": "Unexpected conflict",
  "reject_reason": null,
  "created_at": "2026-10-26T10:00:00Z",
  "updated_at": "2026-10-26T10:20:00Z",
  "responded_at": "2026-10-26T10:20:00Z",
  "client": { ... },
  "coach": { ... },
  "service": { ... }
}
```

---

## `POST /api/v1/coaches/sessions/reschedule-requests/<uuid:id>/reject/`

### Description
Reject a pending session reschedule request.
* Sets status to `REJECTED` and records optional `reason` / `reject_reason` and `responded_at`.
* The booking session remains at its current scheduled time.
* Dispatches an in-app `Notification` to the client user with the rejection reason.

### Auth
* Required (User must have the role `'coach'` and own the session)

### Request Payload Reference (Optional)
```json
{
  "reason": "I am fully booked during that time window."
}
```

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "73c6b245-c32f-410c-9d62-1163273e5123",
  "booking_id": "b9d71c69-fbc8-43d9-9528-97cba41eeb09",
  "status": "REJECTED",
  "original_start_time": "2026-10-15T10:00:00Z",
  "original_end_time": "2026-10-15T10:45:00Z",
  "desired_start_time": "2026-11-05T14:00:00Z",
  "desired_end_time": "2026-11-05T14:45:00Z",
  "reason": "Unexpected conflict",
  "reject_reason": "I am fully booked during that time window.",
  "created_at": "2026-10-26T10:00:00Z",
  "updated_at": "2026-10-26T10:20:00Z",
  "responded_at": "2026-10-26T10:20:00Z",
  "client": { ... },
  "coach": { ... },
  "service": { ... }
}
```

---

## `POST /api/v1/coaches/sessions/<uuid:id>/reschedule/`

### Description
Submits a pending session reschedule request from the authenticated coach to the client user. The session time does **not** change until the client approves the request via `/api/v1/user/sessions/reschedule-requests/<uuid:id>/accept/`.

### Request Payload Reference
```json
{
  "date": "2026-11-05",
  "start_time": "14:00:00",
  "reason": "Schedule conflict on my calendar"
}
```

### Response Payload Reference (201 Created)
Returns `BookingRescheduleRequestSerializer` with `status: "PENDING"`, `requested_by_role: "coach"`, `direction: "outgoing"`.

---

## `POST /api/v1/coaches/sessions/reschedule-requests/<uuid:id>/cancel/`

### Description
Cancels a pending reschedule request created by the authenticated coach before the client responds. Returns `200 OK` with `status: "CANCELLED"`.


