# Accounts Endpoints

Back to index: [ENDPOINT_LIST.md](../ENDPOINT_LIST.md)

## Endpoint Inventory

- POST `/api/v1/accounts/login/`
- POST `/api/v1/accounts/logout/`
- POST `/api/v1/accounts/token/refresh/`
- POST `/api/v1/accounts/register/`
- POST `/api/v1/accounts/verify-email/`
- POST `/api/v1/accounts/password-reset/`
- POST `/api/v1/accounts/check-otp/`
- POST `/api/v1/accounts/password-reset-confirm/`
- POST `/api/v1/accounts/change-password/`
- GET  `/api/v1/accounts/profile/`
- GET  `/api/v1/accounts/profile/<uuid:pk>/`
- PATCH `/api/v1/accounts/profile/update/`
- POST `/api/v1/accounts/select-role/`

---

## POST /api/v1/accounts/register/

Description: Create a new user account and send a verification OTP to email.

Auth: Not required

Request JSON:

```json
{
  "email": "jane@example.com",
  "password": "strongpassword",
  "full_name": "Jane Example"
}
```

Success response (200):

```json
{ 
  "message": "Otp sent to your email",
  "dev_otp": "4821",
  "dev_bypass_otp": "1234"
}
```

Notes: The created user is set `is_active = False` until email verification. When `DEBUG=True`, `dev_otp` and `dev_bypass_otp` are returned in the response for convenience. In development mode, `1234` is accepted as a universal OTP for all OTP verification endpoints (`verify-email/`, `check-otp/`, `password-reset-confirm/`). Additionally, logging in with valid credentials in DEBUG mode automatically activates inactive users.

---

## POST /api/v1/accounts/verify-email/

Description: Verify user email using OTP sent during registration.

Auth: Not required

Request JSON:

```json
{
  "email": "jane@example.com",
  "otp": "123456"
}
```

Success response (200):

```json
{ "message": "Email jane@example.com successfully verified" }
```

Error responses:

- 400: Invalid OTP
```json
{ "error": "OTP is expired or already used" }
```
- 404: No user found
```json
{ "error": "User not found" }
```

---

## POST /api/v1/accounts/google-login/

Description: Verify a Google Sign-In `id_token` (or `access_token`), create/activate the user if needed, and issue JWT `access` and `refresh` tokens.

Auth: Not required

Request JSON:

```json
{
  "id_token": "<google_id_token>",
  "access_token": "<optional_google_access_token>"
}
```

Success response (200):

```json
{
  "access": "<access_token>",
  "refresh": "<refresh_token>",
  "is_new_user": false
}
```

Error responses:

- 400: Missing/invalid/unverified Google token, blocked user, or admin account

---

## POST /api/v1/accounts/login/

Description: Obtain JWT `access` and `refresh` tokens.

Auth: Not required

Request JSON:

```json
{
  "email": "jane@example.com",
  "password": "strongpassword"
}
```

Success response (200):

```json
{
  "refresh": "<refresh_token>",
  "access": "<access_token>"
}
```

Error examples:

- 401 / 400: Invalid credentials
```json
{ "detail": "No active account found with the given credentials" }
```
- 400 when account not active (OTP sent):
```json
{
  "detail": "Account is not active. An OTP has been sent to your email for verification.",
  "code": "EMAIL_NOT_VERIFIED"
}
```
- 400 when admin/staff user attempts login:
```json
{
  "detail": "Admin users cannot log in through this endpoint.",
  "code": "ADMIN_LOGIN_NOT_ALLOWED"
}
```

Curl example:

```bash
curl -X POST https://api.example.com/api/v1/accounts/login/ \
  -H "Content-Type: application/json" \
  -d '{"email":"jane@example.com","password":"strongpassword"}'
```

---

## POST /api/v1/accounts/token/refresh/

Description: Exchange `refresh` token for a new `access` token.

Auth: Not required (uses refresh token body)

Request JSON:

```json
{ "refresh": "<refresh_token>" }
```

Success response (200):

