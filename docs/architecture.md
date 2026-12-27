# Bringit – Architecture

## 1. Architecture Overview

Bringit will use a modular monolithic architecture.

The application consists of:

- A React frontend.
- A FastAPI backend.
- A MySQL relational database.
- RabbitMQ for asynchronous backend event communication.
- WebSockets for real-time communication between the backend and connected clients.
- WebRTC for peer-to-peer video communication.
- TensorFlow.js for browser-based object detection.

The architecture should remain straightforward and maintainable. Separate microservices, Redis, and additional infrastructure are not part of the initial design.

## 2. Technology Stack

| Area                           | Technology     |
| ------------------------------ | -------------- |
| Frontend                       | React          |
| Frontend language              | TypeScript     |
| Styling                        | Tailwind CSS   |
| Frontend build tool            | Vite           |
| Backend                        | Python         |
| Backend framework              | FastAPI        |
| Database                       | MySQL          |
| ORM                            | SQLAlchemy     |
| Database migrations            | Alembic        |
| Real-time client communication | WebSocket      |
| Message broker                 | RabbitMQ       |
| Video communication            | WebRTC         |
| Object detection               | TensorFlow.js  |
| Object detection model         | COCO-SSD       |
| Backend testing                | Pytest         |
| Frontend testing               | Vitest         |
| Version control                | Git and GitHub |

Use compatible and stable dependency versions. Avoid adding dependencies unless they provide a clear benefit.

## 3. High-Level System Architecture

```text
                         +----------------------+
                         |      React App       |
                         |   TypeScript / Vite  |
                         +----------+-----------+
                                    |
                  +-----------------+-----------------+
                  |                                   |
              REST API                            WebSocket
                  |                                   |
                  +-----------------+-----------------+
                                    |
                         +----------v-----------+
                         |      FastAPI         |
                         |                      |
                         |  API / Application   |
                         |  Domain Logic        |
                         |  WebSocket Manager   |
                         +---+--------------+---+
                             |              |
                        SQLAlchemy       RabbitMQ
                             |              |
                       +-----v----+    +----v-------------+
                       |  MySQL   |    | Event Consumers  |
                       |          |    | Event Processing |
                       +----------+    +------------------+

       +----------------------+       +----------------------+
       | Browser AI Detection |       |   WebRTC Video       |
       | TensorFlow.js        |       | Peer-to-Peer Streams |
       +----------------------+       +----------------------+
```

The frontend communicates with FastAPI through REST endpoints and WebSockets.

WebRTC handles video streams between participants. WebSocket signaling is used to establish and manage WebRTC connections.

The backend manages application state, permissions, game logic, persistence, and event distribution.

## 4. Frontend Architecture

The frontend is implemented using React and TypeScript.

### 4.1 Responsibilities

The frontend is responsible for:

- Rendering application pages and components.
- User registration and login interfaces.
- Managing authenticated user state.
- Room creation and joining.
- Displaying participants.
- Room Settings interface.
- Video communication interface.
- Text chat.
- Game activity.
- Game state visualization.
- Countdown and score display.
- Running browser-based object detection.
- Submitting detection results to the backend.

The frontend must not be treated as the authority for permissions, game state, scoring, or winner determination.

### 4.2 Suggested Structure

The following is a suggested starting structure, not a requirement to create every directory immediately.

```text
frontend/
├── src/
│   ├── app/
│   ├── assets/
│   ├── components/
│   │   ├── common/
│   │   ├── room/
│   │   ├── game/
│   │   ├── video/
│   │   └── chat/
│   ├── features/
│   │   ├── auth/
│   │   ├── rooms/
│   │   ├── settings/
│   │   ├── game/
│   │   ├── chat/
│   │   └── detection/
│   ├── hooks/
│   ├── lib/
│   ├── services/
│   ├── types/
│   └── main.tsx
├── public/
├── package.json
└── vite.config.ts
```

Structure should evolve according to actual implementation needs. Avoid creating unnecessary abstractions or empty modules.

### 4.3 Client Communication

Use a REST API client for request/response operations.

Use a dedicated WebSocket connection for real-time room communication.

Keep WebSocket connection management separate from individual UI components. Components should consume application-level state and events rather than independently implementing connection logic.

### 4.4 Browser Object Detection

Object detection runs locally in the browser.

The detection module should:

1. Initialize the TensorFlow.js model.
2. Access the camera stream.
3. Process video frames.
4. Identify detected objects.
5. Compare detected labels with the current target.
6. Apply a confidence threshold.
7. Submit a candidate detection to the backend.

Detection should not block the UI. Avoid unnecessary model initialization and excessive processing of video frames.

## 5. Backend Architecture

The backend uses FastAPI and follows a modular layered architecture.

The main conceptual layers are:

### API Layer

Responsible for:

- HTTP endpoints.
- Request validation.
- Authentication dependencies.
- Authorization dependencies.
- WebSocket connection handling.
- Translating application results into HTTP or WebSocket responses.

The API layer should remain thin and should not contain complex domain logic.

### Application Layer

Responsible for coordinating use cases.

Examples:

- Register user.
- Authenticate user.
- Create room.
- Join room.
- Open Room Settings.
- Acquire or release the editing lock.
- Start game.
- Start round.
- Submit detection.
- Process chat message.

Application services coordinate domain logic and infrastructure dependencies.

### Domain Layer

Contains core business rules and domain behavior.

Examples:

- User and room rules.
- Room membership rules.
- Game and round state transitions.
- Scoring.
- Submission validation.
- Room Settings locking rules.

The domain layer should not depend directly on FastAPI, SQLAlchemy sessions, RabbitMQ clients, or WebSocket implementations.

### Infrastructure Layer

Contains implementations of external dependencies and technical concerns.

Examples:

- SQLAlchemy models and repositories.
- Database session management.
- Alembic migrations.
- RabbitMQ publisher and consumer.
- WebSocket connection manager.
- WebRTC signaling support.
- External integrations.

Use dependency injection to connect application services to infrastructure implementations.

### 5.1 Suggested Structure

```text
backend/
├── app/
│   ├── api/
│   │   ├── routes/
│   │   ├── websocket/
│   │   └── dependencies.py
│   ├── application/
│   │   ├── services/
│   │   └── commands/
│   ├── domain/
│   │   ├── entities/
│   │   ├── enums/
│   │   ├── interfaces/
│   │   ├── services/
│   │   └── strategies/
│   ├── infrastructure/
│   │   ├── database/
│   │   ├── repositories/
│   │   ├── messaging/
│   │   └── realtime/
│   ├── core/
│   └── main.py
├── alembic/
├── tests/
├── alembic.ini
└── requirements.txt
```

This structure is a guideline. Create modules as they become necessary rather than implementing empty directories in advance.

## 6. Database Architecture

MySQL is the persistent data store.

SQLAlchemy is used for ORM-based database access, while Alembic manages schema migrations.

The following entities represent the initial conceptual data model.

### User

Stores registered users and room-scoped guests.

Potential fields:

- `id`
- `username`
- `email` (null for guests)
- `password_hash` (null for guests)
- `is_guest`
- `guest_room_id` (set only for guests; the guest loses access when that room ends, but the row is kept)
- `created_at`

### RefreshToken

Stores issued refresh tokens, one row per rotation step.

Fields:

- `id`
- `user_id`
- `token_hash` (SHA-256 of the raw token, which is never stored)
- `expires_at`
- `revoked_at`
- `created_at`

### Room

Stores room configuration and lifecycle information.

Potential fields:

- `id`
- `code`
- `host_id`
- `name`
- `max_players`
- `category_id`
- `round_duration`
- `max_rounds`
- `status`
- `created_at`

### RoomPlayer

Represents a participant in a room.

Potential fields:

- `id`
- `room_id`
- `user_id` (always set; guests are users with `is_guest`)
- `display_name`
- `is_host`
- `joined_at`
- `is_active` (false after the player leaves; a disconnect doesn't change it, since connection status is tracked separately over the room WebSocket from M4)

### Category

Represents a group of objects available for the game.

Potential fields:

- `id`
- `name`
- `description`

### GameObject

Represents an object that can be selected as a target.

Potential fields:

- `id`
- `category_id`
- `name`
- `detection_label`
- `image_url`
- `difficulty`
- `is_active`

### Game

Represents a game session within a room.

Potential fields:

- `id`
- `room_id`
- `status`
- `current_round`
- `started_at`
- `ended_at`
- `winner_player_id`

### Round

Represents an individual round.

Potential fields:

- `id`
- `game_id`
- `object_id`
- `round_number`
- `started_at`
- `ended_at`
- `winner_player_id`
- `status`

### RoundSubmission

Stores detection submissions.

Potential fields:

- `id`
- `round_id`
- `player_id`
- `detected_label`
- `confidence`
- `is_valid`
- `submitted_at`

### GameEvent

Stores relevant events generated during room and game activity.

Potential fields:

- `id`
- `room_id`
- `event_type`
- `payload`
- `created_at`

### Room Settings Lock

The locking mechanism needs to represent the current editor and the waiting queue.

This can be implemented using dedicated lock and queue records or an equivalent transactional design.

The chosen implementation must guarantee that only one participant can own the editing lock at a time.

The conceptual model should be refined during implementation. Do not create unnecessary database tables if the same guarantees can be achieved with a simpler model.

## 7. Real-Time Communication

The application uses two different communication mechanisms:

- WebSockets for backend-to-client real-time communication.
- RabbitMQ for asynchronous communication between backend components.

They have different responsibilities and should not be treated as interchangeable.

### 7.1 WebSockets

WebSockets are used to communicate with connected room participants.

Responsibilities include:

- Room participant updates.
- Room Settings synchronization.
- Editor and lock queue updates.
- Game state updates.
- Round events.
- Score updates.
- Game activity.
- Text chat.
- WebRTC signaling.

WebSocket messages should follow a consistent event structure.

Example:

```json
{
  "event": "score_updated",
  "room_id": "room-id",
  "payload": {
    "player_id": "player-id",
    "score": 1
  }
}
```

The exact message contract should be defined and shared between the frontend and backend.

The backend must verify room membership and authorization for incoming WebSocket messages.

### 7.2 RabbitMQ

RabbitMQ is used for asynchronous communication between backend components.

Potential responsibilities:

- Publishing domain/application events.
- Processing events asynchronously.
- Persisting relevant events.
- Decoupling event producers from consumers.

Example event flow:

```text
Application Service
       |
       v
  Event Publisher
       |
       v
    RabbitMQ
       |
       v
  Event Consumer
       |
       v
  Event Persistence
       |
       v
      MySQL
```

The application should use appropriate acknowledgment and error-handling behavior.

Event consumers should be designed to handle duplicate delivery safely. Use event identifiers and idempotent processing where appropriate.

Do not use RabbitMQ as a replacement for WebSocket connections to clients.

### 7.3 Event Persistence and Broadcasting

The application should distinguish between:

- Executing a business operation.
- Publishing an event.
- Persisting an event.
- Broadcasting an update to connected clients.

For important events, avoid designs where a successful database operation is followed by an unreliable event publication that silently loses the corresponding event.

Use a reliable publishing and persistence strategy appropriate to the complexity of the project. A transactional outbox can be considered if needed.

Do not introduce unnecessary distributed-system complexity prematurely.

## 8. Room Settings Locking Architecture

The backend is the authority for lock ownership and queue ordering.

A Room Settings session should track:

- Room identifier.
- Current editor.
- Participants waiting for editing access.
- Relevant session or lock state.

When a participant opens the settings:

1. The backend checks whether the participant belongs to the room.
2. If no editor exists, the participant receives the lock.
3. Otherwise, the participant is added to the waiting queue.
4. The participant receives the appropriate editor or read-only state.

When the editor releases the lock:

1. The backend removes or invalidates the current ownership.
2. The next eligible participant is selected.
3. Ownership is transferred atomically.
4. All relevant participants receive an update.

The backend must prevent two participants from acquiring the lock simultaneously.

Handle duplicate open/close requests, disconnects, and stale queue entries.

Use transactional database operations or an appropriate concurrency-control mechanism.

## 9. Game Logic Architecture

Game logic must be authoritative on the backend.

The backend manages:

- Game lifecycle.
- Round lifecycle.
- Target selection.
- Timer deadlines.
- Submission validation.
- Scoring.
- Winner determination.

The frontend displays the game state and submits player actions.

Do not rely on frontend timers or frontend scoring as authoritative values.

The backend should use a single authoritative deadline for each round. Clients should calculate their displayed countdown using synchronized timing information.

### 9.1 State Pattern

Use the State pattern to represent game lifecycle behavior.

Each state should define or coordinate the operations allowed in that state.

For example, starting a round should only be possible from an appropriate game state.

### 9.2 Command Pattern

Use the Command pattern for selected application operations where encapsulating an action is useful.

Potential examples:

- Start game.
- Join room.
- Leave room.
- Update room settings.
- Submit detection.

Do not introduce command classes for every trivial operation without a meaningful benefit.

### 9.3 Strategy Pattern

Use the Strategy pattern for detection validation.

This allows the application to separate validation rules from the game flow and support different validation strategies.

## 10. WebRTC Architecture

WebRTC is used for live video communication.

The initial approach should be peer-to-peer communication suitable for small rooms.

Each participant establishes peer connections with other participants.

WebSocket signaling is used to exchange:

- SDP offers.
- SDP answers.
- ICE candidates.

STUN and TURN configuration should be supported where necessary.

The initial implementation can use a mesh topology for a small number of participants. A media server/SFU is outside the initial scope unless performance testing shows it is necessary.

Audio tracks are not required.

The application must clean up peer connections and media tracks when participants leave.

## 11. Authentication and Security

The backend must:

- Hash passwords securely.
- Validate authenticated requests.
- Check room membership.
- Check role-based permissions.
- Validate WebSocket connections and incoming messages.
- Prevent unauthorized access to room data.
- Validate game submissions.
- Protect configuration and secrets through environment variables.

### 11.1 Token Flow

- `POST /auth/login` returns a short-lived JWT access token (15 min) and an opaque refresh token (24 h from login).
- Clients send `Authorization: Bearer <access_token>`. The `get_current_user` dependency (`CurrentUser`) checks the token and loads the user, so protected routes declare it as a parameter. WebSocket connections will authenticate with the same access token.
- `POST /auth/refresh` rotates the refresh token: the old one is revoked and the new one keeps the original expiry. If a rotated-out token is presented again, all of that user's refresh tokens are revoked.
- `POST /auth/logout` revokes the refresh token. The access token stays valid until it expires.
- Guests (M3b) get the same token pair from `POST /rooms/{code}/join-as-guest`, which needs no login and creates a guest bound to that room. Guests can't use `/auth/login`. When the room ends, its guests' refresh tokens are revoked and their access tokens return 401. The guest rows are kept, so the room's history stays intact.
- Application services raise domain errors, and the API maps them to HTTP status codes: 401 authentication, 403 permission, 404 not found, 409 conflict, 422 validation.

### 11.2 Auth API Notes for Clients

- Full schema: `/docs` or `/openapi.json`. Login takes JSON; `expires_in` is in seconds.
- Errors are `{"detail": ...}`: a string for domain errors, a list for FastAPI request validation (422).
- Store the new refresh token after every refresh, and allow one refresh request at a time. A 401 from `/auth/refresh` means log in again.
- Logout sends the refresh token in the body.

Never commit `.env` files, credentials, tokens, or other secrets.

Use environment variable examples in `.env.example` without real credentials.

## 12. Testing Architecture

### Backend

Use Pytest.

Important test areas:

- Authentication.
- Authorization.
- Room creation and joining.
- Room capacity.
- Room Settings locking.
- Lock queue ordering and transfer.
- Game state transitions.
- Round lifecycle.
- Detection validation.
- Concurrent submissions.
- Scoring.
- Event processing and duplicate prevention.

### Frontend

Use Vitest and appropriate React testing utilities.

Important test areas:

- Authentication forms.
- Room interfaces.
- Room Settings permissions.
- Game state rendering.
- Chat and activity components.
- Detection integration.
- UI behavior during connection changes.

Test important business rules independently of the UI and framework wherever possible.

## 13. Architectural Principles

Follow these principles throughout implementation:

1. Keep the architecture modular but avoid unnecessary complexity.
2. Keep domain rules independent of framework and infrastructure details.
3. Keep the backend authoritative for game state and permissions.
4. Use SQLAlchemy for database access and Alembic for migrations.
5. Use WebSockets for client synchronization.
6. Use RabbitMQ for asynchronous backend event processing.
7. Use WebRTC exclusively for video communication.
8. Run object detection in the browser.
9. Handle concurrency explicitly where multiple participants can perform operations simultaneously.
10. Add abstractions and design patterns only where they improve maintainability.
11. Keep the frontend and backend contracts consistent.
12. Do not introduce additional infrastructure without a concrete requirement.
