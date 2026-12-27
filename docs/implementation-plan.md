# Bringit – Implementation Plan

## 1. Development Approach

The project will be implemented incrementally using the milestones below.

Each milestone represents a major development phase. Work should be divided into smaller tasks and GitHub Issues when implementation begins.

The goal is to maintain a working application throughout development rather than implementing the entire system at once.

### General Rules

- Work on one milestone at a time whenever practical.
- Create feature branches from `dev`.
- Merge completed and tested features into `dev` through pull requests.
- Keep `main` stable.
- Write tests for important business rules.
- Update documentation when architecture or implementation decisions change.
- Do not implement future features prematurely.
- Review the existing project structure before introducing new files or abstractions.

## 2. Milestones

### M1 – Project Initialization

**Goal:** Establish the initial frontend and backend project structure.

Tasks:

- [x] Initialize the repository structure.
- [x] Set up the FastAPI backend.
- [x] Set up the React, TypeScript, and Vite frontend.
- [x] Configure Tailwind CSS.
- [x] Configure dependencies.
- [x] Set up environment variable handling.
- [x] Add `.gitignore` and `.env.example`.
- [x] Configure basic application startup.
- [x] Establish the initial MySQL connection configuration.
- [x] Add basic development instructions to the README.

**Completion criteria:**

- Frontend starts successfully.
- Backend starts successfully.
- Project structure is established.
- Environment-specific configuration is handled correctly.
- Sensitive files are excluded from version control.

### M2 – Database & Authentication

**Goal:** Establish persistent storage and authenticated users.

Backend tasks:

- [x] Configure SQLAlchemy.
- [x] Configure database sessions and connection management.
- [x] Configure Alembic.
- [x] Create the initial database schema.
- [x] Implement user registration.
- [x] Implement password hashing.
- [x] Implement login and authentication.
- [x] Implement authentication dependencies.
- [x] Implement authorization foundations.
- [x] Add backend tests for authentication and user operations.

Frontend tasks:

- [x] Add client-side routing (home, login, register).
- [x] Build the login and registration pages.
- [x] Add form validation and a password strength indicator.
- [x] Connect the forms to the backend auth API.
- [x] Manage the authenticated user state and protect routes.

**Completion criteria:**

- Users can register and log in.
- Users can register and log in through the frontend.
- Passwords are stored securely.
- Protected endpoints require authentication.
- Database schema is managed through migrations.
- Authentication tests pass.

**Decisions:**

- **Login** uses username + password. Registration also requires a unique email, which is stored lowercased.
- **Username:** 3–32 characters from `[A-Za-z0-9_-]`. Uniqueness ignores case through the `utf8mb4_0900_ai_ci` collation, which is set explicitly on the tables. The name is displayed as typed.
- **Password:** 8–128 characters, with at least one character that is not a letter (a digit or a special character). Hashed with Argon2 (`argon2-cffi`).
- **Access token:** JWT (HS256, `JWT_SECRET_KEY`), valid for 15 minutes and sent as `Authorization: Bearer`. It can't be revoked before it expires. We kept 15 minutes, a common default for SPAs, because shorter lifetimes add refresh traffic without much security gain. If instant revocation is needed later (log out everywhere, password change), add a `tokens_valid_after` column on `users` and compare it with the token's `iat`; a shorter lifetime isn't the answer.
- **Refresh token:** an opaque random value. Only its SHA-256 hash is stored, in `refresh_tokens`. It is valid for 24 hours from login, and each `/auth/refresh` rotates it while the new token keeps the original expiry. Presenting a token that was already rotated out revokes all of that user's refresh tokens (replay detection). Logout revokes the token. Because of this, the frontend must allow only one refresh request at a time.
- **Unit of work:** application services commit explicitly through a `UnitOfWork` port. Token rotation needs an atomic revoke + insert, and an explicit commit doesn't depend on when FastAPI runs a yield dependency's teardown. Rows read for rotation are locked with `SELECT … FOR UPDATE`.
- **Authorization foundation:** `CurrentUser` dependency, plus domain errors mapped to HTTP (`AuthenticationError` → 401, `PermissionDeniedError` → 403, …). Room membership and host checks build on this in M3.
- **Datetimes** are stored as naive UTC in whole seconds and set in Python, not with MySQL `NOW()`.
- **Not done yet:** expired refresh-token rows aren't cleaned up, and login has no rate limiting.
- **Frontend session:** the access token is kept in memory only, and the refresh token in `localStorage` so a reload keeps the user logged in. All auth requests go through `frontend/src/lib/api.ts`, which refreshes on a 401 and retries once. Only one refresh runs at a time: requests in a tab share the in-flight refresh, and a Web Lock serializes refreshes across tabs (the stored token is re-read inside the lock). This prevents the backend's replay detection from logging the user out.
- **Frontend validation** mirrors the backend rules (`backend/app/domain/users.py`) for UX only. The password strength bar (low / medium / high) is a hint and isn't enforced.
- **Routes:** `/login` and `/register` are only for logged-out users. The guard is UX only; the backend enforces authentication. `/` required login in M2 and is public since M3 (see M3 decisions).

