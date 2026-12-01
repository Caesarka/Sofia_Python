import { ref, computed } from 'vue'
import { defineStore } from 'pinia'

// Who is logged in. The JWT lives in an HTTP-only cookie that JavaScript cannot read,
// so we ask the API (/api/user/profile) instead of decoding the token ourselves.
export const useAuthStore = defineStore('auth', () => {
  const user = ref(null)
  const loaded = ref(false)

  const isLoggedIn = computed(() => user.value !== null)
  const isAdmin = computed(() => user.value?.role === 'admin')

  async function fetchMe() {
    try {
      const response = await fetch('/api/user/profile', { credentials: 'include' })
      user.value = response.ok ? await response.json() : null
    } catch (e) {
      console.error(e)
      user.value = null
    }
    loaded.value = true
    return user.value
  }

  // Loads the current user once (used by the router guard and the header).
  async function ensureLoaded() {
    if (!loaded.value) await fetchMe()
    return user.value
  }

  async function login(email, password) {
    const response = await fetch('/api/user/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify({ email, password }),
    })
    if (response.status === 401) throw new Error('Incorrect email or password.')
    if (response.status === 403) throw new Error('This account is blocked. Please contact the administrator.')
    if (!response.ok) throw new Error('Login failed. Please try again.')
    return fetchMe()
  }

  async function logout() {
    await fetch('/api/user/logout', { method: 'POST', credentials: 'include' })
    user.value = null
  }

  return { user, loaded, isLoggedIn, isAdmin, fetchMe, ensureLoaded, login, logout }
})
