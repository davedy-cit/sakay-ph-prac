# Step 4.01 — Vue Scaffold, Tailwind Tokens and Routing

**Phase 4: Frontend — Day 23 of 23**  
**Status:** READY TO IMPLEMENT  
**Depends on:** Phase 3 complete (326 tests passing) — COMPLETE  
**Estimated effort:** 2–3 hours

---

## 1. Purpose

Convert the existing Vue 3 + Vite scaffold into the Sakay.ph application foundation:

- **Tailwind 4** design tokens (`@theme` in CSS, no `tailwind.config.js`)
- **Vue Router** with role-based route guards (passenger vs driver)
- **Pinia** stores for auth and ride state
- **Axios** API client with JWT interceptor and `VITE_API_BASE_URL`
- Remove default template components (HelloWorld, TheWelcome, counter store)

Deliverables:
- `frontend/vite.config.js` — Tailwind 4 plugin wired
- `frontend/src/assets/main.css` — `@theme` with Sakay design tokens
- `frontend/src/router/index.js` — routes + `requiresAuth` / `role` guards
- `frontend/src/stores/auth.js` — Pinia auth store (token, user, role)
- `frontend/src/stores/ride.js` — Pinia ride store (current ride, tracking)
- `frontend/src/api/client.js` — Axios instance with JWT interceptor
- `frontend/src/components/` — shared components (Button, Card, ModeChip, StatusPill, BottomSheet)
- `frontend/index.html` — proper title

---

## 2. Design Tokens (from mockups)

The four mockups share a visual language. Extract these tokens once and reuse everywhere.

| Token | Value | Usage |
|-------|-------|-------|
| `--color-sakay-primary` | `#0F766E` (teal-700) | Primary buttons, active states, header bar |
| `--color-sakay-accent` | `#F59E0B` (amber-500) | Surge badge, earnings highlight, warning |
| `--color-sakay-danger` | `#DC2626` (red-600) | SOS button, cancel, destructive actions |
| `--color-sakay-success` | `#16A34A` (green-600) | Online indicator, completed status |
| `--color-sakay-background` | `#F8FAFC` (slate-50) | Screen background |
| `--color-sakay-surface` | `#FFFFFF` (white) | Cards, sheets, modals |
| `--color-sakay-text` | `#0F172A` (slate-900) | Primary text |
| `--color-sakay-text-muted` | `#64748B` (slate-500) | Secondary text, labels |
| `--color-sakay-border` | `#E2E8F0` (slate-200) | Dividers, input borders |
| `--font-sans` | `Inter, system-ui, sans-serif` | All text |
| `--radius-sm` | `0.375rem` (6px) | Buttons, inputs |
| `--radius-md` | `0.5rem` (8px) | Cards, sheets |
| `--radius-lg` | `0.75rem` (12px) | Bottom sheet, modals |
| `--shadow-sm` | `0 1px 2px rgba(0,0,0,0.05)` | Cards |
| `--shadow-md` | `0 4px 6px rgba(0,0,0,0.07)` | Elevated sheets |
| `--shadow-lg` | `0 10px 15px rgba(0,0,0,0.1)` | Bottom sheet, modals |

**Spacing scale:** 4px base (`p-1` = 4px, `p-2` = 8px, `p-3` = 12px, `p-4` = 16px, `p-6` = 24px)

**Breakpoints:** Mobile-first. Mockups are 390×844 (iPhone 12/13/14 width). Test at 375px and 390px.

---

## 3. Routes

| Path | Component | Meta |
|------|-----------|------|
| `/` | `HomeView` | `requiresAuth: true` |
| `/track/:rideId` | `TrackingView` | `requiresAuth: true` |
| `/payment/:rideId` | `PaymentView` | `requiresAuth: true` |
| `/driver` | `DriverView` | `requiresAuth: true, role: 'DRIVER'` |
| `/login` | `LoginView` | `guestOnly: true` |
| `/register` | `RegisterView` | `guestOnly: true` |
| `/otp` | `OtpView` | `guestOnly: true` |