### M3 – Room Management

**Goal:** Implement private multiplayer rooms and participant management.

Backend tasks:

- [x] Implement room creation.
- [x] Generate unique room codes.
- [x] Implement room lookup by code.
- [x] Implement joining a room.
- [x] Implement leaving a room.
- [x] Implement room capacity validation.
- [x] Implement participant management.
- [x] Implement host assignment.
- [x] Implement room lifecycle status.
- [x] Keep membership separate from connection status: `RoomPlayer.is_active` is false only after the player leaves, and nothing in M3 treats a missing client as a leave. Disconnect detection comes with the WebSockets in M4 (see Decisions).
- [x] Add room-related backend tests.

Frontend tasks:

- [x] Build the home page (replaces the `/` placeholder): create a room, or join one by code.
- [x] Add the room page at `/room/:roomCode`, showing the room code, participants and host. A visitor who isn't in the room is asked how to enter, so a shared link works on its own.
- [x] After creating a room, take the host to its room page and show the room code and the share URL (`<origin>/room/<roomCode>`), each with a copy-to-clipboard button.
- [x] Implement leaving a room from the UI.
- [x] Show room errors (room not found, room full, room unavailable).
- [x] Connect the home and room pages to the backend room API through `src/lib/api.ts` (calls are in `src/features/rooms/roomsApi.ts`).

**Completion criteria:**

- Authenticated users can create and join rooms.
- Users can create, join and leave rooms through the frontend.
- After creating a room, the host can copy the room code and the share URL; opening the URL joins the room.
- Room membership is validated.
- Room capacity is enforced.
- Host and participant information is maintained.
- Multiple independent rooms can operate simultaneously.

**Decisions:**

- **Public pages:** `/` and `/room/:roomCode` open without login. No room data is requested until the user logs in, and the backend enforces access.
- **Creating a room** requires login. The "Create room" button sends logged-out users to login, then back to the open form.
- **Entering a room:** members go straight in. Anyone else gets a choice screen, both from a shared link and from a code typed on the home page: log in, or enter as the current user or with another account. After logging in or registering there, the user enters without being asked again. "Enter as guest" was added in M3b.
- **Participant list:** correct after a reload, without polling. Live updates come with the WebSockets.
- **Host and lifecycle:** when the host leaves, the registered user who joined earliest becomes host, or the earliest guest if only guests are left (guests: M3b). Rejoining counts as a new join: the player goes to the back of the order and doesn't get the host role back. When the last player leaves, the room ends for good and can't be joined again.
- **Capacity under simultaneous joins:** join and leave lock the room row before reading its players. The engine uses `READ COMMITTED`, because under MySQL's default isolation a request that waited for the lock would still count players from before it.
- **Room API:**
  - `POST /rooms` with `{name}` returns the room (201). The name is 1–50 characters after trimming. `max_players` is always 4 for now and can't be set in the request.
  - `GET /rooms/{code}` returns the room to active members only; 403 for anyone else, 404 if it doesn't exist.
  - `POST /rooms/{code}/join` returns the room; 404 if it doesn't exist, 409 if it is full or unavailable. Joining again as a member returns the room and changes nothing.
  - `POST /rooms/{code}/leave` returns 204; 403 if the user isn't an active member, 404 if the room doesn't exist.
  - A room is `{code, name, max_players, players}`, where `players` lists active players as `{user_id, username, display_name, is_guest, is_host}`. Codes are 6 uppercase characters without 0/O and 1/I, and lookups ignore case.

