# Admin Dashboard - Plans & Policies Management

Back to [Admin Dashboard Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## `GET /api/v1/dashboard/policies/`

### Description
Lists all platform policies for admin dashboard.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
[
  {
    "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
    "type": "TERMS",
    "content": "Terms content...",
    "created_at": "2026-08-01T10:00:00Z",
    "updated_at": "2026-08-17T10:00:00Z"
  }
]
```

---

## `GET /api/v1/dashboard/policies/<str:policy_type>/`

### Description
Retrieves a specific platform policy by type for admin dashboard.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### URL Parameters
- `policy_type`: Type of the policy (`TERMS`, `HELP`, `PRIVACY`, `PAYMENT`, `MEDICAL`).

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "type": "TERMS",
  "content": "Terms content...",
  "created_at": "2026-08-01T10:00:00Z",
  "updated_at": "2026-08-17T10:00:00Z"
}
```

---

## `POST /api/v1/dashboard/policies/<str:policy_type>/`

### Description
Creates or updates a platform policy by its type. Supported policy types (case-insensitive): `TERMS`, `HELP`, `PRIVACY`, `PAYMENT`, `MEDICAL`.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### URL Parameters
- `policy_type`: Type of the policy. Choices: `TERMS`, `HELP`, `PRIVACY`, `PAYMENT`, `MEDICAL`.

### Request Payload Reference
```json
{
  "content": "Updated comprehensive terms and conditions content for Coach Pearl platform."
}
```

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "type": "TERMS",
  "content": "Updated comprehensive terms and conditions content for Coach Pearl platform.",
  "created_at": "2026-08-01T10:00:00Z",
  "updated_at": "2026-08-17T10:00:00Z"
}
```

---

## `GET /api/v1/dashboard/plans/<str:plan_type>/features/`

### Description
List all supported feature options, input types, and configurations for a specific plan type (`user` or `coach`).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only`

### URL Parameters
- `plan_type`: `user` or `coach`.

### Response Payload Reference
Success example (200 OK) for `user`:
```json
[
  {
    "feature_key": "daily_wisdom",
    "feature_name": "Daily Wisdom",
    "name": "Daily Wisdom",
    "supports_uses_limit": false,
    "input_type": "toggle",
    "description": "Daily Wisdom (From N/C Tracker) - Yes/No Toggle"
  },
  {
    "feature_key": "journal_entries",
    "feature_name": "Journal Entries",
    "name": "Journal Entries",
    "supports_uses_limit": true,
    "input_type": "toggle_and_number",
    "description": "Journal Entries - Yes/No Toggle + Number Input Box (allowed number of entries)"
  },
  {
    "feature_key": "group_joining",
    "feature_name": "Group Joining",
    "name": "Group Joining",
    "supports_uses_limit": true,
    "input_type": "toggle_and_number",
    "description": "Group Joining - Yes/No Toggle + Number Input Box (allowed groups to join)"
  }
]
```

---

## `GET /api/v1/dashboard/plans/<str:plan_type>/`

### Description
List all subscription plans under a specific category (`user` or `coach`). Supports filtering by active status (via `is_active` query parameter).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### URL Parameters
- `plan_type`: The type of plan. Supported values: `user`, `coach`.

### Query Parameters
- `is_active` (boolean, optional): Filter by plan active status (`true` or `false`).

### Response Payload Reference
Success example (200 OK):
```json
[
  {
    "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
    "name": "Standard User Monthly",
    "price": "19.99",
    "currency": "USD",
    "type": "USER",
    "billing_cycle": "MONTHLY",
    "features": [
      {
        "feature_name": "Unlimited Chat",
        "name": "Unlimited Chat",
        "uses_limit": -1,
        "is_active": true
      },
      {
        "feature_name": "No Contact Timer Tracking",
        "name": "No Contact Timer Tracking",
        "uses_limit": 5,
        "is_active": true
      },
      {
        "feature_name": "Community Access",
        "name": "Community Access",
        "uses_limit": null,
        "is_active": true
      }
    ],
    "product_ids": {
      "ios": "com.coachpearl.monthly.user",
      "android": "com.coachpearl.monthly.user.android",
      "stripe": "prod_stripe_123"
    },
    "is_active": true
  }
]
```

---

## `POST /api/v1/dashboard/plans/<str:plan_type>/`

### Description
Create a new subscription plan under a specific plan type (`user` or `coach`).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### URL Parameters
- `plan_type`: The type of plan. Supported values: `user`, `coach`.

### Request Payload Reference
- `billing_cycle` (string, optional, default: `"MONTHLY"`): Supported values are `"WEEKLY"`, `"BI_WEEKLY"`, `"MONTHLY"`, `"THREE_MONTHS"`, `"SIX_MONTHS"`, `"YEARLY"` (flexible input such as `"weekly"`, `"bi weekly"`, `"3 months"`, `"6 months"` is also accepted and normalized automatically). Automatically maps to corresponding `duration_days` (7, 14, 30, 90, 180, 365).

