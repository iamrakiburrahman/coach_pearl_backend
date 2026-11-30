# Chat & Calling Real-Time Endpoints

Back to index: [ENDPOINT_LIST.md](../ENDPOINT_LIST.md)

## Endpoint Inventory

### Chat Endpoints
- `GET /api/v1/chat/conversations/` — List all conversations of the authenticated user
- `GET /api/v1/chat/conversations/credit-check/<uuid:recipient_id>/` — Check coach cold-message credit eligibility vs. paid-client free messaging
- `POST /api/v1/chat/conversations/` — Send a message to another user (creating a DIRECT conversation if none exists)
- `GET /api/v1/chat/conversations/<uuid:conversation_id>/messages/` — Retrieve messages of a conversation (paginated)
- `POST /api/v1/chat/conversations/<uuid:conversation_id>/messages/` — Send a message inside an existing conversation
- `POST /api/v1/chat/conversations/<uuid:conversation_id>/seen/` — Mark all messages in a conversation as seen

### Call History & Presence REST Endpoints
- `GET /api/v1/chat/calls/` — List user's audio/video call history (paginated)
- `GET /api/v1/chat/calls/<uuid:id>/` — Retrieve details of a specific call
- `GET /api/v1/chat/online-friends/` — Retrieve a list of online friend IDs for the authenticated user

### Real-Time WebSocket Gateways
- `WS /ws/call/` — Calling and real-time signaling WebSocket (SimpleJWT authenticated)
- `WS /ws/connect/` — Unified extensible real-time gateway (Calls, Messages, Notifications, Presence Heartbeat)
- `WS /ws/chat/` — Chat and messaging WebSocket

---

## 1. REST Endpoints

### `GET /api/v1/chat/conversations/`

#### Description
Retrieve all conversations the logged-in user is participating in. Conversations are sorted with the most recently active ones (based on message timestamp) at the top.

#### Auth
* Required (Authenticated)

#### Response Payload Reference (200 OK)
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "c393bc3c-c9de-4b68-80f0-c6517be6783d",
      "type": "DIRECT",
      "created_by": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
      "created_at": "2026-08-06T10:00:00Z",
      "participants": [
        {
          "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
          "email": "user1@example.com",
          "role": "user",
          "full_name": "User One",
          "avatar": null
        },
        {
          "id": "78a2cb3c-1b68-4a55-89b5-c0ee78be39cb",
          "email": "coach@example.com",
          "role": "coach",
          "full_name": "Coach Hero",
          "avatar": "http://localhost:8000/media/avatars/coach.png"
        }
      ],
      "last_message": {
        "id": "f9a83b2a-1c66-4e55-89b5-99ee84be39fb",
        "conversation": "c393bc3c-c9de-4b68-80f0-c6517be6783d",
        "sender": {
          "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
          "email": "user1@example.com",
          "role": "user",
          "full_name": "User One",
          "avatar": null
        },
        "message": "Hi, coach!",
        "message_type": "TEXT",
        "attachment": null,
        "is_seen": false,
        "created_at": "2026-08-06T10:15:30Z"
      },
      "unread_count": 0
    }
  ]
}
```

---

### `GET /api/v1/chat/conversations/credit-check/<uuid:recipient_id>/`

#### Description
Checks whether a coach sending a message to `recipient_id` requires spending a cold-message credit or is free because of an active/existing conversation or a paid-client relationship (confirmed/completed session booking, connected/authorized pay-per-minute call, or pay-per-text usage).

#### Auth
* Required (Authenticated)

#### Response Payload Reference (200 OK)
```json
{
  "recipient_id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
  "conversation_id": "c393bc3c-c9de-4b68-80f0-c6517be6783d",
  "is_paid_client": true,
  "has_existing_conversation": false,
  "requires_cold_credit": false,
  "cold_message_credits": 5
}
```

---

### `POST /api/v1/chat/conversations/`

#### Description
Send a message to another user. If a conversation already exists between the users, the message will be added to it. If not, a new DIRECT conversation will be created and the message will be added as the first message. The new message is broadcasted via WebSockets in real-time.

#### Auth
* Required (Authenticated)

#### Request Payload Reference
```json
{
  "recipient_id": "78a2cb3c-1b68-4a55-89b5-c0ee78be39cb",
  "message": "Hello coach!"
}
```

#### Response Payload Reference (201 Created)
```json
{
  "id": "f9a83b2a-1c66-4e55-89b5-99ee84be39fb",
  "conversation": "c393bc3c-c9de-4b68-80f0-c6517be6783d",
  "sender": {
    "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
    "email": "user1@example.com",
    "role": "user",
    "full_name": "User One",
    "avatar": null
  },
  "message": "Hello coach!",
  "message_type": "TEXT",
  "attachment": null,
  "is_seen": false,
  "created_at": "2026-08-06T10:15:30Z"
}
```

---

### `GET /api/v1/chat/conversations/<uuid:conversation_id>/messages/`

#### Description
Retrieve all messages for a specific conversation in reverse chronological order (paginated).

#### Auth
* Required (Authenticated, must be a participant)

#### Response Payload Reference (200 OK)
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "f9a83b2a-1c66-4e55-89b5-99ee84be39fb",
      "conversation": "c393bc3c-c9de-4b68-80f0-c6517be6783d",
      "sender": {
        "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
        "email": "user1@example.com",
        "role": "user",
        "full_name": "User One",
        "avatar": null
      },
      "message": "Hello coach!",
      "message_type": "TEXT",
      "attachment": null,
      "is_seen": false,
      "created_at": "2026-08-06T10:15:30Z"
    }
  ]
}
```