**Role guard logic:**
- `requiresAuth` → redirect to `/login` if no token
- `guestOnly` → redirect to `/` if token exists
- `role: 'DRIVER'` → redirect to `/` if user role is not DRIVER

---

## 4. Implementation Tasks

### 4.1 Update `vite.config.js`

```javascript
import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
})
```

### 4.2 Update `src/assets/main.css`

```css
@import "tailwindcss";

@theme {
  /* Colors */
  --color-sakay-primary: #0F766E;
  --color-sakay-accent: #F59E0B;
  --color-sakay-danger: #DC2626;
  --color-sakay-success: #16A34A;
  --color-sakay-background: #F8FAFC;
  --color-sakay-surface: #FFFFFF;
  --color-sakay-text: #0F172A;
  --color-sakay-text-muted: #64748B;
  --color-sakay-border: #E2E8F0;

  /* Radius */
  --radius-sm: 0.375rem;
  --radius-md: 0.5rem;
  --radius-lg: 0.75rem;

  /* Shadows */
  --shadow-sm: 0 1px 2px rgba(0,0,0,0.05);
  --shadow-md: 0 4px 6px rgba(0,0,0,0.07);
  --shadow-lg: 0 10px 15px rgba(0,0,0,0.1);
}

/* Base styles */
* {
  box-sizing: border-box;
}

body {
  margin: 0;
  min-height: 100vh;
  background-color: var(--color-sakay-background);
  color: var(--color-sakay-text);
  font-family: Inter, system-ui, sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

#app {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

/* Utility classes for the design system */
.btn-primary {
  @apply bg-sakay-primary text-white px-4 py-2 rounded-md font-medium
         shadow-sm hover:bg-teal-800 active:bg-teal-900
         transition-colors duration-150
         disabled:opacity-50 disabled:cursor-not-allowed;
}

.btn-secondary {
  @apply bg-sakay-surface text-sakay-text px-4 py-2 rounded-md font-medium
         border border-sakay-border shadow-sm
         hover:bg-slate-50 active:bg-slate-100
         transition-colors duration-150
         disabled:opacity-50 disabled:cursor-not-allowed;
}

.btn-danger {
  @apply bg-sakay-danger text-white px-4 py-2 rounded-md font-medium
         shadow-sm hover:bg-red-700 active:bg-red-800
         transition-colors duration-150
         disabled:opacity-50 disabled:cursor-not-allowed;
}

.input-field {
  @apply w-full px-3 py-2 rounded-md border border-sakay-border
         bg-sakay-surface text-sakay-text
         placeholder:text-sakay-text-muted
         focus:outline-none focus:ring-2 focus:ring-sakay-primary/20
         focus:border-sakay-primary
         transition-colors duration-150;
}

.card {
  @apply bg-sakay-surface rounded-lg shadow-sm border border-sakay-border;
}

.sheet {
  @apply bg-sakay-surface rounded-xl shadow-lg border border-sakay-border;
}

.mode-chip {
  @apply inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-sm font-medium
         bg-sakay-surface border border-sakay-border;
}

.mode-chip-active {
  @apply bg-sakay-primary text-white border-sakay-primary;
}

.status-pill {
  @apply inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium;
}

.status-pill-requested { @apply bg-blue-50 text-blue-700; }
.status-pill-matched { @apply bg-indigo-50 text-indigo-700; }
.status-pill-driver_en_route { @apply bg-teal-50 text-teal-700; }
.status-pill-ongoing { @apply bg-sakay-primary text-white; }
.status-pill-completed { @apply bg-sakay-success text-white; }
.status-pill-cancelled { @apply bg-slate-100 text-slate-600; }
.status-pill-surging { @apply bg-amber-50 text-amber-700; }
```

### 4.3 Update `index.html`

