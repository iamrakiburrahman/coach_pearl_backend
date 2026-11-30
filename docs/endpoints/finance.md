# Finance Endpoints

Back to index: [ENDPOINT_LIST.md](../ENDPOINT_LIST.md)

## Endpoint Inventory

- `GET /api/v1/finance/plans/` — List active subscription plans available for authenticated user or coach
- `POST /api/v1/finance/discounts/check/` — Check and preview applicable discount for a subscription plan
- `GET /api/v1/finance/subscriptions/current/` — Retrieve authenticated user's current active subscription
- `POST /api/v1/finance/subscriptions/checkout/` — Initiate subscription purchase flow (`payment_sheet` or `checkout_session`) for user or coach
- `POST /api/v1/finance/subscriptions/confirm/` — Verify and activate a `PENDING` subscription directly with Stripe
- `POST /api/v1/finance/subscriptions/cancel/` — Cancel current active subscription
- `POST /api/v1/finance/webhook/` — Process Stripe/mock payment webhook (confirms booking sessions & activates plan subscriptions)
- `POST /api/v1/finance/payment-method/setup/` — Create Stripe SetupIntent to attach card off-session
- `GET  /api/v1/finance/payment-method/` — Retrieve authenticated user's saved card details
- `POST /api/v1/finance/payment-method/` — Attach and set default card
- `POST /api/v1/finance/pay-per-call/authorize/` — Pre-authorize hold for a 15-minute call with a coach
- `GET  /api/v1/finance/pay-per-call/status/` — Retrieve active call pre-authorization status
- `POST /api/v1/finance/pay-per-call/check-duration/` — Check active call duration and trigger 14-min background re-authorization
- `POST /api/v1/finance/pay-per-text/authorize/` — Pre-authorize daily text hold ($10 or $20)
- `GET  /api/v1/finance/pay-per-text/status/` — Retrieve active text authorization, remaining balance, and usages
- `POST /api/v1/finance/pay-per-text/settle/` — Settle daily text authorization and credit multi-coach wallets

---

## `GET /api/v1/finance/plans/`

### Description

Lists active subscription plans. By default, infers the plan type (`USER` or `COACH`) based on the authenticated user's role. Optional query parameter `type` (`USER` or `COACH`) can be passed to explicitly filter plans.

### Auth

- `Bearer Token (JWT)` required

### Query Parameters

- `type` (optional, string): Filter plans by `USER` or `COACH`.

### Response Payload Reference

Success example (200 OK):

```json
[
  {
    "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
    "name": "User Premium Plan",
    "price": "29.99",
    "currency": "USD",
    "type": "USER",
    "features": [
      {
        "feature_name": "Unlimited Chat",
        "name": "Unlimited Chat",
        "uses_limit": -1,
        "is_active": true
      },
      {
        "feature_name": "Daily Wisdom",
        "name": "Daily Wisdom",
        "uses_limit": null,
        "is_active": true
      }
    ],
    "product_ids": {
      "ios": "com.coachpearl.user.premium",
      "android": "com.coachpearl.user.premium",
      "stripe": "prod_stripe_123"
    },
    "is_active": true,
    "billing_cycle": "MONTHLY",
    "discounted_price": "19.99",
    "discount_amount": "10.00"
  }
]
```

---

## `POST /api/v1/finance/discounts/check/`

### Description

Checks and previews any applicable discount for a given plan and the authenticated user or coach. Automatically resolves assigned discounts or validates an optional discount code.

### Auth

- `Bearer Token (JWT)` required

### Request Payload Reference

```json
{
  "plan_id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "discount_code": "SUMMER50"
}
```
*(Note: `discount_code` is optional. If omitted, the system automatically checks for discounts assigned to the authenticated user/coach for this plan).*

### Response Payload Reference

Success example with active discount (200 OK):

```json
{
  "has_discount": true,
  "plan_id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "plan_name": "Pro User Plan",
  "original_price": "100.00",
  "discount_amount": "20.00",
  "final_price": "80.00",
  "is_free": false,
  "discount": {
    "id": "c393bc3c-c9de-4b68-80f0-c6517be6783d",
    "name": "20% Off for VIP",
    "code": "VIP20",
    "discount_type": "PERCENTAGE",
    "discount_value": "20.00"
  }
}
```

Success example when no discount applies (200 OK):

```json
{
  "has_discount": false,
  "plan_id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "plan_name": "Pro User Plan",
  "original_price": "100.00",
  "discount_amount": "0.00",
  "final_price": "100.00",
  "is_free": false,
  "discount": null
}
```

---

## `GET /api/v1/finance/subscriptions/current/`

### Description

Retrieves the currently active subscription for the authenticated user or coach.

