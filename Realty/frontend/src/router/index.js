import { createRouter, createWebHistory } from 'vue-router'
import FirstPage from '@/pages/FirstPage.vue'
import SecondPage from '@/pages/SecondPage.vue'
import Realty from '@/pages/Realty.vue'
import RealtyListPage from '@/pages/RealtyListPage.vue'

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
    }
  ],
})

export default router
