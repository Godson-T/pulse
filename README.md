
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
  <img src="https://img.shields.io/badge/Tests-32%20Passing-brightgreen" alt="Tests" />
  <img src="https://img.shields.io/badge/Status-In%20Development-orange" alt="Status" />
</p>

## Overview

Pulse is a backend-focused real-time messaging application built with FastAPI, WebSockets, PostgreSQL and SQLAlchemy.

The project explores authenticated communication, asynchronous connection management, message delivery, failure handling and distributed system architecture through incremental development.

Its objective is to understand engineering trade-offs, identify system bottlenecks and evaluate scalability through reproducible performance experiments.

**Latest release tag:** v0.3-auth

**Current status:** Phase 3.5 — Multi-room architecture in progress.

The connection manager supports multiple room subscriptions per WebSocket, cross-room broadcast event routing and all-room cleanup during connection failures.

Integration with the WebSocket endpoint and frontend remains in progress.

## Features

### Real-time Communication

- Bidirectional WebSocket communication.
- Room-based messaging and isolation.
- Four predefined rooms: General, Random, Tech and Projects.
- Structured JSON message, join, leave and error events.
- Server-generated timestamps and verified usernames.
- Connection-manager support for multiple room subscriptions.
- Invalid room validation.
- Duplicate subscription prevention.
- All-room subscription cleanup through `disconnect_all()`.
- Room-aware broadcast event routing.
- Room-specific leave notifications following connection failures.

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

- Asynchronous WebSocket communication.
- Synchronous in-memory subscription management.
- Database lookups offloaded to worker threads.
- Two-second WebSocket send timeout.
- Iterative broadcasting using a room-aware local FIFO event queue.
- All-room cleanup following handled broadcast failures.
- Unified handling of WebSocket disconnections, timeouts, runtime errors and operating system errors.
- Duplicate leave notification prevention.
- Membership revalidation during broadcast iteration.
- Single best-effort close attempt by the cleanup handler for timed-out connections.
- Ten-second authentication HTTP request timeout.
- Stale HTTP response and WebSocket event protection.
- Manual connection recovery.
- Pinned dependencies and verified installation in a fresh virtual environment.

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
| Psycopg 3 | PostgreSQL driver |
| Pydantic | Request validation |
| PyJWT | JWT authentication |
| Argon2id | Password hashing |
| asyncio | Asynchronous operations |
| JavaScript | Browser application logic |
| HTML and CSS | User interface |
| pytest | Automated testing |
| pytest-asyncio | Asynchronous testing |

## Architecture

```mermaid
flowchart TD
    C[Browser Client] -->|HTTP| API[FastAPI]
    API --> AUTH[Authentication Service]
    AUTH --> DB[(PostgreSQL)]
    AUTH -->|JWT| C

    C -->|WebSocket and JWT| WS[Room-specific WebSocket Endpoint]
    WS --> V[Token and Identity Verification]
    V --> DB
    V --> M[Connection Manager]

    M --> G[General]
    M --> R[Random]
    M --> T[Tech]
    M --> P[Projects]
```

### Connection Management

Active room subscriptions are maintained using nested dictionaries.

```python
rooms = {
    "general": {
        websocket_1: "alex",
        websocket_2: "john"
    },
    "random": {},
    "tech": {
        websocket_1: "alex"
    },
    "projects": {}
}
```

The same WebSocket object can be registered in multiple rooms at the connection-manager level.

The current WebSocket endpoint and frontend still use a single-room connection architecture. End-to-end multi-room communication is under development.

### Connection Manager Operations

| Method | Responsibility | Average Time Complexity |
|---|---|---|
| `connect()` | Register a socket and reject invalid or duplicate subscriptions | O(1) |
| `disconnect()` | Remove a socket from an individual room | O(1) |
| `disconnect_all()` | Remove a socket from all subscribed rooms | O(R) |
| `broadcast()` | Deliver an event to room members | O(M)* |

Where:

- `R` represents the total number of rooms.
- `M` represents the number of recipients in the target room.
- Broadcasting complexity refers to a single event without additional failure-generated events and excludes network waiting time.

Broadcast failures introduce additional cleanup and leave-event delivery costs.

### Synchronous Subscription Management

Subscription operations are synchronous because they only perform in-memory dictionary operations.

Network operations, including WebSocket acceptance, message reception and message transmission, remain asynchronous.

This avoids unnecessary coroutine overhead while maintaining asynchronous network communication.

### Disconnection Cleanup