### Auth

- `Bearer Token (JWT)` required

### Response Payload Reference

Success example when active subscription exists (200 OK):

```json
{
  "id": "b1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6",
  "user": "user-uuid-here",
  "plan": {
    "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
    "name": "User Premium Plan",
    "price": "29.99",
    "currency": "USD",
    "type": "USER",
    "features": [
      {
        "feature_name": "Unlimited Chat",
        "name": "Unlimited Chat",
        "uses_limit": -1,
        "is_active": true
      },
      {
        "feature_name": "Daily Wisdom",
        "name": "Daily Wisdom",
        "uses_limit": null,
        "is_active": true
      }
    ],
    "product_ids": {
      "ios": "com.coachpearl.user.premium",
      "android": "com.coachpearl.user.premium",
      "stripe": "prod_stripe_123"
    },
    "is_active": true,
    "billing_cycle": "MONTHLY"
  },
  "status": "ACTIVE",
  "transaction_id": "sub_stripe_session_33ee84be-1c66-4e55-89b5-77ee84be39cb",
  "starts_at": "2026-08-17T10:00:00Z",
  "ends_at": "2026-09-16T10:00:00Z",
  "auto_renew": true,
  "created_at": "2026-08-17T09:55:00Z"
}
```

Success example when no active subscription exists (200 OK):

```json
{
  "subscription": null,
  "detail": "No active subscription found."
}
```

---

## `POST /api/v1/finance/subscriptions/checkout/`

### Description

Initiates a subscription purchase flow for a user or coach. Validates that the requested plan matches the user's role, creates a `PENDING` `Subscription` record, and generates a Stripe checkout payment link.

### Auth

- `Bearer Token (JWT)` required

### Request Payload Reference

```json
{
  "plan_id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "discount_code": "OPTIONAL_CODE",
  "payment_mode": "payment_sheet"
}
```
*(Note: `payment_mode` can be `"payment_sheet"` for native in-app Stripe PaymentSheet returning `client_secret`, or `"checkout_session"` returning `payment_link`.)*

### Response Payload Reference

Success example with `payment_sheet` (201 Created):

```json
{
  "subscription_id": "b1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6",
  "plan_id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "plan_name": "User Premium Plan",
  "original_amount": "29.99",
  "discount_amount": "10.00",
  "final_amount": "19.99",
  "amount": "19.99",
  "currency": "USD",
  "transaction_id": "pi_3ABC...",
  "payment_status": "PENDING",
  "payment_link": null,
  "client_secret": "pi_3ABC..._secret_xyz",
  "is_free": false
}
```

```json
{
  "subscription_id": "b1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6",
  "plan_id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "plan_name": "User Premium Plan",
  "original_amount": "29.99",
  "discount_amount": "10.00",
  "final_amount": "19.99",
  "amount": "19.99",
  "currency": "USD",
  "transaction_id": "sub_stripe_session_a1b2c3d4",
  "payment_status": "PENDING",
  "payment_link": "https://checkout.stripe.com/pay/sub_stripe_session_a1b2c3d4",
  "is_free": false
}
```

Success example with 100% Free Discount (201 Created — Activates immediately without payment redirect):

```json
{
  "subscription_id": "b1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6",
  "plan_id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "plan_name": "Coach Premium Plan",
  "original_amount": "200.00",
  "discount_amount": "200.00",
  "final_amount": "0.00",
  "amount": "0.00",
  "currency": "USD",
  "transaction_id": "sub_free_a1b2c3d4",
  "payment_status": "ACTIVE",
  "payment_link": null,
  "is_free": true
}
```

Error example (400 Bad Request - Mismatched role or plan):

```json
{
  "detail": "This plan type (COACH) is not eligible for your role (user)."
}
```

---

## `POST /api/v1/finance/subscriptions/confirm/`

### Description

Verifies a `PENDING` subscription with Stripe (`PaymentIntent` or `CheckoutSession`) and activates it immediately once Stripe confirms payment succeeded (granting any configured subscription entitlements such as coach cold-start credits).

### Auth

- `Bearer Token (JWT)` required

### Request Payload Reference

```json
{
  "subscription_id": "b1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6"
}
```

### Response Payload Reference (200 OK)

Returns the updated `SubscriptionSerializer` payload (`status: "ACTIVE"` once confirmed).

---

## `POST /api/v1/finance/subscriptions/verify-iap/`

### Description

Verifies an Apple App Store or Google Play Store in-app subscription purchase (`product_id` must match `Plan.product_ids[platform]`), activates the subscription idempotently using `iap_<platform>_<transaction_id>`, applies optional admin discount usage, expires prior active subscriptions of the same type, and grants plan entitlements (such as coach cold-start credits).