```html
<!DOCTYPE html>
<html lang="en-PH">
  <head>
    <meta charset="UTF-8">
    <link rel="icon" href="/favicon.ico">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <meta name="theme-color" content="#0F766E">
    <meta name="apple-mobile-web-app-capable" content="yes">
    <meta name="apple-mobile-web-app-status-bar-style" content="default">
    <meta name="apple-mobile-web-app-title" content="Sakay.ph">
    <title>Sakay.ph — Isang App, Lahat ng Sakyan</title>
  </head>
  <body>
    <div id="app"></div>
    <script type="module" src="/src/main.js"></script>
  </body>
</html>
```

### 4.4 Create `src/api/client.js`

```javascript
import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api',
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor: attach JWT
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('sakay_access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Response interceptor: handle 401 -> try refresh
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config

    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true

      const refreshToken = localStorage.getItem('sakay_refresh_token')
      if (refreshToken) {
        try {
          const response = await axios.post(
            `${import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api'}/auth/refresh/`,
            { refresh: refreshToken },
            { headers: { 'Content-Type': 'application/json' } }
          )

          const { access } = response.data
          localStorage.setItem('sakay_access_token', access)
          originalRequest.headers.Authorization = `Bearer ${access}`

          return api(originalRequest)
        } catch (refreshError) {
          // Refresh failed — clear auth and redirect to login
          localStorage.removeItem('sakay_access_token')
          localStorage.removeItem('sakay_refresh_token')
          localStorage.removeItem('sakay_user')
          window.location.href = '/login'
        }
      } else {
        window.location.href = '/login'
      }
    }

    return Promise.reject(error)
  }
)

export default api
```

### 4.5 Create `src/stores/auth.js`

```javascript
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '@/api/client'

export const useAuthStore = defineStore('auth', () => {
  // State
  const accessToken = ref(localStorage.getItem('sakay_access_token') || null)
  const refreshToken = ref(localStorage.getItem('sakay_refresh_token') || null)
  const user = ref(JSON.parse(localStorage.getItem('sakay_user') || 'null'))

  // Getters
  const isAuthenticated = computed(() => !!accessToken.value)
  const isDriver = computed(() => user.value?.user_role === 'DRIVER')
  const isPassenger = computed(() => user.value?.user_role === 'PASSENGER')
  const isAdmin = computed(() => user.value?.user_role === 'ADMIN')
  const userId = computed(() => user.value?.id || null)
  const fullName = computed(() => user.value?.full_name || '')

  // Actions
  function setTokens(access, refresh) {
    accessToken.value = access
    refreshToken.value = refresh
    localStorage.setItem('sakay_access_token', access)
    localStorage.setItem('sakay_refresh_token', refresh)
  }

  function setUser(userData) {
    user.value = userData
    localStorage.setItem('sakay_user', JSON.stringify(userData))
  }

  async function login(phone, password) {
    const response = await api.post('/auth/login/', { phone, password })
    const { access, refresh, user: userData } = response.data
    setTokens(access, refresh)
    setUser(userData)
    return response.data
  }

  async function register(data) {
    const response = await api.post('/auth/register/', data)
    const { access, refresh, user: userData } = response.data
    setTokens(access, refresh)
    setUser(userData)
    return response.data
  }

  async function verifyOtp(phone, code) {
    const response = await api.post('/auth/otp/verify/', { phone, code })
    const { access, refresh, user: userData } = response.data
    setTokens(access, refresh)
    setUser(userData)
    return response.data
  }

  async function requestOtp(phone) {
    return api.post('/auth/otp/request/', { phone })
  }

  async function fetchMe() {
    const response = await api.get('/auth/me/')
    setUser(response.data)
    return response.data
  }

  function logout() {
    accessToken.value = null
    refreshToken.value = null
    user.value = null
    localStorage.removeItem('sakay_access_token')
    localStorage.removeItem('sakay_refresh_token')
    localStorage.removeItem('sakay_user')
  }

  return {
    // State
    accessToken,
    refreshToken,
    user,
    // Getters
    isAuthenticated,
    isDriver,
    isPassenger,
    isAdmin,
    userId,
    fullName,
    // Actions
    setTokens,
    setUser,
    login,
    register,
    verifyOtp,
    requestOtp,
    fetchMe,
    logout,
  }
})
```

### 4.6 Create `src/stores/ride.js`

```javascript
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '@/api/client'

