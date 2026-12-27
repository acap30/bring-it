import { apiRequest } from '../../lib/api'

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

export function leaveRoom(code: string): Promise<void> {
  return apiRequest<void>(`${roomPath(code)}/leave`, { method: 'POST', auth: true })
}

function roomPath(code: string): string {
  return `/rooms/${encodeURIComponent(code)}`
}
