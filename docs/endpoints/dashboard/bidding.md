# Admin Dashboard - Bidding & Featured Slots Management

Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## 1. `GET /api/v1/dashboard/bidding/`

### Description
List all bidding sessions with status, 5-slot summary, and participation stats.

### Auth
- **Required**: Bearer JWT token in header.
- **Role**: Admin only (`is_staff`, `is_superuser`, or `role='admin'`).

### Query Parameters
- `status` (string, optional): Filter by `ACTIVE`, `CLOSED`, `DRAFT`, `CANCELLED`.
- `search` (string, optional): Search by session title or ID.
- `ordering` (string, optional): Order by `bidding_start_date`, `-bidding_start_date`, `created_at`, `-created_at`, `status`, `-status`. (Default: `-created_at`).
- `page` (int, optional): Page number.
- `page_size` (int, optional): Page size.

### Response (200 OK)
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "e305e97e-1234-5678-abcd-ef0123456789",
      "title": "August Featured Slots Bidding",
      "status": "ACTIVE",
      "slot_1_min_price": "100.00",
      "slot_2_min_price": "80.00",
      "slot_3_min_price": "60.00",
      "slot_4_min_price": "40.00",
      "ticket_price": "10.00",
      "bidding_start_date": "2026-08-20T00:00:00Z",
      "bidding_end_date": "2026-08-27T23:59:59Z",
      "featured_start_date": "2026-08-28T00:00:00Z",
      "featured_end_date": "2026-09-04T23:59:59Z",
      "is_finalized": false,
      "finalized_at": null,
      "total_bids_count": 8,
      "total_tickets_sold": 15,
      "slots_summary": [
        {
          "slot_number": 1,
          "slot_type": "BIDDING",
          "minimum_price": "100.00",
          "winning_coach_name": null,
          "winning_bid_amount": null
        },
        {
          "slot_number": 5,
          "slot_type": "LOTTERY",
          "minimum_price": "10.00",
          "winning_coach_name": null,
          "winning_bid_amount": null
        }
      ],
      "created_by_email": "admin@example.com",
      "created_at": "2026-08-19T10:00:00Z"
    }
  ]
}
```

---

## 2. `POST /api/v1/dashboard/bidding/`

### Description
Create a new bidding session if no active bidding session is currently on. Automatically initializes the 5 slots (1 to 4 with respective minimum prices, 5 with ticket price).

### Auth
- **Required**: Admin only.

### Request Body
```json
{
  "title": "September Featured Slots Bidding",
  "slot_1_min_price": "120.00",
  "slot_2_min_price": "90.00",
  "slot_3_min_price": "70.00",
  "slot_4_min_price": "50.00",
  "ticket_price": "15.00",
  "bidding_start_date": "2026-09-01T00:00:00Z",
  "bidding_end_date": "2026-09-07T23:59:59Z",
  "featured_start_date": "2026-09-08T00:00:00Z",
  "featured_end_date": "2026-09-15T23:59:59Z",
  "auto_renew": true,
  "cycle_duration_minutes": 10080,
  "featured_duration_minutes": 10080
}
```

### Response (201 Created)
Returns complete session details including all 5 initialized slots.

---

## 3. `GET /api/v1/dashboard/bidding/current/`

### Description
Retrieve complete overview for the currently **ACTIVE** bidding session with all 5 nested slots and leader info, without providing an ID. If no active session exists, returns 200 OK with `session: null`.

### Auth
- **Required**: Bearer JWT token in header.
- **Role**: Admin only (`is_staff`, `is_superuser`, or `role='admin'`).

### Response (200 OK - Active Session Exists)
```json
{
  "id": "e305e97e-1234-5678-abcd-ef0123456789",
  "title": "August Featured Slots Bidding",
  "status": "ACTIVE",
  "slot_1_min_price": "100.00",
  "slot_2_min_price": "80.00",
  "slot_3_min_price": "60.00",
  "slot_4_min_price": "40.00",
  "ticket_price": "10.00",
  "bidding_start_date": "2026-08-20T00:00:00Z",
  "bidding_end_date": "2026-08-27T23:59:59Z",
  "featured_start_date": "2026-08-28T00:00:00Z",
  "featured_end_date": "2026-09-04T23:59:59Z",
  "is_finalized": false,
  "finalized_at": null,
  "total_bids_count": 8,
  "total_tickets_sold": 15,
  "created_by_email": "admin@example.com",
  "slots": [
    {
      "id": "11111111-2222-3333-4444-555555555555",
      "slot_number": 1,
      "slot_type": "BIDDING",
      "minimum_price": "100.00",
      "winning_coach": null,
      "winning_bid_amount": null,
      "winning_ticket_number": null,
      "current_top_bid": "250.00",
      "total_bids_count": 3,
      "created_at": "2026-08-19T10:00:00Z"
    },
    {
      "id": "55555555-6666-7777-8888-999999999999",
      "slot_number": 5,
      "slot_type": "LOTTERY",
      "minimum_price": "10.00",
      "winning_coach": null,
      "winning_bid_amount": null,
      "winning_ticket_number": null,
      "current_top_bid": null,
      "total_bids_count": 15,
      "total_tickets_count": 15,
      "created_at": "2026-08-19T10:00:00Z"
    }
  ],
  "created_at": "2026-08-19T10:00:00Z",
  "updated_at": "2026-08-20T12:00:00Z"
}
```

### Response (200 OK - No Active Session)
```json
{
  "session": null,
  "automation": {
    "is_enabled": false,
    "auto_renew": true,
    "cycle_duration_minutes": 1440,
    "featured_duration_minutes": 1440
  },
  "detail": "No active bidding session found."
}
```

---

## 9. `GET / PATCH /api/v1/dashboard/bidding/automation/`

### Description
Retrieve or update the recurring bidding automation configuration (`is_enabled`, `auto_renew`, `cycle_duration_minutes`, `featured_duration_minutes`, and slot minimum prices). When `auto_renew` and `is_enabled` are true, expired active sessions automatically finalize winners and immediately spawn the next cycle.

### Auth
- **Required**: Admin only.

### Request Body (`PATCH`, all fields optional)
```json
{
  "is_enabled": true,
  "auto_renew": true,
  "cycle_duration_minutes": 1440,
  "featured_duration_minutes": 1440,
  "slot_1_min_price": "120.00",
  "slot_2_min_price": "90.00",
  "slot_3_min_price": "70.00",
  "slot_4_min_price": "50.00",
  "ticket_price": "15.00",
  "apply_to_active_session": true
}
```

### Response (200 OK)
```json
{
  "id": "a1b2c3d4-1234-5678-abcd-ef0123456789",
  "is_enabled": true,
  "auto_renew": true,
  "title": "Featured Slots Bidding",
  "cycle_duration_minutes": 1440,
  "featured_duration_minutes": 1440,
  "slot_1_min_price": "120.00",
  "slot_2_min_price": "90.00",
  "slot_3_min_price": "70.00",
  "slot_4_min_price": "50.00",
  "ticket_price": "15.00",
  "has_active_session": true,
  "active_session_id": "e305e97e-1234-5678-abcd-ef0123456789",
  "active_session_end_date": "2026-08-27T23:59:59Z"
}
```

---

## 10. `POST /api/v1/dashboard/bidding/toggle/`

### Description
Master Online/Offline toggle for the bidding system. Turning bidding offline (`is_enabled: false`) finalizes/closes any currently active session and pauses auto-renewal; turning it online (`is_enabled: true`) immediately activates a fresh bidding session using the saved configuration if none is running.

### Auth
- **Required**: Admin only.

### Request Body
```json
{
  "is_enabled": false
}
```

### Response (200 OK)
```json
{
  "detail": "Bidding system is now offline.",
  "automation": {
    "is_enabled": false,
    "auto_renew": true,
    "has_active_session": false
  },
  "session": null
}
```

---

## 4. `GET /api/v1/dashboard/bidding/<uuid:pk>/`

### Description
Retrieve complete overview for a single bidding session with all 5 nested slots and leader info.

### Response (200 OK)
```json
{
  "id": "e305e97e-1234-5678-abcd-ef0123456789",
  "title": "August Featured Slots Bidding",
  "status": "ACTIVE",
  "slot_1_min_price": "100.00",
  "slot_2_min_price": "80.00",
  "slot_3_min_price": "60.00",
  "slot_4_min_price": "40.00",
  "ticket_price": "10.00",
  "bidding_start_date": "2026-08-20T00:00:00Z",
  "bidding_end_date": "2026-08-27T23:59:59Z",
  "featured_start_date": "2026-08-28T00:00:00Z",
  "featured_end_date": "2026-09-04T23:59:59Z",
  "is_finalized": false,
  "finalized_at": null,
  "total_bids_count": 8,
  "total_tickets_sold": 15,
  "created_by_email": "admin@example.com",
  "slots": [
    {
      "id": "11111111-2222-3333-4444-555555555555",
      "slot_number": 1,
      "slot_type": "BIDDING",
      "minimum_price": "100.00",
      "winning_coach": null,
      "winning_bid_amount": null,
      "winning_ticket_number": null,
      "current_top_bid": "250.00",
      "total_bids_count": 3,
      "created_at": "2026-08-19T10:00:00Z"
    },
    {
      "id": "55555555-6666-7777-8888-999999999999",
      "slot_number": 5,
      "slot_type": "LOTTERY",
      "minimum_price": "10.00",
      "winning_coach": null,
      "winning_bid_amount": null,
      "winning_ticket_number": null,
      "current_top_bid": null,
      "total_bids_count": 15,
      "total_tickets_count": 15,
      "created_at": "2026-08-19T10:00:00Z"
    }
  ],
  "created_at": "2026-08-19T10:00:00Z",
  "updated_at": "2026-08-20T12:00:00Z"
}
```

---

## 5. `PATCH /api/v1/dashboard/bidding/<uuid:pk>/`

### Description
Partially update an existing bidding session (e.g., title, status, slot minimum prices, ticket price, or bidding/featured duration dates). Automatically synchronizes minimum prices across the corresponding `BiddingSlot` records (slots 1 to 4 update their `minimum_price`, and slot 5 updates to the new `ticket_price`). Cannot update finalized sessions. If updating status to `ACTIVE`, verifies that no other active session exists.

### Auth
- **Required**: Bearer JWT token in header.
- **Role**: Admin only (`is_staff`, `is_superuser`, or `role='admin'`).

### Request Body (all fields optional)
```json
{
  "title": "Updated August Featured Slots Bidding",
  "status": "ACTIVE",
  "slot_1_min_price": "120.00",
  "slot_2_min_price": "90.00",
  "slot_3_min_price": "70.00",
  "slot_4_min_price": "50.00",
  "ticket_price": "15.00",
  "bidding_start_date": "2026-08-20T00:00:00Z",
  "bidding_end_date": "2026-08-27T23:59:59Z",
  "featured_start_date": "2026-08-28T00:00:00Z",
  "featured_end_date": "2026-09-04T23:59:59Z"
}
```

### Response (200 OK)
Returns full updated bidding session details including updated slots.

---

## 6. `GET /api/v1/dashboard/bidding/<uuid:pk>/slots/<int:slot_number>/bidders/`

### Description
List all coaches and their submitted bid amounts on a specific competitive slot (1 to 4), sorted from highest bid to lowest.

### Response (200 OK)
```json
{
  "bidding_session_id": "e305e97e-1234-5678-abcd-ef0123456789",
  "slot_number": 1,
  "bids_count": 2,
  "bids": [
    {
      "bid_id": "99999999-8888-7777-6666-555555555555",
      "amount": "250.00",
      "status": "ACTIVE",
      "created_at": "2026-08-21T14:30:00Z",
      "updated_at": "2026-08-22T16:00:00Z",
      "coach": {
        "id": "4020a597-cae8-4682-9a67-a0e28f32279d",
        "user_id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
        "name": "Coach Pearl",
        "email": "coach@example.com",
        "avatar": "https://example.com/media/avatar.png",
        "rating": "4.90",
        "verified": true
      }
    }
  ]
}
```

---

## 7. `GET /api/v1/dashboard/bidding/<uuid:pk>/lottery/tickets/`

### Description
List all lottery tickets and purchaser statistics for Slot 5 in a session.

### Response (200 OK)
```json
{
  "bidding_session_id": "e305e97e-1234-5678-abcd-ef0123456789",
  "ticket_price": "10.00",
  "total_tickets_sold": 15,
  "total_revenue": "150.00",
  "purchasers_summary": [
    {
      "coach_id": "4020a597-cae8-4682-9a67-a0e28f32279d",
      "name": "Coach Pearl",
      "email": "coach@example.com",
      "ticket_count": 5,
      "total_spent": "50.00",
      "is_winner": false
    }
  ],
  "tickets": [
    {
      "ticket_id": "33333333-4444-5555-6666-777777777777",
      "ticket_number": "TKT-E305E9-9AB3F12C",
      "purchase_price": "10.00",
      "is_winner": false,
      "created_at": "2026-08-21T15:00:00Z",
      "coach": {
        "id": "4020a597-cae8-4682-9a67-a0e28f32279d",
        "name": "Coach Pearl",
        "email": "coach@example.com"
      }
    }
  ]
}
```

---

## 8. `POST /api/v1/dashboard/bidding/<uuid:pk>/finalize/`

### Description
Manually finalize a bidding session:
- Selects the highest valid bidder for each slot (1 to 4) and marks them as winners.
- Executes cryptographic random draw from all purchased tickets for Slot 5.
- Sets session status to `CLOSED` and `is_finalized=true`.

### Response (200 OK)
```json
{
  "detail": "Bidding session successfully finalized.",
  "session": {
    "id": "e305e97e-1234-5678-abcd-ef0123456789",
    "title": "August Featured Slots Bidding",
    "status": "CLOSED",
    "is_finalized": true,
    "finalized_at": "2026-08-27T10:00:00Z",
    "slots": [...]
  }
}
```
