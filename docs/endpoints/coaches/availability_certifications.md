# Coaches - Certifications & Availability Endpoints

Back to [Coaches Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## `GET /api/v1/coaches/certifications/`

### Description
List the uploaded certifications for the authenticated coach.

### Auth
* Required (User must have the role `'coach'`)

### Response Payload Reference
```json
[
  {
    "id": "c88c7f3e-4b47-494b-a25e-3990cfb1e428",
    "file": "http://localhost:8000/media/certifications/cert.pdf",
    "name": "Yoga Certification",
    "created_at": "2026-08-05T10:00:00Z"
  }
]
```

---

## `POST /api/v1/coaches/certifications/`

### Description
Upload a new certification file.

### Auth
* Required (User must have the role `'coach'`)

### Request Payload Reference
Content-Type: `multipart/form-data`
* `file`: (Binary File, required)
* `name`: (String, optional, defaults to the file name)

### Response Payload Reference
Success example (201 Created):
```json
{
  "id": "c88c7f3e-4b47-494b-a25e-3990cfb1e428",
  "file": "http://localhost:8000/media/certifications/cert.pdf",
  "name": "Yoga Certification",
  "created_at": "2026-08-05T10:00:00Z"
}
```

---

## `DELETE /api/v1/coaches/certifications/<uuid:id>/`

### Description
Delete a previously uploaded certification.

### Auth
* Required (User must have the role `'coach'`)

### Response Payload Reference
Status: `204 No Content`

---

## `GET /api/v1/coaches/availabilities/`

### Description
List standard weekly recurring availability slots configured by the coach.

### Auth
* Required (User must have the role `'coach'` and be verified with status `'approved'`)

### Response Payload Reference
```json
[
  {
    "id": "a1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6",
    "day_of_week": "MONDAY",
    "start_time": "09:00:00",
    "end_time": "17:00:00"
  }
]
```

---

## `POST /api/v1/coaches/availabilities/`

### Description
Add a new availability slot for a specific day of the week.
* `day_of_week`: `MONDAY`, `TUESDAY`, etc.
* `start_time` must be earlier than `end_time`.

### Auth
* Required (User must have the role `'coach'` and be verified with status `'approved'`)

### Request Payload Reference
```json
{
  "day_of_week": "MONDAY",
  "start_time": "09:00:00",
  "end_time": "17:00:00"
}
```

### Response Payload Reference
Success example (201 Created):
```json
{
  "id": "a1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6",
  "day_of_week": "MONDAY",
  "start_time": "09:00:00",
  "end_time": "17:00:00"
}
```

Failure example for unverified coach (403 Forbidden):
```json
{
  "detail": "You do not have permission to perform this action."
}
```

---

## `DELETE /api/v1/coaches/availabilities/<uuid:id>/`

### Description
Delete an availability slot.

### Auth
* Required (User must have the role `'coach'` and be verified with status `'approved'`)

### Response Payload Reference
Status: `204 No Content`

---

## `GET /api/v1/coaches/unavailabilities/`

### Description
List specific dates/times when the coach is unavailable (e.g. vacations or time off).

### Auth
* Required (User must have the role `'coach'` and be verified with status `'approved'`)

### Response Payload Reference
```json
[
  {
    "id": "u1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6",
    "start_time": "2026-08-25T00:00:00Z",
    "end_time": "2026-08-27T23:59:59Z",
    "reason": "Family vacation"
  }
]
```

---

## `POST /api/v1/coaches/unavailabilities/`

### Description
Add an unavailability period.
* `start_time` must be earlier than `end_time`.

### Auth
* Required (User must have the role `'coach'`)

### Request Payload Reference
```json
{
  "start_time": "2026-08-25T00:00:00Z",
  "end_time": "2026-08-27T23:59:59Z",
  "reason": "Family vacation"
}
```

### Response Payload Reference
Success example (201 Created):
```json
{
  "id": "u1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6",
  "start_time": "2026-08-25T00:00:00Z",
  "end_time": "2026-08-27T23:59:59Z",
  "reason": "Family vacation"
}
```

---

## `DELETE /api/v1/coaches/unavailabilities/<uuid:id>/`

### Description
Delete an unavailability period.

### Auth
* Required (User must have the role `'coach'`)

### Response Payload Reference
Status: `204 No Content`