```json
{ "access": "<new_access_token>" }
```

---

## POST /api/v1/accounts/logout/

Description: Logout / revoke session tokens (implementation-specific).

Auth: Required (Bearer access token)

Header:

- `Authorization: Bearer <access_token>`

Success response (205):

```json
{ "message": "Successfully logged out" }
```

---

## POST /api/v1/accounts/password-reset/

Description: Send an OTP to the user's email to start password reset.

Auth: Not required

Request JSON:

```json
{ "email": "jane@example.com" }
```

Success (200):

```json
{ "message": "OTP sent to your email" }
```

Errors:

```json
{ "error": "User with this email does not exist" }
```

---

## POST /api/v1/accounts/check-otp/

Description: Validate an OTP without taking action.

Auth: Not required

Request JSON:

```json
{ "email": "jane@example.com", "otp": "123456" }
```

Success (200):

```json
{ "message": "OTP is valid" }
```

Error (400):

```json
{ "error": "OTP is invalid or expired" }
```

---

## POST /api/v1/accounts/password-reset-confirm/

Description: Confirm password reset using OTP and set a new password.

Auth: Not required

Request JSON:

```json
{
  "email": "jane@example.com",
  "otp": "123456",
  "new_password": "newstrongpassword"
}
```

Success (200):

```json
{ "message": "Password for jane@example.com successfully reset" }
```

---

## POST /api/v1/accounts/change-password/

Description: Change the current authenticated user's password.

Auth: Required

Header:

- `Authorization: Bearer <access_token>`

Request JSON:

```json
{
  "old_password": "currentpass",
  "new_password": "newpass",
  "confirm_password": "newpass"
}
```

Success (200):

```json
{ "message": "Password changed successfully" }
```

---

## GET /api/v1/accounts/profile/

Description: Return the authenticated user's profile information and statistics.

Auth: Required

Header:

- `Authorization: Bearer <access_token>`

Success (200) example (when user has role 'user'):

```json
{
  "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
  "email": "jane@example.com",
  "profile_data": {
    "full_name": "Jane Example",
    "role": "user",
    "avatar": "http://example.com/media/avatars/avatar.jpg",
    "bio": "Hello! I am Jane Example and I am looking for some support."
  },
  "profile_stats": {
    "posts": 5,
    "friends": 3,
    "followers": 12,
    "following": 8
  }
}
```

Notes: If the user's role is not `user`, `profile_data` will be `null`.

---

## GET /api/v1/accounts/profile/<uuid:pk>/

Description: Return a specific user's profile information and statistics by ID.

Auth: Required

Header:

- `Authorization: Bearer <access_token>`

Success (200) example: Returns a user object (same shape as GET profile above).

Error responses:

- 404: User not found
```json
{
  "error": "User not found"
}
```

---

## PATCH /api/v1/accounts/profile/update/

Description: Partially update the authenticated user's account fields (e.g. email).

Auth: Required

Request JSON (example):

```json
{
  "email": "jane_new@example.com"
}
```

Success (200): Returns updated user object (same shape as GET profile).

---

## POST /api/v1/accounts/select-role/

Description: Select a role (`user` or `coach`) for the authenticated user and automatically initialize the corresponding profile (`UserProfile` or `CoachProfile`). This role can only be set once.

Auth: Required

Header:

- `Authorization: Bearer <access_token>`

Request JSON:

```json
{
  "role": "user"
}
```

Success response (200):

```json
{
  "message": "Role 'user' selected successfully.",
  "role": "user"
}
```

Error responses:

- 400 Bad Request (Role already set):
```json
{
  "detail": "Role has already been set."
}
```

- 400 Bad Request (Invalid validation, e.g. invalid role option):
```json
{
  "role": [
    "\"invalid_role\" is not a valid choice."
  ]
}
```

- 500 Internal Server Error (Database transaction error):
```json
{
  "detail": "Failed to set role and create profile.",
  "error": "<error_message>"
}
```

Related tests:

- `apps/accounts/tests/test_select_role.py`
