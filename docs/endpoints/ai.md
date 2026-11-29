# AI Control Panel API Endpoints

This document specifies the endpoints for managing the AI Control Panel, including AI Personality and Tones, Quick Settings, Daily Wisdom Source management, Milestone Days, and AI Stats.

All AI management endpoints require authentication by an **Admin** user (JWT token with admin privileges).

---

## 1. Retrieve AI Stats Cards

Retrieve aggregate metric cards shown at the top of the AI Control Panel (`AI Triggers Today`, `Success Rate`, `Active Rules`, `Average Response Time`).

* **Method:** `GET`
* **URL:** `/api/v1/ai/stats/`
* **Authentication:** Required (Admin)
* **Headers:** `Authorization: Bearer <access_token>`

### Success Response (200 OK)
```json
{
  "ai_triggers_today": 1432,
  "success_rate": "85%",
  "success_rate_raw": 85.0,
  "active_rules": 24,
  "average_response_time": "1.2s",
  "average_response_time_raw": 1.2
}
```

---

## 2. AI Personality and Tone Settings

Manage tone, empathy level, and custom AI instructions.

### 2.1 Get Personality Settings
* **Method:** `GET`
* **URL:** `/api/v1/ai/settings/personality/`
* **Authentication:** Required (Admin)
* **Headers:** `Authorization: Bearer <access_token>`

#### Success Response (200 OK)
```json
{
  "tone": "Empathetic",
  "empathy_level": 80,
  "custom_instructions": "Provide compassionate and supportive advice.",
  "updated_at": "2026-09-15T08:26:00Z"
}
```

### 2.2 Update Personality Settings
* **Method:** `PATCH` / `PUT`
* **URL:** `/api/v1/ai/settings/personality/`
* **Authentication:** Required (Admin)
* **Headers:**
  * `Authorization: Bearer <access_token>`
  * `Content-Type: application/json`

#### Request Body
```json
{
  "tone": "Direct",
  "empathy_level": 60,
  "custom_instructions": "Focus on actionable daily routines."
}
```

#### Success Response (200 OK)
```json
{
  "tone": "Direct",
  "empathy_level": 60,
  "custom_instructions": "Focus on actionable daily routines.",
  "updated_at": "2026-09-15T08:27:00Z"
}
```

---

## 3. Quick Settings

Manage system automation toggles and Daily Wisdom source production mode.

### 3.1 Get Quick Settings
* **Method:** `GET`
* **URL:** `/api/v1/ai/settings/quick/`
* **Authentication:** Required (Admin)
* **Headers:** `Authorization: Bearer <access_token>`

#### Success Response (200 OK)
```json
{
  "daily_wisdom": true,
  "follow_up_milestone_messages": true,
  "emotional_detection": true,
  "daily_wisdom_source": "MANUAL",
  "updated_at": "2026-09-15T08:26:00Z"
}
```

### 3.2 Update Quick Settings
* **Method:** `PATCH` / `PUT`
* **URL:** `/api/v1/ai/settings/quick/`
* **Authentication:** Required (Admin)
* **Headers:**
  * `Authorization: Bearer <access_token>`
  * `Content-Type: application/json`

#### Request Body
```json
{
  "daily_wisdom": true,
  "follow_up_milestone_messages": true,
  "emotional_detection": true,
  "daily_wisdom_source": "AI_MODE"
}
```

#### Success Response (200 OK)
```json
{
  "daily_wisdom": true,
  "follow_up_milestone_messages": true,
  "emotional_detection": true,
  "daily_wisdom_source": "AI_MODE",
  "updated_at": "2026-09-15T08:28:00Z"
}
```

---

## 4. Daily Wisdom Source (Manual Quotes)

Manage manually configured quotes for specific calendar dates.

### 4.1 List Daily Wisdom Quotes
* **Method:** `GET`
* **URL:** `/api/v1/ai/daily-wisdom/`
* **Authentication:** Required (Admin)
* **Query Parameters:**
  * `page` (optional, default: `1`)
  * `page_size` (optional, default: `10`, max: `100`)

