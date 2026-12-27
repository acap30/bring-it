import { apiRequest, type TokenPair } from '../../lib/api'

export type RoomPlayer = {
  user_id: number
  username: string
  /** Not unique in a room; the username is. */
  display_name: string
  is_guest: boolean
  is_host: boolean
}

export type Room = {
  code: string
  name: string
  max_players: number
  /** Active players only, in the order they joined. */
  players: RoomPlayer[]
}

export function createRoom(name: string): Promise<Room> {
  return apiRequest<Room>('/rooms', { method: 'POST', body: { name }, auth: true })
}

/** Only for active members: anyone else gets a 403. */
export function getRoom(code: string): Promise<Room> {
  return apiRequest<Room>(roomPath(code), { auth: true })
}

/** Joining again as a member just returns the room. */
export function joinRoom(code: string): Promise<Room> {
  return apiRequest<Room>(`${roomPath(code)}/join`, { method: 'POST', auth: true })
}

/** Always creates a new guest. Use joinAsGuest from useAuth(), which also starts the session. */
export function joinRoomAsGuest(code: string, displayName: string): Promise<TokenPair> {
  return apiRequest<TokenPair>(`${roomPath(code)}/join-as-guest`, {
    method: 'POST',
    body: { display_name: displayName },
  })
}

export function leaveRoom(code: string): Promise<void> {
  return apiRequest<void>(`${roomPath(code)}/leave`, { method: 'POST', auth: true })
}

function roomPath(code: string): string {
  return `/rooms/${encodeURIComponent(code)}`
}