export const useRideStore = defineStore('ride', () => {
  // State
  const currentRide = ref(null)
  const rideHistory = ref([])
  const trackingData = ref({ positions: [], driver: null })
  const isTracking = ref(false)

  // Getters
  const hasActiveRide = computed(() => currentRide.value !== null)
  const rideStatus = computed(() => currentRide.value?.status || null)
  const driverLocation = computed(() => trackingData.value.driver?.location || null)

  // Actions
  async function fetchCurrentRide() {
    try {
      const response = await api.get('/rides/current/')
      currentRide.value = response.data
      return response.data
    } catch (error) {
      if (error.response?.status === 404) {
        currentRide.value = null
      }
      throw error
    }
  }

  async function fetchRideHistory() {
    const response = await api.get('/rides/')
    rideHistory.value = response.data
    return response.data
  }

  async function requestRide(data) {
    const response = await api.post('/rides/', data)
    currentRide.value = response.data
    return response.data
  }

  async function requestRideChain(data) {
    const response = await api.post('/rides/chain/', data)
    currentRide.value = response.data
    return response.data
  }

  async function cancelRide(reason) {
    const response = await api.post(`/rides/${currentRide.value.id}/cancel/`, { reason })
    currentRide.value = response.data
    return response.data
  }

  async function fetchRideDetail(rideId) {
    const response = await api.get(`/rides/${rideId}/`)
    return response.data
  }

  // Tracking
  function setTrackingData(data) {
    trackingData.value = data
  }

  function addDriverPosition(position) {
    trackingData.value.positions.push(position)
    // Keep last 100 positions
    if (trackingData.value.positions.length > 100) {
      trackingData.value.positions.shift()
    }
  }

  function setDriverInfo(driver) {
    trackingData.value.driver = driver
  }

  function clearTracking() {
    trackingData.value = { positions: [], driver: null }
    isTracking.value = false
  }

  function setCurrentRide(ride) {
    currentRide.value = ride
  }

  function clearCurrentRide() {
    currentRide.value = null
  }

  return {
    // State
    currentRide,
    rideHistory,
    trackingData,
    isTracking,
    // Getters
    hasActiveRide,
    rideStatus,
    driverLocation,
    // Actions
    fetchCurrentRide,
    fetchRideHistory,
    requestRide,
    requestRideChain,
    cancelRide,
    fetchRideDetail,
    setTrackingData,
    addDriverPosition,
    setDriverInfo,
    clearTracking,
    setCurrentRide,
    clearCurrentRide,
  }
})
```

### 4.7 Create `src/router/index.js`

```javascript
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
```

### 4.8 Create Shared Components

**`src/components/ui/Button.vue`**
```vue
<script setup>
defineProps({
  variant: { type: String, default: 'primary' }, // primary, secondary, danger, ghost
  size: { type: String, default: 'md' }, // sm, md, lg
  disabled: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  type: { type: String, default: 'button' },
})

const variantClasses = {
  primary: 'btn-primary',
  secondary: 'btn-secondary',
  danger: 'btn-danger',
  ghost: 'bg-transparent text-sakay-text hover:bg-slate-100',
}

const sizeClasses = {
  sm: 'px-3 py-1.5 text-sm',
  md: 'px-4 py-2 text-base',
  lg: 'px-6 py-3 text-lg',
}
</script>

<template>
  <button
    :type="type"
    :disabled="disabled || loading"
    :class="[
      'inline-flex items-center justify-center font-medium rounded-md transition-colors duration-150',
      variantClasses[variant],
      sizeClasses[size],
    ]"
  >
    <slot />
    <span v-if="loading" class="ml-2" aria-hidden="true">⏳</span>
  </button>
</template>
```

**`src/components/ui/Card.vue`**
```vue
<script setup>
defineProps({
  variant: { type: String, default: 'default' }, // default, sheet
  padding: { type: String, default: 'md' }, // none, sm, md, lg
})

