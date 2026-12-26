// FAKE room API: rooms live in localStorage until the backend endpoints exist.
// feature/room-integration replaces the function bodies with apiRequest calls
// (auth: true); the types and signatures are the contract and should stay the same.
//
// Codes for trying out errors: FULL and CLOSED fail on join, unknown codes are not found.
// To clear the fake data: localStorage.removeItem('bringit.fakeRooms')

import { ApiError, apiRequest } from '../../lib/api'
import type { User } from '../auth/authContext'

export type RoomPlayer = {
  user_id: number
  display_name: string
  is_host: boolean
}

export type Room = {
  code: string
  name: string
  max_players: number
  /** Active players only, in the order they joined. */
  players: RoomPlayer[]
}

/** POST /rooms */
export async function createRoom(name: string): Promise<Room> {
  const user = await currentUser()
  const rooms = loadRooms()
  const room: Room = {
    code: generateCode(),
    name: name.trim(),
    max_players: 4,
    players: [{ user_id: user.id, display_name: user.username, is_host: true }],
  }
  saveRooms({ ...rooms, [room.code]: room })
  return room
}

/** GET /rooms/{code}. Only for active members: anyone else gets a 403. */
export async function getRoom(code: string): Promise<Room> {
  const user = await currentUser()
  if (Object.hasOwn(JOIN_ERRORS, code)) throw notAMember()
  const room = findRoom(code)
  if (!isMember(room, user)) throw notAMember()
  return room
}

/** POST /rooms/{code}/join. Joining again as a member just returns the room. */
export async function joinRoom(code: string): Promise<Room> {
  const user = await currentUser()
  if (Object.hasOwn(JOIN_ERRORS, code)) throw new ApiError(409, JOIN_ERRORS[code])
  const room = findRoom(code)
  if (isMember(room, user)) return room
  if (room.players.length >= room.max_players) throw new ApiError(409, JOIN_ERRORS.FULL)

  const joined: Room = {
    ...room,
    players: [
      ...room.players,
      { user_id: user.id, display_name: user.username, is_host: false },
    ],
  }
  saveRooms({ ...loadRooms(), [code]: joined })
  return joined
}

/** POST /rooms/{code}/leave */
export async function leaveRoom(code: string): Promise<void> {
  const user = await currentUser()
  const room = findRoom(code)
  const remaining = room.players.filter((player) => player.user_id !== user.id)
  const rooms = loadRooms()
  if (remaining.length === 0) {
    delete rooms[code]
  } else {
    // If the host left, the player who joined earliest takes over.
    const hasHost = remaining.some((player) => player.is_host)
    rooms[code] = {
      ...room,
      players: remaining.map((player, index) =>
        !hasHost && index === 0 ? { ...player, is_host: true } : player,
      ),
    }
  }
  saveRooms(rooms)
}

// --- Fake storage, deleted together with the fake ---

const STORAGE_KEY = 'bringit.fakeRooms'
const DELAY_MS = 400
const CODE_LENGTH = 6
// No 0/O or 1/I, which are easy to mix up.
const CODE_CHARACTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'

const JOIN_ERRORS: Record<string, string> = {
  FULL: 'This room is full.',
  CLOSED: 'This room is no longer available.',
}

/** Waits like a real request, and fails with a 401 if the session is gone. */
async function currentUser(): Promise<User> {
  await new Promise((resolve) => setTimeout(resolve, DELAY_MS))
  return apiRequest<User>('/users/me', { auth: true })
}

function loadRooms(): Record<string, Room> {
  return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}') as Record<string, Room>
}

function saveRooms(rooms: Record<string, Room>): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(rooms))
}

function findRoom(code: string): Room {
  const rooms = loadRooms()
  if (!Object.hasOwn(rooms, code)) throw new ApiError(404, 'Room not found.')
  return rooms[code]
}

function isMember(room: Room, user: User): boolean {
  return room.players.some((player) => player.user_id === user.id)
}

function notAMember(): ApiError {
  return new ApiError(403, 'You are not a member of this room.')
}

function generateCode(): string {
  return Array.from(
    { length: CODE_LENGTH },
    () => CODE_CHARACTERS[Math.floor(Math.random() * CODE_CHARACTERS.length)],
  ).join('')
}
