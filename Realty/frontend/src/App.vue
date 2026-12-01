
<template>
  <header class="site-header">
    <div class="container">
      <router-link class="brand" :to="{ name: 'home' }">
        <span class="brand-mark">R</span>
        Realty
        <span class="brand-tag">Vue</span>
      </router-link>
      <nav class="nav nav-main">
        <router-link class="nav-link" :to="{ name: 'home' }">Listings</router-link>
        <!-- Plain link, not router-link: leaves the Vue app for the Flask landing page -->
        <a class="nav-link" href="/">All versions</a>
      </nav>
      <nav class="nav">
        <template v-if="auth.isLoggedIn">
          <span class="nav-greeting">Hello, {{ auth.user.name }}</span>
          <router-link v-if="auth.isAdmin" class="nav-link" :to="{ name: 'admin' }">Admin</router-link>
          <button class="nav-link" @click="logout">Log out</button>
        </template>
        <router-link v-else class="btn btn-primary btn-sm" :to="{ name: 'login' }">Log in</router-link>
      </nav>
    </div>
  </header>

  <main class="page-main">
    <div class="container">
      <router-view />
    </div>
  </main>

  <footer class="site-footer">
    <div class="container">
      Realty demo · Vue 3 + Vite single-page app ·
      Compare with the <a href="/ssr">SSR</a> and <a href="/csr/realties">vanilla JS</a> versions
      <br>
      Playground:
      <router-link :to="{ name: 'realty_list' }">Size filter</router-link> ·
      <router-link :to="{ name: 'first' }">Reactivity</router-link> ·
      <router-link :to="{ name: 'second' }">Lists</router-link>
    </div>
  </footer>
</template>

<script setup>
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

async function logout() {
  await auth.logout()
  router.push({ name: 'home' })
}
</script>
