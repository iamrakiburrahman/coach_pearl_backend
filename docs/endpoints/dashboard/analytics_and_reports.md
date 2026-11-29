# Admin Dashboard - Analytics & Reports

Back to [Admin Dashboard Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## `GET /api/v1/dashboard/market-analytics/stats/`

### Description
Retrieves statistical summary metrics for overall market analytics:
- `total_users`: Total count of active users in the system.
- `total_coaches`: Total count of coaches in the system.
- `avg_session_per_user`: Average number of coaching sessions completed per user.
- `percent_in_crisis_mode`: Percentage of onboarded users who selected "I'm in crisis mode" as their emotional state.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "total_users": 150,
  "total_coaches": 25,
  "avg_session_per_user": 2.5,
  "percent_in_crisis_mode": 12.5
}
```

---

## `GET /api/v1/dashboard/market-analytics/user/`

### Description
Retrieves chart data breakdown for user demographic market analytics:
- `age_groups`: Labels and counts for age group categories
- `genders`: Labels and counts for gender categories
- `emotional_states`: Labels and counts for emotional state categories

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "age_groups": [
    { "label": "Under 18", "count": 10 },
    { "label": "18-24", "count": 45 },
    { "label": "25-34", "count": 60 },
    { "label": "35-44", "count": 25 },
    { "label": "45+", "count": 10 }
  ],
  "genders": [
    { "label": "Male", "count": 70 },
    { "label": "Female", "count": 75 },
    { "label": "Other", "count": 5 }
  ],
  "emotional_states": [
    { "label": "I'm in crisis mode", "count": 18 },
    { "label": "I'm fragile but holding", "count": 50 },
    { "label": "I'm ready to level up", "count": 40 },
    { "label": "I'm just... stuck", "count": 42 }
  ]
}
```

---

## `GET /api/v1/dashboard/market-analytics/coach/`