```json
{
  "name": "User Annual VIP",
  "price": 199.99,
  "currency": "USD",
  "billing_cycle": "YEARLY",
  "features": [
    {
      "feature_key": "journal_entries",
      "uses_limit": -1,
      "is_active": true
    },
    {
      "feature_key": "group_joining",
      "uses_limit": 10,
      "is_active": true
    },
    {
      "feature_key": "daily_wisdom",
      "is_active": true
    }
  ],
  "product_ids": {
    "ios": "com.coachpearl.user.annual",
    "android": "com.coachpearl.user.annual"
  },
  "is_active": true
}
```

### Response Payload Reference
Success example (201 Created):
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "name": "User Annual VIP",
  "price": "199.99",
  "currency": "USD",
  "type": "USER",
  "billing_cycle": "YEARLY",
  "features": [
    {
      "feature_key": "journal_entries",
      "feature_name": "Journal Entries",
      "name": "Journal Entries",
      "uses_limit": -1,
      "is_active": true
    },
    {
      "feature_key": "group_joining",
      "feature_name": "Group Joining",
      "name": "Group Joining",
      "uses_limit": 10,
      "is_active": true
    },
    {
      "feature_key": "daily_wisdom",
      "feature_name": "Daily Wisdom",
      "name": "Daily Wisdom",
      "uses_limit": null,
      "is_active": true
    }
  ],
  "product_ids": {
    "ios": "com.coachpearl.user.annual",
    "android": "com.coachpearl.user.annual"
  },
  "is_active": true
}
```

---

## `GET /api/v1/dashboard/plans/<str:plan_type>/<uuid:pk>/`

### Description
Retrieve details of a specific subscription plan.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### URL Parameters
- `plan_type`: `user` or `coach`.
- `pk`: The UUID of the plan.

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "name": "User Annual VIP",
  "price": "199.99",
  "currency": "USD",
  "type": "USER",
  "billing_cycle": "YEARLY",
  "features": [
    {
      "feature_name": "Unlimited Chat",
      "name": "Unlimited Chat",
      "uses_limit": -1,
      "is_active": true
    },
    {
      "feature_name": "Priority Coach Access",
      "name": "Priority Coach Access",
      "uses_limit": 10,
      "is_active": true
    },
    {
      "feature_name": "Daily Wisdom Audio Drops",
      "name": "Daily Wisdom Audio Drops",
      "uses_limit": null,
      "is_active": true
    }
  ],
  "product_ids": {
    "ios": "com.coachpearl.user.annual",
    "android": "com.coachpearl.user.annual"
  },
  "is_active": true
}
```

---

## `PUT /api/v1/dashboard/plans/<str:plan_type>/<uuid:pk>/`

### Description
Full update of an existing plan.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Request Payload Reference
```json
{
  "name": "User Annual Ultra VIP",
  "price": 249.99,
  "currency": "USD",
  "billing_cycle": "YEARLY",
  "features": [
    {
      "feature_name": "Unlimited Chat",
      "uses_limit": -1,
      "is_active": true
    },
    {
      "feature_name": "Priority Coach Access",
      "uses_limit": 10,
      "is_active": true
    },
    {
      "feature_name": "Daily Wisdom Drops",
      "is_active": true
    },
    {
      "feature_name": "Direct Messaging",
      "uses_limit": 50,
      "is_active": true
    }
  ],
  "product_ids": {
    "ios": "com.coachpearl.user.ultra",
    "android": "com.coachpearl.user.ultra"
  },
  "is_active": true
}
```

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "name": "User Annual Ultra VIP",
  "price": "249.99",
  "currency": "USD",
  "type": "USER",
  "billing_cycle": "YEARLY",
  "features": [
    {
      "feature_name": "Unlimited Chat",
      "name": "Unlimited Chat",
      "uses_limit": -1,
      "is_active": true
    },
    {
      "feature_name": "Priority Coach Access",
      "name": "Priority Coach Access",
      "uses_limit": 10,
      "is_active": true
    },
    {
      "feature_name": "Daily Wisdom Drops",
      "name": "Daily Wisdom Drops",
      "uses_limit": null,
      "is_active": true
    },
    {
      "feature_name": "Direct Messaging",
      "name": "Direct Messaging",
      "uses_limit": 50,
      "is_active": true
    }
  ],
  "product_ids": {
    "ios": "com.coachpearl.user.ultra",
    "android": "com.coachpearl.user.ultra"
  },
  "is_active": true
}
```

---

## `PATCH /api/v1/dashboard/plans/<str:plan_type>/<uuid:pk>/`

### Description
Partial update of an existing plan (e.g. updating price or toggling `is_active`).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Request Payload Reference
```json
{
  "price": 219.99,
  "is_active": false
}
```

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "name": "User Annual Ultra VIP",
  "price": "219.99",
  "currency": "USD",
  "type": "USER",
  "billing_cycle": "YEARLY",
  "features": [
    {
      "feature_name": "Unlimited Chat",
      "name": "Unlimited Chat",
      "uses_limit": null,
      "is_active": true
    },
    {
      "feature_name": "Priority Coach Access",
      "name": "Priority Coach Access",
      "uses_limit": 10,
      "is_active": true
    }
  ],
  "is_active": false
}
```