---

### `POST /api/v1/chat/conversations/<uuid:conversation_id>/messages/`

#### Description
Send a message inside an existing conversation. The new message is broadcasted via WebSockets in real-time.

#### Auth
* Required (Authenticated, must be a participant)

#### Request Payload Reference
```json
{
  "message": "Thanks for replying!"
}
```

#### Response Payload Reference (201 Created)
```json
{
  "id": "55f83b2a-1c66-4e55-89b5-88ee84be39aa",
  "conversation": "c393bc3c-c9de-4b68-80f0-c6517be6783d",
  "sender": {
    "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
    "email": "user1@example.com",
    "role": "user",
    "full_name": "User One",
    "avatar": null
  },
  "message": "Thanks for replying!",
  "message_type": "TEXT",
  "attachment": null,
  "is_seen": false,
  "created_at": "2026-08-06T10:18:22Z"
}
```

---

### `POST /api/v1/chat/conversations/<uuid:conversation_id>/seen/`

#### Description
Mark all incoming messages in a conversation as seen (sets `is_seen = True` for all messages in the conversation not authored by the current user).

#### Auth
* Required (Authenticated, must be a participant)

#### Response Payload Reference (200 OK)
```json
{
  "success": true,
  "marked_as_seen_count": 2
}
```

---

### `GET /api/v1/chat/calls/`

#### Description
Retrieve paginated list of calls (audio and video, incoming and outgoing) for the authenticated user, ordered by most recent first. Supports filtering by counterpart role (user vs coach), call direction (incoming, outgoing, missed), exact status, call type (audio vs video), search, date range, and ordering.

#### Auth
* Required (Authenticated)

#### Query Parameters
| Parameter | Type | Required | Choices / Format | Description |
| :--- | :--- | :--- | :--- | :--- |
| `role` / `user_type` | string | No | `coach`, `user` | Filter calls where the other participant (counterpart) has the given role. |
| `direction` | string | No | `incoming`, `outgoing`, `missed` | • `incoming`: calls received by the authenticated user.<br>• `outgoing`: calls initiated by the authenticated user.<br>• `missed`: incoming calls where the user missed the call (`status=MISSED`). |
| `status` | string | No | `ringing`, `accepted`, `declined`, `cancelled`, `completed`, `busy`, `missed` | Filter by call status (case-insensitive). |
| `type` / `call_type` | string | No | `audio`, `video` | Filter by call medium (case-insensitive). |
| `filter` | string | No | `all`, `incoming`, `outgoing`, `missed`, `coach`, `user` | Convenient shortcut parameter for UI tabs (`filter=missed`, `filter=coach`, etc.). |
| `search` | string | No | text | Case-insensitive search on the counterpart's full name, email, or username. |
| `start_date` / `date_from` | string | No | `YYYY-MM-DD` | Filter calls occurring on or after this date. |
| `end_date` / `date_to` | string | No | `YYYY-MM-DD` | Filter calls occurring on or before this date. |
| `ordering` | string | No | `-started_at`, `started_at`, `-created_at`, `created_at`, `-duration`, `duration` | Sort order (default: `-started_at`). |