#### Success Response (200 OK)
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "e7b0a701-a20c-4394-a15d-83f15d2a3f91",
      "date": "2026-06-26",
      "quote": "Begin where you are. Use what you have. Do what you can.",
      "created_at": "2026-06-26T00:00:00Z",
      "updated_at": "2026-06-26T00:00:00Z"
    }
  ]
}
```

### 4.2 Create or Update Daily Wisdom Quote
* **Method:** `POST`
* **URL:** `/api/v1/ai/daily-wisdom/`
* **Authentication:** Required (Admin)
* **Headers:**
  * `Authorization: Bearer <access_token>`
  * `Content-Type: application/json`

#### Request Body
```json
{
  "date": "2026-06-26",
  "quote": "Begin where you are. Use what you have. Do what you can."
}
```

#### Success Response (201 Created)
```json
{
  "id": "e7b0a701-a20c-4394-a15d-83f15d2a3f91",
  "date": "2026-06-26",
  "quote": "Begin where you are. Use what you have. Do what you can.",
  "created_at": "2026-06-26T08:00:00Z",
  "updated_at": "2026-06-26T08:00:00Z"
}
```

### 4.3 Delete Daily Wisdom Quote
* **Method:** `DELETE`
* **URL:** `/api/v1/ai/daily-wisdom/<uuid:id>/`
* **Authentication:** Required (Admin)

#### Success Response (200 OK)
```json
{
  "message": "Daily wisdom quote deleted successfully."
}
```

---

## 5. Milestone Days

Configure milestone days and motivational quotes (e.g. Day 3, Day 7, Day 14, Day 30, Day 60, Day 90).

### 5.1 List Milestone Days
* **Method:** `GET`
* **URL:** `/api/v1/ai/milestones/`
* **Authentication:** Required (Admin)
* **Query Parameters:**
  * `page` (optional, default: `1`)
  * `page_size` (optional, default: `10`, max: `100`)

#### Success Response (200 OK)
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "97e68c8b-ff41-4874-a690-34907a3c306d",
      "day": 3,
      "quote": "Three days of progress is a huge achievement.",
      "created_at": "2026-06-26T08:00:00Z",
      "updated_at": "2026-06-26T08:00:00Z"
    }
  ]
}
```

### 5.2 Create or Update Milestone Day
* **Method:** `POST`
* **URL:** `/api/v1/ai/milestones/`
* **Authentication:** Required (Admin)
* **Headers:**
  * `Authorization: Bearer <access_token>`
  * `Content-Type: application/json`

#### Request Body
```json
{
  "day": 3,
  "quote": "Three days of progress is a huge achievement."
}
```

#### Success Response (201 Created)
```json
{
  "id": "97e68c8b-ff41-4874-a690-34907a3c306d",
  "day": 3,
  "quote": "Three days of progress is a huge achievement.",
  "created_at": "2026-06-26T08:00:00Z",
  "updated_at": "2026-06-26T08:00:00Z"
}
```

### 5.3 Delete Milestone Day
* **Method:** `DELETE`
* **URL:** `/api/v1/ai/milestones/<uuid:id>/`
* **Authentication:** Required (Admin)

#### Success Response (200 OK)
```json
{
  "message": "Milestone day quote deleted successfully."
}
```

---

## 6. AI Control Panel Consolidated Overview

Retrieve full dashboard state (stats, personality settings, quick settings, recent daily quotes, milestone days) in a single request.

* **Method:** `GET`
* **URL:** `/api/v1/ai/control-panel/`
* **Authentication:** Required (Admin)

#### Success Response (200 OK)
```json
{
  "stats": {
    "ai_triggers_today": 1432,
    "success_rate": "85%",
    "success_rate_raw": 85.0,
    "active_rules": 24,
    "average_response_time": "1.2s",
    "average_response_time_raw": 1.2
  },
  "personality_settings": {
    "tone": "Empathetic",
    "empathy_level": 80,
    "custom_instructions": "",
    "updated_at": "2026-09-15T08:26:00Z"
  },
  "quick_settings": {
    "daily_wisdom": true,
    "follow_up_milestone_messages": true,
    "emotional_detection": true,
    "daily_wisdom_source": "MANUAL",
    "updated_at": "2026-09-15T08:26:00Z"
  },
  "daily_wisdom_quotes": [
    {
      "id": "e7b0a701-a20c-4394-a15d-83f15d2a3f91",
      "date": "2026-06-26",
      "quote": "Begin where you are. Use what you have. Do what you can.",
      "created_at": "2026-06-26T00:00:00Z",
      "updated_at": "2026-06-26T00:00:00Z"
    }
  ],
  "milestone_days": [
    {
      "id": "97e68c8b-ff41-4874-a690-34907a3c306d",
      "day": 3,
      "quote": "Three days of progress is a huge achievement.",
      "created_at": "2026-06-26T08:00:00Z",
      "updated_at": "2026-06-26T08:00:00Z"
    }
  ]
}
```

