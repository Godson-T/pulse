<p align="center">
  <img src="app/static/images/pulse-symbol.svg" alt="Pulse" width="80" />
</p>

<h1 align="center">Pulse</h1>

<p align="center">
  Real-time, multi-room messaging over a single authenticated WebSocket connection.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/WebSockets-Real--time-555555" alt="WebSockets" />
  <img src="https://img.shields.io/badge/Status-In%20Development-orange" alt="Development status" />
</p>

<p align="center">
  <a href="#overview">Overview</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#getting-started">Getting Started</a> ·
  <a href="#api-reference">API Reference</a> ·
  <a href="#testing">Testing</a> ·
  <a href="#roadmap">Roadmap</a>
</p>

---

## Overview

Pulse is a real-time messaging application built with FastAPI, WebSockets and PostgreSQL.

Users can authenticate once, subscribe to multiple rooms and exchange messages through a single persistent WebSocket connection.

The backend manages connection lifecycles, room membership, message routing and failed connections. PostgreSQL provides persistent user storage, while room subscriptions are maintained in memory.

The project focuses on the engineering challenges of real-time communication, including asynchronous I/O, failure isolation, authentication and scalability.

> **Project status:** Active development. Multi-room messaging is implemented. Message persistence and distributed communication are planned.

## Features

### Real-time messaging

- Single WebSocket connection per browser tab.
- Multiple simultaneous room subscriptions.
- Dynamic room joining and leaving.
- Room-isolated message delivery.
- Server-generated timestamps and verified sender identities.
- Structured JSON event protocol.

### Authentication and authorization

- PostgreSQL-backed user registration and login.
- Argon2id password hashing.
- JWT-based authentication.
- First-frame WebSocket authentication.
- Server-side room membership validation.
- Token expiration enforcement for active and idle connections.

### Reliability

- Configurable connection lifecycle through asynchronous operations.
- Bounded broadcast send timeouts.
- Failed connection cleanup across multiple rooms.
- Duplicate subscription prevention.
- Room-specific disconnect notifications.
- Iterative processing of failure-generated events.
- Malformed JSON recovery.

### Frontend

- Responsive HTML, CSS and vanilla JavaScript.
- Multi-room navigation and subscription management.
- Room switching without reconnecting.
- Independent message buffers and drafts per room.
- Tab-scoped authentication sessions.
- Connection status and error indicators.

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python 3.12 |
| Backend | FastAPI |
| Real-time communication | WebSockets |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database driver | Psycopg 3 |
| Authentication | PyJWT |
| Password hashing | Argon2id |
| Validation | Pydantic |
| Concurrency | asyncio |
| Frontend | HTML, CSS, JavaScript |
| Testing | pytest, pytest-asyncio, TestClient |

## Architecture

```mermaid
flowchart TD
    Client["Browser Client"]

    Client -->|HTTP| API["FastAPI"]
    Client <-->|WebSocket /ws| WS["WebSocket Handler"]

    API --> Auth["Authentication Service"]
    Auth --> DB[(PostgreSQL)]
    Auth -->|JWT| Client

    WS --> Verify["Token and Identity Verification"]
    Verify --> DB

    WS --> Manager["Connection Manager"]

    Manager --> General["General"]
    Manager --> Random["Random"]
    Manager --> Tech["Tech"]
    Manager --> Projects["Projects"]
```

### Connection lifecycle

```mermaid
sequenceDiagram
    participant C as Client
    participant S as FastAPI
    participant D as PostgreSQL
    participant M as Connection Manager

    C->>S: POST /auth/login
    S->>D: Retrieve account
    D-->>S: User record
    S->>S: Verify password
    S-->>C: JWT access token

    C->>S: Connect to /ws
    S-->>C: Accept connection

    C->>S: Send JWT
    S->>S: Validate token
    S->>D: Retrieve user identity
    D-->>S: Verified username
    S-->>C: auth_ok

    C->>S: Join general
    S->>M: Register subscription
    M-->>C: Join event

    C->>S: Join tech
    S->>M: Register subscription
    M-->>C: Join event

    C->>S: Send message to tech
    S->>M: Validate membership and broadcast
    M-->>C: Message event

    C->>S: Disconnect
    S->>M: Remove all subscriptions
```

