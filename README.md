# Pulse

A real-time messaging service built with FastAPI, WebSockets,
PostgreSQL, SQLAlchemy, and JWT authentication.

## Overview

Pulse is a backend-focused messaging application that enables
real-time communication between authenticated users within
isolated chat rooms.

The application is being developed incrementally to explore
backend architecture, authentication, database management,
asynchronous programming, and distributed systems.

## Features

- Real-time bidirectional communication using WebSockets.
- Room-based messaging and message isolation.
- Dynamic active room listing.
- Automatic cleanup of inactive rooms.
- PostgreSQL-backed user registration.
- Argon2id password hashing and verification.
- JWT-based authentication and authorization.
- First-message WebSocket authentication.
- Five-second WebSocket authentication timeout.
- Database-backed user identity verification.
- JWT expiration checks before message broadcasting.
- Non-blocking database lookup using worker threads.
- Database transaction rollback and constraint-specific error handling.

## Tech Stack

| Technology | Purpose |
|---|---|
| Python | Backend development |
| FastAPI | REST API and WebSocket framework |
| WebSockets | Real-time communication |
| PostgreSQL | Relational database |
| SQLAlchemy | ORM and transaction management |
| Pydantic | Request and response validation |
| Argon2id | Password hashing |
| PyJWT | JWT generation and verification |
| asyncio | Asynchronous task execution |
| JavaScript | Client-side WebSocket communication |
| HTML | Browser interface |

## Architecture

```mermaid
flowchart TD
    Client[Browser Client]

    Client -->|HTTP Registration and Login| API[FastAPI REST API]
    API --> Auth[Authentication Service]
    Auth --> DB[(PostgreSQL)]
    Auth --> JWT[JWT Generation]
    JWT --> Client

    Client -->|WebSocket Connection| WS[WebSocket Endpoint]
    WS --> Verify[JWT Verification]
    Verify --> User[Database User Verification]
    User --> DB

    User --> Manager[Connection Manager]
    Manager --> RoomA[Room A]
    Manager --> RoomB[Room B]
    Manager --> RoomC[Room C]
```

### Authentication Workflow

1. A user registers through the authentication API.
2. The password is hashed using Argon2id.
3. User information is stored in PostgreSQL.
4. The user logs in using their credentials.
5. The server verifies the password and generates a JWT.
6. The client establishes a WebSocket connection.
7. The JWT is transmitted as the first WebSocket message.
8. The server validates the token and verifies the user's existence.
9. The authenticated connection is registered in the requested room.

Unauthenticated connections are not permitted to join chat rooms.

### Connection Management

Active WebSocket connections are maintained using an in-memory
dictionary.

```python
rooms = {
    "room-A": [websocket_1, websocket_2],
    "room-B": [websocket_3]
}
```

Each room maintains its own connections, allowing messages to be
broadcast exclusively to clients within that room.

Empty rooms are automatically removed when their last connection
disconnects.

### WebSocket Authentication

Pulse uses first-message authentication instead of transmitting
JWTs through URL query parameters.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as FastAPI
    participant D as PostgreSQL

    C->>S: POST /auth/login
    S->>D: Retrieve user
    D-->>S: User information
    S->>S: Verify password
    S-->>C: JWT access token

    C->>S: Establish WebSocket connection
    S-->>C: Accept connection
    C->>S: Send JWT
    S->>S: Verify signature and expiration
    S->>D: Verify user existence
    D-->>S: User information

    alt Authentication successful
        S->>S: Register connection in room
        C->>S: Send chat message
        S-->>C: Broadcast message
    else Authentication failed
        S-->>C: Close connection (1008)
    end
```

The authentication token must be received within five seconds.
Invalid, expired, or missing tokens result in connection closure.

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

Windows:

```bash
.venv\Scripts\activate
```

Linux or macOS:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

If a requirements file is available:

```bash
pip install -r requirements.txt
```

Otherwise:

```bash
pip install fastapi "uvicorn[standard]" sqlalchemy psycopg2-binary python-dotenv "pwdlib[argon2]" PyJWT
```

### 4. Configure PostgreSQL

Create a PostgreSQL database named `pulse_db` and a dedicated
application role named `pulse_user`.

Configure the role with the permissions required by the application.

### 5. Configure environment variables

Create a `.env` file in the project root.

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

Never commit actual credentials or secret keys to version control.

### 6. Run the application

```bash
uvicorn main:app --reload
```

| Resource | URL |
|---|---|
| Application | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Serve the chat interface |
| GET | `/get_rooms` | Retrieve active rooms |
| POST | `/auth/register` | Register a new user |
| POST | `/auth/login` | Authenticate a user and issue a JWT |
| WebSocket | `/ws/{room_id}/{client_id}` | Establish an authenticated WebSocket connection |

### Register

`POST /auth/register`

Request:

```json
{
  "username": "alex",
  "password": "example_password"
}
```

Response — `201 Created`:

```json
{
  "id": 1,
  "username": "alex",
  "message": "Successfully registered"
}
```

### Login

`POST /auth/login`

Request:

```json
{
  "username": "alex",
  "password": "example_password"
}
```

Response — `200 OK`:

```json
{
  "access_token": "<JWT_ACCESS_TOKEN>",
  "token_type": "bearer"
}
```

### Authentication Status Codes

| Status Code | Description |
|---|---|
| 200 | Successful login |
| 201 | Successful registration |
| 401 | Invalid username or password |
| 409 | Username already exists |
| 422 | Request validation failed |

### WebSocket Usage

Log in through the authentication API and obtain an access token.

Open the browser developer console:

```javascript
const ws = new WebSocket(
    "ws://localhost:8000/ws/room1/123"
);

