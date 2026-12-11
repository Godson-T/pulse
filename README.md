
<p align="center">
  <img src="app/static/images/pulse-symbol.svg" alt="Pulse" width="80" />
</p>

<h1 align="center">Pulse</h1>

<p align="center">
  Real-time messaging and notification service
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB" alt="Python" />
  <img src="https://img.shields.io/badge/FastAPI-009688" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL-4169E1" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/WebSockets-Real--time-555555" alt="WebSockets" />
  <img src="https://img.shields.io/badge/Status-In%20Development-orange" alt="Status" />
</p>

## Overview

Pulse is a backend-focused real-time messaging application built with FastAPI, WebSockets, PostgreSQL and SQLAlchemy.

The project explores authenticated communication, asynchronous connection management, message delivery, failure handling and distributed system architecture through incremental development.

**Current status:** Phase 3 — Authentication and Reliability, release candidate in progress.

## Features

### Real-time Communication

- Bidirectional WebSocket communication.
- Room-based messaging and isolation.
- Four predefined rooms: General, Random, Tech and Projects.
- Structured JSON message, join, leave and error events.
- Server-generated timestamps and verified usernames.

### Authentication and Security

- PostgreSQL-backed user registration and login.
- Argon2id password hashing.
- JWT-based authentication.
- First-message WebSocket authentication.
- Five-second server-side authentication timeout.
- Database-backed user identity verification.
- Room membership and incoming message validation.
- POST form submission fallback to prevent credentials appearing in URLs.

### Reliability

- Asynchronous connection management.
- Non-blocking database lookups using worker threads.
- WebSocket send timeouts.
- Iterative broadcasting using local FIFO queues.
- Failed connection cleanup.
- Duplicate leave notification prevention.
- Ten-second authentication HTTP request timeout.
- Stale HTTP response and WebSocket event protection.
- Manual connection recovery.

### Frontend

- Responsive HTML, CSS and vanilla JavaScript.
- Modular JavaScript architecture.
- Tab-scoped JWT session storage.
- Event-driven room directory fetching.
- Loading indicators and room transitions.
- Connection status and sound controls.
- Automatic WebSocket protocol selection for HTTP and HTTPS.

## Tech Stack

| Technology | Purpose |
|---|---|
| Python | Backend development |
| FastAPI | HTTP APIs and WebSockets |
| PostgreSQL | Relational database |
| SQLAlchemy | Object-relational mapping |
| Pydantic | Request validation |
| PyJWT | JWT authentication |
| Argon2id | Password hashing |
| asyncio | Asynchronous operations |
| JavaScript | Browser application logic |
| HTML and CSS | User interface |
| pytest | Automated testing |

## Architecture

```mermaid
flowchart TD
    C[Browser Client] -->|HTTP| API[FastAPI]
    API --> AUTH[Authentication Service]
    AUTH --> DB[(PostgreSQL)]
    AUTH -->|JWT| C

    C -->|WebSocket and JWT| WS[WebSocket Endpoint]
    WS --> V[Token and Identity Verification]
    V --> DB
    V --> M[Connection Manager]

    M --> G[General]
    M --> R[Random]
    M --> T[Tech]
    M --> P[Projects]
```

### Connection Management

Active connections are maintained using nested dictionaries.

```python
rooms = {
    "general": {
        websocket_1: "alex",
        websocket_2: "john"
    },
    "random": {},
    "tech": {},
    "projects": {}
}
```

Each WebSocket connection currently belongs to one room.

The connection manager handles message broadcasting, room isolation, failed connections and disconnection cleanup.

Broadcast events use a local FIFO queue to avoid recursive broadcasting when failed connections generate additional leave events.

## Frontend Architecture

| Module | Responsibility |
|---|---|
| main.js | Application state and event handling |
| auth.js | Authentication, session storage and HTTP timeouts |
| rooms.js | Room directory and local validation |
| websocket.js | WebSocket lifecycle and communication |
| ui.js | DOM rendering, transitions and sound |

The backend remains the single source of truth for available rooms.

Room information is fetched when needed and stored in JavaScript memory. Periodic polling has been removed to reduce unnecessary HTTP requests.

Authentication requests use AbortController to cancel requests that exceed ten seconds, including response-body reading.

## Getting Started

### Prerequisites

- Python 3.10 or later
- PostgreSQL
- Git

### 1. Clone the repository

```bash
git clone https://github.com/Godson-T/pulse.git
cd pulse
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux or macOS:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure PostgreSQL

Create a PostgreSQL database named `pulse_db` and a dedicated application role with the necessary database permissions.

### 5. Configure environment variables

Use `.env.example` as a reference and create a `.env` file in the location expected by the application.

```env
DATABASE_URL=postgresql://pulse_user:YOUR_PASSWORD@localhost:5432/pulse_db
JWT_SECRET=YOUR_SECRET_KEY
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

Generate a secure JWT secret:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Never commit credentials or secret keys.

### 6. Start the application

```bash
cd app
python -m uvicorn main:app --reload
```

| Resource | URL |
|---|---|
| Application | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Browser interface |
| GET | `/get_rooms` | Retrieve available rooms |
| POST | `/auth/register` | Register a user |
| POST | `/auth/login` | Authenticate and issue JWT |
| WebSocket | `/ws/{room_id}` | Connect to a room |

### Authentication Request

```json
{
  "username": "alex",
  "password": "example_password"
}
```