### Description
Retrieves location distribution metrics for coaches:
- Returns top 6 locations with location name, percentage, and count.
- Groups all remaining locations into an "Other" category.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "locations": [
    {
      "location": "New York, USA",
      "percentage": 35.0,
      "count": 7
    },
    {
      "location": "London, UK",
      "percentage": 25.0,
      "count": 5
    },
    {
      "location": "Other",
      "percentage": 40.0,
      "count": 8
    }
  ]
}
```

---

## `GET /api/v1/dashboard/market-analytics/growth/`

### Description
Retrieves monthly user and coach registration growth metrics. Each month is returned as a key with `user` and `coach` count values. Defaults to the last 6 months (inclusive of current month) or a customized date frame defined by start and end month/year parameters.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Query Parameters
- `start_month` (integer, optional): Starting month number (`1` to `12`).
- `start_year` (integer, optional): Starting year (e.g. `2026`).
- `end_month` (integer, optional): Ending month number (`1` to `12`).
- `end_year` (integer, optional): Ending year (e.g. `2026`).
- `month_format` (string, optional): Key format: `name` (e.g. `April 2026`, default), `iso` (e.g. `2026-04`), `short` (e.g. `Apr 2026`).

### Response Payload Reference
Success example (200 OK):
```json
{
  "April 2026": {
    "user": 12,
    "coach": 3,
    "users": 12,
    "coaches": 3,
    "month": 4,
    "year": 2026,
    "month_name": "April",
    "iso_month": "2026-04"
  },
  "May 2026": {
    "user": 18,
    "coach": 5,
    "users": 18,
    "coaches": 5,
    "month": 5,
    "year": 2026,
    "month_name": "May",
    "iso_month": "2026-05"
  },
  "June 2026": {
    "user": 25,
    "coach": 8,
    "users": 25,
    "coaches": 8,
    "month": 6,
    "year": 2026,
    "month_name": "June",
    "iso_month": "2026-06"
  },
  "July 2026": {
    "user": 30,
    "coach": 10,
    "users": 30,
    "coaches": 10,
    "month": 7,
    "year": 2026,
    "month_name": "July",
    "iso_month": "2026-07"
  },
  "August 2026": {
    "user": 42,
    "coach": 12,
    "users": 42,
    "coaches": 12,
    "month": 8,
    "year": 2026,
    "month_name": "August",
    "iso_month": "2026-08"
  },
  "September 2026": {
    "user": 55,
    "coach": 15,
    "users": 55,
    "coaches": 15,
    "month": 9,
    "year": 2026,
    "month_name": "September",
    "iso_month": "2026-09"
  }
}
```

---

## `GET /api/v1/dashboard/market-analytics/revenue-trend/`

### Description
Retrieves monthly revenue trend metrics across the platform. Each month is returned as a key with total revenue and breakdown values. Defaults to the last 6 months (inclusive of current month) or a customized date frame defined by start and end month/year parameters.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Query Parameters
- `start_month` (integer, optional): Starting month number (`1` to `12`).
- `start_year` (integer, optional): Starting year (e.g. `2026`).
- `end_month` (integer, optional): Ending month number (`1` to `12`).
- `end_year` (integer, optional): Ending year (e.g. `2026`).
- `month_format` (string, optional): Key format: `name` (e.g. `April 2026`, default), `iso` (e.g. `2026-04`), `short` (e.g. `Apr 2026`).

### Response Payload Reference
Success example (200 OK):
```json
{
  "April 2026": {
    "revenue": 12250.0,
    "total_revenue": 12250.0,
    "revenue_display": "$12,250",
    "service_revenue": 10000.0,
    "subscription_revenue": 2250.0,
    "bidding_revenue": 0.0,
    "month": 4,
    "year": 2026,
    "month_name": "April",
    "iso_month": "2026-04"
  },
  "May 2026": {
    "revenue": 15400.0,
    "total_revenue": 15400.0,
    "revenue_display": "$15,400",
    "service_revenue": 12500.0,
    "subscription_revenue": 2900.0,
    "bidding_revenue": 0.0,
    "month": 5,
    "year": 2026,
    "month_name": "May",
    "iso_month": "2026-05"
  },
  "June 2026": {
    "revenue": 18900.0,
    "total_revenue": 18900.0,
    "revenue_display": "$18,900",
    "service_revenue": 15000.0,
    "subscription_revenue": 3900.0,
    "bidding_revenue": 0.0,
    "month": 6,
    "year": 2026,
    "month_name": "June",
    "iso_month": "2026-06"
  },
  "July 2026": {
    "revenue": 21350.0,
    "total_revenue": 21350.0,
    "revenue_display": "$21,350",
    "service_revenue": 17000.0,
    "subscription_revenue": 4350.0,
    "bidding_revenue": 0.0,
    "month": 7,
    "year": 2026,
    "month_name": "July",
    "iso_month": "2026-07"
  },
  "August 2026": {
    "revenue": 24800.0,
    "total_revenue": 24800.0,
    "revenue_display": "$24,800",
    "service_revenue": 19500.0,
    "subscription_revenue": 5300.0,
    "bidding_revenue": 0.0,
    "month": 8,
    "year": 2026,
    "month_name": "August",
    "iso_month": "2026-08"
  },
  "September 2026": {
    "revenue": 28500.0,
    "total_revenue": 28500.0,
    "revenue_display": "$28,500",
    "service_revenue": 22000.0,
    "subscription_revenue": 6500.0,
    "bidding_revenue": 0.0,
    "month": 9,
    "year": 2026,
    "month_name": "September",
    "iso_month": "2026-09"
  }
}
```

---

## `GET /api/v1/dashboard/market-analytics/analytics-stats/`

### Description
Retrieves high-level platform performance stats and overview metrics for the dashboard:
- **Last month metrics**:
  - `user_growth_percentage`: Month-over-month growth of registered users.
  - `revenue_growth_percentage`: Month-over-month growth of total platform revenue.
  - `inactive_user_percentage`: Percentage of users who are inactive or haven't logged in for 30+ days.
  - `conversion_rate_percentage`: Percentage of users who made bookings, payments, or active subscriptions.
  - `active_user_count`: Monthly Active Users (MAU).
- **Activity breakdowns**:
  - `daily_active_users` (DAU, active in last 24h)
  - `weekly_active_users` (WAU, active in last 7 days)
  - `monthly_active_users` (MAU, active in last 30 days)
- **Top 3 Coaches**:
  - List of the top 3 coaches ordered by total earnings and completed sessions, with formatted session count (e.g., `"132 Sessions"`), earnings (e.g., `"$29,340.20"`), and rank badge display (e.g., `"1st"`, `"2nd"`, `"Third"`).
- **Total registered users**:
  - `total_users`: Total count of registered users with role `user`.
- **Conversion tracking metrics**:
  - `signups`: Total registered users with role `user`.
  - `onboardings`: Number of users who completed onboarding questions.
  - `started_no_contact_timer`: Number of users who started at least one no-contact timer.
  - `contacted_coach`: Number of users who reached out to or booked a coach.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "total_users": 1250,
  "signups": 1250,
  "onboardings": 980,
  "started_no_contact_timer": 750,
  "contacted_coach": 420,
  "last_month": {
    "user_growth_percentage": 14.5,
    "revenue_growth_percentage": 22.8,
    "inactive_user_percentage": 12.3,
    "conversion_rate_percentage": 48.6,
    "active_user_count": 1250
  },
  "user_growth_percentage": 14.5,
  "revenue_growth_percentage": 22.8,
  "inactive_user_percentage": 12.3,
  "conversion_rate_percentage": 48.6,
  "active_users": {
    "daily": 320,
    "weekly": 890,
    "monthly": 1250
  },
  "daily_active_users": 320,
  "weekly_active_users": 890,
  "monthly_active_users": 1250,
  "top_coaches": [
    {
      "id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
      "name": "Jane Doe",
      "avatar": "http://localhost:8000/media/avatars/coach1.png",
      "rating": 4.9,
      "sessions": 132,
      "sessions_display": "132 Sessions",
      "earnings": 29340.2,
      "earnings_display": "$29,340.20",
      "rank": 1,
      "rank_display": "1st"
    },
    {
      "id": "e2f75e3c-8495-46aa-bd42-6a75091c5306",
      "name": "John Smith",
      "avatar": "http://localhost:8000/media/avatars/coach2.png",
      "rating": 4.8,
      "sessions": 115,
      "sessions_display": "115 Sessions",
      "earnings": 24150.0,
      "earnings_display": "$24,150",
      "rank": 2,
      "rank_display": "2nd"
    },
    {
      "id": "f3f75e3c-8495-46aa-bd42-6a75091c5307",
      "name": "Sarah Connor",
      "avatar": null,
      "rating": 4.7,
      "sessions": 98,
      "sessions_display": "98 Sessions",
      "earnings": 19800.0,
      "earnings_display": "$19,800",
      "rank": 3,
      "rank_display": "Third"
    }
  ]
}
```

