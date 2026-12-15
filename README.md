
<p align="center">
  <img src="app/static/images/pulse-symbol.svg" alt="Pulse" width="80" />
</p>

<h1 align="center">Pulse</h1>

<p align="center">
  Real-time messaging and notification service
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/WebSockets-Real--time-555555" alt="WebSockets" />
  <img src="https://img.shields.io/badge/Tests-39%20Passing-brightgreen" alt="Latest recorded test results" />
  <img src="https://img.shields.io/badge/Status-In%20Development-orange" alt="Status" />
</p>

## Overview

Pulse is a backend-focused real-time messaging application built with FastAPI, WebSockets, PostgreSQL and SQLAlchemy.

The project explores the engineering challenges involved in building reliable real-time systems, including connection lifecycle management, authentication, asynchronous communication, failure isolation, database persistence and horizontal scaling.

Architectural improvements are introduced incrementally and evaluated through automated testing and planned performance experiments.

**Latest release tag:** `v0.3-auth`

**Development status:** Phase 3.5 — Multi-room architecture

## Features

### Real-time communication

- Bidirectional WebSocket communication.
- Room-based messaging and isolation.
- Four predefined rooms: General, Random, Tech and Projects.
- Structured JSON events.
- Server-generated timestamps and verified sender identities.
- Multi-room subscription management at the connection-manager level.
- Duplicate subscription prevention.
- Room-aware broadcast event routing.

### Authentication and security

- PostgreSQL-backed user registration and login.
- Argon2id password hashing.
- JWT-based authentication.
- First-message WebSocket authentication.
- Five-second authentication timeout.
- Database-backed identity verification.
- Independent authentication through the new `/ws` endpoint.
- Explicit `auth_ok` acknowledgement.
- Idle connection expiration based on JWT lifetime.
- Server-side input and room membership validation.

### Reliability

- Asynchronous network operations.
- Synchronous in-memory subscription management.
- Database lookups offloaded to worker threads.
- Two-second WebSocket send timeout.
- All-room cleanup following handled broadcast failures.
- Room-specific leave notifications.
- Membership revalidation during broadcasting.
- Unified exception handling.
- Iterative FIFO event processing.
- Malformed JSON recovery.
- Automated unit and integration testing.

### Frontend

- Responsive HTML, CSS and vanilla JavaScript.
- Modular client-side architecture.
- Tab-scoped authentication storage.
- Event-driven room directory fetching.
- Authentication request cancellation.
- Connection status indicators.
- Automatic HTTP/HTTPS WebSocket protocol selection.

## Technology Stack

| Layer | Technology |
|---|---|
| Language | Python |
| Backend | FastAPI |
| Real-time transport | WebSockets |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database driver | Psycopg 3 |
| Validation | Pydantic |
| Authentication | PyJWT |
| Password hashing | Argon2id |
| Concurrency | asyncio |
| Frontend | HTML, CSS, JavaScript |
| Testing | pytest, pytest-asyncio, TestClient |

### Planned infrastructure

Redis, Docker, Docker Compose, GitHub Actions, Alembic and k6.

## Architecture

### Current architecture

```mermaid
flowchart TD
    Client[Browser Client] -->|HTTP| API[FastAPI]
    API --> Auth[Authentication Service]
    Auth --> DB[(PostgreSQL)]
    Auth -->|JWT| Client

    Client -->|WebSocket| Legacy[Existing Room Endpoint]
    Client -.->|Under Development| WS[Independent WebSocket Endpoint]

    Legacy --> Verify[Token and Identity Verification]
    WS --> Verify
    Verify --> DB

    Legacy --> Manager[Connection Manager]
    WS -.->|Planned Event Routing| Manager

    Manager --> General[General]
    Manager --> Random[Random]
    Manager --> Tech[Tech]
    Manager --> Projects[Projects]
```

The existing `/ws/{room_id}` endpoint remains functional while the new `/ws` endpoint is developed.

