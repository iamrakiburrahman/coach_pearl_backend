# Coaches - Profile & Discovery Endpoints

Back to [Coaches Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## `GET /api/v1/coaches/`

### Description
List all coaches with their profiles (paginated). Supports optional search filter via the `query` query parameter.

### Auth
* Required (User must be authenticated)

### Query Parameters
* `query` (string, optional): Searches for matches in username, name, location, description, specialties, coaching styles, or bio.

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
      "location": "New York, USA",
      "avatar": null,
      "description": "Hi, I am Coach Pearl.",
      "rating": "4.85",
      "total_reviews": 12,
      "verified": true,
      "has_booked_before": false
    }
  ]
}
```

---

## `GET /api/v1/coaches/profile/`

### Description
Retrieve the logged-in coach's profile details.

### Auth
* Required (User must have the role `'coach'`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "name": "Coach Pearl",
  "location": "New York, USA",
  "description": null,
  "rating": "0.00",
  "total_reviews": 0,
  "verified": false,
  "specialties": ["life_coaching", "relationship_coaching"],
  "coaching_styles": ["empathetic_soft"],
  "years_of_experience": 5,
  "elevator_pitch": "I help you find your soulmate.",
  "bio": "Deeper dive into philosophy.",
  "per_minute_rate": "0.00",
  "per_text_rate": "0.00",
  "cancellation_policy": null,
  "cancellation_prior": null,
  "profile_completed": false,
  "avatar": null,
  "certifications": [],
  "availabilities": [],
  "unavailabilities": [],
  "services": []
}
```

---

## `POST /api/v1/coaches/profile/status/`

### Description
Deactivate or reactivate the authenticated coach's profile.
- When **inactive**, the coach can still log in, but:
  - Other users cannot see their profile in the coach list (`GET /api/v1/coaches/`) or profile detail (`GET /api/v1/coaches/profile/<uuid:id>/`).
  - No one can start calls or send messages to the coach.
  - The coach cannot participate in bidding sessions or buy lottery tickets.
- When **active** (reactivated), their status returns to `approved` and their profile becomes visible and interactable again.

Supports `POST` and `PATCH`.

### Auth
* Required (User must have the role `'coach'`)

### Request Body
Optional JSON payload:
```json
{
  "action": "inactive"
}
```
Available `action` values:
* `"inactive"` (or `"deactivate"`): Set account status to `inactive`. (Requires coach to currently be `approved`).
* `"active"` (or `"reactivate"`): Reactivate account status back to `approved`. (Requires coach to currently be `inactive`).
* Omitted: Toggles between `approved` (active) and `inactive`.

### Response Payload Reference
Success example (200 OK):
```json
{
  "status": "inactive",
  "is_active": false,
  "message": "Account deactivated successfully."
}
```

---

## `GET /api/v1/coaches/profile/<uuid:id>/`

### Description
Retrieve any coach's profile details by their user ID.

### Auth
* Required (Authenticated user of any role)

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "name": "Coach Pearl",
  "location": "New York, USA",
  "description": "Certified relationship counselor with 5+ years experience.",
  "rating": "4.85",
  "total_reviews": 12,
  "verified": true,
  "specialties": ["life_coaching", "relationship_coaching"],
  "coaching_styles": ["empathetic_soft", "direct_honest"],
  "years_of_experience": 5,
  "elevator_pitch": "I help you find your soulmate.",
  "bio": "Deeper dive into philosophy.",
  "per_minute_rate": "2.50",
  "per_text_rate": "1.00",
  "cancellation_policy": "24h cancellation prior.",
  "cancellation_prior": "24h",
  "profile_completed": true,
  "avatar": "http://localhost:8000/media/avatars/coach.png",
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
      "id": "a1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6",
      "day_of_week": 1,
      "start_time": "09:00:00",
      "end_time": "17:00:00"
    }
  ],
  "unavailabilities": [],
  "services": [
    {
      "id": "77fe3b2a-1c66-4e55-89b5-77ee84be39cb",
      "title": "Initial 45-min Consultation",
      "duration": 45,
      "price": "100.00",
      "is_active": true
    }
  ]
}
```

---

## `PATCH /api/v1/coaches/profile/`

### Description
Update the coach's profile details.

### Auth
* Required (User must have the role `'coach'`)

### Request Payload Reference
```json
{
  "name": "Coach Pearl Updated",
  "location": "San Francisco, USA",
  "specialties": ["life_coaching", "relationship_coaching"],
  "coaching_styles": ["empathetic_soft", "direct_honest"],
  "years_of_experience": 6,
  "elevator_pitch": "Finding your soulmate",
  "bio": "Deeper thoughts",
  "per_minute_rate": "2.50",
  "per_text_rate": "1.00",
  "cancellation_policy": "24h cancellation prior.",
  "cancellation_prior": "24h",
  "profile_completed": true
}
```

### Response Payload Reference
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "name": "Coach Pearl Updated",
  "location": "San Francisco, USA",
  "description": null,
  "rating": "0.00",
  "total_reviews": 0,
  "verified": false,
  "specialties": ["life_coaching", "relationship_coaching"],
  "coaching_styles": ["empathetic_soft", "direct_honest"],
  "years_of_experience": 6,
  "elevator_pitch": "Finding your soulmate",
  "bio": "Deeper thoughts",
  "per_minute_rate": "2.50",
  "per_text_rate": "1.00",
  "cancellation_policy": "24h cancellation prior.",
  "cancellation_prior": "24h",
  "profile_completed": true,
  "avatar": null,
  "certifications": [],
  "availabilities": [],
  "unavailabilities": [],
  "services": []
}
```

---

## `GET /api/v1/coaches/onboarding/options/`

### Description
Retrieve all active coach onboarding options configured by the admin, grouped by category (`coaching_styles`, `expertise_areas`, `expertise_levels`).

### Auth
* None (Public endpoint)

### Response Payload Reference
Success example (200 OK):
```json
{
  "coaching_styles": [
    {
      "id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
      "name": "Holistic Healing",
      "slug": "holistic_healing",
      "icon": "http://localhost:8000/media/coaching_styles/holistic.png"
    },
    {
      "id": "c2f75e3c-8495-46aa-bd42-6a75091c5306",
      "name": "Goal-Oriented Action",
      "slug": "goal_oriented_action",
      "icon": null
    }
  ],
  "expertise_areas": [
    {
      "id": "e1f75e3c-8495-46aa-bd42-6a75091c5305",
      "name": "Breakup Recovery",
      "slug": "breakup_recovery",
      "icon": null
    },
    {
      "id": "e2f75e3c-8495-46aa-bd42-6a75091c5306",
      "name": "Anxiety & Self-Worth",
      "slug": "anxiety_self_worth",
      "icon": "http://localhost:8000/media/expertise_areas/anxiety.png"
    }
  ],
  "expertise_levels": [
    {
      "id": "l1f75e3c-8495-46aa-bd42-6a75091c5305",
      "name": "Certified Professional",
      "slug": "certified_professional",
      "icon": null
    },
    {
      "id": "l2f75e3c-8495-46aa-bd42-6a75091c5306",
      "name": "Master Practitioner",
      "slug": "master_practitioner",
      "icon": null
    }
  ]
}
```
