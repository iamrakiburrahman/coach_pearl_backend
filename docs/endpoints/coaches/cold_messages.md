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

---

## `GET /api/v1/coaches/credits/packs/`

### Description
Returns the authenticated coach's current cold-message credit balance, saved payment card summary (if attached), and active dynamic `CreditPack` options managed from the admin dashboard.

### Auth
* Required (`IsCoach`).

### Response Payload Reference (`200 OK`)
```json
{
  "coach_id": "902d3345-21d3-49d7-8094-0cfc340df6e1",
  "balance": 15,
  "cold_message_credits": 15,
  "updated_at": "2026-11-30T10:00:00Z",
  "has_saved_card": true,
  "saved_card": {
    "brand": "visa",
    "last4": "4242",
    "exp_month": 12,
    "exp_year": 2028
  },
  "packs": [
    {
      "id": "0f46a350-6910-4275-9b1e-a120ad0c9d00",
      "slug": "starter_10",
      "name": "Starter Pack",
      "credits": 10,
      "price": "9.99",
      "currency": "USD"
    }
  ]
}
```

---

## `POST /api/v1/coaches/credits/checkout/`

### Description
Initiates payment for an active `CreditPack` (`pack_id` accepts UUID or `slug`). When `use_saved_card` is `true` (default) and the coach has a saved default payment method, charges it off-session and grants credits immediately (`status: "SUCCEEDED"`). Otherwise returns a `client_secret` for the card sheet.

### Auth
* Required (`IsCoach`).

### Request Body
```json
{
  "pack_id": "0f46a350-6910-4275-9b1e-a120ad0c9d00",
  "use_saved_card": true
}
```

### Response Payload Reference (`201 Created`)
```json
{
  "purchase_id": "a1b2c3d4-...",
  "pack_id": "0f46a350-6910-4275-9b1e-a120ad0c9d00",
  "pack_name": "Starter Pack",
  "credits": 10,
  "amount": "9.99",
  "currency": "USD",
  "payment_intent_id": "pi_3ABC...",
  "client_secret": "pi_3ABC..._secret_xyz",
  "customer_id": "cus_ABC...",
  "status": "SUCCEEDED",
  "charged_saved_card": true,
  "credits_added": 10,
  "balance": 25
}
```

---

## `POST /api/v1/coaches/credits/confirm/`

### Description
Verifies the Stripe `PaymentIntent` has succeeded and fulfills the purchased credits idempotently. (Webhook `payment_intent.succeeded` with `metadata.type = "cold_credit_pack"` performs the same idempotent fulfillment asynchronously.)

### Auth
* Required (`IsCoach`).

### Request Body
```json
{
  "purchase_id": "a1b2c3d4-...",
  "payment_intent_id": "pi_3ABC..."
}
```

### Response Payload Reference (`200 OK`)
```json
{
  "purchase_id": "a1b2c3d4-...",
  "status": "SUCCEEDED",
  "credits_added": 10,
  "balance": 25,
  "cold_message_credits": 25
}
```