The new endpoint currently supports independent authentication, connection lifetime management and malformed JSON recovery. Room subscription and message routing are not yet integrated.

### Connection management

Room membership is represented using nested dictionaries.

```python
rooms = {
    "general": {
        socket_a: "jack",
        socket_b: "rose"
    },
    "tech": {
        socket_a: "jack",
        socket_c: "john"
    }
}
```

A single WebSocket can be registered in multiple rooms at the connection-manager level.

| Operation | Average Complexity |
|---|---|
| Room subscription | O(1) |
| Individual room removal | O(1) |
| All-room removal | O(R) |
| Single-event broadcast | O(M) |

`R` represents the total number of rooms.

`M` represents the number of recipients in the target room.

Broadcast complexity excludes network waiting time and additional failure-generated events.

A room scan is used for connection cleanup because the initial room directory is bounded. A reverse subscription index can be introduced if future benchmarks justify its additional memory and consistency requirements.

### Authentication lifecycle

```mermaid
sequenceDiagram
    participant C as Client
    participant S as FastAPI
    participant D as PostgreSQL

    C->>S: WebSocket connection
    S-->>C: Accept connection
    C->>S: Raw JWT
    S->>S: Verify signature and claims
    S->>D: Retrieve user identity
    D-->>S: Verified username
    S->>S: Verify token lifetime
    S-->>C: auth_ok
    Note over C,S: Authenticated without room membership
    S->>S: Wait for events within token lifetime
    S-->>C: Close with 1008 when token expires
```

JWT expiration is enforced during authentication and while waiting for incoming events on the new endpoint.

The remaining token lifetime determines the receive timeout, allowing idle connections to expire without requiring an additional background task.

### Broadcast failure handling

```mermaid
flowchart TD
    A[Broadcast event] --> B[Recipient snapshot]
    B --> C{Still subscribed?}
    C -->|No| H[Continue]
    C -->|Yes| D[Send with timeout]
    D --> E{Send failed?}
    E -->|No| H
    E -->|Yes| F[Remove socket from all rooms]
    F --> G[Queue room-specific leave events]
    G --> I{Timeout and subscriptions removed?}
    I -->|Yes| J[Attempt socket closure]
    I -->|No| H
    J --> H
```

The broadcast queue stores destination-room and event-payload pairs.

```python
queue = deque([(room_id, message)])
```

When a recipient fails, its subscriptions are removed from all rooms. Independent leave events are queued for the affected rooms.

This avoids recursive failure broadcasting and reduces duplicated cleanup logic.

The queue is local to each broadcast invocation. It does not provide global message ordering or per-connection backpressure isolation.

## Project Structure

```text
pulse/
├── app/
│   ├── auth/
│   ├── static/
│   │   ├── css/
│   │   ├── images/
│   │   └── js/
│   ├── templates/
│   ├── tests/
│   │   ├── test_connection_manager.py
│   │   ├── test_websocket.py
│   │   └── test_websocket_v2.py
│   ├── database.py
│   ├── models.py
│   └── main.py
├── requirements.txt
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.12 recommended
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
python -m pip check
```

### 4. Configure PostgreSQL

Create a PostgreSQL database named `pulse_db` and a dedicated application role with the required database permissions.

Avoid using a PostgreSQL superuser as the application database account.

### 5. Configure environment variables

Create a `.env` file in the location expected by the application.

