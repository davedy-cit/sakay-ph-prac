import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

// Lazy-loaded route components
const HomeView = () => import('@/views/HomeView.vue')
const TrackingView = () => import('@/views/TrackingView.vue')
const PaymentView = () => import('@/views/PaymentView.vue')
const DriverView = () => import('@/views/DriverView.vue')
const LoginView = () => import('@/views/LoginView.vue')
const RegisterView = () => import('@/views/RegisterView.vue')
const OtpView = () => import('@/views/OtpView.vue')

const routes = [
  {
    path: '/',
    name: 'home',
    component: HomeView,
    meta: { requiresAuth: true },
  },
  {
    path: '/track/:rideId',
    name: 'tracking',
    component: TrackingView,
    meta: { requiresAuth: true },
    props: true,
  },
  {
    path: '/payment/:rideId',
    name: 'payment',
    component: PaymentView,
    meta: { requiresAuth: true },
    props: true,
  },
  {
    path: '/driver',
    name: 'driver',
    component: DriverView,
    meta: { requiresAuth: true, role: 'DRIVER' },
  },
  {
    path: '/login',
    name: 'login',
    component: LoginView,
    meta: { guestOnly: true },
  },
  {
    path: '/register',
    name: 'register',
    component: RegisterView,
    meta: { guestOnly: true },
  },
  {
    path: '/otp',
    name: 'otp',
    component: OtpView,
    meta: { guestOnly: true },
  },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
})

// Global navigation guards
router.beforeEach(async (to, from, next) => {
  const authStore = useAuthStore()

  // Initialize auth from localStorage on first load
  if (authStore.accessToken && !authStore.user) {
    try {
      await authStore.fetchMe()
    } catch {
      authStore.logout()
    }
  }

  const requiresAuth = to.meta.requiresAuth
  const guestOnly = to.meta.guestOnly
  const requiredRole = to.meta.role

  if (requiresAuth && !authStore.isAuthenticated) {
    next({ name: 'login', query: { redirect: to.fullPath } })
    return
  }

  if (guestOnly && authStore.isAuthenticated) {
    next({ name: 'home' })
    return
  }

  if (requiredRole && authStore.user?.user_role !== requiredRole) {
    next({ name: 'home' })
    return
  }

  next()
})

export default router