The `disconnect_all()` method iterates through the available rooms and removes the socket from every subscribed room.

The method returns the affected room identifiers, allowing room-specific leave notifications to be generated.

```text
Before cleanup:

general  -> socket_A, socket_B
random   -> socket_A
tech     -> socket_A, socket_C

disconnect_all(socket_A)

After cleanup:

general  -> socket_B
random   -> empty
tech     -> socket_C
```

The current implementation uses O(R) cleanup.

With four predefined rooms and a planned initial maximum of ten rooms, scanning all rooms avoids the additional memory and consistency requirements of maintaining a reverse subscription index.

A reverse index may be considered if future benchmarks demonstrate that room scanning becomes a significant bottleneck.

### Room-Aware Broadcasting

Broadcast events use a local FIFO queue containing the destination room and event payload.

```python
queue = deque([(room_id, message)])
```

Each queued event is processed according to its destination room.

```python
room_id, message = queue.popleft()
```

This allows failure-generated leave events to target different rooms without recursively invoking the broadcast method.

### Broadcast Failure Handling

The connection manager handles the following exceptions through a unified cleanup path:

- WebSocketDisconnect
- asyncio.TimeoutError
- RuntimeError
- OSError

When a handled send failure occurs:

1. Identify the failed recipient.
2. Remove its subscriptions from all rooms.
3. Retrieve the affected room identifiers.
4. Generate an independent leave event for each affected room.
5. Append the events to the local FIFO queue.
6. Attempt to close the socket if the failure was a timeout and subscriptions were removed.
7. Continue processing remaining events and recipients.

```mermaid
flowchart TD
    A[Broadcast event] --> B[Iterate recipient snapshot]
    B --> C{Still subscribed?}
    C -->|No| H[Continue processing]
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

### Example Failure Scenario

```text
Initial subscriptions:

general -> Jack, Rose
tech    -> Jack, John

Broadcast a message to general
              |
              v
       Jack's send fails
              |
              v
     disconnect_all(Jack)
              |
      +-------+-------+
      |               |
   general           tech
      |               |
 Rose receives     John receives
 message + leave   leave only
```

The original chat message remains isolated to its target room.

### Membership Revalidation

Broadcasting iterates over a snapshot of room members.

Because asynchronous network operations may allow other coroutines to modify room membership, the connection manager checks whether a socket remains subscribed before attempting transmission.

```python
if connection not in self.room[room_id]:
    continue
