
# Pulse

A backend-focused real-time messaging application built with FastAPI, WebSockets, PostgreSQL and SQLAlchemy.

Pulse explores authenticated real-time communication, asynchronous connection management, database persistence and distributed systems through incremental development.

**Development status:** Phase 3 — Authentication and WebSocket reliability (in progress).

## Features

- Real-time bidirectional communication using WebSockets.
- Room-based messaging and message isolation.
- Four predefined rooms: General, Tech, Projects and Random.
- Permanent in-memory rooms that remain available when empty.
- PostgreSQL-backed user registration and login.
- Argon2id password hashing and verification.
- JWT-based authentication.
- First-message WebSocket authentication.
- Five-second WebSocket authentication timeout.
- Database-backed user identity verification.
- Server-verified usernames.
- Structured JSON chat, join, leave and error events.
- JWT expiration and room membership validation.
- Non-blocking database lookups using worker threads.
- WebSocket send timeouts and exception handling.
- Queue-based broadcasting using FIFO event processing.
- Automatic removal of failed connections.
- Duplicate leave notification prevention.
- Automated unit testing using pytest.

## Tech Stack

| Technology | Purpose |
|---|---|
| Python | Backend development |
| FastAPI | REST API and WebSocket framework |
| WebSockets | Real-time communication |
| PostgreSQL | Relational database |
| SQLAlchemy | ORM and transaction management |
| Pydantic | Request validation |
| Argon2id | Password hashing |
| PyJWT | JWT generation and verification |
| asyncio | Asynchronous operations |
| collections.deque | FIFO event processing |
| pytest | Automated testing |
| JavaScript | Client-side communication |
| HTML | Browser interface |

## Architecture

```mermaid
flowchart TD
    C[Browser Client] -->|Register / Login| API[FastAPI REST API]
    API --> AUTH[Authentication Service]
    AUTH --> DB[(PostgreSQL)]
    AUTH -->|JWT Access Token| C

    C -->|WebSocket Connection| WS[WebSocket Endpoint]
    WS --> R{Valid Room?}
    R -->|No| DENY[Reject Connection]
    R -->|Yes| V[JWT Authentication]
    V --> DB
    V --> M[Connection Manager]

    M --> G[General]
    M --> T[Tech]
    M --> P[Projects]
    M --> X[Random]
```

## Authentication Workflow

1. The user registers through the authentication API.
2. The password is hashed using Argon2id.
3. User information is stored in PostgreSQL.
4. The user logs in and receives a JWT access token.
5. The client establishes a WebSocket connection to a valid room.
6. The JWT is transmitted as the first WebSocket message.
7. The server validates the token and verifies the user's existence.
8. The authenticated connection is registered in the room.
9. A structured join event is broadcast to room members.
10. The user can send and receive messages.

Unauthenticated connections cannot join chat rooms.

The server retrieves usernames from the database instead of trusting client-supplied identities.

## Connection Management

Active WebSocket connections are maintained using nested Python dictionaries.

```python
rooms = {
    "general": {
        websocket_1: "alex",
        websocket_2: "john"
    },
    "tech": {},
    "projects": {},
    "random": {}
}
```

Each room maintains its own connections.

Unlike the initial dynamic-room architecture, the current implementation uses four fixed rooms.

Users cannot create arbitrary rooms, and empty rooms are not deleted.

### Disconnection Management

The `disconnect()` method returns:

- `True` when a connection is successfully removed.
- `False` when the connection is already absent or the room is invalid.

This allows the application to distinguish successful removal from repeated cleanup attempts and prevents duplicate leave notifications for the same connection.

Removing a connection from the dictionary does not automatically close its network connection.

## Queue-Based Broadcasting

Pulse uses `collections.deque` to process broadcast events iteratively without recursive broadcasting.

Every invocation of `broadcast()` initializes a local FIFO queue containing the original event.

```mermaid
flowchart TD
    A[Incoming Event] --> B[Initialize Queue]
    B --> C{Queue Empty?}
    C -->|Yes| Z[Finish]
    C -->|No| D[Pop Next Event]
    D --> E[Send to Room Connections]
    E --> F{Send Successful?}

    F -->|Yes| G[Continue to Next Connection]
    F -->|No| H[Retrieve Failed Username]
    H --> I[Remove Connection]
    I --> J{Removal Successful?}
    J -->|Yes| K[Append Leave Event]
    J -->|No| G
    K --> G
    G --> L{More Connections?}
    L -->|Yes| E
    L -->|No| C
```

When a connection fails:

1. The exception is caught.
2. The failed connection's username is retrieved.
3. The connection is removed from the room.
4. A leave event is appended to the queue if removal succeeds.
5. Broadcasting continues to the remaining connections.
6. Pending leave events are processed after the current event.