```env
DATABASE_URL=postgresql://pulse_user:YOUR_PASSWORD@localhost:5432/pulse_db
JWT_SECRET=YOUR_SECRET_KEY
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

Generate a secure secret:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Never commit environment files containing credentials or secret keys.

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

## API Reference

### HTTP endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Browser interface |
| GET | `/get_rooms` | Retrieve available rooms |
| POST | `/auth/register` | Register a user |
| POST | `/auth/login` | Authenticate and obtain JWT |

### Authentication request

```json
{
  "username": "jack",
  "password": "example_password"
}
```

### WebSocket endpoints

| Endpoint | Status |
|---|---|
| `/ws/{room_id}` | Existing room-based protocol |
| `/ws` | Multi-room protocol under development |

### Independent WebSocket authentication

After establishing a connection to `/ws`, the client must send the raw JWT access token within five seconds.

Successful authentication:

```json
{
  "type": "auth_ok",
  "username": "jack"
}
```

Malformed JSON response:

```json
{
  "type": "error",
  "message": "Invalid JSON"
}
```

Authentication rejection and token expiration use WebSocket closure code `1008`.

Authentication does not automatically subscribe the connection to a room.

### Existing room-based messaging

The existing `/ws/{room_id}` endpoint accepts messages using the following format:

```json
{
  "message": "Hello Pulse!"
}
```

Example server event:

```json
{
  "type": "message",
  "username": "jack",
  "room": "general",
  "message": "Hello Pulse!",
  "sent_at": "2026-12-15T10:00:00+00:00"
}
```

### Event types

| Event | Purpose |
|---|---|
| `auth_ok` | Successful independent authentication |
| `message` | Chat message |
| `join` | Room subscription notification |
| `leave` | Room departure notification |
| `error` | Invalid input or operation |

Client-driven join, leave and message events for the new `/ws` endpoint remain under development.

## Testing

Configure the database and application environment variables before running tests.

From the repository root:

```bash
cd app
python -m pytest tests/ -v
```

### Latest recorded results

December 15, 2026:

```text
39 passed in 23.15s
```

| Test suite | Cases |
|---|---:|
| Connection manager unit tests | 20 |
| Existing WebSocket integration tests | 12 |
| Independent authentication tests | 7 |
| Total | 39 |

### Connection manager coverage

- Room initialization.
- Room membership validation.
- Duplicate subscription prevention.
- Multiple room subscriptions.
- Individual and all-room cleanup.
- Repeated disconnection.
- Broadcast room isolation.
- Broadcast failure handling.
- Multi-room leave-event routing.
- Multi-room timeout handling.

### Authentication coverage

- Successful authentication without room membership.
- Invalid JWT rejection.
- Nonexistent user rejection.
- Expired JWT rejection.
- Missing JWT timeout.
- Idle token expiration.
- Malformed JSON recovery.

### Test progression

| Milestone | Passing tests |
|---|---:|
| Authentication and reliability | 22 |
| Multi-room subscription management | 29 |
| Multi-room broadcast failure handling | 32 |
| Independent WebSocket authentication | 39 |

### Testing methodology

Tests use simulated WebSocket connections, mocked database user lookups and asynchronous fault injection.

Failure scenarios are reproduced using mock exceptions and deliberately delayed network operations.

This allows connection cleanup, timeout handling and event routing to be verified independently of actual network failures.

### Testing limitations

- Full database integration testing remains pending.
- End-to-end multi-room communication is not yet tested.
- Concurrent broadcast race conditions require additional testing.
- Timeout tests currently use real elapsed time.
- Production load and distributed communication tests remain pending.

Test execution times are not application performance benchmarks.

## Engineering Decisions

| Decision | Rationale |
|---|---|
| WebSockets | Persistent bidirectional communication |
| PostgreSQL | Relational integrity and transaction support |
| Argon2id | Password hashing |
| JWT | Signed token-based authentication |
| Nested dictionaries | Efficient membership lookup |
| Synchronous subscription management | In-memory operations require no asynchronous I/O |
| Worker-thread database lookups | Avoid blocking the event loop during synchronous database operations |
| Room-aware FIFO queue | Process failure-generated events without recursive broadcasts |
| O(R) connection cleanup | Reduce complexity for a bounded room directory |
| Unified exception handling | Maintain one failure-cleanup path |
| Membership revalidation | Reduce sends to removed connections |
| Independent authentication | Decouple connection establishment from room subscriptions |
| JWT-based receive deadline | Enforce expiration for idle authenticated connections |
| Incremental endpoint migration | Preserve existing functionality during architectural changes |

## Current Limitations

- Message history is not persisted.
- The frontend still uses one room per WebSocket connection.
- The new `/ws` endpoint does not yet process room subscription or chat events.
- Connection state is maintained in a single server process.
- Sequential broadcasting allows slow recipients to delay other recipients.
- Concurrent broadcasts are not explicitly serialized per socket.
- Global message ordering is not guaranteed.
- The existing room-specific endpoint does not enforce idle JWT expiration.
- Automatic reconnection and subscription recovery are pending.
- Reliable message acknowledgements and retries are not implemented.
- Database migrations and dedicated database integration tests are pending.
- Production security hardening remains incomplete.
- Performance and scalability limits have not been measured.

The application is not currently intended for production use.

## Roadmap

### Completed

- [x] Phase 1 — Basic WebSocket communication.
- [x] Phase 2 — Room-based messaging.
- [x] Phase 2.5 — Connection management cleanup.
- [x] Phase 3 — Authentication and reliability.
- [x] Dependency reproducibility and regression testing.

### Phase 3.5 — Multi-Room Architecture

**Status: In progress**

- [x] Synchronous subscription management.
- [x] Duplicate subscription prevention.
- [x] Multiple room subscriptions at manager level.
- [x] All-room disconnection cleanup.
- [x] Room-aware FIFO broadcasting.
- [x] Multi-room broadcast failure handling.
- [x] Dedicated multi-room failure tests.
- [x] Independent `/ws` endpoint.
- [x] Explicit authentication acknowledgement.
- [x] Authentication without room membership.
- [x] Idle JWT expiration.
- [x] Malformed JSON recovery.
- [x] Seven independent authentication tests.
- [x] Pass all 39 automated tests.
- [ ] Client-driven join and leave events.
- [ ] Room-based message routing.
- [ ] Room-level authorization.
- [ ] Incoming event validation.
- [ ] Room-specific leave notifications on endpoint disconnection.
- [ ] Single WebSocket frontend integration.
- [ ] Joined-room sidebar.
- [ ] Room switching without reconnection.
- [ ] Migrate existing integration tests.
- [ ] Remove the legacy WebSocket endpoint.
- [ ] Complete regression testing.

### Phase 4 — Message Persistence

- [ ] Configure Alembic.
- [ ] Establish an initial database migration baseline.
- [ ] Verify migrations against the existing schema.
- [ ] Replace automatic startup table creation with explicit migrations.
- [ ] Implement message length limits before persistence.
- [ ] Implement Room and Message models.
- [ ] Configure relationships and indexes.
- [ ] Retrieve predefined rooms from PostgreSQL.
- [ ] Persist messages before broadcasting.
- [ ] Handle transactions and rollback.
- [ ] Retrieve the latest 50 messages when joining.
- [ ] Configure an isolated test database.
- [ ] Implement database integration tests.

### Phase 5 — Unread Messages and Recovery

- [ ] Implement per-user, per-room read state.
- [ ] Apply required Alembic migrations.
- [ ] Track last-read message identifiers.
- [ ] Calculate unread counts.
- [ ] Implement unread badge components.
- [ ] Retrieve missed messages after reconnection.
- [ ] Optimize unread-message queries.
- [ ] Test read-state synchronization.

### Phase 6 — MVP Completion

**Target release: v1.0**

- [ ] Login and message rate limiting.
- [ ] WebSocket origin validation.
- [ ] Security and token lifecycle review.
- [ ] Safe message rendering.
- [ ] Secret management review.
- [ ] Health endpoint.
- [ ] Resolve critical bugs.
- [ ] Complete regression testing.
- [ ] Publish MVP release.

### Phase 7 — Baseline Benchmarking and Deployment

- [ ] Implement authenticated k6 workloads.
- [ ] Benchmark single-instance performance.
- [ ] Measure delivery latency and throughput.
- [ ] Measure connection capacity.
- [ ] Measure CPU and memory utilization.
- [ ] Identify system bottlenecks.
- [ ] Deploy a secure demonstration if feasible.

### Phase 8 — Infrastructure and Horizontal Scaling

- [ ] Docker and Docker Compose.
- [ ] GitHub Actions for automated testing.
- [ ] Automatic reconnection with bounded backoff.
- [ ] Re-authenticate after reconnecting.
- [ ] Wait for authentication acknowledgement.
- [ ] Restore previous room subscriptions.
- [ ] Retrieve missed messages.
- [ ] Handle expired authentication tokens.
- [ ] Run multiple backend instances.
- [ ] Demonstrate cross-instance communication limitations.
- [ ] Implement Redis Pub/Sub.
- [ ] Handle Redis failures.
- [ ] Test distributed messaging.

### Phase 9 — Comparative Benchmarking

- [ ] Compare single-instance and multi-instance architectures.
- [ ] Evaluate cross-instance delivery correctness.
- [ ] Compare latency, throughput and resource consumption.
- [ ] Conduct stress and spike testing.
- [ ] Identify remaining bottlenecks.
- [ ] Document architectural trade-offs.

### Phase 10 — Final Engineering Report

**Target release: v1.1**

- [ ] Complete regression testing.
- [ ] Document final architecture.
- [ ] Publish reproducible benchmark results.
- [ ] Document remaining limitations.
- [ ] Publish final release.

## Planned Performance Evaluation

The project will evaluate three architecture configurations using comparable workloads.

```mermaid
flowchart LR
    subgraph A[Experiment 1]
        A1[Clients] --> A2[Single Server]
    end

    subgraph B[Experiment 2]
        B1[Clients] --> B2[Server A]
        B3[Clients] --> B4[Server B]
    end

    subgraph C[Experiment 3]
        C1[Clients] --> C2[Server A]
        C3[Clients] --> C4[Server B]
        C2 <--> Redis[Redis Pub/Sub]
        C4 <--> Redis
    end