---

## `GET /api/v1/dashboard/financial-stats/chart/`

### Description
Retrieves the platform financial chart series. Four revenue streams are reported for every month in the range:
- `subscription`: Value of activated subscription plan purchases (`Subscription` with status `ACTIVE`, summed from `Plan.price`).
- `pay_per_minute`: Per-minute coaching call billing. **Placeholder** - returns `0.0` until a per-minute billing ledger exists.
- `credit`: Prepaid coaching credit top-ups. **Placeholder** - returns `0.0` until a credit ledger exists.
- `session`: Value of succeeded coaching session payments (`ServicePayment` with status `SUCCEEDED`).

The response contains three parts:
- `data`: one row per month (oldest first), each with the four fields plus a `*_display` formatted string and a `total`.
- `series`: per-field arrays of values, aligned with the `data` row order - ready to hand to a chart library.
- `summary`: per-field `total`, `average` and `peak` across the range, plus a `grand_total`.

Defaults to the last 6 months (inclusive of the current month) or a customized date frame defined by start and end month/year parameters.

> **Placeholder fields**: `pay_per_minute` and `credit` have no backing ledger in the database yet, so they always return `0.0`. The response flags this via `summary.is_placeholder` and `summary.placeholder_fields`. The `# TODO:` markers documenting the queries that will replace them live in `apps/dashboard/services/financial_charts.py` (`_get_pay_per_minute_total` and `_get_credit_total`). Remove those two entries from `placeholder_fields` once real data is wired in.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Headers
```http
Authorization: Bearer <admin_access_token>
```