### M3b – Guest Participation

**Goal:** Let players join and play without registering.

Backend tasks:

- [x] Alembic migration on `users`: add an `is_guest` flag and a `guest_room_id` FK to `rooms` (set only for guests); make `email` and `password_hash` nullable for guests.
- [x] "Join room as guest" endpoint: takes a room code and a display name. In one transaction it checks the room can be joined (exists, open, not full), creates a guest user bound to that room with a generated unique username, joins the room and returns access + refresh tokens. If the room can't be joined, no guest is created.
- [x] Restrict guests to their room: reject room creation by guests and joining any room other than `guest_room_id` (`PermissionDeniedError` → 403). `is_guest` and the guest's room code are already exposed on the current user.
- [x] Rejoin: a guest who left can rejoin its own room as the same guest; the `RoomPlayer` is reactivated (capacity is checked again; the host role is not given back).
- [x] Revoke the refresh tokens of a room's guests in the same transaction that ends the room, and reject access tokens of guests whose room has ended (401). Guest rows are kept.
- [x] Reject guest accounts at `/auth/login`.
- [x] Add backend tests: guest join with no guest left behind on failure, guest refused room creation and other rooms, leave and rejoin as the same guest, a guest inheriting the host role, guests losing access when the room ends (their tokens return 401, their rows and history stay).

Frontend tasks:

- [x] Make the home page (`/`) and the room page accessible without login (done in M3).
- [x] Simplify the home page UI to two buttons: "Create room" and "Join room" (done in M3).
- [x] Make "Create room" send guests to the login page first, as it already does for logged-out visitors (UX only; the backend enforces it).
- [x] Enable "Enter as guest" on the room page's choice screen. A guest whose session belongs to this room rejoins right away as the same guest. Anyone else joins as a new guest.
- [x] Guest display name prompt on the room page: a visitor who enters as a new guest must enter a display name (validation mirrors the backend) before entering the room. Submitting it calls "join room as guest"; the room isn't shown until that succeeds. A new guest session replaces any previous one, so the browser holds one guest session at a time.
- [x] Keep the guest session through `useAuth()` / `src/lib/api.ts`, stored the same way as a registered session, together with the guest's room.
- [x] Clear the guest session in the frontend when the backend rejects it (401: the room ended or the refresh token expired).
- [x] Mark guests in the UI (header badge, participant list).

**Completion criteria:**

- The home page works without login and offers "Create room" and "Join room".
- A visitor without an account can join a room by code after entering a display name on the room page.
- A guest can leave and rejoin its room as the same guest, and enters any other room as a new guest.
- Guests can't create rooms or join other rooms; the backend enforces this.
- A guest can become host when the host leaves and no registered user is left in the room.
- When a room ends, its guests' tokens stop working. The room's history still shows them.
- Guests can't log in with a password.

**Decisions:**

