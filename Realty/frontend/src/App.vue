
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
        <router-link class="nav-link" :to="{ name: 'realty_list' }">Size filter</router-link>
        <router-link class="nav-link" :to="{ name: 'first' }">Playground 1</router-link>
        <router-link class="nav-link" :to="{ name: 'second' }">Playground 2</router-link>
        <!-- Plain link, not router-link: leaves the Vue app for the Flask landing page -->
        <a class="nav-link" href="/">All versions</a>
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
    </div>
  </footer>
</template>

<script setup>


</script>
