# Admin Dashboard - Overview

Back to [Admin Dashboard Index](README.md) | Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## `GET /api/v1/dashboard/`

### Description
Main Admin Dashboard overview endpoint. Returns top summary metric cards, recent activity stream, featured coaches bidding ranking & lottery winners, pending coach approval applications, and revenue overview charts.

### Auth
- `Required` (Bearer token in `Authorization` header)
- `Admin Roles Only` (User must have `role='admin'`, or have `is_staff=True` or `is_superuser=True`)

### Request Query Parameters
None.

### Response Payload Reference
Success example (`200 OK`):
```json
{
  "summary_cards": {
    "total_users": 9480,
    "active_coaches": 1545,
    "total_revenue": 940.5,
    "new_signups_today": 45,
    "bookings_today": 48,
    "instant_texts": 154,
    "instant_calls": 94,
    "pending_reports": 45
  },
  "recent_activity": [
    {
      "id": "sub_49a9ecf2-8951-4034-8c08-04f76269b61d",
      "user_name": "Joseph",
      "user_avatar": null,
      "action": "Joseph purchased Elite Plan",
      "type": "PURCHASE",
      "created_at": "2026-09-14T06:15:00Z",
      "time_ago": "15 mins ago"
    },
    {
      "id": "report_1b8d27fc-03fa-4b83-8a30-07bf656c00d4",
      "user_name": "Helene",
      "user_avatar": null,
      "action": "User Helene flagged a message",
      "type": "REPORT",
      "created_at": "2026-09-14T06:10:00Z",
      "time_ago": "20 mins ago"
    },
    {
      "id": "booking_e7a79e44-4861-4560-84fe-19a9d2bf5a1e",
      "user_name": "Micheal",
      "user_avatar": null,
      "action": "Micheal booked a session with Coach Amanda",
      "type": "BOOKING",
      "created_at": "2026-09-14T05:30:00Z",
      "time_ago": "1 hour ago"
    },
    {
      "id": "call_18485290-761a-4712-a72a-cbf46261ee94",
      "user_name": "Thomas",
      "user_avatar": null,
      "action": "Missed call from user Thomas",
      "type": "CALL",
      "created_at": "2026-09-14T03:30:00Z",
      "time_ago": "3 hours ago"
    },
    {
      "id": "booking_269bcfec-fcf8-4171-8bc6-9464e7c37b03",
      "user_name": "Micheal",
      "user_avatar": null,
      "action": "Micheal booked a session with Coach Amanda",
      "type": "BOOKING",
      "created_at": "2026-09-14T05:30:00Z",
      "time_ago": "1 hour ago"
    }
  ],
  "featured_coaches_bidding": [
    {
      "rank": 1,
      "slot_number": 1,
      "type": "BIDDING",
      "coach_id": "a901844b-4876-4d11-9653-ff5436bb55c1",
      "coach_name": "Amanda Byrd",
      "coach_avatar": null,
      "current_winning_bid": 75.0,
      "is_raffle_winner": false,
      "display_text": "#1 Amanda Byrd · Current Winning Bid: $75"
    },
    {
      "rank": 2,
      "slot_number": 2,
      "type": "BIDDING",
      "coach_id": "270381f9-d586-455c-9c7a-97bb52382ca2",
      "coach_name": "Jonathon Pricchet",
      "coach_avatar": null,
      "current_winning_bid": 60.0,
      "is_raffle_winner": false,
      "display_text": "#2 Jonathon Pricchet · Current Winning Bid: $60"
    },
    {
      "rank": 3,
      "slot_number": 3,
      "type": "BIDDING",
      "coach_id": "b968a335-51aa-43d9-95a9-467eaeb551e1",
      "coach_name": "Roberta Tucker",
      "coach_avatar": null,
      "current_winning_bid": 40.0,
      "is_raffle_winner": false,
      "display_text": "#3 Roberta Tucker · Current Winning Bid: $40"
    },
    {
      "rank": 4,
      "slot_number": 4,
      "type": "BIDDING",
      "coach_id": "b968a335-51aa-43d9-95a9-467eaeb551e1",
      "coach_name": "Roberta Tucker",
      "coach_avatar": null,
      "current_winning_bid": 40.0,
      "is_raffle_winner": false,
      "display_text": "#4 Roberta Tucker · Current Winning Bid: $40"
    },
    {
      "rank": 5,
      "slot_number": 5,
      "type": "LOTTERY",
      "coach_id": "b968a335-51aa-43d9-95a9-467eaeb551e1",
      "coach_name": "Roberta Tucker",
      "coach_avatar": null,
      "current_winning_bid": 0.0,
      "is_raffle_winner": true,
      "display_text": "#5 Roberta Tucker · Raffle Draw Winner"
    }
  ],
  "coach_approval": {
    "total_pending_count": 3,
    "coaches": [
      {
        "id": "c1f6b80e-3c97-4042-8cba-c41bf636a0d1",
        "name": "Robert McFall",
        "email": "robert.mcfall@example.com",
        "avatar": null,
        "status": "Pending",
        "specialty": "Relationship Recovery",
        "experience": "8 Years Exp.",
        "subtitle": "Relationship Recovery · 8 Years Exp.",
        "created_at": "2026-09-14T06:00:00Z"
      },
      {
        "id": "6eb3309a-6fcb-4886-9a2c-1fa5a7707e59",
        "name": "Leslie Knope",
        "email": "leslie.knope@example.com",
        "avatar": null,
        "status": "Pending",
        "specialty": "Dating Strategy",
        "experience": "Certified Coach",
        "subtitle": "Dating Strategy · Certified Coach",
        "created_at": "2026-09-14T05:45:00Z"
      },
      {
        "id": "764ea496-e2a2-4a0b-93ff-244e4fa425fe",
        "name": "Joseph McFall",
        "email": "joseph.mcfall@example.com",
        "avatar": null,
        "status": "Pending",
        "specialty": "Self-Love and Confidence",
        "experience": "8 Years Exp.",
        "subtitle": "Self-Love and Confidence · 8 Years Exp.",
        "created_at": "2026-09-14T05:30:00Z"
      }
    ]
  },
  "revenue_overview": {
    "chart_data": [
      {"month": "Sep", "year": 2025, "revenue": 10000.0},
      {"month": "Oct", "year": 2025, "revenue": 20000.0},
      {"month": "Nov", "year": 2025, "revenue": 45000.0},
      {"month": "Dec", "year": 2025, "revenue": 55000.0},
      {"month": "Jan", "year": 2026, "revenue": 15000.0},
      {"month": "Feb", "year": 2026, "revenue": 25000.0},
      {"month": "March", "year": 2026, "revenue": 50000.0},
      {"month": "April", "year": 2026, "revenue": 65000.0}
    ],
    "this_month": {
      "monthly_revenue": 35000.0,
      "platform_fees": -5500.0,
      "platform_fee_percentage": 20.0,
      "net_earnings": 27000.0
    }
  }
}
```

Success example - Empty State (`200 OK` when no data available):
```json
{
  "summary_cards": {
    "total_users": 0,
    "active_coaches": 0,
    "total_revenue": 0.0,
    "new_signups_today": 0,
    "bookings_today": 0,
    "instant_texts": 0,
    "instant_calls": 0,
    "pending_reports": 0
  },
  "recent_activity": [],
  "featured_coaches_bidding": [],
  "coach_approval": {
    "total_pending_count": 0,
    "coaches": []
  },
  "revenue_overview": {
    "chart_data": [],
    "this_month": {
      "monthly_revenue": 0.0,
      "platform_fees": 0.0,
      "platform_fee_percentage": 20.0,
      "net_earnings": 0.0
    }
  }
}
```

Error example (`401 Unauthorized`):
```json
{
  "detail": "Authentication credentials were not provided."
}
```

Error example (`403 Forbidden`):
```json
{
  "detail": "You do not have permission to perform this action."
}
```
