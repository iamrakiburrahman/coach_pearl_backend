# Coaches - Cold Message Credits Endpoints

Back to [Coaches Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## `GET /api/v1/coaches/cold-messages/credits/`
*(Alias: `GET /api/v1/coaches/credits/balance/`)*

### Description
Retrieve the cold message credit balance for the authenticated coach. If the coach does not yet have a credit record initialized, one is automatically created with a balance of `0`.

### Auth
* Required (`IsCoach` permission; user must have the `'coach'` role or a valid coach profile).

### Request Headers
```http
Authorization: Bearer <access_token>
Content-Type: application/json
```

### Request Parameters
None.

### Response Payload Reference

**Success example (`200 OK`):**
```json
{
  "coach_id": "902d3345-21d3-49d7-8094-0cfc340df6e1",
  "coach_name": "Coach John Doe",
  "balance": 15,
  "cold_message_credits": 15,
  "updated_at": "2026-09-30T15:00:00Z"
}
```

#### Fields Description:
* `coach_id` *(uuid)*: The unique ID of the coach profile.
* `coach_name` *(string)*: Full name of the coach.
* `balance` *(integer)*: Available cold message credits remaining.
* `cold_message_credits` *(integer)*: Direct alias of `balance` for convenience in frontend consumption.
* `updated_at` *(datetime|null)*: Timestamp of the last balance update.

**Failure responses:**
* `401 Unauthorized`: Token is missing or invalid.
  ```json
  {
    "detail": "Authentication credentials were not provided."
  }
  ```
* `403 Forbidden`: User is authenticated but does not possess coach permissions.
  ```json
  {
    "detail": "Only verified coaches can perform this action."
  }
  ```
