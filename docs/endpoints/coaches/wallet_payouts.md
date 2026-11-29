# Coaches - Wallet, Payouts & Stripe Connect Endpoints

Back to [Coaches Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## `GET /api/v1/coaches/stats/earning/`

### Description
Retrieve high-level earning statistics for the logged-in coach.
* `net_this_month`: Total net earnings for the current calendar month.
* `lifetime`: Total net earnings across all time.
* `rating`: Average review rating of the coach.
* `total_coached_minutes`: Total duration (in minutes) of completed coaching sessions.

### Auth
* Required (User must have the role `'coach'`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "net_this_month": "850.00",
  "lifetime": "3400.00",
  "rating": "4.90",
  "total_coached_minutes": 1350
}
```

---

## `GET /api/v1/coaches/stats/monthly-earning/`

### Description
Retrieve monthly earning details and session-by-session breakdown for the authenticated coach.
* By default, returns the earnings for the current month and year.
* An option is provided to query any selected month and year using query parameters.
* Returns high-level monthly summaries (`total_earnings`, `total_sessions`) along with the detailed list of session earnings (`earnings`).

### Auth
* Required (User must have the role `'coach'`)

### Query Parameters
* `month` (integer or string, optional): Selected month. Accepts integer `1`–`12`, two-digit month `01`–`12`, full month name (e.g. `April`), abbreviation (e.g. `Apr`), or ISO month `YYYY-MM` (e.g. `2026-04`). Defaults to the current month.
* `year` (integer, optional): Selected four-digit year (e.g. `2026`). Defaults to the current year.
* `selected_month` (integer or string, optional): Alias for `month`.
* `selected_year` (integer, optional): Alias for `year`.
* `date` (string, optional): Selected month or date formatted as `YYYY-MM` or `YYYY-MM-DD` (e.g. `2026-04`).

### Response Payload Reference
Success example (200 OK):
```json
{
  "month": 4,
  "month_name": "April",
  "year": 2026,
  "total_earnings": 400.0,
  "total_sessions": 1,
  "earnings": [
    {
      "client_name": "John Doe",
      "client_avatar": "http://localhost:8000/media/avatars/john_avatar.png",
      "session_date": "12 April",
      "session_time_window": "9:30AM - 10:00AM",
      "duration_formatted": "30 Minutes",
      "amount_formatted": "400$",
      "amount": 400.0
    }
  ]
}
```

Success example when no sessions occurred in the selected month (200 OK):
```json
{
  "month": 1,
  "month_name": "January",
  "year": 2026,
  "total_earnings": 0.0,
  "total_sessions": 0,
  "earnings": []
}
```

---

## `POST /api/v1/coaches/connect-stripe/`

### Description
Trigger Stripe Connect onboarding flow for the coach:
* Creates or retrieves a Stripe Connect Express Account.
* Generates a Stripe Account Link URL for onboarding.

### Auth
* Required (User must have the role `'coach'`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "account_id": "acct_1O123456789ABCDEF",
  "url": "https://connect.stripe.com/setup/s/1234567890",
  "status": "pending"
}
```

---

## `GET /api/v1/coaches/connect-stripe/`

### Description
Retrieve the connected Stripe account status for the coach, including whether payouts and charges are enabled, and an Express Dashboard login link.

### Auth
* Required (User must have the role `'coach'`)

### Response Payload Reference
Success example when connected (200 OK):
```json
{
  "connected": true,
  "account_id": "acct_1O123456789ABCDEF",
  "currency": "usd",
  "details_submitted": true,
  "charges_enabled": true,
  "payouts_enabled": true,
  "status": "active",
  "dashboard_url": "https://connect.stripe.com/express/login_mock",
  "requirements": {},
  "created_at": "2026-08-21T03:40:00Z",
  "updated_at": "2026-08-21T03:45:00Z"
}
```

Success example when not connected (200 OK):
```json
{
  "connected": false,
  "detail": "No Stripe account connected yet."
}
```

---

## `DELETE /api/v1/coaches/connect-stripe/`

### Description
Disconnect/delete the coach's connected Stripe account.
* Deletes the `CoachStripeAccount` database record.
* Triggers the Stripe API (`stripe.Account.delete`) to delete/deauthorize the connected account on Stripe.

### Auth
* Required (User must have the role `'coach'`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "detail": "Stripe connected account successfully deleted."
}
```

Error example when no connected account exists (404 Not Found):
```json
{
  "detail": "No connected Stripe account found."
}
```

---

## `GET /api/v1/coaches/wallet/`

### Description
Retrieve the authenticated coach's wallet summary.
* `pending_balance`: Net earnings from confirmed sessions awaiting completion.
* `withdrawable_balance`: Cleared funds ready for payout.
* `total_balance`: Sum of `pending_balance` and `withdrawable_balance`.
* `stripe_payouts_enabled`: Boolean indicating if Stripe Connect is active with payouts enabled.
* `recent_transactions`: Recent wallet credit/debit transaction records.
* `recent_payouts`: Recent payout withdrawal requests.

### Auth
* Required (User must have the role `'coach'`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "wallet_id": "8bb5d122-3860-49ba-8178-57d609a473f3",
  "coach_id": "4020a597-cae8-4682-9a67-a0e28f32279d",
  "pending_balance": "85.00",
  "withdrawable_balance": "170.00",
  "total_balance": "255.00",
  "currency": "USD",
  "stripe_payouts_enabled": true,
  "recent_transactions": [
    {
      "id": "11985392-f04b-4a57-bfa8-2eb4d5fa3f06",
      "transaction_type": "SESSION_AVAILABLE_RELEASE",
      "gross_amount": "100.00",
      "commission_rate": "15.00%",
      "commission_amount": "15.00",
      "net_amount": "85.00",
      "description": "Earnings released for completed booking b9d71c69-fbc8-43d9-9528-97cba41eeb09",
      "created_at": "2026-08-24T09:00:00Z"
    }
  ],
  "recent_payouts": [
    {
      "id": "22e70e9c-4828-4447-b86e-b6151f15aa31",
      "amount": "100.00",
      "currency": "USD",
      "status": "APPROVED",
      "stripe_transfer_id": "tr_1O23456789",
      "rejection_reason": null,
      "requested_at": "2026-08-23T14:30:00Z",
      "processed_at": "2026-08-23T15:00:00Z"
    }
  ]
}
```

---

## `POST /api/v1/coaches/payout/request/`

### Description
Request a payout withdrawal from withdrawable wallet balance.
* Requires the coach to have an active connected Stripe account with `payouts_enabled`.
* Validates that requested `amount` <= `withdrawable_balance`.
* Holds requested amount from `withdrawable_balance` and creates a `PayoutRequest` in `PENDING` status.

### Auth
* Required (User must have the role `'coach'`)

### Request Body Reference
```json
{
  "amount": "100.00"
}
```

### Response Payload Reference
Success example (201 Created):
```json
{
  "id": "33a9b1c2-d3e4-5678-90ab-cdef12345678",
  "amount": "100.00",
  "currency": "USD",
  "status": "PENDING",
  "stripe_transfer_id": null,
  "rejection_reason": null,
  "requested_at": "2026-08-24T09:15:00Z",
  "processed_at": null
}
```

Error example - Insufficient balance (400 Bad Request):
```json
{
  "amount": "Insufficient withdrawable balance. You have $50.00 available for payout."
}
```

Error example - No connected Stripe account (400 Bad Request):
```json
{
  "detail": "You must connect an active Stripe account with payouts enabled before requesting a payout."
}
```

---

## `GET /api/v1/coaches/payout/history/`

### Description
Retrieve a paginated list of payout requests for the authenticated coach.

### Auth
* Required (User must have the role `'coach'`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "33a9b1c2-d3e4-5678-90ab-cdef12345678",
      "amount": "100.00",
      "currency": "USD",
      "status": "PENDING",
      "stripe_transfer_id": null,
      "rejection_reason": null,
      "requested_at": "2026-08-24T09:15:00Z",
      "processed_at": null
    }
  ]
}
```
