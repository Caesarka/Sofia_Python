<template>
  <div>
    <div class="toolbar">
      <div class="chips">
        <button
          v-for="f in filters"
          :key="f.value"
          class="chip"
          :class="{ active: status === f.value }"
          @click="status = f.value"
        >{{ f.label }}</button>
      </div>
      <span class="muted">{{ listings.length }} shown</span>
    </div>

    <p v-if="error" class="alert" role="alert">{{ error }}</p>
    <p v-if="loading" class="muted">Loading…</p>

    <div v-else class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th></th><th>Listing</th><th>Price</th><th>Realtor</th><th>Status</th><th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in listings" :key="item.id">
            <td><img class="thumb" :src="item.image || defaultImage" alt="" @error="onImageError"></td>
            <td>
              <div class="cell-main">{{ item.title }}</div>
              <div class="cell-sub">{{ item.address }}, {{ item.city }}</div>
            </td>
            <td>{{ formatPrice(item.price) }}</td>
            <td>
              <div>{{ item.owner?.name || '—' }}</div>
              <div class="cell-sub">{{ item.owner?.email }}</div>
            </td>
            <td>
              <span class="badge" :class="`status-${item.status}`">{{ item.status_label }}</span>
              <div v-if="item.expires_at" class="cell-sub">until {{ item.expires_at.slice(0, 10) }}</div>
            </td>
            <td class="actions">
              <!-- The API tells us which actions are allowed for this listing -->
              <button
                v-for="a in item.actions"
                :key="a.action"
                class="btn btn-sm"
                :class="{ publish: 'btn-primary', delete: 'btn-danger' }[a.action] || 'btn-outline'"
                style="margin-left: 6px;"
                :disabled="busyId === item.id"
                @click="moderate(item, a)"
              >{{ a.label }}</button>
            </td>
          </tr>
          <tr v-if="listings.length === 0">
            <td colspan="6" class="muted" style="text-align: center; padding: 32px;">Nothing here.</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'

const emit = defineEmits(['changed'])

const filters = [
  { value: 'pending', label: 'Pending review' },
  { value: 'active', label: 'Active' },
  { value: 'on_hold', label: 'On hold' },
  { value: 'sold', label: 'Sold' },
  { value: 'withdrawn', label: 'Withdrawn' },
  { value: 'expired', label: 'Expired' },
  { value: '', label: 'All' },
]
const defaultImage = '/assets/default.jpg'
const status = ref('pending')
const listings = ref([])
const loading = ref(false)
const error = ref('')
const busyId = ref(null)

const priceFormat = new Intl.NumberFormat('en-CA', { style: 'currency', currency: 'CAD', maximumFractionDigits: 0 })
const formatPrice = (value) => priceFormat.format(Number(value) || 0)

function onImageError(event) {
  if (!event.target.src.endsWith(defaultImage)) event.target.src = defaultImage
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const query = status.value ? `?status=${status.value}` : ''
    const response = await fetch(`/api/admin/realties${query}`, { credentials: 'include' })
    if (!response.ok) throw new Error('Could not load listings')
    listings.value = await response.json()
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function moderate(item, { action, label }) {
  if (action === 'delete' && !confirm(`Delete "${item.title}"? This cannot be undone.`)) return
  busyId.value = item.id
  error.value = ''
  try {
    // Delete is the normal listing endpoint (admins are allowed); the rest is moderation.
    const response = action === 'delete'
      ? await fetch(`/api/realty/${item.id}`, { method: 'DELETE', credentials: 'include' })
      : await fetch(`/api/admin/realties/${item.id}/${action}`, { method: 'PATCH', credentials: 'include' })
    if (!response.ok) throw new Error(`"${label}" failed for "${item.title}"`)
    await load()
    emit('changed')
  } catch (e) {
    error.value = e.message
  } finally {
    busyId.value = null
  }
}

watch(status, load)
onMounted(load)
</script>