## WebSocket Protocol

The first message sent after establishing a WebSocket connection must contain the raw JWT access token.

After authentication, the client sends messages as JSON.

```json
{
  "message": "Hello Pulse!"
}
```

Example server response:

```json
{
  "type": "message",
  "username": "alex",
  "room": "general",
  "message": "Hello Pulse!",
  "sent_at": "2026-12-11T10:00:00+00:00"
}
```

### Supported Events

| Event | Description |
|---|---|
| message | Chat message |
| join | Connection joined a room |
| leave | Connection left a room |
| error | Invalid operation or input |

The server determines the sender's identity instead of trusting client-supplied usernames.

## Testing

Run the automated tests from the `app/` directory.

```bash
python -m pytest tests/ -v
```

### Latest Recorded Results

December 10, 2026:

```text
22 passed in 8.46s
```

| Test Category | Cases |
|---|---:|
| Connection manager unit tests | 10 |
| WebSocket integration tests | 12 |
| Total | 22 |

Coverage includes:

- Room initialization and isolation.
- Connection cleanup.
- Broadcast failure handling.
- WebSocket send timeouts.
- Invalid and expired authentication tokens.
- Verified sender identities.
- Multi-client messaging.
- Malformed JSON and invalid input.

Integration tests currently use mocked user lookups and simulated connections. Full database integration and production load testing remain pending.

### Manual Browser Testing

- Static asset loading.
- Login and room joining.
- Credential exposure prevention with JavaScript disabled.
- Authentication timeout using fault injection.
- Room directory failure and retry.
- Removal of periodic room polling.

Final regression testing is required before the Phase 3 release.

## Engineering Decisions

| Decision | Reason |
|---|---|
| PostgreSQL | Relational data integrity and transaction support |
| WebSockets | Bidirectional real-time communication |
| Argon2id | Secure password hashing |
| JWT | Token-based authentication |
| Event-driven room fetching | Avoid unnecessary periodic requests |
| Request timeouts | Prevent indefinitely pending authentication operations |
| Local FIFO broadcast queue | Avoid recursive failure broadcasting |

## Current Limitations

- Message history is not persisted.
- One room per WebSocket connection.
- Single-process connection management.
- Concurrent broadcasts may interleave.
- Slow clients may delay sequential broadcasting.
- Idle connections may continue receiving messages after JWT expiration.
- Authentication acknowledgement relies on matching join events.
- Automatic reconnection and reliable message retry are not yet implemented.
- Unique user presence across browser tabs is pending.
- Production security hardening and load testing remain pending.

Production deployment must use HTTPS and secure WebSocket connections (WSS).

## Roadmap

### Phase 1 — Basic WebSocket Communication

- [x] Establish WebSocket connections.
- [x] Support multiple clients.
- [x] Handle disconnections.

### Phase 2 — Room-Based Messaging

- [x] Room-specific broadcasting.
- [x] Room isolation.
- [x] Room directory.
- [x] Failed connection cleanup.

### Phase 3 — Authentication and Reliability

- [x] PostgreSQL user management.
- [x] Registration and login.
- [x] Argon2id password hashing.
- [x] JWT-authenticated WebSockets.
- [x] Server-verified usernames.
- [x] Structured event protocol.
- [x] Broadcast timeout handling.
- [x] Automated backend tests.
- [x] Modular frontend integration.
- [x] Authentication HTTP timeout.
- [x] Secure form submission fallback.
- [x] Event-driven room fetching.
- [x] Final regression testing.
- [ ] Release v0.3-auth.

### Phase 3.5 — Multi-Room Architecture

- [ ] Single authenticated WebSocket per browser tab.
- [ ] Multiple room subscriptions.
- [ ] Explicit authentication acknowledgement.
- [ ] Joined-room sidebar.
- [ ] Unique online user tracking.
- [ ] Room member lists.
- [ ] Improved offline feedback.
- [ ] Automatic reconnection.
- [ ] Restore subscriptions after reconnecting.
- [ ] Preserve unsent messages.
- [ ] Subscription and presence tests.

### Phase 4 — Message Persistence

- [ ] Room and Message database models.
- [ ] Database migrations.
- [ ] Transaction-based message persistence.
- [ ] Persist messages before broadcasting.
- [ ] Retrieve recent message history.
- [ ] Unique client message IDs.
- [ ] Server delivery acknowledgements.
- [ ] Database integration tests.

### Phase 4.1 — Reliable Message Delivery

- [ ] Pending outgoing message queue.
- [ ] Automatic retry after reconnection.
- [ ] Persistent duplicate prevention.
- [ ] Lost acknowledgement recovery.

### Phase 5 — Notifications

- [ ] Per-user room read state.
- [ ] Unread message counts.
- [ ] Missed message retrieval.
- [ ] Unread message badges.
- [ ] Live notification events.

### Phase 6 — Distributed Communication

- [ ] Redis Pub/Sub.
- [ ] Multi-instance messaging.
- [ ] Improved broadcast ordering.
- [ ] Scalability and load testing.

### Phase 7 — Production Engineering

- [ ] Docker and Docker Compose.
- [ ] CI/CD with GitHub Actions.
- [ ] Structured logging and monitoring.
- [ ] Security hardening.
- [ ] Production deployment.

## Project Status

Pulse is under active development.

The initial MVP aims to provide authenticated multi-room communication, persistent message history and unread notifications.

The application is not yet intended for production use.
