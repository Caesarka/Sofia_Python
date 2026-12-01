<template>
  <div>
    <div class="toolbar">
      <form @submit.prevent="load">
        <input v-model.trim="query" class="input" type="search" placeholder="Search by name or email" style="min-width: 260px;">
        <button class="btn btn-outline" type="submit">Search</button>
      </form>
      <span class="muted">{{ users.length }} users</span>
    </div>

    <p v-if="error" class="alert" role="alert">{{ error }}</p>
    <p v-if="loading" class="muted">Loading…</p>

    <div v-else class="table-wrap">
      <table class="data-table">
        <thead>
          <tr><th>User</th><th>Role</th><th>Status</th><th>Registered</th><th></th></tr>
        </thead>
        <tbody>
          <tr v-for="user in users" :key="user.id">
            <td>
              <div class="cell-main">{{ user.name }}</div>
              <div class="cell-sub">{{ user.email }}</div>
            </td>
            <td><span class="badge badge-muted">{{ user.role }}</span></td>
            <td>
              <span class="badge" :class="user.status === 'active' ? 'badge-success' : 'badge-danger'">
                {{ user.status === 'active' ? 'Active' : 'Blocked' }}
              </span>
            </td>
            <td>{{ String(user.reg_date || '').slice(0, 10) }}</td>
            <td class="actions">
              <span v-if="user.id === currentUserId" class="cell-sub">You</span>
              <button
                v-else-if="user.status === 'active'"
                class="btn btn-danger btn-sm"
                :disabled="busyId === user.id"
                @click="setBlocked(user, true)"
              >Block</button>
              <button
                v-else
                class="btn btn-outline btn-sm"
                :disabled="busyId === user.id"
                @click="setBlocked(user, false)"
              >Unblock</button>
            </td>
          </tr>
          <tr v-if="users.length === 0">
            <td colspan="5" class="muted" style="text-align: center; padding: 32px;">No users found.</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const currentUserId = computed(() => auth.user?.id)

const query = ref('')
const users = ref([])
const loading = ref(false)
const error = ref('')
const busyId = ref(null)

async function load() {
  loading.value = true
  error.value = ''
  try {
    const params = query.value ? `?q=${encodeURIComponent(query.value)}` : ''
    const response = await fetch(`/api/admin/users${params}`, { credentials: 'include' })
    if (!response.ok) throw new Error('Could not load users')
    users.value = await response.json()
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function setBlocked(user, blocked) {
  if (blocked && !confirm(`Block ${user.email}? They will not be able to log in.`)) return
  busyId.value = user.id
  error.value = ''
  try {
    const action = blocked ? 'block' : 'unblock'
    const response = await fetch(`/api/admin/users/${user.id}/${action}`, { method: 'PATCH', credentials: 'include' })
    if (!response.ok) throw new Error((await response.json()).message || `Could not ${action} user`)
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    busyId.value = null
  }
}

onMounted(load)
</script>
