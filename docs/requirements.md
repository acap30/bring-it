# Bringit – Requirements

## 1. Project Overview

Bringit is a real-time multiplayer web application built around a game in which players compete to find and present objects detected through their webcams.

Players can create private rooms, invite others, communicate through live video and text chat, and compete in multiple rounds. During each round, players receive a target object and have a limited amount of time to find and show it to their camera.

Object detection is performed directly in the browser using a machine learning model. The first player to successfully submit a valid detection wins the round and receives a point.

The application must support multiple independent rooms operating simultaneously.

## 2. Project Goals

The main goals are:

- Provide a functional real-time multiplayer game experience.
- Support private rooms with multiple participants.
- Enable live video communication between players.
- Provide real-time text chat.
- Detect objects using browser-based AI.
- Synchronize game state, rounds, timers, and scores across all participants.
- Implement shared Room Settings with pessimistic locking.
- Persist application data using a relational database and ORM.
- Demonstrate appropriate object-oriented design and software design patterns.

## 3. User Roles

### 3.1 Registered User

A registered user can:

- Register and log in.
- Create a room.
- Join an existing room using its code.
- Participate in a game.
- Use video communication and text chat.
- View game activity and scores.

### 3.2 Guest

A guest joins a single room without registering by entering a display name. Within that room, a guest can:

- Participate in a game.
- Use video communication and text chat.
- View game activity and scores.
- Leave and rejoin the room as the same guest.
- Inherit the host role when no registered user is left in the room.

A guest cannot create rooms or join other rooms, and loses access when the room ends. The room's history still shows the guest.

### 3.3 Room Host

The room host is the user who creates the room.

In addition to regular participant functionality, the host can:

- Manage room configuration.
- Start the game when the required conditions are met.
- Control host-specific operations.
- Manage the room lifecycle where applicable.

Being the host does not automatically mean that the host currently owns the Room Settings editing lock.

### 3.4 Room Settings Editor

The Room Settings editor is the participant who currently holds the editing lock.

Only this participant can modify shared Room Settings while the settings window is open.

The editor may or may not be the room host, depending on the locking queue.

## 4. Authentication and Authorization

The application must provide:

- User registration.
- User login.
- Room-scoped guest access without registration.
- Secure password storage.
- Authentication for protected operations.
- Authorization based on user roles and room membership.

The backend must validate permissions independently. Hiding or disabling frontend controls is not sufficient authorization.

## 5. Room Management

Users must be able to create and join private rooms.

Each room must have:

- A unique room code.
- A host.
- A configurable maximum number of players.
- A list of active participants.
- Room configuration.
- A room lifecycle status.

Required functionality:

- Create a room.
- Join a room using its code.
- Leave a room.
- Display current participants.
- Track participant connection status.
- Assign and maintain the host role.
- Prevent joining rooms that are full or unavailable.
- Support multiple independent rooms simultaneously.

The application must correctly handle participants disconnecting and reconnecting.

## 6. Shared Room Settings and Pessimistic Locking

Room Settings represent a shared document that can be viewed by multiple participants but edited by only one participant at a time.

The application must implement pessimistic locking with the following behavior:

1. When a participant opens Room Settings and no editor currently exists, that participant receives editing permission.
2. When another participant opens the same settings while an editor exists, they receive read-only access.
3. Read-only participants must receive setting changes in real time.
4. Participants waiting for editing permission must be maintained in a queue.
5. When the current editor closes Room Settings, disconnects, or otherwise releases the lock, the next eligible participant in the queue receives editing permission.
6. The new editor must be notified about the permission change.
7. The application must prevent simultaneous editing by multiple participants.

The locking mechanism must be enforced by the backend, not only by the frontend.

The system must also handle stale locks, unexpected disconnects, and participants leaving the room.

Room Settings editing permissions are independent of the room host role.

## 7. Game Configuration

The host must be able to configure the game before starting it.

Configuration should include:

- Object category or target object pool.
- Maximum number of players.
- Round duration.
- Number of rounds or winning score.

The exact configuration options should be implemented consistently across the frontend, backend, and database.

The game must validate configuration values before starting.

## 8. Multiplayer Game Functionality

The game consists of multiple rounds.

The agreed gameplay flow is:

1. The host starts the game.
2. The backend initializes the game and selects the target object for the round.
3. All participants receive the same target object.
4. A countdown starts and is synchronized across participants.
5. Each player searches for the requested object and presents it to their webcam.
6. Browser-based object detection attempts to recognize the object.
7. When a player obtains a valid detection, the frontend submits the result to the backend.
8. The backend validates the submission.
9. The first valid submission wins the round and receives a point.
10. The result is broadcast to all participants.
11. The next round begins, or the game finishes when the configured end condition is reached.

The backend is authoritative for:

- Game state.
- Round state.
- Round timing.
- Target object selection.
- Submission validation.
- Scoring.
- Winner determination.