### Subscription management

Each room maintains a mapping between active WebSocket connections and authenticated usernames.

A single connection can belong to multiple rooms simultaneously.

```python
rooms = {
    "general": {
        socket_a: "jack",
        socket_b: "rose",
    },
    "tech": {
        socket_a: "jack",
        socket_c: "john",
    },
}
```

| Operation | Average time complexity |
|---|---|
| Room subscription | O(1) |
| Membership lookup | O(1) |
| Individual room removal | O(1) |
| Connection cleanup | O(R) |
| Single-event broadcast | O(M) |

- `R` represents the total number of rooms.
- `M` represents the number of recipients in the target room.

Broadcast complexity excludes network waiting time and additional failure-generated events.

The current implementation uses a room scan during connection cleanup because the room directory is bounded.

## Engineering Decisions

| Decision | Rationale |
|---|---|
| Single WebSocket connection | Reduces connection overhead when subscribing to multiple rooms |
| Independent authentication | Separates user identity verification from room membership |
| Nested dictionaries | Provides efficient membership lookup and removal |
| Synchronous membership operations | Keeps in-memory state changes free of unnecessary asynchronous calls |
| Worker-thread database lookups | Prevents synchronous account queries from blocking the event loop |
| FIFO event queue | Processes failure-generated events without recursive broadcasts |
| JWT-based receive deadline | Enforces token expiration on idle connections |
| Server-controlled identity | Prevents sender impersonation through client-supplied usernames |
| PostgreSQL | Provides relational integrity and a foundation for persistent messaging |

## Getting Started

### Prerequisites

- Python 3.12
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

**Windows PowerShell**

```powershell
.\.venv\Scripts\Activate.ps1
```

**Linux and macOS**

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
python -m pip check
```

### 4. Configure PostgreSQL

Open `psql` using a database administrator account.

```sql
CREATE ROLE pulse_user LOGIN;
\password pulse_user
CREATE DATABASE pulse_db OWNER pulse_user;
```

Use a dedicated application account with the permissions required to initialize and access the database schema.

### 5. Configure environment variables

Create a `.env` file in the location loaded by the application.

```dotenv
DATABASE_URL=postgresql://pulse_user:YOUR_PASSWORD@localhost:5432/pulse_db
JWT_SECRET=YOUR_SECRET_KEY
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

Generate a secure signing secret.

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Ensure the database URL matches the driver configuration in `database.py`.

> Never commit `.env` files, database credentials or JWT signing secrets.

### 6. Run the application

```bash
cd app
python -m uvicorn main:app --reload
```

| Resource | URL |
|---|---|
| Application | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |
| WebSocket | ws://localhost:8000/ws |

Run the application with a single worker while connection state is maintained in process memory.

## API Reference

### HTTP endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Serve the browser interface |
| GET | `/get_rooms` | Retrieve available rooms |
| POST | `/auth/register` | Register a new user |
| POST | `/auth/login` | Authenticate and obtain an access token |

### Authentication request

```json
{
  "username": "jack",
  "password": "example_password"
}
```

A successful login returns a JWT access token through the `access_token` field.

### Available rooms

```json
[
  "general",
  "random",
  "tech",
  "projects"
]
```

## WebSocket Protocol

### Connection

```text
ws://localhost:8000/ws
```

The client must send its JWT access token as a raw text frame within five seconds of establishing the connection.

The server verifies the token signature, expiration and associated user identity.

### Authentication acknowledgement

**Server → Client**

```json
{
  "type": "auth_ok",
  "username": "jack"
}
```

The connection is now authenticated and can remain active without joining a room.

### Join a room

**Client → Server**