```

This reduces unnecessary sends to removed connections but does not eliminate every possible concurrency race.

### Broadcasting Limitations

The FIFO queue is local to each broadcast invocation.

It is not a dedicated outgoing queue for each connection and does not guarantee global message ordering.

Broadcasting remains sequential within each event. Slow recipients may delay subsequent recipients.

Advanced backpressure handling and per-connection outgoing queues are deferred.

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

- Python 3.12 recommended
- PostgreSQL
- Git

The previous regression suite has also passed using Python 3.11.9.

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
  "sent_at": "2026-12-14T10:00:00+00:00"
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

A single `/ws` endpoint, explicit `auth_ok` acknowledgement and client-driven room subscription events are planned for Phase 3.5 and are not yet part of the current protocol.

## Testing

Configure the database and required environment variables before running the tests.

From the repository root:

```bash
cd app
python -m pytest tests/ -v
```

Using `python -m pytest` includes the current working directory in Python's import path, allowing the test modules to import `main.py`.

### Latest Recorded Results

```text
32 passed in 10.85s
```

| Test Category | Cases |
|---|---:|
| Connection manager unit tests | 20 |
| WebSocket integration tests | 12 |
| Total | 32 |

### Connection Manager Test Coverage

- Fixed room initialization.
- Empty room initialization.
- Valid room subscriptions.
- Invalid room subscriptions.
- Duplicate subscription prevention.
- Multiple room subscriptions.
- Invalid room disconnection.
- Repeated disconnection.
- All-room disconnection cleanup.
- Disconnection isolation.
- Repeated all-room disconnection.
- Successful broadcasting.
- Broadcast room isolation.
- Failed connection cleanup.
- Duplicate leave notification prevention.
- WebSocket send timeout handling.
- Multi-room broadcast failure cleanup.
- Cross-room leave-event routing.
- Multi-room timeout handling.

### Multi-Room Broadcast Tests

| Test | Verified Behavior |
|---|---|
| `test_multi_room_connection_failure` | Failed sockets are removed from all subscribed rooms |
| `test_multi_room_leave_routing` | Leave events contain correct room identifiers and chat messages remain isolated |
| `test_multi_room_timeout` | A timed-out socket is removed from all rooms and its close method is awaited once |

These tests verify that healthy connections remain unaffected when another connection fails.

### WebSocket Integration Test Coverage

- Invalid authentication tokens.
- Expired authentication tokens.
- Verified sender identities.
- Multi-client communication.
- Room isolation.
- Malformed JSON.
- Invalid message input.
- Connection lifecycle behavior.

### Test Progress

| Development milestone | Tests passed | Execution time |
|---|---:|---:|
| Authentication regression suite | 22 | 9.48s |
| Multi-room subscription management | 29 | 8.52s |
| Multi-room broadcast failure handling | 32 | 10.85s |

These are local automated test execution times, not application performance benchmarks.

### Dependency Reproducibility

On December 12, 2026, the dependencies were installed in a fresh Python 3.11.9 virtual environment.

```text
22 passed in 9.48s
```

The dependency verification included:

- Installation from requirements.txt.
- Dependency compatibility checks using `pip check`.
- PostgreSQL driver verification.
- Regression testing.

### Testing Limitations

Integration tests currently use mocked user lookups and simulated WebSocket connections.

The following areas remain pending:

- Full database integration testing.
- End-to-end multi-room WebSocket testing.
- Concurrent broadcast race-condition testing.
- Multi-room failure testing for every handled exception type.
- Production load testing.
- Distributed system testing.
- pytest-asyncio fixture loop-scope configuration cleanup.

### Manual Browser Testing

- Static asset loading.
- Login and room joining.
- Credential exposure prevention with JavaScript disabled.
- Authentication timeout using fault injection.
- Room directory failure and retry.
- Removal of periodic room polling.

## Engineering Decisions

| Decision | Reason |
|---|---|
| PostgreSQL | Relational data integrity and transaction support |
| WebSockets | Bidirectional real-time communication |
| Argon2id | Secure password hashing |
| JWT | Token-based authentication |
| Event-driven room fetching | Avoid unnecessary periodic requests |
| Request timeouts | Prevent indefinitely pending operations |
| Room-aware FIFO broadcast queue | Route failure-generated events without recursive broadcasting |
| Nested dictionaries | Efficient room membership lookup |
| Synchronous subscription operations | No asynchronous I/O required |
| O(R) disconnection cleanup | Simple state management for a bounded room directory |
| Duplicate subscription prevention | Avoid redundant subscription operations |
| Unified exception handling | Reduce duplicated failure-cleanup logic |
| All-room failure cleanup | Prevent stale subscriptions across rooms |
| Membership revalidation | Reduce sends to removed recipients |
| Conditional socket closure | Avoid repeated close attempts during timeout cleanup |
| Pinned dependencies | Improve reproducibility across environments |

## Current Limitations

- Message history is not persisted.
- The WebSocket endpoint and frontend still support one room per connection.
- All-room cleanup is integrated into broadcast failure handling but not yet into normal multi-room endpoint disconnection.
- Connection state is maintained within a single server process.
- Concurrent broadcasts may interleave.
- Concurrent sends to the same socket are not explicitly serialized.
- Slow clients may delay sequential broadcasting.
- Membership revalidation does not eliminate every concurrency race.
- Socket closure during timeout handling is best-effort.
- Idle connections may continue receiving messages after JWT expiration.
- Authentication acknowledgement relies on matching join events.
- Automatic reconnection is not implemented.
- Reliable message retries are not implemented.
- Production security hardening remains pending.
- Performance and scalability limits have not yet been measured.

Production deployment must use HTTPS and secure WebSocket connections (WSS).

## Roadmap

The MVP scope focuses on authenticated multi-room communication, persistent message history, unread messages and essential security.

Distributed infrastructure and scalability improvements will be evaluated through controlled experiments after completing the MVP.

### Phase 1 — Basic WebSocket Communication

**Status: Completed**

- [x] Establish WebSocket connections.
- [x] Support multiple clients.
- [x] Implement bidirectional communication.
- [x] Handle disconnections.

### Phase 2 — Room-Based Messaging

**Status: Completed**

- [x] Room-specific broadcasting.
- [x] Room isolation.
- [x] Room directory.
- [x] Failed connection cleanup.

### Phase 2.5 — Code Cleanup

**Status: Completed**

- [x] Improve endpoint structure.
- [x] Improve naming and organization.
- [x] Improve dead connection handling.
- [x] Establish predefined rooms.

### Phase 3 — Authentication and Reliability

**Status: Completed**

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
- [x] Tag v0.3-auth.

### Phase 3 Maintenance — Dependency Management

**Status: Completed**

- [x] Review and update requirements.txt.
- [x] Include testing dependencies.
- [x] Verify PostgreSQL driver.
- [x] Verify dependency compatibility.
- [x] Test installation in a fresh virtual environment.
- [x] Pass all 22 regression tests.

### Phase 3.5 — Multi-Room Architecture

**Status: In Progress**

#### Connection management

- [x] Convert subscription registration to a synchronous operation.
- [x] Implement invalid room validation.
- [x] Prevent duplicate room subscriptions.
- [x] Support multiple room subscriptions at the manager level.
- [x] Implement `disconnect_all()`.
- [x] Return affected room identifiers during cleanup.
- [x] Add seven subscription and cleanup tests.

#### Broadcast failure handling

- [x] Implement room-aware FIFO event routing.
- [x] Revalidate room membership before sending.
- [x] Combine exception handlers.
- [x] Integrate all-room cleanup into broadcast failure handling.
- [x] Generate independent leave events for affected rooms.
- [x] Prevent repeated close attempts during multi-room timeout cleanup.
- [x] Add three multi-room broadcast failure tests.
- [x] Pass all 32 automated tests.

#### WebSocket endpoint

- [ ] Implement a single `/ws` endpoint.
- [ ] Authenticate once per WebSocket connection.
- [ ] Implement explicit `auth_ok` acknowledgement.
- [ ] Implement client-driven join and leave events.
- [ ] Implement room-based message routing.
- [ ] Verify room-level authorization.
- [ ] Integrate all-room cleanup into endpoint disconnection.
- [ ] Handle invalid event types and room identifiers.
- [ ] Update WebSocket integration tests.

#### Frontend integration

- [ ] Maintain one authenticated WebSocket per browser tab.
- [ ] Implement joined-room sidebar.
- [ ] Support switching rooms without reconnecting.
- [ ] Route incoming events to the correct room.
- [ ] Update connection lifecycle management.
- [ ] Perform browser regression testing.

### Phase 4 — Message Persistence

#### Database migrations

- [ ] Install and configure Alembic.
- [ ] Establish a migration baseline for the existing database schema.
- [ ] Review and verify the initial migration.
- [ ] Replace automatic startup `Base.metadata.create_all()` with an explicit migration workflow.
- [ ] Document database migration commands.

#### Database and messaging

- [ ] Implement message length validation before persistence.
- [ ] Room and Message database models.
- [ ] Database relationships and indexes.
- [ ] Create and apply database migrations.
- [ ] Retrieve predefined rooms from PostgreSQL.
- [ ] Transaction-based message persistence.
- [ ] Persist messages before broadcasting.
- [ ] Handle database failures and rollback.
- [ ] Retrieve the latest 50 messages when joining.
- [ ] Display persisted message history.
- [ ] Configure a dedicated test database.
- [ ] Database integration tests.

### Phase 5 — Unread Messages and Recovery

- [ ] Implement per-user room read state.
- [ ] Create and apply required Alembic migrations.
- [ ] Track the last-read message.
- [ ] Calculate unread message counts.
- [ ] Implement unread badge components.
- [ ] Display and update unread message badges.
- [ ] Retrieve missed messages after reconnection.
- [ ] Synchronize read states with PostgreSQL.
- [ ] Optimize unread-count queries.
- [ ] Test unread-message accuracy.
- [ ] Test missed-message recovery.

### Phase 6 — MVP Completion and Security

**Target release: v1.0**

- [ ] Login rate limiting.
- [ ] Message rate limiting.
- [ ] WebSocket origin validation.
- [ ] Review token expiration handling.
- [ ] Review message length validation.
- [ ] Review unsafe HTML rendering.
- [ ] Review secret management.
- [ ] Implement a health endpoint.
- [ ] Resolve critical application bugs.
- [ ] Resolve pytest configuration warnings.
- [ ] Complete regression testing.
- [ ] Document architecture and protocol.
- [ ] Publish MVP release.

### Phase 7 — Baseline Benchmarking and Deployment

- [ ] Implement authenticated k6 WebSocket workloads.
- [ ] Benchmark a single server without Redis.
- [ ] Measure concurrent connections.
- [ ] Measure message delivery latency.
- [ ] Measure throughput.
- [ ] Measure delivery success rate.
- [ ] Measure CPU and memory consumption.
- [ ] Identify and document bottlenecks.
- [ ] Evaluate deployment infrastructure.
- [ ] Deploy a secure demonstration if feasible.

### Phase 8 — Infrastructure and Horizontal Scaling

#### Infrastructure

- [ ] Dockerfile.
- [ ] Docker Compose.
- [ ] GitHub Actions for automated testing.

#### Connection recovery

- [ ] Implement automatic reconnection.
- [ ] Implement bounded reconnection backoff.
- [ ] Re-authenticate after establishing a new connection.
- [ ] Wait for successful authentication acknowledgement.
- [ ] Restore previous room subscriptions.
- [ ] Retrieve missed messages.
- [ ] Handle expired authentication tokens.
- [ ] Test reconnection and subscription recovery.

#### Distributed communication

- [ ] Run multiple backend instances.
- [ ] Demonstrate cross-instance messaging limitations without Redis.
- [ ] Implement Redis Pub/Sub.
- [ ] Enable cross-instance messaging.
- [ ] Prevent duplicate broadcasting.
- [ ] Handle Redis failures.
- [ ] Test distributed communication.

### Phase 9 — Comparative Benchmarking

- [ ] Benchmark a single backend instance.
- [ ] Benchmark multiple instances without Redis.
- [ ] Benchmark multiple instances with Redis.
- [ ] Compare message delivery success.
- [ ] Compare latency and throughput.
- [ ] Compare CPU and memory usage.
- [ ] Perform stress testing.
- [ ] Identify remaining bottlenecks.
- [ ] Document architectural trade-offs.

### Phase 10 — Final Engineering Report and Release

**Target release: v1.1**

- [ ] Complete regression testing.
- [ ] Document architecture before Redis.
- [ ] Document architecture after Redis.
- [ ] Publish reproducible benchmark results.
- [ ] Document engineering decisions.
- [ ] Document performance limitations.
- [ ] Publish final release.

## Planned Scalability Experiments

### Experiment 1 — Single Server Without Redis

Establish baseline performance and identify bottlenecks in the existing architecture.

### Experiment 2 — Multiple Servers Without Redis

Demonstrate the limitations of maintaining active WebSocket connections in separate server processes.

```text
Client A              Client B
    |                     |
 Server A              Server B
    |                     |
    +----- No sync -------+