```

| Metric | Single Instance | Multiple Instances | Multiple Instances + Redis |
|---|---|---|---|
| Concurrent connections | Pending | Pending | Pending |
| Cross-instance delivery | N/A | Pending | Pending |
| Message throughput | Pending | Pending | Pending |
| p95 delivery latency | Pending | Pending | Pending |
| p99 delivery latency | Pending | Pending | Pending |
| Delivery success rate | Pending | Pending | Pending |
| CPU utilization | Pending | Pending | Pending |
| Memory consumption | Pending | Pending | Pending |

Redis Pub/Sub will be introduced primarily to enable live communication across server instances.

Its impact on performance will be evaluated experimentally rather than assumed.

Redis Pub/Sub does not provide durable message delivery. PostgreSQL persistence and missed-message retrieval will provide the foundation for message recovery.

No capacity or performance claims are made before benchmarking.

## Deferred Features

The following features are outside the current MVP and scalability roadmap:

- Private messaging and direct conversations.
- Advanced presence management.
- Live room member lists.
- Per-connection outgoing queues.
- Advanced backpressure handling.
- Message acknowledgements.
- Idempotency and durable retries.
- Five-hour message retention and cleanup.
- End-to-end encryption.
- Administration and moderation.

## Security

Production deployment must use HTTPS and secure WebSocket connections (WSS).

JWT secrets, database credentials and environment files containing sensitive information must not be committed to version control.

The application remains under active development and has not undergone a production security audit.

## Development Philosophy

Pulse prioritizes correctness before optimization, incremental architectural improvements and measurable engineering outcomes.

The objective is to understand how real-time systems work, why they fail and how their architecture can evolve as workloads increase.