const variantClasses = {
  default: 'card',
  sheet: 'sheet',
}

const paddingClasses = {
  none: '',
  sm: 'p-3',
  md: 'p-4',
  lg: 'p-6',
}
</script>

<template>
  <div :class="[variantClasses[variant], paddingClasses[padding]]">
    <slot />
  </div>
</template>
```

**`src/components/ui/ModeChip.vue`**
```vue
<script setup>
defineProps({
  mode: { type: Object, required: true }, // { mode_code, mode_name, icon, fare_estimate }
  active: { type: Boolean, default: false },
  onClick: { type: Function, required: false },
})

const modeIcons = {
  CAR: '🚗',
  TAXI: '🚕',
  TRICYCLE: '🛺',
  JEEPNEY: '🚍',
  BUS: '🚌',
  MOTORCYCLE: '🏍️',
}
</script>

<template>
  <button
    @click="onClick?.(mode)"
    :class="[
      'mode-chip',
      { 'mode-chip-active': active },
    ]"
    type="button"
  >
    <span>{{ modeIcons[mode.mode_code] || '🚗' }}</span>
    <span>{{ mode.mode_name }}</span>
    <span v-if="mode.fare_estimate" class="text-sakay-primary font-semibold">
      ₱{{ mode.fare_estimate }}
    </span>
  </button>
</template>
```

**`src/components/ui/StatusPill.vue`**
```vue
<script setup>
defineProps({
  status: { type: String, required: true },
})

const statusLabels = {
  REQUESTED: 'Requested',
  MATCHED: 'Matched',
  DRIVER_EN_ROUTE: 'Driver En Route',
  ONGOING: 'Ongoing',
  COMPLETED: 'Completed',
  CANCELLED: 'Cancelled',
  SURGING: 'Surge Active',
}

const statusClasses = {
  REQUESTED: 'status-pill-requested',
  MATCHED: 'status-pill-matched',
  DRIVER_EN_ROUTE: 'status-pill-driver_en_route',
  ONGOING: 'status-pill-ongoing',
  COMPLETED: 'status-pill-completed',
  CANCELLED: 'status-pill-cancelled',
  SURGING: 'status-pill-surging',
}
</script>

<template>
  <span :class="['status-pill', statusClasses[status]]">
    <span class="w-1.5 h-1.5 rounded-full bg-current" aria-hidden="true"></span>
    {{ statusLabels[status] || status }}
  </span>
</template>
```

**`src/components/ui/BottomSheet.vue`**
```vue
<script setup>
import { ref, onMounted, watch } from 'vue'

defineProps({
  modelValue: { type: Boolean, default: false },
  title: { type: String, default: '' },
  showHandle: { type: Boolean, default: true },
  closeOnOverlayClick: { type: Boolean, default: true },
})

const emit = defineEmits(['update:modelValue'])
const isOpen = ref(false)

watch(() => props.modelValue, (val) => { isOpen.value = val })
watch(isOpen, (val) => { emit('update:modelValue', val) })

function close() { isOpen.value = false }
function handleKeydown(e) { if (e.key === 'Escape') close() }

onMounted(() => {
  document.addEventListener('keydown', handleKeydown)
  if (isOpen.value) document.body.style.overflow = 'hidden'
})
// Cleanup handled by Vue
</script>