ws.onopen = () => {
    ws.send("YOUR_ACCESS_TOKEN");
};

ws.onmessage = (event) => {
    console.log(event.data);
};

ws.onclose = (event) => {
    console.log("Closed:", event.code);
};
```

After authentication has completed, send a message:

```javascript
ws.send("Hello Pulse");
```

The first WebSocket message must contain the raw JWT.

The WebSocket `onopen` event confirms connection establishment,
not successful authentication.

### WebSocket Close Codes

| Code | Description |
|---|---|
| 1000 | Normal closure |
| 1008 | Authentication or policy violation |
| 1006 | Abnormal closure reported by the client |

## Security

The current implementation includes:

- Argon2id password hashing with random salts.
- Environment-based secret management.
- JWT signature and expiration verification.
- Database-enforced username uniqueness.
- Transaction rollback on database integrity violations.
- Consistent invalid-credential responses.
- WebSocket authentication timeout.
- Database user verification before room registration.
- Token expiration validation before message broadcasting.

Production deployments should use HTTPS and secure WebSocket
connections (`wss://`).

## Database Management

Pulse uses PostgreSQL and SQLAlchemy for user management.

Database sessions are created for individual operations and
closed after use.

WebSocket user lookups execute in worker threads using
`asyncio.to_thread()` to avoid blocking the asynchronous event loop.

Database constraint violations are handled using transaction
rollback and constraint-specific exception handling.

Rooms and message history are currently stored in memory or
not persisted.

## Testing

### Manual Test Results

| Test Case | Status |
|---|---|
| Multiple WebSocket connections | Passed |
| Room-based broadcasting | Passed |
| Room isolation | Passed |
| Client disconnection | Passed |
| Empty room cleanup | Passed |
| Valid user registration | Passed |
| Duplicate username rejection | Passed |
| Invalid registration input | Passed |
| Valid JWT authentication | Passed |
| Invalid JWT rejection | Passed |
| Expired JWT rejection | Passed |
| Missing JWT rejection | Passed |
| Concurrent duplicate registration | Pending verification |
| Active connection token expiration | Pending verification |
| Automated test suite | Pending |

## Current Limitations

- Rooms are maintained in server memory.
- Message history is not persisted.
- Client-supplied IDs are still used as message sender labels.
- Structured JSON messages are not yet implemented.
- Browser login and registration interfaces are pending.
- Explicit WebSocket authentication acknowledgement is pending.
- Idle connections can receive messages after JWT expiration.
- Active room listings do not automatically refresh.
- Messaging is limited to a single server process.
- Automated testing and production deployment are pending.

## Roadmap

### Phase 1 — Basic WebSocket Communication

- [x] Establish WebSocket connections.
- [x] Support multiple connected clients.
- [x] Implement connection management.
- [x] Handle client disconnections.

### Phase 2 — Room-Based Messaging

- [x] Implement room-based connection management.
- [x] Support room creation and joining.
- [x] Implement room-specific broadcasting.
- [x] Display active rooms.
- [x] Implement automatic room cleanup.

### Phase 2.5 — Code Cleanup

- [x] Improve dead connection handling.
- [x] Refactor URL structure.
- [x] Improve naming and code organization.

### Phase 3 — Authentication (In Progress)

- [x] Configure PostgreSQL and application database role.
- [x] Configure environment variables.
- [x] Verify database connectivity.
- [x] Implement the User model.
- [x] Implement registration and login with JWT.
- [x] Implement JWT-authenticated WebSocket connections.
- [ ] Implement verified usernames and structured JSON messages.
- [ ] Implement frontend login and registration.
- [ ] Complete authentication tests.
- [ ] Release `v0.3-auth`.

### Phase 4 — Database Persistence

- [ ] Implement room and message models.
- [ ] Persist messages in PostgreSQL.
- [ ] Load the last 50 messages when joining a room.
- [ ] Retrieve rooms from PostgreSQL.

### Phase 5 — Notifications

- [ ] Track the last-read position per user and room.
- [ ] Deliver missed messages on login.
- [ ] Implement live unread message badges.

### Phase 6 — Scalability

- [ ] Integrate Redis Pub/Sub.
- [ ] Synchronize communication across server instances.
- [ ] Test multi-instance messaging.

### Phase 7 — Testing and Deployment

- [ ] Implement automated tests using pytest.
- [ ] Create Dockerfile.
- [ ] Configure Docker Compose.
- [ ] Document system architecture.
- [ ] Deploy the application.

### Phase 8 — Administration (Optional)

- [ ] Implement role-based access control.
- [ ] Implement administrator-only operations.
- [ ] Implement audit logging.

## Project Status

**Current phase:** Phase 3 — Authentication

**Completed milestone:** JWT-authenticated WebSocket connections.

**Next milestone:** Verified usernames and structured JSON messages.

Pulse is under active development and is not yet intended for
production use.