```json
{
  "type": "join",
  "room": "general"
}
```

**Server → Room members**

```json
{
  "type": "join",
  "username": "jack",
  "room": "general",
  "sent_at": "2026-12-23T17:40:00+00:00"
}
```

The client can subscribe to additional rooms using the same connection.

### Send a message

**Client → Server**

```json
{
  "type": "message",
  "room": "general",
  "message": "Hello Pulse!"
}
```

**Server → Room members**

```json
{
  "type": "message",
  "username": "jack",
  "room": "general",
  "message": "Hello Pulse!",
  "sent_at": "2026-12-23T17:40:02+00:00"
}
```

The server validates room membership, removes surrounding whitespace and attaches the authenticated username and UTC timestamp.

### Leave a room

**Client → Server**

```json
{
  "type": "leave",
  "room": "general"
}
```

**Server → Remaining members and departing client**

```json
{
  "type": "leave",
  "username": "jack",
  "room": "general",
  "sent_at": "2026-12-23T17:40:05+00:00"
}
```

Leaving a room preserves the connection and any remaining subscriptions.

### Error handling

Recoverable validation errors produce a structured error event.

```json
{
  "type": "error",
  "message": "Not subscribed to this room"
}
```

| Condition | Response |
|---|---|
| Invalid JSON | `Invalid JSON` |
| Invalid JSON structure | `Expected a JSON object` |
| Unsupported event | `Unsupported event type` |
| Unknown room | `Enter a valid room` |
| Duplicate subscription | `user is already joined` |
| Missing room membership | `Not subscribed to this room` |
| Invalid message content | `Expected a non-empty string` |

Authentication failures, missing credentials and expired tokens result in WebSocket closure with code `1008`.

## Reliability and Failure Handling

The connection manager isolates failed recipients and removes their subscriptions across all rooms.

```mermaid
flowchart TD
    A["Broadcast event"] --> B["Snapshot recipients"]
    B --> C{"Still subscribed?"}

    C -->|No| H["Continue broadcasting"]
    C -->|Yes| D["Send with timeout"]

    D --> E{"Send failed?"}

    E -->|No| H
    E -->|Yes| F["Remove connection from all rooms"]

    F --> G["Queue room-specific leave events"]
    G --> I{"Send timeout?"}

    I -->|Yes| J["Attempt socket closure"]
    I -->|No| H

    J --> H
```

### Timeout policies

| Operation | Timeout |
|---|---|
| Initial JWT reception | 5 seconds |
| Individual broadcast send | 2 seconds |
| Socket closure after send timeout | 2 seconds |
| Authenticated event reception | Remaining JWT lifetime |

Failure-generated leave events are processed using a local FIFO queue.

```python
queue = deque([(room_id, message)])
```

This prevents recursive broadcast calls during cascading connection failures.

The queue is scoped to an individual broadcast operation. Global message ordering and per-connection backpressure isolation remain future improvements.

## Frontend Architecture

The frontend uses modular JavaScript and the browser's native WebSocket API.

| Module | Responsibility |
|---|---|
| `auth.js` | Registration, login, session storage and token expiration |
| `websocket.js` | Connection lifecycle, authentication and event transport |
| `rooms.js` | Room directory retrieval and selection |
| `main.js` | Application state, subscriptions and event routing |
| `ui.js` | Message rendering, forms and interface updates |

The client maintains independent state for each subscribed room, including recent events and unsent drafts.

Switching between subscribed rooms updates the active view without establishing another WebSocket connection.

Each room retains up to 500 recent events in browser memory. Reloading the page clears these buffers.

## Project Structure

```text
pulse/
├── app/
│   ├── auth/
│   ├── static/
│   │   ├── css/
│   │   ├── images/
│   │   └── js/
│   │       ├── auth.js
│   │       ├── main.js
│   │       ├── rooms.js
│   │       ├── ui.js
│   │       └── websocket.js
│   ├── templates/
│   │   └── index.html
│   ├── tests/
│   ├── database.py
│   ├── models.py
│   └── main.py
├── requirements.txt
└── README.md
```