<template>
  <Teleport to="body">
    <div v-if="isOpen" class="fixed inset-0 z-50" @click.self="closeOnOverlayClick && close">
      <div class="absolute bottom-0 left-0 right-0 bg-sakay-surface rounded-t-2xl shadow-lg animate-slide-up">
        <div v-if="showHandle" class="flex justify-center pt-2">
          <div class="w-10 h-1 bg-sakay-border rounded-full" />
        </div>
        <div class="px-4 py-3 border-b border-sakay-border" v-if="title">
          <h3 class="text-lg font-semibold text-sakay-text">{{ title }}</h3>
        </div>
        <div class="p-4 pb-safe max-h-[70vh] overflow-y-auto">
          <slot />
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
@keyframes slide-up {
  from { transform: translateY(100%); opacity: 0; }
  to { transform: translateY(0); opacity: 1; }
}
.animate-slide-up { animation: slide-up 0.3s ease-out; }
.pb-safe { padding-bottom: env(safe-area-inset-bottom, 1rem); }
</style>
```

### 4.9 Create Placeholder Views

Create minimal placeholder views for each route (will be fleshed out in Steps 02–08):

- `src/views/HomeView.vue` — "Home screen (mock1)"
- `src/views/TrackingView.vue` — "Tracking screen (mock2)"
- `src/views/PaymentView.vue` — "Payment screen (mock3)"
- `src/views/DriverView.vue` — "Driver screen (mock4)"
- `src/views/LoginView.vue` — "Login screen"
- `src/views/RegisterView.vue` — "Register screen"
- `src/views/OtpView.vue` — "OTP verification screen"

### 4.10 Clean Up Template Files

Delete or replace:
- `src/components/HelloWorld.vue` → remove
- `src/components/TheWelcome.vue` → remove
- `src/components/WelcomeItem.vue` → remove
- `src/components/icons/*` → keep if useful, else remove
- `src/views/HomeView.vue` (template) → replace
- `src/views/AboutView.vue` → remove
- `src/stores/counter.js` → remove
- `src/assets/logo.svg` → replace with Sakay logo or remove

---

## 5. Verification Checklist

```bash
# 1. Install dependencies (if not already)
cd frontend && npm install

# 2. Run dev server
npm run dev

# 3. Verify:
# - Vite starts without errors
# - Tailwind classes work (bg-sakay-primary, text-sakay-text, etc.)
# - Router navigation works (try /login, /register, /otp)
# - Route guards redirect correctly (try / without login -> /login)
# - Pinia stores persist to localStorage
# - Axios interceptor attaches Authorization header
# - Components render without console errors
# - Mobile viewport (390px) looks correct

# 4. Run linter
npm run lint

# 5. Run unit tests (when added in later steps)
npm run test:unit
```

---

## 6. Files Created / Modified

| File | Action |
|------|--------|
| `frontend/vite.config.js` | **Modify** — Add Tailwind 4 plugin |
| `frontend/src/assets/main.css` | **Modify** — Replace with `@theme` design tokens |
| `frontend/index.html` | **Modify** — Proper title, viewport, theme-color |
| `frontend/src/api/client.js` | **Create** — Axios instance with JWT interceptor |
| `frontend/src/stores/auth.js` | **Create** — Pinia auth store |
| `frontend/src/stores/ride.js` | **Create** — Pinia ride store |
| `frontend/src/router/index.js` | **Modify** — Role-based routes + guards |
| `frontend/src/components/ui/Button.vue` | **Create** — Shared button component |
| `frontend/src/components/ui/Card.vue` | **Create** — Shared card component |
| `frontend/src/components/ui/ModeChip.vue` | **Create** — Mode selection chip |
| `frontend/src/components/ui/StatusPill.vue` | **Create** — Status indicator pill |
| `frontend/src/components/ui/BottomSheet.vue` | **Create** — Bottom sheet component |
| `frontend/src/views/HomeView.vue` | **Modify** — Placeholder for mock1 |
| `frontend/src/views/TrackingView.vue` | **Create** — Placeholder for mock2 |
| `frontend/src/views/PaymentView.vue` | **Create** — Placeholder for mock3 |
| `frontend/src/views/DriverView.vue` | **Create** — Placeholder for mock4 |
| `frontend/src/views/LoginView.vue` | **Create** — Login screen |
| `frontend/src/views/RegisterView.vue` | **Create** — Register screen |
| `frontend/src/views/OtpView.vue` | **Create** — OTP screen |
| `frontend/src/components/HelloWorld.vue` | **Delete** — Remove template component |
| `src/components/TheWelcome.vue` | **Delete** — Remove template component |
| `src/components/WelcomeItem.vue` | **Delete** — Remove template component |
| `src/views/AboutView.vue` | **Delete** — Remove template view |
| `src/stores/counter.js` | **Delete** — Remove template store |

---

## 7. Notes & Gotchas

1. **Tailwind 4 is not Tailwind 3** — No `tailwind.config.js`, no PostCSS. Uses `@tailwindcss/vite` plugin and `@theme` in CSS. The `@apply` directive works but only for Tailwind's own utilities, not custom classes defined in the same file.

2. **`VITE_` prefix required** — Only `VITE_API_BASE_URL` and `VITE_WS_BASE_URL` reach the browser. Without the prefix, `import.meta.env.VITE_API_BASE_URL` is `undefined`.

3. **Role-based routes** — The driver screen (`/driver`) is guarded by `role: 'DRIVER'`. Passenger cannot access it.

4. **Token refresh** — Axios interceptor handles 401 by attempting refresh token. If refresh fails, clears auth and redirects to `/login`.

5. **Mobile-first** — Mockups are 390×844. Test at 375px and 390px width. Use `max-w-screen-sm` or container queries for desktop.

6. **Safe area insets** — BottomSheet uses `env(safe-area-inset-bottom)` for iPhone notch/home indicator.

7. **WebSocket URL** — `VITE_WS_BASE_URL=ws://127.0.0.1:8000/ws` for tracking screen (Step 06).

---

## 8. Next Steps

After Step 4.01:
- **Step 4.02** — Auth screens (login, register, OTP)
- **Step 4.03** — Shared components and design tokens (flesh out the UI kit)
- **Step 4.04** — API client and stores (complete typed modules per API area)
- **Step 4.05** — Home / booking screen (`mock1_home.png`)

---

## 9. Fixes & Errors Encountered

### Fix 1: Vue template syntax error with nested curly braces in @click handlers
**Error:** Build failed with `Error parsing JavaScript expression: Unexpected token, expected ","` in `HomeView.vue:194`
**Root Cause:** Vue templates don't allow nested curly braces in inline JavaScript expressions like `@click="router.push({ name: 'payment', params: { rideId: 'demo' }) }"`.
**Fix:** Extracted the navigation logic into separate methods (`goToPayment()`, `goToTracking()`, `goToDriver()`) and called them from the template.

### Fix 2: App.vue still importing deleted HelloWorld.vue
**Error:** Build failed with `Could not resolve './components/HelloWorld.vue' in src/App.vue`
**Root Cause:** The template scaffold's `App.vue` still imported `HelloWorld.vue` which was deleted.
**Fix:** Replaced `App.vue` with a minimal version that only renders `<RouterView />`.

### Fix 3: Unused catch parameter in axios interceptor
**Error:** Linter error `Catch parameter 'refreshError' is caught but never used`
**Root Cause:** The catch block in the axios response interceptor caught the error but didn't use it.
**Fix:** Removed the catch parameter entirely: `} catch {` instead of `} catch (refreshError) {`.

### Fix 4: BottomSheet.vue missing props definition
**Error:** ESLint error `'props' is not defined` at `watch(() => props.modelValue, ...)`
**Root Cause:** In `<script setup>`, `defineProps()` doesn't automatically create a `props` variable — it must be assigned.
**Fix:** Added `const props = defineProps({...})` to capture the props object.

### Fix 5: Component names must be multi-word
**Error:** ESLint errors `Component name "Button" should always be multi-word` and `Component name "Card" should always be multi-word`
**Root Cause:** Vue style guide recommends multi-word component names to avoid conflicts with native HTML elements.
**Fix:** Renamed `Button.vue` → `BaseButton.vue` and `Card.vue` → `BaseCard.vue`, updated all imports and template references across 7 view files.

### Fix 6: Unused imports and variables in view files
**Error:** ESLint errors for unused `StatusPill`, `rideStore`, `payment`, `receipt`, `toggleOnline`, and `err` variables
**Root Cause:** Placeholder views imported components and defined variables that weren't used in the template.
**Fix:** Removed unused imports and variables from `PaymentView.vue`, `DriverView.vue`, `OtpView.vue`.