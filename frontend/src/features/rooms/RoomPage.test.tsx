import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { expect, test, vi } from 'vitest'
import App from '../../App'
import { ApiError } from '../../lib/api'
import { AuthContext, type AuthContextValue } from '../auth/authContext'
import { getRoom, joinRoom, type Room } from './roomsApi'

vi.mock('./roomsApi')

const LOGGED_IN_AS_MARKO: AuthContextValue = {
  status: 'authenticated',
  user: {
    id: 2,
    username: 'marko',
    email: 'marko@example.com',
    created_at: '2026-01-01T00:00:00',
    is_guest: false,
    guest_room_code: null,
  },
  login: vi.fn(),
  register: vi.fn(),
  joinAsGuest: vi.fn(),
  logout: vi.fn(),
  checkSession: vi.fn(),
}

const ROOM: Room = {
  code: 'K7M2QX',
  name: 'Friday game',
  max_players: 4,
  players: [
    { user_id: 1, username: 'ana', display_name: 'ana', is_guest: false, is_host: true },
    {
      user_id: 2,
      username: 'marko',
      display_name: 'marko',
      is_guest: false,
      is_host: false,
    },
  ],
}

test('a logged-in visitor joins only after confirming', async () => {
  vi.mocked(getRoom).mockRejectedValue(new ApiError(403, 'You are not a member.'))
  vi.mocked(joinRoom).mockResolvedValue(ROOM)

  render(
    <MemoryRouter initialEntries={[`/room/${ROOM.code}`]}>
      <AuthContext.Provider value={LOGGED_IN_AS_MARKO}>
        <App />
      </AuthContext.Provider>
    </MemoryRouter>,
  )

  const enterButton = await screen.findByRole('button', { name: 'Enter as @marko' })
  expect(joinRoom).not.toHaveBeenCalled()

  fireEvent.click(enterButton)
  await screen.findByRole('heading', { name: ROOM.name })
  expect(joinRoom).toHaveBeenCalledWith(ROOM.code)
})
