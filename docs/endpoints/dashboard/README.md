# Admin Dashboard API Documentation

Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

This section provides comprehensive documentation for all endpoints powering the Admin Portal, organized by functional sub-modules.

---

## Sub-Modules

### 1. [Authentication & User Management](auth_and_users.md)
- `POST /api/v1/dashboard/login/` — Log in an admin user and return JWT tokens.
- `GET /api/v1/dashboard/users/` — List, search, filter user accounts (paginated).
- `PATCH /api/v1/dashboard/users/<uuid:pk>/status/` — Update user profile status.
- `GET /api/v1/dashboard/users/stats/` — High-level user management metrics.
- `GET /api/v1/dashboard/users/<uuid:pk>/` — Detailed user profile overview.
- `GET /api/v1/dashboard/users/<uuid:pk>/sessions/completed/` — User's completed coaching sessions.
- `GET /api/v1/dashboard/users/<uuid:pk>/sessions/upcoming/` — User's upcoming coaching sessions.
- `GET /api/v1/dashboard/users/<uuid:pk>/payments/` — User's payment history records.

### 2. [Coach Management](coach_management.md)
- `GET /api/v1/dashboard/coaches/` — List, search, filter coach accounts (paginated).
- `GET /api/v1/dashboard/coaches/<uuid:pk>/` — Detailed coach profile overview with certifications & services.
- `GET /api/v1/dashboard/coaches/stats/` — Coach management aggregate statistics.
- `PATCH /api/v1/dashboard/coaches/<uuid:pk>/status/` — Update coach profile status.
- `POST /api/v1/dashboard/coaches/<uuid:pk>/reject/` — Reject coach application with reason.
- `POST /api/v1/dashboard/coaches/<uuid:pk>/approve/` — Approve coach application and verify profile.

### 3. [Payout & Payment Management](payout_management.md)
- `GET /api/v1/dashboard/financial-stats/` — Retrieve high-level financial stats (total payment today, platform earnings today, pending payouts amount, open disputes count).
- `GET /api/v1/dashboard/payments/` — List platform service payments with summary stats and filters (paginated).
- `PATCH /api/v1/dashboard/payments/<uuid:pk>/status/` — Update service payment status.
- `GET /api/v1/dashboard/transactions/` — List wallet transactions with summary stats and filters (paginated).
- `GET /api/v1/dashboard/payouts/` — List payout requests with summary metrics (`summary_stats`).
- `GET /api/v1/dashboard/payouts/<uuid:pk>/` — Comprehensive payout detail with Stripe account & wallet history.
- `POST /api/v1/dashboard/payouts/<uuid:pk>/approve/` — Approve payout and execute Stripe Transfer.
- `POST /api/v1/dashboard/payouts/<uuid:pk>/reject/` — Reject payout and restore held funds to coach wallet.

### 4. [Onboarding Options Management](onboarding_options.md)
- `GET /api/v1/dashboard/coaching-styles/` — List coaching styles.
- `POST /api/v1/dashboard/coaching-styles/` — Add a new coaching style.
- `DELETE /api/v1/dashboard/coaching-styles/<uuid:pk>/` — Remove a coaching style.
- `GET /api/v1/dashboard/expertise-areas/` — List expertise areas.
- `POST /api/v1/dashboard/expertise-areas/` — Add an expertise area.
- `DELETE /api/v1/dashboard/expertise-areas/<uuid:pk>/` — Remove an expertise area.
- `GET /api/v1/dashboard/expertise-levels/` — List expertise levels.
- `POST /api/v1/dashboard/expertise-levels/` — Add an expertise level.
- `DELETE /api/v1/dashboard/expertise-levels/<uuid:pk>/` — Remove an expertise level.

### 5. [Plans & Policies Management](plans_and_policies.md)
- `POST /api/v1/dashboard/policies/<str:policy_type>/` — Create or update a legal policy.
- `GET /api/v1/dashboard/plans/<str:plan_type>/` — List plans under a category (`user` or `coach`).
- `POST /api/v1/dashboard/plans/<str:plan_type>/` — Create a new subscription plan option.
- `GET /api/v1/dashboard/plans/<str:plan_type>/<uuid:pk>/` — Retrieve detailed plan option.
- `PUT /api/v1/dashboard/plans/<str:plan_type>/<uuid:pk>/` — Full update of plan option.
- `PATCH /api/v1/dashboard/plans/<str:plan_type>/<uuid:pk>/` — Partial update of plan option.
- `DELETE /api/v1/dashboard/plans/<str:plan_type>/<uuid:pk>/` — Delete a plan option.

### 6. [Settings & Notifications](settings_and_notifications.md)
- `GET /api/v1/dashboard/settings/` — Retrieve session commission percentage & 30-day plan revenue metrics.
- `PATCH /api/v1/dashboard/settings/` — Update platform session commission percentage.
- `GET /api/v1/dashboard/notifications/settings/` — Retrieve active push notification rule toggles.
- `PATCH /api/v1/dashboard/notifications/settings/` — Update active push notification rule toggles.
- `POST /api/v1/dashboard/notifications/push/` — Create broadcast push notification entry.
- `GET /api/v1/dashboard/notifications/push/` — List created broadcast push notifications.

### 7. [Analytics & Moderation Reports](analytics_and_reports.md)
- `GET /api/v1/dashboard/market-analytics/stats/` — System-wide user/coach counts and crisis mode metrics.
- `GET /api/v1/dashboard/market-analytics/user/` — User demographic distributions (age, gender, emotional state).
- `GET /api/v1/dashboard/market-analytics/coach/` — Coach location breakdown (top 6 + Other).
- `GET /api/v1/dashboard/financial-stats/chart/` — Monthly chart series for subscription, pay per minute, credit and session revenue (last 6 months by default; `pay_per_minute` and `credit` are placeholders).
- `GET /api/v1/dashboard/reports/` — List user reports submitted against accounts.
- `GET /api/v1/dashboard/reports/<uuid:pk>/` — Retrieve single report details.
- `POST /api/v1/dashboard/reports/<uuid:pk>/resolve/` — Mark report as resolved with admin resolution note.

---

## Related Tests
- [apps/dashboard/tests.py](file:///home/mahmud/Projects/coach_pearl/apps/dashboard/tests.py)
