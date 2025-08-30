# API Contracts - BeSafe AI Backend

This document defines the exact API contracts between frontend and backend to ensure synchronization.

## Authentication Endpoints

### POST /api/auth/register
**Request:**
```json
{
  "email": "user@example.com",
  "password": "securepassword",
  "display_name": "John Doe",
  "country": "Nigeria"
}
```

**Response:**
```json
{
  "message": "User registered successfully",
  "user_id": "uuid-string"
}
```

### POST /api/auth/login
**Request:**
```json
{
  "email": "user@example.com",
  "password": "securepassword"
}
```

**Response:**
```json
{
  "access_token": "jwt-token",
  "refresh_token": "jwt-refresh-token",
  "token_type": "bearer",
  "user": {
    "id": "uuid",
    "email": "user@example.com",
    "display_name": "John Doe",
    "country": "Nigeria",
    "is_verified": false,
    "created_at": "2024-01-01T00:00:00Z"
  }
}
```

### POST /api/auth/refresh
**Request:**
```json
{
  "refresh_token": "jwt-refresh-token"
}
```

**Response:**
```json
{
  "access_token": "new-jwt-token"
}
```

### GET /api/auth/me
**Headers:** `Authorization: Bearer <access_token>`

**Response:**
```json
{
  "id": "uuid",
  "email": "user@example.com",
  "display_name": "John Doe",
  "country": "Nigeria",
  "is_verified": false,
  "created_at": "2024-01-01T00:00:00Z"
}
```

## Plans Endpoints

### GET /api/plans
**Response:**
```json
[
  {
    "id": 1,
    "slug": "ng-basic",
    "name": "Basic",
    "currency": "NGN",
    "amount": 500000,
    "features": [
      "1 live session / month",
      "Chat with BeSafe",
      "Mood tracking",
      "Journal"
    ],
    "popular": false,
    "created_at": "2024-01-01T00:00:00Z"
  }
]
```

### GET /api/plans/{plan_id}
**Response:**
```json
{
  "id": 1,
  "slug": "ng-basic",
  "name": "Basic",
  "currency": "NGN",
  "amount": 500000,
  "features": ["1 live session / month", "Chat with BeSafe"],
  "popular": false,
  "created_at": "2024-01-01T00:00:00Z"
}
```

## Chat Endpoints

### POST /api/chat
**Headers:** `Authorization: Bearer <access_token>`

**Request:**
```json
{
  "message": "I'm feeling anxious today",
  "conversation_id": "uuid-optional"
}
```

**Response:**
```json
{
  "conversation_id": "uuid",
  "assistant_message": "I understand you're feeling anxious. Would you like to talk about what's contributing to these feelings?",
  "usage": {
    "prompt_tokens": 45,
    "completion_tokens": 23,
    "total_tokens": 68
  }
}
```

### GET /api/chat/stream
**Headers:** `Authorization: Bearer <access_token>`
**Query Params:** `message=string&conversation_id=uuid`

**Response:** Server-Sent Events stream
```
data: {"conversation_id": "uuid", "message_part": "I ", "finished": false}
data: {"conversation_id": "uuid", "message_part": "understand ", "finished": false}
data: {"conversation_id": "uuid", "message_part": "you're feeling anxious.", "finished": true}
```

## Journal Endpoints

### POST /api/journal
**Headers:** `Authorization: Bearer <access_token>`

**Request:**
```json
{
  "title": "Today's Reflection",
  "content": "Had a challenging day at work but managed to practice breathing exercises.",
  "mood": 6
}
```

**Response:**
```json
{
  "id": "uuid",
  "title": "Today's Reflection",
  "content": "Had a challenging day at work but managed to practice breathing exercises.",
  "mood": 6,
  "created_at": "2024-01-01T00:00:00Z"
}
```

### GET /api/journal
**Headers:** `Authorization: Bearer <access_token>`
**Query Params:** `limit=50` (optional)

**Response:**
```json
[
  {
    "id": "uuid",
    "title": "Today's Reflection",
    "content": "Had a challenging day...",
    "mood": 6,
    "created_at": "2024-01-01T00:00:00Z"
  }
]
```

### GET /api/journal/{entry_id}
**Headers:** `Authorization: Bearer <access_token>`

**Response:**
```json
{
  "id": "uuid",
  "title": "Today's Reflection",
  "content": "Had a challenging day at work but managed to practice breathing exercises.",
  "mood": 6,
  "created_at": "2024-01-01T00:00:00Z"
}
```

### DELETE /api/journal/{entry_id}
**Headers:** `Authorization: Bearer <access_token>`

**Response:**
```json
{
  "message": "Journal entry deleted successfully"
}
```

## Payment Endpoints

### POST /api/payments/checkout
**Headers:** `Authorization: Bearer <access_token>`

**Request:**
```json
{
  "plan_id": 1
}
```

**Response (Stripe - USD):**
```json
{
  "checkout_url": "https://checkout.stripe.com/pay/cs_...",
  "session_id": "cs_session_id"
}
```

**Response (Paystack - NGN):**
```json
{
  "checkout_url": "https://checkout.paystack.com/...",
  "reference": "paystack_reference"
}
```

### POST /api/payments/webhook/stripe
**Headers:** `stripe-signature: signature`
**Body:** Raw Stripe webhook payload

**Response:**
```json
{
  "status": "success"
}
```

### POST /api/payments/webhook/paystack
**Body:** Paystack webhook payload

**Response:**
```json
{
  "status": "success"
}
```

## Error Responses

All endpoints may return these error formats:

### 400 Bad Request
```json
{
  "detail": "Validation error message"
}
```

### 401 Unauthorized
```json
{
  "detail": "Could not validate credentials"
}
```

### 404 Not Found
```json
{
  "detail": "Resource not found"
}
```

### 500 Internal Server Error
```json
{
  "detail": "Internal server error",
  "error": "Specific error message"
}
```

## Rate Limiting

- Chat endpoints: 5 requests per 30 seconds per user
- Other endpoints: 100 requests per minute per user
- Exceeded limits return 429 status with retry-after header

## Authentication

All protected endpoints require:
```
Authorization: Bearer <jwt_access_token>
```

Tokens expire after 30 minutes. Use refresh token to get new access token.