---

## 7. Log AI Trigger

Record an AI execution log for metrics and audit tracking.

* **Method:** `POST`
* **URL:** `/api/v1/ai/triggers/`
* **Authentication:** Required (Admin)

#### Request Body
```json
{
  "trigger_type": "emotional_detection",
  "is_success": true,
  "response_time_seconds": 1.25,
  "metadata": {
    "detected_sentiment": "anxious"
  }
}
```

#### Success Response (201 Created)
```json
{
  "id": "a9314751-df54-4fec-be10-6c9274296dbf",
  "user": "58e1c6e1-255d-45bf-9311-b06fc8ef9ea2",
  "trigger_type": "emotional_detection",
  "is_success": true,
  "response_time_seconds": 1.25,
  "metadata": {
    "detected_sentiment": "anxious"
  },
  "created_at": "2026-09-15T08:28:00Z"
}
```

---

## 8. AI Reports

View and manage AI-generated reports triggered when inappropriate behavior or policy infractions are detected on posts, comments, or chat messages.

### 8.1 List AI Reports
* **Method:** `GET`
* **URL:** `/api/v1/ai/reports/`
* **Authentication:** Required (Admin)
* **Query Parameters:**
  * `page` (optional, default: `1`)
  * `page_size` (optional, default: `10`, max: `100`)
  * `user_type` (optional, choices: `user`, `coach`)
  * `is_resolved` (optional, boolean: `true` / `false`)
  * `search` (optional, text search in message, email, username, full name)

