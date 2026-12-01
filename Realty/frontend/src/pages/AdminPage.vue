<template>
  <div class="page-head">
    <div>
      <h1>Admin panel</h1>
      <p class="muted">Review new listings before they go public and manage user accounts.</p>
    </div>
  </div>

  <nav class="tabs">
    <button class="tab" :class="{ active: tab === 'listings' }" @click="tab = 'listings'">
      Listings <span class="count">{{ pendingCount ?? '…' }} pending</span>
    </button>
    <button class="tab" :class="{ active: tab === 'users' }" @click="tab = 'users'">Users</button>
  </nav>

  <AdminListings v-if="tab === 'listings'" @changed="loadPendingCount" />
  <AdminUsers v-else />
</template>

<script setup>
import { ref, onMounted } from 'vue'
import AdminListings from '@/components/admin/AdminListings.vue'
import AdminUsers from '@/components/admin/AdminUsers.vue'

const tab = ref('listings')
const pendingCount = ref(null)

async function loadPendingCount() {
  const response = await fetch('/api/admin/realties?status=pending', { credentials: 'include' })
  pendingCount.value = response.ok ? (await response.json()).length : null
}

onMounted(loadPendingCount)
</script>