The backend must prevent multiple players from winning the same round, including when valid submissions arrive nearly simultaneously.

### 8.1 Game States

The game should support the following states:

- `WAITING` – waiting for the host to start the game.
- `STARTING` – preparing the game and initial round.
- `IN_PROGRESS` – a round is active.
- `ROUND_ENDED` – the current round has ended.
- `FINISHED` – the game has finished.

Invalid state transitions must be rejected.

### 8.2 Scoring

- A player receives one point for winning a round.
- Only one player can win a round.
- Scores must remain synchronized across participants.
- The final winner is determined using the configured winning condition.

## 9. AI Object Detection

Object detection must run in the browser.

The planned implementation uses:

- TensorFlow.js.
- COCO-SSD object detection model.

The application must:

- Request camera permission.
- Display the local camera stream.
- Run object detection against camera frames.
- Display detection information where appropriate.
- Compare detected labels with the current target object.
- Apply a confidence threshold.
- Submit detection results to the backend.

Continuous camera frames should not be sent to the backend for normal detection processing.

The backend must independently validate the submitted result using available game information, including:

- Participant identity.
- Active game and round.
- Current target object.
- Round status.
- Submission time.
- Detection label.
- Confidence threshold.

Browser-based detection results are not inherently trustworthy. The implementation should be structured so that stronger server-side verification could be introduced later if required.

## 10. Video Communication

Players must be able to see one another through live video communication.

The application will use WebRTC.

Requirements:

- Request camera permission.
- Display the local video stream.
- Establish video connections with other participants.
- Display remote video streams.
- Handle participants joining and leaving.
- Handle connection failures and camera permission errors.
- Release camera and peer connection resources when leaving a room.

Video communication is required. Audio communication is intentionally excluded from the project scope.

## 11. Real-Time Text Chat

Participants must be able to exchange text messages during a room session.

Requirements:

- Send and receive messages in real time.
- Display the sender and message timestamp.
- Synchronize messages between room participants.
- Associate messages with the correct room.
- Prevent users who are not room members from sending messages to that room.

## 12. Game Activity

The application must provide a game activity area showing important events, such as:

- Participants joining or leaving.
- Game starting.
- New rounds starting.
- Players finding the requested object.
- Score changes.
- Round completion.
- Game completion.

Activity updates must be synchronized in real time.

## 13. User Interface

The interface should provide a clear and simple multiplayer experience.

The main room interface should include:

- A video grid displaying all participants.
- A clearly visible target object and countdown timer.
- Game scores and relevant game information.
- Camera controls.
- A text chat panel.
- A game activity panel.
- Room Settings access for authorized participants.

The video grid should be the primary visual element.

The chat and activity panels should be independently collapsible so they do not unnecessarily occupy screen space.

Room Settings must clearly indicate whether the current participant has editing or read-only access.

The interface must adapt to different screen sizes where reasonably possible.

## 14. Data Persistence

The application must persist relevant domain data in MySQL using SQLAlchemy ORM.

Database schema changes must be managed using Alembic migrations.

Persistent information should include, where applicable:

- Users.
- Rooms.
- Room participants.
- Categories and game objects.
- Games and rounds.
- Round submissions.
- Game events and relevant activity history.

The database must maintain appropriate relationships, constraints, and data integrity.

## 15. Software Design Requirements

The application must demonstrate meaningful use of object-oriented design and software design patterns.

The planned patterns are:

### State Pattern

Use the State pattern to manage game lifecycle behavior and valid game state transitions.

### Command Pattern

Use the Command pattern to encapsulate relevant user operations, such as room or game actions, where it provides a clear benefit.

### Strategy Pattern

Use the Strategy pattern to encapsulate object detection validation strategies, allowing validation behavior to be extended or changed without modifying the core game logic.

Patterns must be implemented in the domain/application logic where appropriate. Merely using framework features does not satisfy this requirement.

## 16. Reliability and Error Handling

The application must handle:

- Invalid user input.
- Unauthorized operations.
- Invalid game state transitions.
- Full or unavailable rooms.
- Unexpected participant disconnections.
- WebSocket connection failures.
- WebRTC connection failures.
- Camera permission errors.
- Invalid object detection submissions.
- Duplicate or simultaneous round submissions.
- RabbitMQ publishing and consumption failures.
- Database errors.

The application should avoid inconsistent game state and duplicate processing of events.

## 17. Initial Project Scope

The initial implementation focuses on a working multiplayer experience with:

- Authentication.
- Room creation and joining.
- Shared Room Settings with pessimistic locking.
- Game lifecycle and rounds.
- Browser-based object detection.
- Real-time video.
- Real-time text chat.
- Game activity and score synchronization.
- Persistent domain data and events.

Features not required by the agreed project scope should not be introduced without a clear reason.