### Query Parameters
- `start_month` (integer, optional): Starting month number (`1` to `12`).
- `start_year` (integer, optional): Starting year (e.g. `2026`).
- `end_month` (integer, optional): Ending month number (`1` to `12`).
- `end_year` (integer, optional): Ending year (e.g. `2026`).

If no start is supplied, it defaults to 6 months before the end month. If no end is supplied, it defaults to the current month.

### Response Payload Reference
Success example (200 OK):
```json
{
  "start_month": 4,
  "start_year": 2026,
  "end_month": 9,
  "end_year": 2026,
  "data": [
    {
      "month": 4,
      "year": 2026,
      "month_name": "April",
      "iso_month": "2026-04",
      "subscription": 2250.0,
      "subscription_display": "$2,250",
      "pay_per_minute": 0.0,
      "pay_per_minute_display": "$0",
      "credit": 0.0,
      "credit_display": "$0",
      "session": 10000.0,
      "session_display": "$10,000",
      "total": 12250.0,
      "total_display": "$12,250"
    },
    {
      "month": 5,
      "year": 2026,
      "month_name": "May",
      "iso_month": "2026-05",
      "subscription": 2900.0,
      "subscription_display": "$2,900",
      "pay_per_minute": 0.0,
      "pay_per_minute_display": "$0",
      "credit": 0.0,
      "credit_display": "$0",
      "session": 12500.0,
      "session_display": "$12,500",
      "total": 15400.0,
      "total_display": "$15,400"
    }
  ],
  "series": {
    "subscription": [2250.0, 2900.0],
    "pay_per_minute": [0.0, 0.0],
    "credit": [0.0, 0.0],
    "session": [10000.0, 12500.0]
  },
  "summary": {
    "month_count": 6,
    "currency": "USD",
    "is_placeholder": true,
    "placeholder_fields": ["pay_per_minute", "credit"],
    "subscription": {
      "total": 26300.0,
      "total_display": "$26,300",
      "average": 4383.33,
      "average_display": "$4,383.33",
      "peak": 6500.0,
      "peak_display": "$6,500"
    },
    "pay_per_minute": {
      "total": 0.0,
      "total_display": "$0",
      "average": 0.0,
      "average_display": "$0",
      "peak": 0.0,
      "peak_display": "$0"
    },
    "credit": {
      "total": 0.0,
      "total_display": "$0",
      "average": 0.0,
      "average_display": "$0",
      "peak": 0.0,
      "peak_display": "$0"
    },
    "session": {
      "total": 86000.0,
      "total_display": "$86,000",
      "average": 14333.33,
      "average_display": "$14,333.33",
      "peak": 22000.0,
      "peak_display": "$22,000"
    },
    "grand_total": 112300.0,
    "grand_total_display": "$112,300"
  }
}
```

Error example (400 Bad Request):
```json
{
  "start_month": ["Ensure this value is less than or equal to 12."]
}
```

### Related Tests
`apps/dashboard/tests.py` → `DashboardFinancialChartTests`

---

## `GET /api/v1/dashboard/reports/`

### Description
Retrieves a paginated list of user reports submitted against problematic accounts.
Supports searching by reporter/reported user full name or email (via `search` parameter), and filtering by status (via `status` parameter: `pending` or `resolved`).

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Query Parameters
- `page` (integer, optional): Page number (defaults to `1`).
- `page_size` (integer, optional): Results per page (defaults to `10`).
- `search` (string, optional): Case-insensitive match on reporter/reported user full name, email, or report reason.
- `status` (string, optional): Filter by report status (`pending` or `resolved`).