## Testing

The test suite combines connection manager unit tests and WebSocket integration tests using pytest, asynchronous mocks and FastAPI's TestClient.

Configure the application environment and an isolated database before running tests.

```bash
cd app
python -m pytest tests/ -v
```

### Test coverage

| Category | Scenarios |
|---|---|
| Authentication | Valid, invalid, missing and expired JWTs |
| Connection lifecycle | Authentication without subscriptions and idle expiration |
| Subscriptions | Multiple rooms, duplicate joins and invalid rooms |
| Authorization | Membership validation and verified sender identity |
| Messaging | Message validation, routing and room isolation |
| Error recovery | Malformed JSON and invalid event handling |
| Failure handling | Send failures, timeouts and disconnected recipients |
| Cleanup | Multi-room removal and duplicate leave prevention |

Database integration, concurrent broadcast behavior and distributed messaging require additional testing.

## Current Limitations

| Limitation | Impact |
|---|---|
| In-memory subscriptions | Connection state is lost when the server restarts |
| Single-process architecture | Room events cannot propagate across independent workers |
| Temporary messages | Previous conversations cannot be retrieved after reconnecting |
| Sequential broadcasting | Slow recipients can increase delivery latency |
| Manual reconnection | Clients must restore subscriptions after connection loss |
| No durable acknowledgements | Delivery to every recipient cannot be guaranteed |
| No explicit message size limit | Additional resource protection is required |
| No rate limiting | Abuse prevention remains incomplete |

The current implementation is intended for development and controlled testing.

## Roadmap

### Implemented

- [x] Real-time WebSocket communication
- [x] PostgreSQL-backed user authentication
- [x] JWT verification and expiration handling
- [x] Room-based message isolation
- [x] Single WebSocket architecture
- [x] Multi-room subscriptions
- [x] Connection failure recovery and cleanup
- [x] Frontend multi-room integration
- [x] Automated unit and integration tests

### In progress

- [ ] Consolidate WebSocket integration tests
- [ ] Complete regression testing following endpoint migration

### Planned

| Milestone | Scope |
|---|---|
| Message persistence | Alembic migrations, room and message models, transactional storage and message history |
| Unread tracking | Per-user read state, unread counts and missed-message retrieval |
| Security hardening | Rate limiting, WebSocket origin validation and message size limits |
| Performance testing | Authenticated k6 workloads and baseline measurements |
| Infrastructure | Docker, Docker Compose and GitHub Actions |
| Connection recovery | Automatic reconnection, re-authentication and subscription restoration |
| Horizontal scaling | Redis Pub/Sub and multi-instance communication |
| Performance analysis | Comparative benchmarks, bottleneck analysis and architectural trade-offs |

## Performance Evaluation

Planned performance experiments will compare three deployment configurations.

1. Single FastAPI instance.
2. Multiple FastAPI instances without a shared message broker.
3. Multiple FastAPI instances using Redis Pub/Sub.

### Evaluation metrics

- Concurrent authenticated connections.
- Message throughput.
- End-to-end delivery latency (p50, p95 and p99).
- Message delivery success rate.
- Cross-instance delivery correctness.
- CPU and memory utilization.
- Connection failure and recovery behavior.

Workloads will be evaluated under comparable hardware, room distributions and message sizes.

Redis Pub/Sub is planned to enable cross-instance live message delivery. PostgreSQL will provide the foundation for durable message storage and recovery.

Performance results will be published after reproducible benchmarks are completed.

## Security

- Passwords are stored using Argon2id hashing.
- JWT signatures and expiration are validated server-side.
- Sender identities are derived from authenticated accounts.
- Room membership is enforced before message delivery.
- Sensitive configuration must remain outside version control.
- Network deployments require HTTPS and secure WebSocket connections (WSS).

The application has not undergone a production security audit.