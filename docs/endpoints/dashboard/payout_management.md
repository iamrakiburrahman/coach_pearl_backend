# Admin Dashboard - Payments, Transactions & Payout Management

Back to [Admin Dashboard Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## `GET /api/v1/dashboard/financial-stats/`

### Description
Retrieve high-level platform financial statistics for today and pending coach payouts:
- `total_payment_today`: Total payments completed today across service bookings and tickets.
- `platform_earnings_today`: Total platform fees/earnings captured today.
- `total_pending_payouts_amount`: Total amount of coach payout requests currently pending approval.
- `open_disputes_count`: Total count of open disputes (dummy placeholder `0` until dispute management is integrated).

> **Aliases**: This endpoint is also accessible via `GET /api/v1/dashboard/payments/stats/`, `GET /api/v1/finance/financial-stats/`, and `GET /api/v1/finance/stats/`.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Headers
```http
Authorization: Bearer <admin_access_token>
```

### Query Parameters
None.

### Response Payload Reference
Success example (200 OK):
```json
{
  "total_payment_today": "250.00",
  "platform_earnings_today": "45.00",
  "total_pending_payouts_amount": "125.50",
  "open_disputes_count": 0
}
```

#### Fields Description
- `total_payment_today` (string/decimal): Total gross payments completed today.
- `platform_earnings_today` (string/decimal): Platform's net share/fees from transactions today.
- `total_pending_payouts_amount` (string/decimal): Sum of all coach payout requests with `PENDING` status.
- `open_disputes_count` (integer): Current count of open payment/session disputes. Currently returns dummy data `0` with internal `# TODO:` marker until dispute tracking models and Stripe dispute webhooks are implemented.

---

## `GET /api/v1/dashboard/payments/`

### Description
List all platform service payments with filter options (`status`, `coach_id`, `user_id`, `payment_method`, `search`, `start_date`, `end_date`, `ordering`) and summary statistics (`total_count`, `total_amount`, `succeeded_count`, `succeeded_amount`, `pending_count`, `pending_amount`, `failed_count`, `failed_amount`).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Query Parameters
- `status` (string, optional): Filter by `SUCCEEDED`, `PENDING`, `FAILED`.
- `coach_id` (uuid, optional): Filter payments for a specific coach.
- `user_id` (uuid, optional): Filter payments for a specific client user.
- `payment_method` (string, optional): Filter by payment method (e.g. `stripe`).
- `search` (string, optional): Search by client email/name, coach email/name, transaction ID, or booking service title.
- `start_date` (string/date, optional): Filter payments on or after this date/datetime (e.g. `2026-08-01`).
- `end_date` (string/date, optional): Filter payments on or before this date/datetime (e.g. `2026-08-31`).
- `ordering` (string, optional): Order by field (`paid_at`, `-paid_at`, `amount`, `-amount`, `status`, `-status`). Default: `-paid_at`.
- `page` (int, optional): Page number.
- `page_size` (int, optional): Number of results per page.

### Response Payload Reference
Success example (200 OK):
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "summary_stats": {
    "total_count": 2,
    "total_amount": "300.00",
    "total_platform_fee": "60.00",
    "total_net_amount": "240.00",
    "succeeded_count": 1,
    "succeeded_amount": "150.00",
    "succeeded_platform_fee": "30.00",
    "succeeded_net_amount": "120.00",
    "pending_count": 1,
    "pending_amount": "150.00",
    "failed_count": 0,
    "failed_amount": "0.00"
  },
  "results": [
    {
      "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
      "user": {
        "id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
        "email": "client@example.com",
        "full_name": "Michael Dunphy",
        "avatar": "https://example.com/media/user.png"
      },
      "coach": {
        "id": "4020a597-cae8-4682-9a67-a0e28f32279d",
        "user_id": "8495c1f7-5e3c-46aa-bd42-6a75091c5305",
        "name": "Coach Pearl",
        "email": "coach@example.com",
        "avatar": "https://example.com/media/avatar.png",
        "rating": "4.90",
        "verified": true
      },
      "booking": {
        "id": "7890abcd-ef12-3456-7890-abcdef123456",
        "service_title": "Relationship Counseling",
        "duration": 60,
        "status": "CONFIRMED",
        "start_time": "2026-08-25T14:00:00Z",
        "end_time": "2026-08-25T15:00:00Z"
      },
      "amount": "150.00",
      "commission_rate": "20.00",
      "platform_fee": "30.00",
      "net_amount": "120.00",
      "currency": "USD",
      "payment_method": "stripe",
      "transaction_id": "tx_pay_succ_123",
      "status": "SUCCEEDED",
      "paid_at": "2026-08-25T14:00:00Z"
    }
  ]
}
```

---

## `PATCH /api/v1/dashboard/payments/<uuid:pk>/status/`

### Description
Updates the payment status of a specific `ServicePayment` record.
- If status is updated to `SUCCEEDED`: sets `paid_at` timestamp if null, confirms the associated booking session (`CONFIRMED`), and credits the coach's pending wallet balance.
- If status is updated to `FAILED`, `CANCELED`, or `CANCELED_BY_STRIPE`: marks the associated booking session as `CANCELLED`.
- If status is updated to `PENDING`: marks the associated booking session as `PENDING`.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Request Body
```json
{
  "status": "SUCCEEDED"
}
```

Valid status choices:
- `SUCCEEDED`
- `FAILED`
- `PENDING`
- `REFUNDED`
- `CANCELED`
- `CANCELED_BY_STRIPE`

*(Status values are case-insensitive)*

### Response Payload Reference
Success example (200 OK):
```json
{
  "message": "Payment status updated successfully.",
  "status": "SUCCEEDED",
  "payment": {
    "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
    "user": {
      "id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
      "email": "client@example.com",
      "full_name": "Michael Dunphy",
      "avatar": "https://example.com/media/user.png"
    },
    "coach": {
      "id": "4020a597-cae8-4682-9a67-a0e28f32279d",
      "user_id": "8495c1f7-5e3c-46aa-bd42-6a75091c5305",
      "name": "Coach Pearl",
      "email": "coach@example.com",
      "avatar": "https://example.com/media/avatar.png",
      "rating": "4.90",
      "verified": true
    },
    "booking": {
      "id": "7890abcd-ef12-3456-7890-abcdef123456",
      "service_title": "Relationship Counseling",
      "duration": 60,
      "status": "CONFIRMED",
      "start_time": "2026-08-25T14:00:00Z",
      "end_time": "2026-08-25T15:00:00Z"
    },
    "amount": "150.00",
    "commission_rate": "20.00",
    "platform_fee": "30.00",
    "net_amount": "120.00",
    "currency": "USD",
    "payment_method": "stripe",
    "transaction_id": "tx_pay_succ_123",
    "status": "SUCCEEDED",
    "paid_at": "2026-08-25T14:00:00Z",
    "created_at": "2026-08-25T13:50:00Z"
  }
}
```

---

## `GET /api/v1/dashboard/transactions/`

### Description
List all coach wallet transactions with filter options (`transaction_type`, `coach_id`, `search`, `start_date`, `end_date`, `ordering`) and summary statistics (`total_count`, `total_gross_amount`, `total_commission_amount`, `total_net_amount`, `total_credits_amount`, `total_debits_amount`, `breakdown_by_type`).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Query Parameters
- `transaction_type` (string, optional): Filter by `SESSION_PENDING_CREDIT`, `SESSION_AVAILABLE_RELEASE`, `PAYOUT_HOLD`, `PAYOUT_DEDUCTION`, `PAYOUT_REVERSAL`.
- `coach_id` (uuid, optional): Filter transactions for a specific coach.
- `search` (string, optional): Search by coach name, email, description, service title, or Stripe transfer ID.
- `start_date` (string/date, optional): Filter transactions created on or after this date/datetime (e.g. `2026-08-01`).
- `end_date` (string/date, optional): Filter transactions created on or before this date/datetime (e.g. `2026-08-31`).
- `ordering` (string, optional): Order by field (`created_at`, `-created_at`, `amount`, `-amount`, `gross_amount`, `-gross_amount`, `commission_amount`, `-commission_amount`). Default: `-created_at`.
- `page` (int, optional): Page number.
- `page_size` (int, optional): Number of results per page.

### Response Payload Reference
Success example (200 OK):
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "summary_stats": {
    "total_count": 4,
    "total_gross_amount": "330.00",
    "total_commission_amount": "45.00",
    "total_net_amount": "125.00",
    "total_credits_amount": "205.00",
    "total_debits_amount": "80.00",
    "breakdown_by_type": {
      "SESSION_PENDING_CREDIT": {
        "count": 2,
        "total_amount": "125.00"
      },
      "SESSION_AVAILABLE_RELEASE": {
        "count": 1,
        "total_amount": "80.00"
      },
      "PAYOUT_DEDUCTION": {
        "count": 1,
        "total_amount": "-80.00"
      }
    }
  },
  "results": [
    {
      "id": "e4f5a6b7-c8d9-0123-4567-89abcdef0123",
      "wallet_id": "f5a6b7c8-d9e0-1234-5678-9abcdef01234",
      "coach": {
        "id": "4020a597-cae8-4682-9a67-a0e28f32279d",
        "user_id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
        "name": "Coach Pearl",
        "email": "coach@example.com",
        "avatar": "https://example.com/media/avatar.png",
        "rating": "4.90",
        "verified": true
      },
      "booking": {
        "id": "7890abcd-ef12-3456-7890-abcdef123456",
        "service_title": "Mindfulness Coaching",
        "client_name": "Michael Dunphy",
        "client_email": "michael.dunphy@gmail.com",
        "status": "CONFIRMED"
      },
      "payout_request": null,
      "transaction_type": "SESSION_PENDING_CREDIT",
      "transaction_type_display": "Session Pending Credit",
      "gross_amount": "100.00",
      "commission_rate": "20.00",
      "commission_amount": "20.00",
      "amount": "80.00",
      "description": "Pending credit for booking",
      "created_at": "2026-08-25T09:30:00Z"
    }
  ]
}
```