#### Success Response (200 OK)
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "3bb8cf82-a0b2-4d08-a53d-d42ec2e99f91",
      "user_id": "58e1c6e1-255d-45bf-9311-b06fc8ef9ea2",
      "user_email": "member@example.com",
      "profile_name": "John Doe",
      "avatar": "https://avatar.url/john.jpg",
      "user_type": "user",
      "message": "Profanity detected in group post #102.",
      "reported_item_type": "post",
      "reported_item_id": "102",
      "is_resolved": false,
      "created_at": "2026-09-15T08:45:00Z",
      "updated_at": "2026-09-15T08:45:00Z"
    }
  ]
}
```

### 8.2 Create AI Report
* **Method:** `POST`
* **URL:** `/api/v1/ai/reports/`
* **Authentication:** Required (Admin)
* **Headers:**
  * `Authorization: Bearer <access_token>`
  * `Content-Type: application/json`

#### Request Body
```json
{
  "user": "58e1c6e1-255d-45bf-9311-b06fc8ef9ea2",
  "user_type": "user",
  "message": "Inappropriate content in group post #102.",
  "reported_item_type": "post",
  "reported_item_id": "102"
}
```

#### Success Response (201 Created)
```json
{
  "id": "3bb8cf82-a0b2-4d08-a53d-d42ec2e99f91",
  "user_id": "58e1c6e1-255d-45bf-9311-b06fc8ef9ea2",
  "user_email": "member@example.com",
  "profile_name": "John Doe",
  "avatar": "https://avatar.url/john.jpg",
  "user_type": "user",
  "message": "Inappropriate content in group post #102.",
  "reported_item_type": "post",
  "reported_item_id": "102",
  "is_resolved": false,
  "created_at": "2026-09-15T08:45:00Z",
  "updated_at": "2026-09-15T08:45:00Z"
}
```

### 8.3 Get AI Report Detail
* **Method:** `GET`
* **URL:** `/api/v1/ai/reports/<uuid:id>/`
* **Authentication:** Required (Admin)

#### Success Response (200 OK)
```json
{
  "id": "3bb8cf82-a0b2-4d08-a53d-d42ec2e99f91",
  "user_id": "58e1c6e1-255d-45bf-9311-b06fc8ef9ea2",
  "user_email": "member@example.com",
  "profile_name": "John Doe",
  "avatar": "https://avatar.url/john.jpg",
  "user_type": "user",
  "message": "Inappropriate content in group post #102.",
  "reported_item_type": "post",
  "reported_item_id": "102",
  "is_resolved": false,
  "is_warned": false,
  "is_blocked": false,
  "created_at": "2026-09-15T08:45:00Z",
  "updated_at": "2026-09-15T08:45:00Z"
}
```

### 8.4 Update AI Report Resolution Status
* **Method:** `PATCH`
* **URL:** `/api/v1/ai/reports/<uuid:id>/`
* **Authentication:** Required (Admin)
* **Headers:**
  * `Authorization: Bearer <access_token>`
  * `Content-Type: application/json`

#### Request Body
```json
{
  "is_resolved": true
}
```

#### Success Response (200 OK)
```json
{
  "id": "3bb8cf82-a0b2-4d08-a53d-d42ec2e99f91",
  "user_id": "58e1c6e1-255d-45bf-9311-b06fc8ef9ea2",
  "user_email": "member@example.com",
  "profile_name": "John Doe",
  "avatar": "https://avatar.url/john.jpg",
  "user_type": "user",
  "message": "Inappropriate content in group post #102.",
  "reported_item_type": "post",
  "reported_item_id": "102",
  "is_resolved": true,
  "is_warned": false,
  "is_blocked": false,
  "created_at": "2026-09-15T08:45:00Z",
  "updated_at": "2026-09-15T08:50:00Z"
}
```

### 8.5 Resolve AI Report
* **Method:** `POST`
* **URL:** `/api/v1/ai/reports/<uuid:id>/resolve/`
* **Authentication:** Required (Admin)
* **Headers:**
  * `Authorization: Bearer <access_token>`
  * `Content-Type: application/json`

#### Request Body
```json
{
  "resolution_note": "User content removed and warning issued."
}
```

#### Success Response (200 OK)
```json
{
  "id": "3bb8cf82-a0b2-4d08-a53d-d42ec2e99f91",
  "user_id": "58e1c6e1-255d-45bf-9311-b06fc8ef9ea2",
  "user_email": "member@example.com",
  "profile_name": "John Doe",
  "avatar": "https://avatar.url/john.jpg",
  "user_type": "user",
  "message": "Inappropriate content in group post #102.",
  "reported_item_type": "post",
  "reported_item_id": "102",
  "is_resolved": true,
  "is_warned": false,
  "is_blocked": false,
  "resolution_note": "User content removed and warning issued.",
  "resolved_at": "2026-09-15T11:20:00Z",
  "created_at": "2026-09-15T08:45:00Z",
  "updated_at": "2026-09-15T11:20:00Z"
}
```

### 8.6 Send Warning Email to Reported User
* **Method:** `POST`
* **URL:** `/api/v1/ai/reports/<uuid:id>/warn/`
* **Authentication:** Required (Admin)
* **Query Parameters:**
  * `source` (optional): Set to `ai_reports` to automatically mark `is_warned=True` on all unresolved reports for this user.
* **Headers:**
  * `Authorization: Bearer <access_token>`
  * `Content-Type: application/json`

#### Request Body
```json
{
  "message": "Warning: Inappropriate content was detected on your account. Please review our community guidelines.",
  "subject": "Community Guidelines Warning - Coach Pearl"
}
```
*(Note: `subject` is optional and defaults to `"Account Policy Warning - Coach Pearl"`).*

#### Success Response (200 OK)
```json
{
  "message": "Warning email sent successfully to the user.",
  "recipient": "member@example.com",
  "subject": "Community Guidelines Warning - Coach Pearl"
}
```

### 8.7 Delete AI Report
* **Method:** `DELETE`
* **URL:** `/api/v1/ai/reports/<uuid:id>/`
* **Authentication:** Required (Admin)

#### Success Response (200 OK)
```json
{
  "message": "AI report deleted successfully."
}
```



