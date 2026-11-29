# Admin Dashboard - Onboarding Options

Back to [Admin Dashboard Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## `GET /api/v1/dashboard/coaching-styles/`

### Description
List all coaching styles registered in the system.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
[
  {
    "id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
    "name": "Holistic Healing",
    "created_at": "2026-08-01T10:00:00Z"
  }
]
```

---

## `POST /api/v1/dashboard/coaching-styles/`

### Description
Add a new coaching style option.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Content-Type
- `application/json`

### Request Payload Reference
```json
{
  "name": "Direct & Action-Oriented"
}
```

### Response Payload Reference
Success example (201 Created):
```json
{
  "id": "c2f75e3c-8495-46aa-bd42-6a75091c5306",
  "name": "Direct & Action-Oriented",
  "created_at": "2026-08-17T10:00:00Z"
}
```

---

## `DELETE /api/v1/dashboard/coaching-styles/<uuid:pk>/`

### Description
Remove a coaching style option.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Status: `204 No Content`

---

## `GET /api/v1/dashboard/expertise-areas/`

### Description
List all expertise areas registered in the system.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
[
  {
    "id": "e1f75e3c-8495-46aa-bd42-6a75091c5305",
    "name": "Breakup Recovery",
    "created_at": "2026-08-01T10:00:00Z"
  }
]
```

---

## `POST /api/v1/dashboard/expertise-areas/`

### Description
Add a new expertise area option.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Content-Type
- `application/json`

### Request Payload Reference
```json
{
  "name": "Anxiety & Self-Worth"
}
```

### Response Payload Reference
Success example (201 Created):
```json
{
  "id": "e2f75e3c-8495-46aa-bd42-6a75091c5306",
  "name": "Anxiety & Self-Worth",
  "created_at": "2026-08-17T10:00:00Z"
}
```

---

## `DELETE /api/v1/dashboard/expertise-areas/<uuid:pk>/`

### Description
Remove an expertise area option.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Status: `204 No Content`

---

## `GET /api/v1/dashboard/expertise-levels/`

### Description
List all expertise levels registered in the system.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
[
  {
    "id": "l1f75e3c-8495-46aa-bd42-6a75091c5305",
    "name": "Certified Professional",
    "created_at": "2026-08-01T10:00:00Z"
  }
]
```

---

## `POST /api/v1/dashboard/expertise-levels/`

### Description
Add a new expertise level option.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Content-Type
- `application/json`

### Request Payload Reference
```json
{
  "name": "Master Practitioner"
}
```

### Response Payload Reference
Success example (201 Created):
```json
{
  "id": "l2f75e3c-8495-46aa-bd42-6a75091c5306",
  "name": "Master Practitioner",
  "created_at": "2026-08-17T10:00:00Z"
}
```

---

## `DELETE /api/v1/dashboard/expertise-levels/<uuid:pk>/`

### Description
Remove an expertise level option.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Status: `204 No Content`
