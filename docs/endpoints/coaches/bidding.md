# Coaches - Bidding, Lottery & Featured Coaches

Back to [Master Endpoint List](../../ENDPOINT_LIST.md)

---

## 1. `GET /api/v1/coaches/bidding/active/`

### Description
Retrieve the currently active bidding session with slot minimums, current top bids, and the requesting coach's own bids/tickets.

### Auth
- **Required**: Bearer JWT token in header.

### Response (200 OK)
```json
{
  "id": "e305e97e-1234-5678-abcd-ef0123456789",
  "title": "August Featured Slots Bidding",
  "status": "ACTIVE",
  "is_open_for_bidding": true,
  "bidding_start_date": "2026-08-20T00:00:00Z",
  "bidding_end_date": "2026-08-27T23:59:59Z",
  "featured_start_date": "2026-08-28T00:00:00Z",
  "featured_end_date": "2026-09-04T23:59:59Z",
  "slot_1_min_price": "100.00",
  "slot_2_min_price": "80.00",
  "slot_3_min_price": "60.00",
  "slot_4_min_price": "40.00",
  "ticket_price": "10.00",
  "slots": [
    {
      "slot_number": 1,
      "slot_type": "BIDDING",
      "minimum_price": "100.00",
      "current_top_bid": "250.00",
      "total_bids_count": 3,
      "my_bid": {
        "bid_id": "99999999-8888-7777-6666-555555555555",
        "amount": "200.00",
        "status": "ACTIVE",
        "updated_at": "2026-08-22T16:00:00Z"
      }
    },
    {
      "slot_number": 5,
      "slot_type": "LOTTERY",
      "minimum_price": "10.00",
      "ticket_price": "10.00",
      "total_tickets_sold": 15,
      "my_tickets_count": 3
    }
  ]
}
```

---

## 2. `POST /api/v1/coaches/bidding/bid/`

### Description
Place a new bid or increase an existing bid on a competitive slot (1 to 4).

### Auth
- **Required**: Coach role only.

### Request Body
```json
{
  "slot": 1,
  "amount": "250.00"
}
```

### Response (200 OK)
```json
{
  "detail": "Successfully placed bid of $250.00 for Slot #1.",
  "bid": {
    "id": "99999999-8888-7777-6666-555555555555",
    "bidding_session_id": "e305e97e-1234-5678-abcd-ef0123456789",
    "slot_number": 1,
    "amount": "250.00",
    "status": "ACTIVE",
    "updated_at": "2026-08-22T16:30:00Z"
  }
}
```

---

## 3. `POST /api/v1/coaches/bidding/lottery/buy/`

### Description
Initiate batch purchase of lottery tickets for Slot 5. Returns a Stripe Checkout payment link.

### Auth
- **Required**: Coach role only.

### Request Body
```json
{
  "ticket_count": 5
}
```

### Response (201 Created)
```json
{
  "purchase_id": "88888888-7777-6666-5555-444444444444",
  "bidding_session_id": "e305e97e-1234-5678-abcd-ef0123456789",
  "quantity": 5,
  "unit_price": "10.00",
  "total_amount": "50.00",
  "transaction_id": "cs_test_lottery_checkout_123",
  "payment_link": "https://checkout.stripe.com/pay/cs_test_lottery_checkout_123",
  "status": "PENDING"
}
```

---

## 4. `POST /api/v1/coaches/bidding/lottery/verify-purchase/`

### Description
Verify and fulfill lottery ticket purchase (creates the individual lottery ticket entries for Slot 5 draw).

### Auth
- **Required**: Coach role only.

### Request Body
```json
{
  "purchase_id": "88888888-7777-6666-5555-444444444444"
}
```

### Response (200 OK)
```json
{
  "detail": "Successfully fulfilled 5 lottery tickets.",
  "purchase_id": "88888888-7777-6666-5555-444444444444",
  "quantity": 5,
  "total_amount": "50.00",
  "status": "SUCCEEDED"
}
```

---

## 5. `GET /api/v1/coaches/bidding/my-history/`

### Description
Retrieve the coach's past and active bids, as well as purchased lottery tickets.

### Auth
- **Required**: Coach role only.

### Response (200 OK)
```json
{
  "coach_id": "4020a597-cae8-4682-9a67-a0e28f32279d",
  "total_bids": 2,
  "total_tickets": 5,
  "bids": [
    {
      "bid_id": "99999999-8888-7777-6666-555555555555",
      "bidding_session_id": "e305e97e-1234-5678-abcd-ef0123456789",
      "bidding_session_title": "August Featured Slots Bidding",
      "slot_number": 1,
      "amount": "250.00",
      "status": "ACTIVE",
      "updated_at": "2026-08-22T16:30:00Z"
    }
  ],
  "tickets": [
    {
      "ticket_id": "33333333-4444-5555-6666-777777777777",
      "bidding_session_id": "e305e97e-1234-5678-abcd-ef0123456789",
      "ticket_number": "TKT-E305E9-9AB3F12C",
      "purchase_price": "10.00",
      "is_winner": false,
      "created_at": "2026-08-21T15:00:00Z"
    }
  ]
}
```

---

## 6. `GET /api/v1/coaches/featured/`

### Description
Public client endpoint returning the 5 winning featured coaches in slots 1 to 5 for the currently active featured window.

### Auth
- **None** (Public).

### Response (200 OK)
```json
{
  "is_featured_active": true,
  "featured_session": {
    "id": "e305e97e-1234-5678-abcd-ef0123456789",
    "title": "August Featured Slots Bidding",
    "featured_start_date": "2026-08-28T00:00:00Z",
    "featured_end_date": "2026-09-04T23:59:59Z"
  },
  "featured_coaches": [
    {
      "slot_number": 1,
      "slot_type": "BIDDING",
      "coach": {
        "id": "4020a597-cae8-4682-9a67-a0e28f32279d",
        "user_id": "c1f75e3c-8495-46aa-bd42-6a75091c5305",
        "name": "Coach Pearl",
        "email": "coach@example.com",
        "avatar": "https://example.com/media/avatar.png",
        "bio": "Certified Life Coach with 10+ years experience",
        "location": "New York, USA",
        "rating": "4.95",
        "total_reviews": 24,
        "verified": true,
        "services": [
          {
            "id": "7890abcd-ef12-3456-7890-abcdef123456",
            "title": "1-on-1 Transformation",
            "price": "150.00",
            "duration": 60
          }
        ]
      }
    }
  ]
}
```