---

## `DELETE /api/v1/dashboard/plans/<str:plan_type>/<uuid:pk>/`

### Description
Deletes an existing plan option under a specific plan type.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Status: `204 No Content`

---

# Admin Dashboard - Credit Packs Management

---

## `GET /api/v1/dashboard/credit-packs/`

### Description
Lists all configured `CreditPack` records (optional `?is_active=true|false` and `?search=name|slug`).

### Auth
- `Required` (Bearer token)
- `Admin Roles Only`

---

## `POST /api/v1/dashboard/credit-packs/`

### Description
Creates a dynamic cold-message credit pack with customizable name, credits count, and price.

### Auth
- `Required` (Bearer token)
- `Admin Roles Only`

### Request Body
```json
{
  "name": "VIP Surge Pack",
  "credits": 50,
  "price": "34.00",
  "currency": "USD",
  "is_active": true,
  "sort_order": 0
}
```

### Response (`201 Created`)
```json
{
  "id": "0f46a350-6910-4275-9b1e-a120ad0c9d00",
  "slug": "vip-surge-pack",
  "name": "VIP Surge Pack",
  "credits": 50,
  "price": "34.00",
  "currency": "USD",
  "is_active": true,
  "sort_order": 0,
  "created_at": "2026-11-30T10:30:00Z",
  "updated_at": "2026-11-30T10:30:00Z"
}
```

---

## `GET/PUT/PATCH/DELETE /api/v1/dashboard/credit-packs/<uuid:pk>/`

### Description
Retrieve, update (`name`, `credits`, `price`, `is_active`, `sort_order`), or delete a credit pack (`200 OK` / `204 No Content`).

### Auth
- `Required` (Bearer token)
- `Admin Roles Only`

---

# Admin Dashboard - Discounts Management

---

## `GET /api/v1/dashboard/discounts/`

### Description
Lists all platform subscription discounts. Supports filtering by active status (`is_active`), discount type (`discount_type`), and search query (`search` matching name or code).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Query Parameters
| Parameter | Type | Required | Choices / Description |
| :--- | :--- | :--- | :--- |
| `is_active` | boolean | No | Filter by active state (`true` or `false`). |
| `discount_type` | string | No | `AMOUNT`, `PERCENTAGE`, `FREE` |
| `search` | string | No | Search discount by name or code. |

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
      "name": "VIP Special",
      "code": "VIP50",
      "discount_type": "PERCENTAGE",
      "discount_value": "50.00",
      "applicable_plans": [
        {
          "id": "c393bc3c-c9de-4b68-80f0-c6517be6783d",
          "name": "Pro User Plan",
          "price": "50.00",
          "type": "USER",
          "billing_cycle": "MONTHLY"
        }
      ],
      "applicable_plans_count": 1,
      "assigned_users": [
        {
          "id": "78a2cb3c-1b68-4a55-89b5-c0ee78be39cb",
          "email": "user@example.com",
          "role": "user",
          "full_name": "Test User"
        }
      ],
      "assigned_users_count": 1,
      "start_date": "2026-11-01T00:00:00Z",
      "end_date": "2026-12-01T00:00:00Z",
      "max_uses": 100,
      "max_uses_per_user": 1,
      "used_count": 0,
      "is_active": true,
      "created_at": "2026-11-03T10:00:00Z",
      "updated_at": "2026-11-03T10:00:00Z"
    }
  ]
}
```

---

## `POST /api/v1/dashboard/discounts/`

### Description
Creates a new discount for platform subscription plans. Admin can assign multiple users and/or coaches and specify which plans are part of the discount.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only`

### Request Payload Reference
```json
{
  "name": "VIP Special",
  "code": "VIP50",
  "discount_type": "PERCENTAGE",
  "discount_value": "50.00",
  "applicable_plan_ids": ["c393bc3c-c9de-4b68-80f0-c6517be6783d"],
  "assigned_user_ids": ["78a2cb3c-1b68-4a55-89b5-c0ee78be39cb"],
  "start_date": "2026-11-01T00:00:00Z",
  "end_date": "2026-12-01T00:00:00Z",
  "max_uses": 100,
  "max_uses_per_user": 1,
  "is_active": true
}
```

### Response Payload Reference
Status: `201 Created` with full discount representation.

---

## `GET /api/v1/dashboard/discounts/<uuid:pk>/`

### Description
Retrieves full details of a specific discount.

### Auth
- `Required` (Bearer token)
- `Admin Roles Only`

### Response Payload Reference
Status: `200 OK`

---

## `PUT/PATCH /api/v1/dashboard/discounts/<uuid:pk>/`

### Description
Updates an existing discount, including reassigning users/coaches, changing plans, modifying discount type/value, or toggling active state.

### Auth
- `Required` (Bearer token)
- `Admin Roles Only`

### Response Payload Reference
Status: `200 OK`

---

## `DELETE /api/v1/dashboard/discounts/<uuid:pk>/`

### Description
Permanently deletes a discount.

### Auth
- `Required` (Bearer token)
- `Admin Roles Only`

### Response Payload Reference
Status: `204 No Content`
