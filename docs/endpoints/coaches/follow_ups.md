# Coaches - Follow Up Automation Set Up Endpoints

Back to [Coaches Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## Overview
Allows coaches to configure automated follow-up messages based on client milestone frequencies:
- `7_days` ("7 Days" / 7 days)
- `30_days` ("30 Days" / 30 days)
- `60_days` ("60 Days" / 60 days)
- `90_days` ("90 Days" / 90 days)
- `6_months` ("6 Months" / 180 days)
- `12_months` ("12 Months" / 365 days)
- `14_months` ("14 Months" / 420 days)

Each frequency can have one active follow-up message per coach.

---

## 1. `GET /api/v1/coaches/follow-ups/`

### Description
Retrieve all configured automated follow-up messages for the authenticated coach. Can optionally be filtered by frequency.

### Auth
* Required (`IsCoach` permission; user must have the `'coach'` role or a valid coach profile).

### Query Parameters
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `frequency` | string | No | Filter by frequency (e.g. `30_days`, `7_days`, `6_months`). |

### Response Example (`200 OK`)
```json
[
  {
    "id": "1d80e729-1f4a-4712-881c-6d91bb351d38",
    "frequency": "30_days",
    "frequency_display": "30 Days",
    "days_interval": 30,
    "message": "Hey! It's been 30 days since our last session. How are your goals progressing?",
    "is_active": true,
    "created_at": "2026-09-30T10:00:00Z",
    "updated_at": "2026-09-30T10:00:00Z"
  }
]
```

---

## 2. `POST /api/v1/coaches/follow-ups/`

### Description
Create or update (upsert) the automated follow-up text for one or multiple frequencies. If a follow-up configuration already exists for a frequency, its text and active status are updated.

### Auth
* Required (`IsCoach` permission).

### Request Body (Single Frequency)
```json
{
  "frequency": "30_days",
  "message": "Set automated Follow Up Text to send your clients",
  "is_active": true
}
```

### Request Body (Bulk Selection)
*(Matches the UI where multiple frequency checkboxes are selected with a single text)*
```json
{
  "frequencies": ["30_days", "60_days", "90_days"],
  "message": "Set automated Follow Up Text to send your clients",
  "is_active": true
}
```

### Response Example (`201 Created` - Single)
```json
{
  "id": "1d80e729-1f4a-4712-881c-6d91bb351d38",
  "frequency": "30_days",
  "frequency_display": "30 Days",
  "days_interval": 30,
  "message": "Set automated Follow Up Text to send your clients",
  "is_active": true,
  "created_at": "2026-09-30T10:00:00Z",
  "updated_at": "2026-09-30T10:00:00Z"
}
```

### Response Example (`201 Created` - Bulk)
```json
[
  {
    "id": "1d80e729-1f4a-4712-881c-6d91bb351d38",
    "frequency": "30_days",
    "frequency_display": "30 Days",
    "days_interval": 30,
    "message": "Set automated Follow Up Text to send your clients",
    "is_active": true,
    "created_at": "2026-09-30T10:00:00Z",
    "updated_at": "2026-09-30T10:00:00Z"
  },
  {
    "id": "2b91f830-2e5b-4823-992d-7e02cc462e49",
    "frequency": "60_days",
    "frequency_display": "60 Days",
    "days_interval": 60,
    "message": "Set automated Follow Up Text to send your clients",
    "is_active": true,
    "created_at": "2026-09-30T10:00:00Z",
    "updated_at": "2026-09-30T10:00:00Z"
  }
]
```

---

## 3. `GET /api/v1/coaches/follow-ups/options/`

### Description
Retrieve the list of supported frequency options along with the coach's current configuration state for each option (useful for rendering checkboxes and pre-filling configured messages in the UI).

### Auth
* Required (`IsCoach` permission).

### Response Example (`200 OK`)
```json
[
  {
    "value": "7_days",
    "label": "7 Days",
    "days": 7,
    "is_configured": false,
    "configured_follow_up": null
  },
  {
    "value": "30_days",
    "label": "30 Days",
    "days": 30,
    "is_configured": true,
    "configured_follow_up": {
      "id": "1d80e729-1f4a-4712-881c-6d91bb351d38",
      "message": "Set automated Follow Up Text to send your clients",
      "is_active": true,
      "updated_at": "2026-09-30T10:00:00Z"
    }
  },
  {
    "value": "60_days",
    "label": "60 Days",
    "days": 60,
    "is_configured": false,
    "configured_follow_up": null
  },
  {
    "value": "90_days",
    "label": "90 Days",
    "days": 90,
    "is_configured": false,
    "configured_follow_up": null
  },
  {
    "value": "6_months",
    "label": "6 Months",
    "days": 180,
    "is_configured": false,
    "configured_follow_up": null
  },
  {
    "value": "12_months",
    "label": "12 Months",
    "days": 365,
    "is_configured": false,
    "configured_follow_up": null
  },
  {
    "value": "14_months",
    "label": "14 Months",
    "days": 420,
    "is_configured": false,
    "configured_follow_up": null
  }
]
```

---

## 4. `GET /api/v1/coaches/follow-ups/<uuid:id>/`

### Description
Retrieve a single follow-up message configuration by ID.

### Response Example (`200 OK`)
```json
{
  "id": "1d80e729-1f4a-4712-881c-6d91bb351d38",
  "frequency": "30_days",
  "frequency_display": "30 Days",
  "days_interval": 30,
  "message": "Set automated Follow Up Text to send your clients",
  "is_active": true,
  "created_at": "2026-09-30T10:00:00Z",
  "updated_at": "2026-09-30T10:00:00Z"
}
```

---

## 5. `PATCH /api/v1/coaches/follow-ups/<uuid:id>/`

### Description
Update an existing follow-up message text or active status.

### Request Body
```json
{
  "message": "Updated check-in text",
  "is_active": false
}
```

### Response Example (`200 OK`)
```json
{
  "id": "1d80e729-1f4a-4712-881c-6d91bb351d38",
  "frequency": "30_days",
  "frequency_display": "30 Days",
  "days_interval": 30,
  "message": "Updated check-in text",
  "is_active": false,
  "created_at": "2026-09-30T10:00:00Z",
  "updated_at": "2026-09-30T10:30:00Z"
}
```

---

## 6. `DELETE /api/v1/coaches/follow-ups/<uuid:id>/`

### Description
Delete a configured follow-up message.

### Response
* `204 No Content`