#### Response Payload Reference (200 OK)
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "b901fc3c-1b68-4a55-89b5-c0ee78be39cb",
      "conversation_id": "c393bc3c-c9de-4b68-80f0-c6517be6783d",
      "caller": {
        "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
        "email": "caller@example.com",
        "role": "user",
        "full_name": "Caller User",
        "avatar": null
      },
      "receiver": {
        "id": "78a2cb3c-1b68-4a55-89b5-c0ee78be39cb",
        "email": "coach@example.com",
        "role": "coach",
        "full_name": "Coach Hero",
        "avatar": "http://localhost:8000/media/avatars/coach.png"
      },
      "direction": "outgoing",
      "type": "VIDEO",
      "status": "COMPLETED",
      "channel_name": "call_b901fc3c1b684a5589b5c0ee78be39cb",
      "started_at": "2026-09-17T10:00:00Z",
      "ended_at": "2026-09-17T10:15:20Z",
      "duration_seconds": 920,
      "created_at": "2026-09-17T10:00:00Z"
    }
  ]
}
```

---

### `GET /api/v1/chat/calls/<uuid:id>/`

#### Description
Retrieve detailed information about a specific call. Accessible only by the caller or receiver of the call.

#### Auth
* Required (Authenticated, caller or receiver)

#### Response Payload Reference (200 OK)
```json
{
  "id": "b901fc3c-1b68-4a55-89b5-c0ee78be39cb",
  "conversation_id": "c393bc3c-c9de-4b68-80f0-c6517be6783d",
  "caller": {
    "id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
    "email": "caller@example.com",
    "role": "user",
    "full_name": "Caller User",
    "avatar": null
  },
    "receiver": {
      "id": "78a2cb3c-1b68-4a55-89b5-c0ee78be39cb",
      "email": "coach@example.com",
      "role": "coach",
      "full_name": "Coach Hero",
      "avatar": "http://localhost:8000/media/avatars/coach.png"
    },
    "direction": "outgoing",
    "type": "AUDIO",
  "status": "COMPLETED",
  "channel_name": "call_b901fc3c1b684a5589b5c0ee78be39cb",
  "started_at": "2026-09-17T10:00:00Z",
  "ended_at": "2026-09-17T10:05:30Z",
  "duration_seconds": 330,
  "created_at": "2026-09-17T10:00:00Z"
}
```

---

### `GET /api/v1/chat/online-friends/`

#### Description
Retrieves a list of online friends with profile info for the authenticated user based on real-time presence caching.

#### Auth
* Required (Authenticated)

#### Response Payload Reference (200 OK)
```json
{
  "online_friends": [
    {
      "id": "b901fc3c-1b68-4a55-89b5-c0ee78be39cb",
      "email": "friend1@example.com",
      "role": "user",
      "profile_data": {
        "full_name": "Jane Doe",
        "avatar": "http://localhost:8000/media/avatars/user.png",
        "bio": "Living life to the fullest."
      }
    },
    {
      "id": "c802fa2d-2c79-4b66-99c6-d1ff89cf40dc",
      "email": "coach@example.com",
      "role": "coach",
      "profile_data": {
        "full_name": "Coach Hero",
        "avatar": "http://localhost:8000/media/avatars/coach.png",
        "bio": "Certified relationship coach."
      }
    }
  ]
}
```

---

## 2. Real-Time Calling & WebSocket Protocol

### Connection
Clients connect to any of the following WebSocket URLs:
```text
ws://<host>:<port>/ws/call/?token=<jwt_access_token>
ws://<host>:<port>/ws/connect/?token=<jwt_access_token>
ws://<host>:<port>/ws/chat/?token=<jwt_access_token>
```
- **Authentication**: JWT token passed in the `token` query string parameter.
- **Close Code 4001**: If token is invalid or missing.
- **Connected Confirmation**:
  ```json
  {
    "event": "connected",
    "data": {
      "user_id": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
      "status": "online"
    }
  }
  ```

---

### Calling Sequence & Event Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Caller as Caller Client
    participant WS as WebSocket Gateway
    actor Callee as Callee Client
    participant Agora as Agora RTC Engine

    Caller->>WS: call:start {receiver_id, type: "AUDIO"|"VIDEO"}
    WS-->>Caller: call:initiated {call_id, receiver, type, started_at}
    WS-->>Callee: call:incoming {call_id, caller, type, started_at}

    alt Callee Accepts Call
        Callee->>WS: call:accept {call_id}
        WS-->>Caller: call:accepted {call_id, channel_name, agora_app_id, token, uid, caller, receiver}
        WS-->>Callee: call:accepted {call_id, channel_name, agora_app_id, token, uid, caller, receiver}
        Caller->>Agora: Join channel with token & uid
        Callee->>Agora: Join channel with token & uid
        Note over Caller,Callee: Real-time Audio/Video Streaming
        Caller->>WS: call:end {call_id}
        WS-->>Caller: call:ended {call_id, status: "COMPLETED", duration_seconds}
        WS-->>Callee: call:ended {call_id, status: "COMPLETED", duration_seconds}
    else Callee Rejects Call
        Callee->>WS: call:reject {call_id, reason: "busy"}
        WS-->>Caller: call:rejected {call_id, reason: "busy", status: "DECLINED"}
        WS-->>Callee: call:rejected {call_id, reason: "busy", status: "DECLINED"}
    else Caller Cancels Before Answer
        Caller->>WS: call:cancel {call_id}
        WS-->>Callee: call:cancelled {call_id, reason: "cancelled_by_caller", status: "CANCELLED"}
        WS-->>Caller: call:cancelled {call_id, reason: "cancelled_by_caller", status: "CANCELLED"}
    end
```

