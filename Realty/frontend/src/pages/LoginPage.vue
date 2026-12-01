<template>
  <div class="panel panel-narrow">
    <h1>Welcome back</h1>
    <p class="muted">Log in to manage listings or open the admin panel.</p>

    <form class="form" @submit.prevent="submit">
      <div v-if="error" class="alert" role="alert">{{ error }}</div>
      <div class="field">
        <label for="email">Email</label>
        <input id="email" v-model.trim="email" type="email" required placeholder="name@example.com">
      </div>
      <div class="field">
        <label for="password">Password</label>
        <input id="password" v-model="password" type="password" required>
      </div>
      <button type="submit" class="btn btn-primary btn-lg btn-block" :disabled="busy">
        {{ busy ? 'Logging in…' : 'Log in' }}
      </button>
    </form>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const email = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)

async function submit() {
  error.value = ''
  busy.value = true
  try {
    await auth.login(email.value, password.value)
    // Go back to the page that asked for login (e.g. /admin), or to the listings.
    router.push(route.query.redirect || { name: 'home' })
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
</script>
