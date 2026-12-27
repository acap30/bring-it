import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { expect, test, vi } from 'vitest'
import App from '../../App'
import AuthProvider from './AuthProvider'

test('a guest whose room has ended is signed out and sent home', async () => {
  localStorage.setItem('bringit.refreshToken', 'revoked-token')
  localStorage.setItem('bringit.guestRoom', 'K7M2QX')
  // The backend rejects everything this guest sends.
  const fetchMock = vi.fn<typeof fetch>(
    async () => new Response(JSON.stringify({ detail: 'Rejected.' }), { status: 401 }),
  )
  vi.stubGlobal('fetch', fetchMock)

  render(
    <MemoryRouter initialEntries={['/room/K7M2QX']}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  )

  await screen.findByText(/your guest session is over/i)
  expect(screen.getByRole('link', { name: 'Log in' })).toBeTruthy()
  expect(localStorage.getItem('bringit.refreshToken')).toBeNull()
  expect(localStorage.getItem('bringit.guestRoom')).toBeNull()

  // One refresh attempt, not a loop.
  expect(fetchMock).toHaveBeenCalledTimes(1)
  expect(String(fetchMock.mock.calls[0][0])).toContain('/auth/refresh')
})