---

### WebSocket Event Specifications

#### 1. Initiate Call (`call:start`)
- **Client to Server**:
  ```json
  {
    "event": "call:start",
    "data": {
      "receiver_id": "78a2cb3c-1b68-4a55-89b5-c0ee78be39cb",
      "type": "AUDIO",
      "conversation_id": "optional_uuid"
    }
  }
  ```
- **Server to Caller (`call:initiated`)**:
  ```json
  {
    "event": "call:initiated",
    "data": {
      "call_id": "b901fc3c-1b68-4a55-89b5-c0ee78be39cb",
      "conversation_id": "c393bc3c-c9de-4b68-80f0-c6517be6783d",
      "type": "AUDIO",
      "status": "RINGING",
      "caller": { "id": "...", "email": "caller@example.com", "full_name": "Caller", "avatar": null, "role": "user" },
      "receiver": { "id": "...", "email": "coach@example.com", "full_name": "Coach", "avatar": null, "role": "coach" },
      "started_at": "2026-09-17T10:00:00Z"
    }
  }
  ```
- **Server to Callee (`call:incoming`)**:
  ```json
  {
    "event": "call:incoming",
    "data": {
      "call_id": "b901fc3c-1b68-4a55-89b5-c0ee78be39cb",
      "conversation_id": "c393bc3c-c9de-4b68-80f0-c6517be6783d",
      "type": "AUDIO",
      "status": "RINGING",
      "caller": { "id": "...", "email": "caller@example.com", "full_name": "Caller", "avatar": null, "role": "user" },
      "receiver": { "id": "...", "email": "coach@example.com", "full_name": "Coach", "avatar": null, "role": "coach" },
      "started_at": "2026-09-17T10:00:00Z"
    }
  }
  ```

#### 2. Accept Call (`call:accept`)
- **Callee to Server**:
  ```json
  {
    "event": "call:accept",
    "data": {
      "call_id": "b901fc3c-1b68-4a55-89b5-c0ee78be39cb"
    }
  }
  ```
- **Server to Both Caller and Callee (`call:accepted`)**:
  ```json
  {
    "event": "call:accepted",
    "data": {
      "call_id": "b901fc3c-1b68-4a55-89b5-c0ee78be39cb",
      "conversation_id": "c393bc3c-c9de-4b68-80f0-c6517be6783d",
      "channel_name": "call_b901fc3c1b684a5589b5c0ee78be39cb",
      "agora_app_id": "00000000000000000000000000000000",
      "token": "007eJxTYJj9...",
      "uid": 7281928,
      "role": "publisher",
      "type": "AUDIO",
      "status": "ACCEPTED",
      "caller": { ... },
      "receiver": { ... },
      "accepted_at": "2026-09-17T10:00:05Z"
    }
  }
  ```