### Auth

- `Bearer Token (JWT)` required

### Request Payload Reference

```json
{
  "plan_id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "platform": "android",
  "product_id": "com.coachpearl.coach.essential",
  "transaction_id": "gpa.1234-5678-9012-34567",
  "purchase_token": "opaque_play_purchase_token",
  "receipt_data": "",
  "discount_code": "OPTIONAL_CODE"
}
```

### Response Payload Reference (200 OK)

Returns the activated `SubscriptionSerializer` payload (`status: "ACTIVE"`, `transaction_id: "iap_<platform>_<transaction_id>"`).

Error responses (`400 Bad Request`):
- Role mismatch (`plan.type` does not match user's role).
- `product_id` does not match configured `Plan.product_ids[platform]`.
- Store receipt/token verification failed (`APPLE_IAP_SHARED_SECRET` + optional `APPLE_IAP_BUNDLE_ID` for Apple App Store; `GOOGLE_PLAY_PACKAGE_NAME` + `GOOGLE_PLAY_SERVICE_ACCOUNT_JSON` for Google Play Developer API v3).

---

## `POST /api/v1/finance/subscriptions/cancel/`

### Description

Cancels the authenticated user or coach's current active subscription.

### Auth

- `Bearer Token (JWT)` required

### Response Payload Reference

Success example (200 OK):

```json
{
  "id": "b1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6",
  "user": "user-uuid-here",
  "plan": { ... },
  "status": "CANCELLED",
  "transaction_id": "sub_stripe_session_33ee84be-1c66-4e55-89b5-77ee84be39cb",
  "starts_at": "2026-08-17T10:00:00Z",
  "ends_at": "2026-09-16T10:00:00Z",
  "auto_renew": false,
  "created_at": "2026-08-17T09:55:00Z"
}
```

---

## `POST /api/v1/finance/webhook/`

### Description

Stripe/payment gateway webhook endpoint. Handles:
1. **Stripe Connect Connected Account Events**:
   - `account.updated`: Updates `CoachStripeAccount` details (`details_submitted`, `charges_enabled`, `payouts_enabled`, `requirements`, and `status`).
   - `account.application.deauthorized`: Marks `CoachStripeAccount` as `disabled`.
2. **Payments & Subscriptions**:
   - Processes payment confirmation or failure notifications for both booking sessions (`ServicePayment`) and plan subscriptions (`Subscription`).
   - On subscription payment `SUCCEEDED`, activates the subscription (`status = ACTIVE`), sets `starts_at = now()`, and calculates `ends_at` based on plan duration.
3. Supports Stripe Webhook signature verification via `Stripe-Signature` header and `STRIPE_WEBHOOK_SECRET`.

### Auth

- `Not required` (Public webhook endpoint)

### Request Payload Reference

Stripe Connect Account Update Example:
```json
{
  "type": "account.updated",
  "data": {
    "object": {
      "id": "acct_1Nxxxxxxxxxxxxxx",
      "object": "account",
      "details_submitted": true,
      "charges_enabled": true,
      "payouts_enabled": true,
      "requirements": {}
    }
  }
}
```

Legacy / Mock Transaction Example:
```json
{
  "transaction_id": "sub_stripe_session_33ee84be-1c66-4e55-89b5-77ee84be39cb",
  "status": "succeeded"
}
```

### Response Payload Reference

Stripe Connect account update success example (200 OK):
```json
{
  "type": "account_updated",
  "account_id": "acct_1Nxxxxxxxxxxxxxx",
  "coach_id": "coach-uuid-here",
  "details_submitted": true,
  "charges_enabled": true,
  "payouts_enabled": true,
  "status": "active"
}
```

Subscription success example (200 OK):

```json
{
  "type": "subscription",
  "subscription_id": "b1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6",
  "user": "user-uuid-here",
  "plan": "plan-uuid-here",
  "status": "ACTIVE",
  "starts_at": "2026-08-17T10:00:00Z",
  "ends_at": "2026-09-16T10:00:00Z",
  "transaction_id": "sub_stripe_session_33ee84be-1c66-4e55-89b5-77ee84be39cb"
}
```

Booking service payment success example (200 OK):

```json
{
  "type": "service_payment",
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "booking": "a1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6",
  "user": "user-uuid-here",
  "coach": "coach-uuid-here",
  "amount": "150.00",
  "currency": "USD",
  "payment_method": "stripe",
  "transaction_id": "stripe_session_33ee84be-1c66-4e55-89b5-77ee84be39cb",
  "status": "SUCCEEDED",
  "paid_at": "2026-08-10T09:30:00Z"
}
```

---

## `POST /api/v1/finance/payment-method/setup/`

### Description
Creates a Stripe SetupIntent for the authenticated user to securely enter or update card details off-session using Stripe SDK.

### Auth
- `Bearer Token (JWT)` required

### Response (200 OK)
```json
{
  "setup_intent_id": "seti_1P...",
  "client_secret": "seti_1P..._secret_...",
  "customer_id": "cus_..."
}
```

---

## `GET /api/v1/finance/payment-method/` & `POST /api/v1/finance/payment-method/`

### Description
- `GET`: Retrieve user's saved card details (brand, last4, exp).
- `POST`: Attach and set a default payment method ID (`pm_...`) after confirming SetupIntent.

### Auth
- `Bearer Token (JWT)` required

### Request Body (POST)
```json
{
  "payment_method_id": "pm_1P..."
}
```

### Response (200 OK)
```json
{
  "has_payment_method": true,
  "customer_id": "cus_...",
  "payment_method_id": "pm_1P...",
  "brand": "visa",
  "last4": "4242",
  "exp_month": 12,
  "exp_year": 2028
}
```

---

## `POST /api/v1/finance/pay-per-call/authorize/`

### Description
Places a Stripe pre-authorization hold (`capture_method='manual'`) for a 15-minute call duration with the coach.

### Auth
- `Bearer Token (JWT)` required

### Request Body
```json
{
  "coach_id": "coach-uuid-here",
  "duration_minutes": 15
}
```

### Response (201 Created)
```json
{
  "id": "call-auth-uuid",
  "user": "user-uuid",
  "coach": "coach-uuid",
  "coach_name": "Coach Pearl",
  "call": null,
  "stripe_payment_intent_id": "pi_...",
  "client_secret": "pi_..._secret_...",
  "status": "AUTHORIZED",
  "rate_per_minute": "10.00",
  "authorized_amount": "150.00",
  "duration_authorized_seconds": 900,
  "captured_amount": "0.00",
  "commission_rate": "10.00",
  "platform_fee": "0.00",
  "coach_earning": "0.00"
}
```

---

## `POST /api/v1/finance/pay-per-call/check-duration/`

### Description
Checks the duration of an ongoing call. At the 14th minute, triggers an automatic background re-authorization (+15 minutes). If re-authorization fails, warns users and automatically terminates the call when the current authorization expires.

### Auth
- `Bearer Token (JWT)` required

### Request Body
```json
{
  "call_id": "call-uuid"
}
```

### Response (200 OK)
```json
{
  "status": "extended",
  "new_limit": 1800
}
```

---

## `POST /api/v1/finance/pay-per-text/authorize/`

### Description
Authorizes a daily pre-authorization hold ($10 or $20) for messaging coaches today. Incoming coach messages are free.

### Auth
- `Bearer Token (JWT)` required

### Request Body
```json
{
  "hold_amount": "20.00"
}
```

### Response (201 Created)
```json
{
  "id": "text-auth-uuid",
  "user": "user-uuid",
  "stripe_payment_intent_id": "pi_...",
  "client_secret": "pi_..._secret_...",
  "status": "AUTHORIZED",
  "authorized_amount": "20.00",
  "used_amount": "0.00",
  "remaining_amount": "20.00",
  "captured_amount": "0.00",
  "valid_until": "2026-09-30T23:59:59Z"
}
```

---

## `GET /api/v1/finance/pay-per-text/status/`

### Description
Retrieves the user's active daily text pre-authorization, remaining balance, and usage history across all coaches.

### Auth
- `Bearer Token (JWT)` required

### Response (200 OK)
```json
{
  "has_active_authorization": true,
  "authorization": {
    "id": "text-auth-uuid",
    "status": "AUTHORIZED",
    "authorized_amount": "20.00",
    "used_amount": "5.00",
    "remaining_amount": "15.00"
  },
  "usages": [
    {
      "id": "usage-uuid",
      "coach": "coach-uuid",
      "coach_name": "Coach One",
      "amount": "1.50",
      "is_settled": false,
      "created_at": "2026-09-30T10:15:00Z"
    }
  ]
}
```

---

## `POST /api/v1/finance/pay-per-text/settle/`

### Description
Settles the user's daily text authorization. Executes a single Stripe capture for total used text amount, voids unused hold, and credits each coach's wallet with platform commission deducted.

### Auth
- `Bearer Token (JWT)` required

### Response (200 OK)
```json
{
  "id": "text-auth-uuid",
  "status": "SETTLED",
  "captured_amount": "5.00",
  "settled_at": "2026-09-30T23:59:59Z"
}
```

### Related Tests

- [apps/finance/tests.py](file:///home/mahmud/Projects/coach_pearl/apps/finance/tests.py)
