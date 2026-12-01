import { createRouter, createWebHistory } from 'vue-router'
import FirstPage from '@/pages/FirstPage.vue'
import SecondPage from '@/pages/SecondPage.vue'
import Realty from '@/pages/Realty.vue'
import RealtyListPage from '@/pages/RealtyListPage.vue'
import LoginPage from '@/pages/LoginPage.vue'
import AdminPage from '@/pages/AdminPage.vue'
import { useAuthStore } from '@/stores/auth'

// Flask serves the built app under /vue, the Vite dev server serves it at the root.
const base = window.location.pathname.startsWith('/vue') ? '/vue/' : import.meta.env.BASE_URL

const router = createRouter({
  history: createWebHistory(base),
  routes: [
    {
      path: '/',
      name: 'home',
      component: Realty,
    },
    {
      path: '/first-page',
      name: 'first',
      component: FirstPage,
    },
    {
      path: '/second-page',
      name: 'second',
      component: SecondPage,
    },
    {
      path: '/realty',
      name: 'realty',
      component: Realty,
    },
    {
      path: '/realty-list',
      name: 'realty_list',
      component: RealtyListPage,
    },
    {
      path: '/login',
      name: 'login',
      component: LoginPage,
    },
    {
      path: '/admin',
      name: 'admin',
      component: AdminPage,
      meta: { requiresAdmin: true },
    }
  ],
})

// Route guard: the admin page needs a logged-in admin.
// The API checks the role again on every request, this only keeps the UI tidy.
router.beforeEach(async (to) => {
  const auth = useAuthStore()
  await auth.ensureLoaded()

  if (to.meta.requiresAdmin && !auth.isLoggedIn) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.meta.requiresAdmin && !auth.isAdmin) {
    return { name: 'home' }
  }
  if (to.name === 'login' && auth.isLoggedIn) {
    return { name: 'home' }
  }
})

export default router