The current implementation handles:

- `WebSocketDisconnect`
- `asyncio.TimeoutError`
- `RuntimeError`
- `OSError`

Send timeouts trigger a best-effort attempt to close the failed WebSocket.

The queue avoids recursive broadcasting, but does not yet guarantee consistent ordering across concurrent broadcast calls.

Broadcast failure handling is implemented but still requires asynchronous testing.

## Getting Started

### Prerequisites

- Python 3.10+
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

If the requirements file is available:

```bash
pip install -r requirements.txt
```

Otherwise:

```bash
pip install fastapi "uvicorn[standard]" sqlalchemy psycopg2-binary python-dotenv "pwdlib[argon2]" PyJWT pytest
```

### 4. Configure PostgreSQL

Create a PostgreSQL database named `pulse_db` and a dedicated application role named `pulse_user`.

Configure the necessary database permissions.

### 5. Configure environment variables

Create a `.env` file in the location loaded by the backend configuration.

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

Never commit credentials or secret keys to version control.

### 6. Run the application

From the repository root:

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
| GET | `/` | Serve the browser interface |
| GET | `/get_rooms` | Retrieve all four fixed rooms |
| POST | `/auth/register` | Register a new user |
| POST | `/auth/login` | Authenticate and issue a JWT |
| WebSocket | `/ws/{room_id}` | Establish a room connection |

### Registration and Login

Example request body:

```json
{
    "username": "alex",
    "password": "example_password"
}
```

Use Swagger UI to inspect the current authentication request and response schemas.

### Available Rooms

```json
[
    "general",
    "random",
    "tech",
    "projects"
]
```

Invalid room IDs are rejected before WebSocket acceptance.

## WebSocket Usage

Log in through the authentication API and obtain a JWT access token.

Open the browser developer console:

```javascript
const ws = new WebSocket(
    "ws://localhost:8000/ws/general"
);

ws.onopen = () => {
    ws.send("YOUR_ACCESS_TOKEN");
};

ws.onmessage = (event) => {
    console.log(JSON.parse(event.data));
};

ws.onclose = (event) => {
    console.log("Connection closed:", event.code);
};
```

After observing the authenticated join event, send a JSON message:

```javascript
ws.send(JSON.stringify({
    message: "Hello Pulse"
}));
```

The first WebSocket message must contain the raw JWT.

Subsequent chat messages must contain a valid JSON object with a non-empty message string.

The `onopen` event confirms connection establishment, not successful authentication.

## WebSocket Event Protocol

### Chat Message

```json
{
    "type": "message",
    "username": "alex",
    "room": "general",
    "message": "Hello Pulse",
    "sent_at": "2026-12-07T10:00:00+00:00"
}
```

### Join Event

```json
{
    "type": "join",
    "username": "alex",
    "room": "general",
    "sent_at": "2026-12-07T10:00:00+00:00"
}
```

### Leave Event

```json
{
    "type": "leave",
    "username": "alex",
    "room": "general",
    "sent_at": "2026-12-07T10:05:00+00:00"
}
```

### Error Event

```json
{
    "type": "error",
    "message": "Expected a non-empty string"
}
```

| Event Type | Purpose |
|---|---|
| `message` | Display a chat message |
| `join` | Notify clients of a new connection |
| `leave` | Notify clients of a removed connection |
| `error` | Report invalid input |

Join and leave events currently represent individual connections. Deduplicated user presence across multiple browser tabs is planned.

## Security

The current authentication implementation includes:

- Argon2id password hashing.
- Environment-based secret management.
- JWT signature and expiration verification.
- Database-backed identity verification.
- WebSocket authentication timeout.
- Server-verified usernames.
- Room membership validation.
- Invalid room rejection.
- Incoming JSON and message validation.

Server-side username format validation and additional security regression tests are planned.

Production deployments should use HTTPS and secure WebSocket connections (`wss://`).

## Database Management

Pulse uses PostgreSQL and SQLAlchemy for user management.

Database sessions are created for individual operations and closed after use.

WebSocket user lookups execute in worker threads using `asyncio.to_thread()` to avoid blocking the asynchronous event loop.

Room membership is currently maintained in memory. Persistent rooms and message history will be implemented in Phase 4.

## Testing

Pulse uses pytest for automated testing.

### Run Tests

From the `app/` directory:

```bash
python -m pytest test/ -v
```

### Latest Test Results

**December 7, 2026**

```text
5 passed in 1.61s
```

