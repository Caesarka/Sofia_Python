import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'

// Shared theme for all three front ends. Flask serves it from /assets;
// during `vite` development the /assets path is proxied to Flask.
const theme = document.createElement('link')
theme.rel = 'stylesheet'
theme.href = '/assets/css/theme.css'
document.head.appendChild(theme)

const app = createApp(App)

app.use(createPinia())
app.use(router)

app.mount('#app')
