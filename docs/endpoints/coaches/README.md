# Coaches API Documentation

Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

This section provides comprehensive documentation for coach onboarding, profile discovery, availabilities, services, bookings, payouts, and Stripe Connect.

---

## Sub-Modules

### 1. [Profiles & Onboarding](profiles.md)
- `GET /api/v1/coaches/` — List all coaches with search filter.
- `GET /api/v1/coaches/profile/` — Retrieve the logged-in coach's profile.
- `GET /api/v1/coaches/profile/<uuid:id>/` — Retrieve any coach's profile details.
- `PATCH /api/v1/coaches/profile/` — Update the logged-in coach's profile.
- `GET /api/v1/coaches/onboarding/options/` — Retrieve active coach onboarding options (styles, areas, levels).

### 2. [Reviews](reviews.md)
- `GET /api/v1/coaches/profile/<uuid:id>/reviews/` — List reviews for a coach with star distribution statistics.
- `POST /api/v1/coaches/profile/<uuid:id>/reviews/` — Submit a rating and review for a coach.

### 3. [Availability & Certifications](availability_certifications.md)
- `GET /api/v1/coaches/certifications/` — List coach certifications.
- `POST /api/v1/coaches/certifications/` — Upload a certification document.
- `DELETE /api/v1/coaches/certifications/<uuid:id>/` — Delete a certification.
- `GET /api/v1/coaches/availabilities/` — List weekly recurring availability slots.
- `POST /api/v1/coaches/availabilities/` — Add a new availability slot.
- `DELETE /api/v1/coaches/availabilities/<uuid:id>/` — Delete an availability slot.
- `GET /api/v1/coaches/unavailabilities/` — List time-off / unavailability periods.
- `POST /api/v1/coaches/unavailabilities/` — Add an unavailability period.
- `DELETE /api/v1/coaches/unavailabilities/<uuid:id>/` — Delete an unavailability period.

### 4. [Services & Bookings](services_bookings.md)
- `GET /api/v1/coaches/services/` — List coaching service offerings.
- `POST /api/v1/coaches/services/` — Create a new coaching service option.
- `POST /api/v1/coaches/services/bulk/` — Bulk update and sync service offerings.
- `DELETE /api/v1/coaches/services/<uuid:id>/` — Delete a service offering.
- `GET /api/v1/coaches/services/available-slots/` — Calculate available time slot intervals on a specific date.
- `POST /api/v1/coaches/services/book/` — Book a session and generate a Stripe Checkout link.
- `GET /api/v1/coaches/sessions/upcoming/` — Retrieve upcoming booked sessions for the coach.
- `POST /api/v1/coaches/sessions/<uuid:id>/complete/` — Mark session completed and release earnings to withdrawable balance.

### 5. [Wallet, Payouts & Stripe Connect](wallet_payouts.md)
- `GET /api/v1/coaches/stats/earning/` — Retrieve monthly & lifetime earnings stats.
- `GET /api/v1/coaches/stats/monthly-earning/` — Retrieve monthly earning details and session breakdown for current or selected month.
- `POST /api/v1/coaches/connect-stripe/` — Trigger Stripe Connect onboarding flow.
- `GET /api/v1/coaches/connect-stripe/` — Retrieve connected Stripe account status & dashboard link.
- `DELETE /api/v1/coaches/connect-stripe/` — Disconnect/delete connected Stripe account.
- `GET /api/v1/coaches/wallet/` — Retrieve coach wallet balances, transaction logs, and recent payouts.
- `POST /api/v1/coaches/payout/request/` — Request a payout withdrawal to connected Stripe account.
- `GET /api/v1/coaches/payout/history/` — List payout request history.

### 6. [Cold Message Credits](cold_messages.md)
- `GET /api/v1/coaches/cold-messages/credits/` — Retrieve the coach's cold message credit balance (authenticated coach only).
- `GET /api/v1/coaches/credits/balance/` — Alias endpoint to retrieve cold message credit balance (authenticated coach only).

### 7. [Follow Up Automation Set Up](follow_ups.md)
- `GET /api/v1/coaches/follow-ups/` — List configured follow-up messages for coach with optional frequency filter (authenticated coach only).
- `POST /api/v1/coaches/follow-ups/` — Create or update (upsert) follow-up message for single or multiple frequencies (authenticated coach only).
- `GET /api/v1/coaches/follow-ups/options/` — Retrieve supported frequency options and coach configuration status (authenticated coach only).
- `GET /api/v1/coaches/follow-ups/<uuid:id>/` — Retrieve single follow-up message setup (authenticated coach only).
- `PATCH /api/v1/coaches/follow-ups/<uuid:id>/` — Update follow-up message text or active status (authenticated coach only).
- `DELETE /api/v1/coaches/follow-ups/<uuid:id>/` — Delete a follow-up message setup (authenticated coach only).

---

## Related Tests
- [apps/coaches/tests.py](file:///home/mahmud/Projects/coach_pearl/apps/coaches/tests.py)