```

### Experiment 3 — Multiple Servers With Redis

Introduce Redis Pub/Sub to enable communication between backend instances.

```text
Client A              Client B
    |                     |
 Server A              Server B
    |                     |
    +------ Redis --------+
            Pub/Sub
```

### Planned Performance Metrics

| Metric | Status |
|---|---|
| Concurrent connection capacity | Not measured |
| Message throughput | Not measured |
| p50 message delivery latency | Not measured |
| p95 message delivery latency | Not measured |
| p99 message delivery latency | Not measured |
| Message delivery success rate | Not measured |
| CPU utilization | Not measured |
| Memory consumption | Not measured |

### Benchmarking Methodology

1. Establish a single-server baseline.
2. Identify architectural limitations.
3. Introduce multiple backend instances.
4. Verify cross-instance communication limitations.
5. Introduce Redis Pub/Sub.
6. Repeat comparable workloads.
7. Compare measured results.
8. Document improvements and remaining bottlenecks.

Redis Pub/Sub is intended to enable cross-instance live communication. Its effect on latency, throughput and resource consumption will be evaluated experimentally.

Redis Pub/Sub does not provide durable message delivery. PostgreSQL-backed message persistence and missed-message retrieval will provide the foundation for message recovery.

No production capacity claims are made before benchmarking.

## Deferred Features — Future v2.0

The following features are outside the current MVP and scalability roadmap:

- Private messaging.
- Direct conversations.
- Advanced presence management.
- Unique online-user tracking.
- Live room member lists.
- Per-connection outgoing queues.
- Advanced backpressure handling.
- Message acknowledgements.
- Idempotency and durable message retries.
- Five-hour message retention.
- Scheduled message cleanup.
- End-to-end encryption.
- Administration and moderation features.

File sharing, media messaging and commercial product development are outside the current project scope.

## Project Status

Pulse is under active development.

The initial MVP aims to provide authenticated multi-room communication, persistent message history, unread notifications and essential security protections.

Subsequent development focuses on distributed messaging, infrastructure management and reproducible performance benchmarking.

The application is not yet intended for production use.