---

## `GET /api/v1/dashboard/payouts/`

### Description
List all coach payout requests with filter options (`status`, `coach_id`, `search`, `start_date`, `end_date`, `ordering`) and summary statistics (`total_count`, `pending_count`, `pending_amount`, `approved_count`, `approved_amount`, `rejected_count`).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Query Parameters
- `status` (string, optional): Filter by `PENDING`, `APPROVED`, `REJECTED`, `FAILED`.
- `coach_id` (uuid, optional): Filter payout requests for a specific coach.
- `search` (string, optional): Search by coach name, user email, Stripe transfer ID, or Stripe account ID.
- `start_date` (string/date, optional): Filter payout requests requested on or after this date/datetime (e.g. `2026-08-01`).
- `end_date` (string/date, optional): Filter payout requests requested on or before this date/datetime (e.g. `2026-08-31`).
- `ordering` (string, optional): Order by field (`requested_at`, `-requested_at`, `amount`, `-amount`, `status`, `-status`). Default: `-requested_at`.
- `page` (int, optional): Page number.
- `page_size` (int, optional): Number of results per page.

### Response Payload Reference
Success example (200 OK):
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "summary_stats": {
    "total_count": 5,
    "pending_count": 2,
    "pending_amount": "250.00",
    "approved_count": 2,
    "approved_amount": "300.00",
    "rejected_count": 1
  },
  "results": [
    {
      "id": "33a9b1c2-d3e4-5678-90ab-cdef12345678",
      "coach": {
        "id": "4020a597-cae8-4682-9a67-a0e28f32279d",
        "user_id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
        "name": "Coach Pearl",
        "email": "coach@example.com",
        "rating": "4.90",
        "verified": true
      },
      "amount": "100.00",
      "currency": "USD",
      "status": "PENDING",
      "stripe_transfer_id": null,
      "rejection_reason": null,
      "requested_at": "2026-08-24T09:15:00Z",
      "processed_at": null,
      "processed_by": null
    }
  ]
}
```

---

## `GET /api/v1/dashboard/payouts/<uuid:pk>/`

### Description
Retrieve comprehensive detail for a specific payout request, including coach profile, Stripe connected account capability, current wallet balances, and recent transaction history.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "33a9b1c2-d3e4-5678-90ab-cdef12345678",
  "amount": "100.00",
  "currency": "USD",
  "status": "PENDING",
  "stripe_transfer_id": null,
  "rejection_reason": null,
  "requested_at": "2026-08-24T09:15:00Z",
  "processed_at": null,
  "processed_by_email": null,
  "coach": {
    "id": "4020a597-cae8-4682-9a67-a0e28f32279d",
    "user_id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
    "name": "Coach Pearl",
    "email": "coach@example.com",
    "rating": "4.90",
    "verified": true
  },
  "stripe_account": {
    "account_id": "acct_1O12345678",
    "status": "active",
    "payouts_enabled": true,
    "charges_enabled": true,
    "currency": "usd"
  },
  "wallet": {
    "pending_balance": "50.00",
    "withdrawable_balance": "100.00",
    "total_balance": "150.00"
  },
  "recent_transactions": [
    {
      "id": "11985392-f04b-4a57-bfa8-2eb4d5fa3f06",
      "transaction_type": "PAYOUT_HOLD",
      "gross_amount": "100.00",
      "commission_rate": "0.00%",
      "commission_amount": "0.00",
      "net_amount": "-100.00",
      "description": "Funds held for payout request 33a9b1c2-d3e4-5678-90ab-cdef12345678",
      "created_at": "2026-08-24T09:15:00Z"
    }
  ]
}
```

