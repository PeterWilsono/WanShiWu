import { createRouter, createWebHistory } from 'vue-router'

import { useAuthStore } from '../stores/auth'
import HomeView from '../views/HomeView.vue'

const viewLoaders = {
  todos: () => import('../views/TodoView.vue'),
  events: () => import('../views/EventView.vue'),
  transactions: () => import('../views/TransactionView.vue'),
  calendar: () => import('../views/CalendarView.vue'),
  stats: () => import('../views/StatsView.vue'),
  pantry: () => import('../views/PantryView.vue'),
  inbox: () => import('../views/InboxView.vue'),
  trip: () => import('../views/TripView.vue'),
  tripDetail: () => import('../views/TripDetailView.vue'),
  profile: () => import('../views/ProfileView.vue'),
  settings: () => import('../views/SettingsView.vue'),
  categories: () => import('../views/CategoryView.vue'),
}

// 先预热常用小页面，再按顺序加载体积较大的日历/统计，避免一次性占用主线程。
const warmOrder: (keyof typeof viewLoaders)[] = [
  'todos',
  'calendar',
  'stats',
  'transactions',
  'inbox',
  'pantry',
  'trip',
  'events',
  'tripDetail',
  'profile',
  'settings',
  'categories',
]

function nextIdle(): Promise<void> {
  return new Promise((resolve) => {
    window.requestIdleCallback(() => resolve(), { timeout: 300 })
  })
}

/** 首屏渲染完成后逐个在空闲时拉取页面分包，切换导航时不再等待网络与编译，也不长时间独占主线程。 */
export async function warmRoutes(): Promise<void> {
  for (const key of warmOrder) {
    await nextIdle()
    await viewLoaders[key]().catch(() => undefined)
  }
}

const router = createRouter({
  history: createWebHistory(),
  // 立即回到顶部：smooth 滚动会在切换页面时额外占用主线程并拖慢首屏出现。
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    {
      path: '/',
      name: 'home',
      component: HomeView,
      meta: { requiresAuth: true },
    },
    {
      path: '/todos',
      name: 'todos',
      component: viewLoaders.todos,
      meta: { requiresAuth: true },
    },
    {
      path: '/events',
      name: 'events',
      component: viewLoaders.events,
      meta: { requiresAuth: true },
    },
    {
      path: '/transactions',
      name: 'transactions',
      component: viewLoaders.transactions,
      meta: { requiresAuth: true },
    },
    {
      path: '/calendar',
      name: 'calendar',
      component: viewLoaders.calendar,
      meta: { requiresAuth: true },
    },
    {
      path: '/stats',
      name: 'stats',
      component: viewLoaders.stats,
      meta: { requiresAuth: true },
    },
    {
      path: '/pantry',
      name: 'pantry',
      component: viewLoaders.pantry,
      meta: { requiresAuth: true },
    },
    {
      path: '/inbox',
      name: 'inbox',
      component: viewLoaders.inbox,
      meta: { requiresAuth: true },
    },
    {
      path: '/trip',
      name: 'trip',
      component: viewLoaders.trip,
      meta: { requiresAuth: true },
    },
    {
      path: '/trip/:id',
      name: 'trip-detail',
      component: viewLoaders.tripDetail,
      meta: { requiresAuth: true },
    },
    {
      path: '/me',
      name: 'profile',
      component: viewLoaders.profile,
      meta: { requiresAuth: true },
    },
    {
      path: '/settings',
      name: 'settings',
      component: viewLoaders.settings,
      meta: { requiresAuth: true },
    },
    {
      path: '/settings/categories',
      name: 'categories',
      component: viewLoaders.categories,
      meta: { requiresAuth: true },
    },
    {
      path: '/login',
      name: 'login',
      component: () => import('../views/LoginView.vue'),
      meta: { guestOnly: true },
    },
    {
      path: '/register',
      name: 'register',
      component: () => import('../views/LoginView.vue'),
      meta: { guestOnly: true },
    },
  ],
})

router.beforeEach(async (to) => {
  const authStore = useAuthStore()

  if (to.meta.guestOnly) {
    if (!authStore.isAuthenticated) return true
    if (!authStore.user) {
      try {
        await authStore.fetchCurrentUser()
      } catch {
        // 本地 Token 已失效，store 会清理登录状态，允许进入登录页。
        return true
      }
    }
    return { name: 'home' }
  }

  if (!to.meta.requiresAuth) return true

  if (!authStore.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }

  if (!authStore.user) {
    try {
      await authStore.fetchCurrentUser()
    } catch {
      return { name: 'login', query: { redirect: to.fullPath } }
    }
  }

  return true
})

export default router
