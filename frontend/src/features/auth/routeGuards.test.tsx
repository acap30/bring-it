import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { expect, test } from 'vitest'
import App from '../../App'
import AuthProvider from './AuthProvider'

test('an anonymous user opening a protected page is redirected to login', () => {
  localStorage.clear()

  render(
    <MemoryRouter initialEntries={['/']}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  )

  expect(screen.getByRole('heading', { name: 'Log in' })).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Log out' })).toBeNull()
})