#### 3. Reject Call (`call:reject`)
- **Callee to Server**:
  ```json
  {
    "event": "call:reject",
    "data": {
      "call_id": "b901fc3c-1b68-4a55-89b5-c0ee78be39cb",
      "reason": "busy"
    }
  }
  ```
- **Server to Both Caller and Callee (`call:rejected`)**:
  ```json
  {
    "event": "call:rejected",
    "data": {
      "call_id": "b901fc3c-1b68-4a55-89b5-c0ee78be39cb",
      "reason": "busy",
      "status": "DECLINED",
      "ended_at": "2026-09-17T10:00:08Z"
    }
  }
  ```

#### 4. Cancel Call (`call:cancel`)
- **Caller to Server**:
  ```json
  {
    "event": "call:cancel",
    "data": {
      "call_id": "b901fc3c-1b68-4a55-89b5-c0ee78be39cb"
    }
  }
  ```
- **Server to Both Caller and Callee (`call:cancelled`)**:
  ```json
  {
    "event": "call:cancelled",
    "data": {
      "call_id": "b901fc3c-1b68-4a55-89b5-c0ee78be39cb",
      "reason": "cancelled_by_caller",
      "status": "CANCELLED",
      "ended_at": "2026-09-17T10:00:10Z"
    }
  }
  ```

#### 5. End Call (`call:end`)
- **Either Participant to Server**:
  ```json
  {
    "event": "call:end",
    "data": {
      "call_id": "b901fc3c-1b68-4a55-89b5-c0ee78be39cb"
    }
  }
  ```
- **Server to Both Caller and Callee (`call:ended`)**:
  ```json
  {
    "event": "call:ended",
    "data": {
      "call_id": "b901fc3c-1b68-4a55-89b5-c0ee78be39cb",
      "ended_by": "e2c8846c-c9de-4b68-80f0-c6517be6783d",
      "status": "COMPLETED",
      "started_at": "2026-09-17T10:00:00Z",
      "ended_at": "2026-09-17T10:15:30Z",
      "duration_seconds": 930
    }
  }
  ```

#### 6. Callee Busy Event (`call:busy`)
- If the receiver is already engaged in an active or ringing call when `call:start` is sent:
  ```json
  {
    "event": "call:busy",
    "data": {
      "receiver_id": "78a2cb3c-1b68-4a55-89b5-c0ee78be39cb",
      "message": "User is currently busy in another call."
    }
  }
  ```

#### 7. Presence Heartbeat (`heartbeat`)
- **Client to Server**:
  ```json
  {
    "action": "heartbeat"
  }
  ```
- **Server to Client (`heartbeat_ack`)**:
  ```json
  {
    "event": "heartbeat_ack",
    "data": {
      "status": "ok"
    }
  }
  ```

---

## Coach "Free" Messaging Toggle

### `GET /api/v1/chat/conversations/<uuid:conversation_id>/`
Retrieves metadata for a single conversation (`ConversationSerializer`), including `is_free_for_seeker` and `free_toggled_at`.

### `POST /api/v1/chat/conversations/<uuid:conversation_id>/toggle-free/`
*(Also `POST /api/v1/chat/conversations/toggle-free/` with `{"recipient_id": "..."}`)*

#### Description
Allows a **Coach** to activate or deactivate free replies for the Help Seeker in a conversation (for rescheduling, cancellations, etc.). When `is_free_for_seeker` is `true`, seeker replies skip `TextAuthorization` & pay-per-text charges and a `conversation_free_toggled` WebSocket event updates both clients in real time.

#### Request Body (all optional on `/<conversation_id>/toggle-free/`)
```json
{
  "is_free": true
}
```

#### Response (`200 OK`)
Returns the updated `ConversationSerializer` payload with `"is_free_for_seeker": true|false`.

---

## Related Tests
* [apps/chat/tests.py](file:///home/mahmud/Projects/coach_pearl/apps/chat/tests.py)