- **Guests** are `users` rows with `is_guest = true`, no email and no password, bound to one room through `guest_room_id`. They get the same JWT access and refresh tokens, so `CurrentUser`, membership and host checks need little guest-specific code. A CHECK constraint on `users` enforces which fields a guest and a registered user have.
- **Current user:** `GET /users/me` returns `is_guest` and `guest_room_code` (null for registered users), and `email` is null for guests. It returns the code and not the room id, because the room API and the frontend routes only use codes.
- **Joining as a guest:** `POST /rooms/{code}/join-as-guest` with `{display_name}` needs no login and returns the same token pair as login (201); 404 if the room doesn't exist, 409 if it is full or unavailable, 422 if the name is invalid. It ignores any `Authorization` header and always creates a new guest.
- **Players in room responses** also carry `username` and `is_guest`, for registered users and guests alike, so the UI can mark guests.
- **Room-scoped lifetime:** a guest can act only within its room, and only until the room ends. The transaction that ends the room revokes its guests' refresh tokens, and `user_from_access_token` returns 401 for a guest whose room has ended, so access tokens stop working at once. `/auth/refresh` makes the same check, because a refresh running while the room ends could otherwise store a new token just after the revocation. Guest rows and their `RoomPlayer` rows are never deleted: `rooms.host_id` and the room's history refer to them.
- **Leaving:** an explicit leave only marks the guest's `RoomPlayer` inactive (and transfers the host role if the guest held it). That way chat, activity and score history stay intact, and the guest can rejoin with the display name they first joined with. Disconnects never delete a guest.
- **One guest session per browser:** joining another room as a guest replaces the stored session. If the guest then goes back to the first room, they join it as a new guest. The old guest stays inactive there. This keeps the single-session storage and refresh lock in `src/lib/api.ts`.
- **Switching sessions:** when a guest logs in, logs out or joins another room as a guest, the frontend first calls "leave" for the old room. Nobody can come back as that guest, so otherwise they would keep taking a place and keep the room open. If the call fails, switching continues anyway. Joining as a guest from an account logs the account out, but only after the join succeeds.
- **Ended guest sessions:** when the backend rejects a guest's refresh token, the frontend signs the guest out. If they are on their room's page, it sends them to the home page with a message. The stored room code is what identifies that page after a reload, when the current user can no longer be loaded.
- **Guest scope:** guests can't create rooms, which avoids unlimited anonymous room creation, and can only join their own room; both return 403. Host transfer prefers registered users, even over guests who joined earlier. A guest becomes host only when no registered user is left, so a room never has to close just because only guests remain. A guest who is host keeps the role until they leave, even if a registered user joins.
- **Routes:** `/` and the room page are already public (see M3 decisions). A guest is created only when a display name is submitted and the room can be joined, so just browsing or a failed join creates no guest rows.
- **Guest names:** the guest enters a display name on the room page (same character rules as usernames). The backend generates a unique username (`guest_` + 8 hex characters), and the display name goes in `RoomPlayer.display_name`. Display names may repeat within a room; `username` is what tells players apart, so the participant list shows it for everyone. Outside the room the UI shows only the guest's username, because `/users/me` doesn't return the display name. For registered users, the display name is their username.
- **Session lifetime:** the room's lifetime, capped by the refresh token's 24 h expiry. A guest can't log back in. After the token expires, the visitor comes back as a new guest.
- **Not done yet:** a guest can't be converted into a registered account. Joining as a guest has no rate limiting, so repeated join and leave calls can pile up guest rows.

### M4 – Room Settings & Document Locking

**Goal:** Implement shared Room Settings with pessimistic locking.

Tasks:

- [ ] Define the Room Settings data model.
- [ ] Implement settings retrieval and updates.
- [ ] Implement lock ownership.
- [ ] Implement the waiting queue.
- [ ] Implement editor assignment.
- [ ] Implement read-only access for other participants.
- [ ] Implement lock release.
- [ ] Implement automatic editor promotion.
- [ ] Handle participant disconnects and stale locks.
- [ ] Introduce the WebSocket infrastructure required for settings synchronization.
- [ ] Track each participant's connection status from their room WebSocket (connected or disconnected; a reconnect restores it), broadcast changes, and show it in the participant list. A disconnect doesn't make the player leave the room (moved here from M3).
- [ ] Broadcast settings updates and editor changes.
- [ ] Implement the Room Settings frontend.
- [ ] Add tests for locking, queue ordering, and concurrent access.

**Completion criteria:**

- Only one participant can edit settings at a time.
- Other participants can view settings.
- Changes are synchronized in real time.
- The next eligible participant receives editing access after lock release.
- Disconnects do not leave the document permanently locked.
- Participants can see who is connected, and reconnecting restores a participant's status.
- The backend enforces all locking rules.