---

## `POST /api/v1/dashboard/payouts/<uuid:pk>/approve/`

### Description
Approves a pending payout request:
1. Validates that the payout request is `PENDING`.
2. Validates that the coach has an active connected Stripe account with `payouts_enabled`.
3. Calls Stripe Transfers API (`stripe.Transfer.create`) to transfer the payout amount in cents to the coach's connected account.
4. Updates payout status to `APPROVED`, records transfer ID and admin timestamp, and logs `PAYOUT_DEDUCTION` on the coach wallet.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "detail": "Payout request approved successfully and funds transferred via Stripe.",
  "payout": {
    "id": "33a9b1c2-d3e4-5678-90ab-cdef12345678",
    "coach": {
      "id": "4020a597-cae8-4682-9a67-a0e28f32279d",
      "user_id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
      "name": "Coach Pearl",
      "email": "coach@example.com",
      "rating": "4.90",
      "verified": true
    },
    "amount": "100.00",
    "currency": "USD",
    "status": "APPROVED",
    "stripe_transfer_id": "tr_1O987654321",
    "rejection_reason": null,
    "requested_at": "2026-08-24T09:15:00Z",
    "processed_at": "2026-08-24T09:30:00Z",
    "processed_by": {
      "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "email": "admin@coachpearl.com"
    }
  }
}
```

---

## `POST /api/v1/dashboard/payouts/<uuid:pk>/reject/`

### Description
Rejects a pending payout request:
1. Validates that the payout request is `PENDING`.
2. Restores the held amount back to `CoachWallet.withdrawable_balance`.
3. Logs `PAYOUT_REVERSAL` transaction on the coach wallet.
4. Marks the payout request status as `REJECTED` with an optional rejection reason.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Request Body
```json
{
  "rejection_reason": "Stripe account bank verification required."
}
```

### Response Payload Reference
Success example (200 OK):
```json
{
  "detail": "Payout request rejected and held funds restored to coach wallet.",
  "payout": {
    "id": "33a9b1c2-d3e4-5678-90ab-cdef12345678",
    "coach": {
      "id": "4020a597-cae8-4682-9a67-a0e28f32279d",
      "user_id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
      "name": "Coach Pearl",
      "email": "coach@example.com",
      "rating": "4.90",
      "verified": true
    },
    "amount": "100.00",
    "currency": "USD",
    "status": "REJECTED",
    "stripe_transfer_id": null,
    "rejection_reason": "Stripe account bank verification required.",
    "requested_at": "2026-08-24T09:15:00Z",
    "processed_at": "2026-08-24T09:30:00Z",
    "processed_by": {
      "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "email": "admin@coachpearl.com"
    }
  }
}
```
