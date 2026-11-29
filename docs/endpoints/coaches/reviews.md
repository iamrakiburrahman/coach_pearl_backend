# Coaches - Reviews Endpoints

Back to [Coaches Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## `GET /api/v1/coaches/profile/<uuid:id>/reviews/`

### Description
List reviews for a coach (paginated), including overall review statistics (`total_reviews`, `average_rating`, and distribution counts by 1 to 5 stars).

### Auth
* Required (User must be authenticated)

### Response Payload Reference
Success example (200 OK):
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "stats": {
    "total_reviews": 1,
    "average_rating": "5.00",
    "distribution": {
      "5_star": 1,
      "4_star": 0,
      "3_star": 0,
      "2_star": 0,
      "1_star": 0
    }
  },
  "results": [
    {
      "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
      "user": {
        "id": "b1b2b3b4-b5b6-b7b8-b9b0-b1b2b3b4b5b6",
        "full_name": "Jane Doe",
        "avatar": null
      },
      "rating": 5,
      "review": "Coach Pearl completely turned my life around. Highly recommend!",
      "created_at": "2026-08-10T14:30:00Z"
    }
  ]
}
```

---

## `POST /api/v1/coaches/profile/<uuid:id>/reviews/`

### Description
Submit a rating (1-5) and review for a coach. 
* Only accessible by users with the `'user'` role.
* A user can only review a given coach once.

### Auth
* Required (User must have the role `'user'`)

### Request Payload Reference
```json
{
  "rating": 5,
  "review": "Coach Pearl completely turned my life around. Highly recommend!"
}
```

### Response Payload Reference
Success example (201 Created):
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "user": {
    "id": "b1b2b3b4-b5b6-b7b8-b9b0-b1b2b3b4b5b6",
    "full_name": "Jane Doe",
    "avatar": null
  },
  "rating": 5,
  "review": "Coach Pearl completely turned my life around. Highly recommend!",
  "created_at": "2026-08-10T14:30:00Z"
}
```

Error example - Already reviewed (400 Bad Request):
```json
{
  "detail": "You have already reviewed this coach."
}
```