### M5 – RabbitMQ & Event Persistence

**Goal:** Introduce asynchronous backend event processing and persistent event storage.

Tasks:

- [ ] Configure RabbitMQ.
- [ ] Implement event publishing.
- [ ] Define event structures and identifiers.
- [ ] Implement event consumers.
- [ ] Implement event persistence in MySQL.
- [ ] Define event processing and acknowledgment behavior.
- [ ] Handle failed message processing.
- [ ] Prevent duplicate event processing where necessary.
- [ ] Add tests for event publishing and consumption.
- [ ] Document the event flow.

**Completion criteria:**

- Backend components can exchange asynchronous events.
- Relevant events are persisted.
- Consumers handle failures appropriately.
- Duplicate deliveries do not cause duplicate persistence or unintended side effects.
- The event processing flow is documented.

### M6 – Game Logic & WebSockets

**Goal:** Implement the multiplayer game lifecycle and real-time game synchronization.

Tasks:

- [ ] Implement game and round domain models.
- [ ] Implement game lifecycle states.
- [ ] Apply the State pattern.
- [ ] Implement game initialization.
- [ ] Implement target object selection.
- [ ] Implement round initialization and deadlines.
- [ ] Implement round expiration.
- [ ] Implement player detection submissions.
- [ ] Implement backend submission validation.
- [ ] Implement atomic winner determination.
- [ ] Implement scoring.
- [ ] Implement game completion conditions.
- [ ] Implement WebSocket room communication.
- [ ] Define and implement real-time event contracts.
- [ ] Implement game activity updates.
- [ ] Implement real-time text chat.
- [ ] Implement frontend game state synchronization.
- [ ] Add tests for state transitions, concurrent submissions, scoring, and WebSocket behavior.

**Completion criteria:**

- A host can start a game.
- The backend controls game and round states.
- All participants receive synchronized game updates.
- Only one player can win a round.
- Scores are consistent across clients.
- Text chat works in real time.
- Important game events are visible in the activity area.

**Design pattern:** State pattern for game lifecycle behavior. Command pattern should be introduced for selected operations where it provides a clear architectural benefit.

### M7 – WebRTC Video Communication

**Goal:** Enable real-time video communication between room participants.

Tasks:

- [ ] Implement local camera access.
- [ ] Display the local video stream.
- [ ] Implement WebRTC peer connection management.
- [ ] Implement WebSocket-based signaling.
- [ ] Exchange SDP offers and answers.
- [ ] Exchange ICE candidates.
- [ ] Configure STUN/TURN support.
- [ ] Display remote video streams.
- [ ] Handle participants joining and leaving.
- [ ] Handle connection failures.
- [ ] Release media tracks and peer connections when leaving.
- [ ] Integrate video with the main room interface.

**Completion criteria:**

- Participants can see their own camera stream.
- Participants can see other room members.
- New participants can establish video connections.
- Disconnections and resource cleanup are handled correctly.
- Audio communication is not implemented.

### M8 – AI Object Detection

**Goal:** Integrate browser-based object detection into the game.

Tasks:

- [ ] Integrate TensorFlow.js.
- [ ] Load the COCO-SSD model.
- [ ] Implement camera frame processing.
- [ ] Display detected objects.
- [ ] Define detection label matching rules.
- [ ] Implement confidence thresholds.
- [ ] Implement the Strategy pattern for detection validation.
- [ ] Submit candidate detections to the backend.
- [ ] Integrate detection results with round validation.
- [ ] Handle unsupported or unrecognized objects.
- [ ] Optimize detection frequency and UI performance.
- [ ] Add tests for detection validation logic.

**Completion criteria:**

- The browser can detect supported objects.
- Detection results are compared with the current target.
- Valid candidate submissions reach the backend.
- The backend determines whether a submission is accepted.
- Successful detections update the game and score in real time.

### M9 – UI, Integration & Finalization

**Goal:** Complete the application, verify integration, and prepare the project for demonstration and deployment.

Tasks:

- [ ] Refine the main application interface.
- [ ] Complete the room lobby.
- [ ] Complete the participant video grid.
- [ ] Refine the target object and countdown display.
- [ ] Complete collapsible chat and activity panels.
- [ ] Refine Room Settings and permission indicators.
- [ ] Complete role-specific UI behavior.
- [ ] Verify frontend and backend integration.
- [ ] Perform end-to-end testing.
- [ ] Test multiple simultaneous rooms.
- [ ] Test disconnect and reconnect scenarios.
- [ ] Test important concurrency scenarios.
- [ ] Fix identified bugs.
- [ ] Review security and authorization.
- [ ] Review performance.
- [ ] Complete README and technical documentation.
- [ ] Prepare deployment configuration.
- [ ] Prepare the final project demonstration.

**Completion criteria:**

- The complete game flow works.
- All major application components are integrated.
- Important functional and concurrency scenarios are tested.
- Documentation is sufficient to understand and run the project.
- The application is ready for demonstration.

## 3. Design Pattern Placement

The selected design patterns should be implemented as part of the relevant development phases.

| Pattern  | Planned milestone | Purpose                                                 |
| -------- | ----------------- | ------------------------------------------------------- |
| State    | M6                | Manage game lifecycle and valid transitions             |
| Command  | M3, M4, M6        | Encapsulate selected user operations                    |
| Strategy | M8                | Support interchangeable detection validation strategies |

These patterns should solve actual design problems. Avoid implementing them artificially just to increase the number of patterns.

## 4. Branching Strategy

The repository uses the following branch structure:

- `main` – stable project version.
- `dev` – integration branch.
- `feature/*` – individual features.

Examples:

```text
feature/backend-setup
feature/frontend-setup
feature/authentication
feature/room-management
feature/room-locking
feature/event-persistence
feature/game-logic
feature/websocket-communication
feature/video-communication
feature/object-detection
```

Development rules:

1. Create feature branches from `dev` whenever possible.
2. Implement one logically cohesive feature per branch.
3. Open pull requests targeting `dev`.
4. Test and review changes before merging.
5. Keep feature branches up to date with `dev`.
6. Merge stable integration work from `dev` into `main`.

If a feature depends on another feature that has not yet been merged, coordinate the dependency rather than creating conflicting or duplicated implementations.

### Continuous Integration

GitHub Actions (`.github/workflows/ci.yml`) runs on pull requests into `dev` and `main` and on pushes to them. Feature branches get CI by opening a pull request; a draft is enough for early feedback.

- **Backend:** `ruff check`, `alembic upgrade head`, `alembic check` (models must match migrations), and `pytest` against a MySQL 8.0 service container, so integration tests run too. With `CI` set, `tests/conftest.py` fails the run if DB credentials are missing instead of skipping integration tests.
- **Frontend:** `npm run lint`, `npm test -- --run`, and `npm run build` (includes the type check), on Node 22.
- **No secrets:** the DB credentials and JWT key in the workflow are throwaway CI-only values. The token is read-only, and workflows from fork pull requests need approval before they run.
- When a milestone adds infrastructure the tests need (e.g. RabbitMQ in M5), add it to the workflow as a service.
- [x] Require the `backend` and `frontend` checks through branch protection on `dev` and `main`.

## 5. Progress Tracking

Use GitHub Milestones to track the major development phases and GitHub Issues to track individual implementation tasks.

Update this document as work progresses.

For each milestone:

- Mark completed tasks.
- Record important implementation decisions.
- Document deviations from the original plan.
- Update completion criteria if requirements change.

A milestone should only be considered complete when its functionality has been implemented and the relevant tests pass.

## 6. Current Status

- [x] M1 – Project Initialization
- [x] M2 – Database & Authentication
- [x] M3 – Room Management
- [x] M3b – Guest Participation
- [ ] M4 – Room Settings & Document Locking
- [ ] M5 – RabbitMQ & Event Persistence
- [ ] M6 – Game Logic & WebSockets
- [ ] M7 – WebRTC Video Communication
- [ ] M8 – AI Object Detection
- [ ] M9 – UI, Integration & Finalization