| Test | Status |
|---|---|
| Fixed room initialization | Passed |
| Initially empty rooms | Passed |
| Invalid room disconnection | Passed |
| Successful disconnection | Passed |
| Repeated disconnection | Passed |
| Disconnection isolation between rooms | Passed |
| Broadcast failure isolation | Pending |
| Timeout handling | Pending |
| Duplicate leave notification prevention | Pending |
| JWT and WebSocket integration | Pending |
| Live member list verification | Pending |

Five test functions currently cover six basic behavioural scenarios.

Dummy Python objects are used to test dictionary-based connection management without requiring actual WebSocket connections.

Asynchronous broadcasting tests will use simulated WebSocket connections with `AsyncMock`.

The current tests import `main.py`, which initializes the database. Database-independent unit testing is a future improvement.

## Current Limitations

- Room membership is maintained in server memory.
- Message history is not persisted.
- Messaging is limited to a single server process.
- Concurrent broadcasts can interleave.
- Slow connections can delay other recipients during sequential broadcasting.
- RuntimeError and OSError remove failed connections without explicitly attempting network closure.
- Idle connections may continue receiving messages after JWT expiration.
- Deduplicated live member lists are pending.
- Browser registration and login integration is pending.
- Comprehensive asynchronous and integration testing is pending.
- Production deployment is pending.

## Roadmap

### Phase 1 — Basic WebSocket Communication

- [x] Establish WebSocket connections.
- [x] Support multiple connected clients.
- [x] Implement connection management.
- [x] Handle client disconnections.

### Phase 2 — Room-Based Messaging

- [x] Implement room-based connection management.
- [x] Implement room-specific broadcasting.
- [x] Implement room listing.
- [x] Support initial dynamic room management.

### Phase 2.5 — Code Cleanup

- [x] Improve dead connection handling.
- [x] Refactor URL structure.
- [x] Improve naming and code organization.

### Phase 3 — Authentication and Reliability (In Progress)

- [x] Configure PostgreSQL and database role.
- [x] Configure environment variables.
- [x] Verify database connectivity.
- [x] Implement the User model.
- [x] Implement registration and login with JWT.
- [x] Implement JWT-authenticated WebSocket connections.
- [x] Implement server-verified usernames.
- [x] Implement structured JSON messages.
- [x] Replace dynamic rooms with four fixed rooms.
- [x] Reject invalid room connections.
- [x] Implement membership validation.
- [x] Implement WebSocket send timeouts.
- [x] Handle broadcasting exceptions.
- [x] Implement queue-based broadcasting.
- [x] Implement duplicate leave notification prevention.
- [x] Implement basic connection manager unit tests.
- [ ] Test asynchronous broadcasting.
- [ ] Test failed connection removal and leave notifications.
- [ ] Implement server-verified live member lists.
- [ ] Deduplicate users connected through multiple tabs.
- [ ] Implement frontend registration and login.
- [ ] Complete frontend JWT and WebSocket integration.
- [ ] Verify username validation.
- [ ] Complete authentication integration tests.
- [ ] Release `v0.3-auth`.

### Phase 4 — Database Persistence

- [ ] Implement Room and Message models.
- [ ] Seed four permanent rooms.
- [ ] Implement database transactions.
- [ ] Persist messages before broadcasting.
- [ ] Load the latest 50 messages when joining a room.
- [ ] Retrieve rooms from PostgreSQL.
- [ ] Complete persistence tests.
- [ ] Release `v0.4-persistence`.

### Phase 5 — Notifications

- [ ] Track the last-read position per user and room.
- [ ] Calculate unread message counts.
- [ ] Retrieve missed messages.
- [ ] Implement unread message badges.
- [ ] Implement optional live notification updates.
- [ ] Complete notification tests.

### Phase 6 — Scalability

- [ ] Integrate Redis Pub/Sub.
- [ ] Synchronize communication across server instances.
- [ ] Improve broadcast ordering.
- [ ] Test multi-instance messaging.

### Phase 7 — Testing and Deployment

- [ ] Expand automated test coverage.
- [ ] Configure GitHub Actions.
- [ ] Create Dockerfile.
- [ ] Configure Docker Compose.
- [ ] Improve architecture documentation.
- [ ] Deploy the application.

### Phase 8 — Private Messaging and Administration

- [ ] Implement private messaging requests.
- [ ] Implement direct conversations.
- [ ] Implement optional role-based access control.
- [ ] Implement optional audit logging.

## Project Status

**Current phase:** Phase 3 — Authentication and Reliability

**Latest milestone:** Fixed-room architecture, queue-based broadcasting, disconnection management and basic automated testing.

**Next milestone:** Asynchronous broadcasting tests and server-verified live member lists.

Pulse is under active development as a backend engineering learning and portfolio project. It is not yet intended for production use.