### Response Payload Reference
Success example (200 OK):
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "all_reports_count": 1,
  "pending_count": 1,
  "resolved_count": 0,
  "results": [
    {
      "id": "a9a83b2a-1c66-4e55-89b5-99ee84be39fb",
      "reporter": {
        "id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
        "full_name": "Michael Dunphy",
        "email": "michael.dunphy@gmail.com",
        "avatar": "http://localhost:8000/media/avatars/user.png"
      },
      "reported_user": {
        "id": "d2f75e3c-8495-46aa-bd42-6a75091c5306",
        "full_name": "Bad Spammer",
        "email": "spammer@example.com",
        "avatar": null
      },
      "target_source": "POST",
      "target_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "reason": "Harassment",
      "details": "Sent inappropriate messages repeatedly.",
      "status": "PENDING",
      "resolution_message": null,
      "resolved_at": null,
      "created_at": "2026-08-18T10:00:00Z"
    }
  ]
}
```

---

## `GET /api/v1/dashboard/reports/<uuid:pk>/`

### Description
Retrieves detailed information for a single report.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Response Payload Reference
Success example (200 OK):
```json
{
  "id": "a9a83b2a-1c66-4e55-89b5-99ee84be39fb",
  "reporter": {
    "id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
    "full_name": "Michael Dunphy",
    "email": "michael.dunphy@gmail.com",
    "avatar": "http://localhost:8000/media/avatars/user.png"
  },
  "reported_user": {
    "id": "d2f75e3c-8495-46aa-bd42-6a75091c5306",
    "full_name": "Bad Spammer",
    "email": "spammer@example.com",
    "avatar": null
  },
  "target_source": "POST",
  "target_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "reason": "Harassment",
  "details": "Sent inappropriate messages repeatedly.",
  "status": "Pending",
  "resolution_message": null,
  "resolved_at": null,
  "created_at": "2026-08-18T10:00:00Z"
}
```

---

## `POST /api/v1/dashboard/reports/<uuid:pk>/actions/`

### Description
Applies an admin moderation action on a report:
- `remove_post` — deletes the linked post (requires post id)
- `remove_comment` — deletes the linked comment (requires comment id)
- `hide_post` — soft-hides post by setting visibility to `PRIVATE`
- `warn_user` — flags seeker / sends coach warning notice
- `suspend_user` — deactivates seeker or sets coach inactive
- `block_user` — blocks reported seeker or coach
- `send_warning` — sends admin warning message to reported account
- `ban_from_group` — removes membership from linked group (requires group id)
- `resolve` — marks the report resolved only
- `remove_content` — alias: `remove_comment` when `target_source=COMMENT`, else `remove_post`

By default (`also_resolve: true`) moderation actions also resolve the report.

### Request Body
```json
{
  "action": "remove_post",
  "resolution_message": "Removed offending post.",
  "also_resolve": true
}
```

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only`

---

## `POST /api/v1/dashboard/reports/<uuid:pk>/resolve/`

### Description
Marks a user report as `RESOLVED` and records an admin resolution message along with the resolution timestamp.

### Auth
- `Required` (Bearer token in authorization header)
- `Admin Roles Only` (User must have role `admin`, or have `is_staff` or `is_superuser` set to `True`)

### Request Body
```json
{
  "resolution_message": "User warned and temporary restriction applied."
}
```

### Response Payload Reference
Success example (200 OK):
```json
{
  "detail": "Report resolved successfully.",
  "report": {
    "id": "a9a83b2a-1c66-4e55-89b5-99ee84be39fb",
    "reporter": {
      "id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
      "full_name": "Michael Dunphy",
      "email": "michael.dunphy@gmail.com",
      "avatar": "https://example.com/avatar.jpg"
    },
    "reported_user": {
      "id": "d2f75e3c-8495-46aa-bd42-6a75091c5306",
      "full_name": "Bad Spammer",
      "email": "spammer@example.com",
      "avatar": null
    },
    "reason": "Harassment",
    "details": "Sent inappropriate messages repeatedly.",
    "status": "Resolved",
    "resolution_message": "User warned and temporary restriction applied.",
    "resolved_at": "2026-08-18T14:34:00Z",
    "created_at": "2026-08-18T10:00:00Z"
  }
}
```
