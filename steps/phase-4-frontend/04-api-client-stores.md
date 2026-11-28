# Step 4.04 — API Client and Pinia Stores

**Phase 4: Frontend — Day 23 of 23**  
**Status:** ✅ COMPLETE  
**Depends on:** Step 4.01 complete (Vue scaffold + Tailwind tokens + routing) — COMPLETE  
**Estimated effort:** 2–3 hours  
**Actual effort:** ~1.5 hours

---

## 1. Purpose

Build the data layer that every screen talks to:

- **Axios API client** (`src/api/client.js`) — JWT request interceptor, 401 → token refresh response interceptor, `VITE_API_BASE_URL`
- **Auth store** (`src/stores/auth.js`) — Pinia store: tokens, user, role getters, login/register/verifyOtp/requestOtp/fetchMe/logout actions
- **Ride store** (`src/stores/ride.js`) — Pinia store: current ride, ride history, tracking state, booking actions, payment/rating actions, driver actions
- **Vue Router** (`src/router/index.js`) — Role-based route guards (`requiresAuth`, `guestOnly`, `role: 'DRIVER'`)

All API calls go through the `api` instance so the Authorization header is attached automatically and 401s trigger a silent token refresh.

---

## 2. API Endpoints Needed

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/auth/login/` | POST | Phone + password auth |
| `/auth/register/` | POST | User registration |
| `/auth/otp/request/` | POST | Request OTP code |
| `/auth/otp/verify/` | POST | Verify OTP code |
| `/auth/refresh/` | POST | Refresh access token (interceptor only) |
| `/auth/me/` | GET | Fetch current user profile |
| `/rides/` | GET | Ride history (driver rides filtered server-side) |
| `/rides/current/` | GET | Active ride |
| `/rides/{id}/` | GET | Ride detail |
| `/rides/` | POST | Request a ride |
| `/rides/chain/` | POST | Request a multi-leg trip chain |
| `/rides/{id}/cancel/` | POST | Cancel a ride |
| `/rides/{id}/accept/` | POST | Driver accepts a ride |
| `/rides/{id}/decline/` | POST | Driver declines a ride |
| `/rides/modes/` | GET | Available ride modes |
| `/rides/estimate/` | POST | Fare estimate |
| `/rides/{rideId}/payment/` | GET | Payment detail |
| `/payments/` | POST | Process payment |
| `/payments/{id}/receipt/` | POST | Issue receipt |
| `/ratings/` | POST | Submit driver rating |
| `/payments/payouts/my/` | GET | Driver payouts |

---

## 3. Implementation Tasks

### 3.1 Create `src/api/client.js`

Axios instance with two interceptors:

**Request interceptor** — attaches `Authorization: Bearer <access_token>` from `localStorage` to every outgoing request.

**Response interceptor** — on 401:
1. Sets `_retry` flag to prevent infinite loops
2. Calls `POST /auth/refresh/` with the refresh token
3. On success: stores new access token, retries the original request with the new header
4. On failure: clears all auth storage and redirects to `/login`

```javascript
import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api',
  timeout: 10000,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('sakay_access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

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
        } catch {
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

### 3.2 Create `src/stores/auth.js`

Pinia store with:

**State:** `accessToken`, `refreshToken`, `user` — all hydrated from `localStorage` on creation.

**Getters:** `isAuthenticated`, `isDriver`, `isPassenger`, `isAdmin`, `userId`, `fullName`.

**Actions:**
- `setTokens(access, refresh)` — persists both tokens to memory + localStorage
- `setUser(userData)` — persists user to memory + localStorage
- `login(phone, password)` — POST `/auth/login/`, stores tokens + user
- `register(data)` — POST `/auth/register/`, stores tokens + user
- `verifyOtp(phone, code)` — POST `/auth/otp/verify/`, stores tokens + user
- `requestOtp(phone)` — POST `/auth/otp/request/`
- `fetchMe()` — GET `/auth/me/`, updates user
- `logout()` — clears all state and localStorage keys

### 3.3 Create `src/stores/ride.js`

Pinia store with:

**State:** `currentRide`, `rideHistory`, `trackingData` ({positions, driver}), `isTracking`, plus home/booking state (`modes`, `selectedMode`, `fareEstimate`, `pickup`, `dropoff`, `isFetchingEstimate`) and tracking WebSocket state.

**Getters:** `hasActiveRide`, `rideStatus`, `driverLocation`, `canRequest`, `isMultiLeg`, `legCount`, `savings`, `surgeMultiplier`, `isSurging`.

**Actions:**
- Ride lifecycle: `fetchCurrentRide`, `fetchRideHistory`, `requestRide`, `requestRideChain`, `cancelRide`, `fetchRideDetail`
- Payment/rating: `fetchPayment`, `processPayment`, `issueReceipt`, `submitRating`
- Driver: `acceptRide`, `declineRide`, `fetchDriverPayouts`
- Home/booking: `fetchModes`, `fetchFareEstimate`, `selectMode`, `setPickup`, `setDropoff`, `clearBooking`
- Tracking WebSocket: `connectTracking`, `disconnectTracking`, `handleTrackingMessage`
- Tracking data: `setTrackingData`, `addDriverPosition`, `setDriverInfo`, `clearTracking`
- Current ride: `setCurrentRide`, `clearCurrentRide`

### 3.4 Update `src/router/index.js`

Routes with meta guards:

| Path | Name | Meta |
|------|------|------|
| `/` | home | `requiresAuth: true` |
| `/track/:rideId` | tracking | `requiresAuth: true` |
| `/payment/:rideId` | payment | `requiresAuth: true` |
| `/driver` | driver | `requiresAuth: true, role: 'DRIVER'` |
| `/login` | login | `guestOnly: true` |
| `/register` | register | `guestOnly: true` |
| `/otp` | otp | `guestOnly: true` |

**Global beforeEach guard:**
1. If `accessToken` exists but no `user`, call `fetchMe()` (or logout on failure)
2. `requiresAuth` + not authenticated → redirect to `/login` with `redirect` query
3. `guestOnly` + authenticated → redirect to `/`
4. `role: 'DRIVER'` + user role ≠ DRIVER → redirect to `/`

---

## 4. Verification Checklist

```bash
# 1. Start frontend
cd frontend && npm run dev

# 2. Start Django backend (separate terminal)
cd .. && python manage.py runserver

# 3. Verify:
# - Axios attaches Authorization header on every request (check Network tab)
# - 401 triggers silent token refresh (expire access token manually, verify retry works)
# - Refresh failure clears auth and redirects to /login
# - Login stores access + refresh + user in localStorage
# - isAuthenticated / isDriver / isPassenger getters reflect stored user
# - /driver accessible only when user_role === DRIVER
# - /login, /register, /otp redirect to / when already authenticated
# - / (home) redirects to /login when not authenticated
# - Ride store actions call correct endpoints with correct payloads
# - localStorage keys: sakay_access_token, sakay_refresh_token, sakay_user
# - No console errors

# 4. Run linter
npm run lint

# 5. Run tests
npm run test:unit
```

---

## 5. Files Created / Modified

| File | Action |
|------|--------|
| `frontend/src/api/client.js` | **Create** — Axios with JWT interceptor |
| `frontend/src/stores/auth.js` | **Create** — Pinia auth store |
| `frontend/src/stores/ride.js` | **Create** — Pinia ride store |
| `frontend/src/router/index.js` | **Modify** — Role-based route guards |

---

## 6. Notes & Gotchas

1. **`VITE_` prefix required** — Only `VITE_API_BASE_URL` and `VITE_WS_BASE_URL` reach the browser via `import.meta.env`. Without the `VITE_` prefix, the value is `undefined`. This is the single most common frontend mistake.
2. **Token refresh on 401** — The interceptor retries the original request once with the new access token. If refresh also fails, all auth storage is cleared and the user is redirected to `/login`.
3. **`_retry` flag** — Prevents infinite refresh loops when the refresh token itself is expired or invalid.
4. **Role-based routes** — The `/driver` route is guarded by `role: 'DRIVER'`. A passenger attempting to navigate there is redirected to `/`.
5. **localStorage hydration** — Both stores read their initial state from `localStorage` on creation, so a page refresh preserves the session.
6. **No component library** — All UI built with BaseButton/BaseCard + Tailwind utilities. No Vuetify, PrimeVue, or Element Plus.

---

## 7. Next Steps

After Step 4.04:
- **Step 4.05** — Home / booking screen (`mock1_home.png`)

---

## 8. Fixes & Errors Encountered

### During Implementation

**Fix 1: Vue template nested curly braces in @click handlers:**
- **Error:** Build failed with `Error parsing JavaScript expression: Unexpected token, expected ","` in `HomeView.vue`
- **Root Cause:** Vue templates don't allow nested curly braces in inline expressions like `@click="router.push({ name: 'payment', params: { rideId: 'demo' }) }"`.
- **Fix:** Extracted navigation logic into separate methods (`goToPayment()`, `goToTracking()`, `goToDriver()`).

**Fix 2: App.vue importing deleted HelloWorld.vue:**
- **Error:** Build failed with `Could not resolve './components/HelloWorld.vue' in src/App.vue`
- **Root Cause:** The template scaffold's `App.vue` still imported `HelloWorld.vue` which was deleted during cleanup.
- **Fix:** Replaced `App.vue` with a minimal version rendering only `<RouterView />`.

**Fix 3: Unused catch parameter in axios interceptor:**
- **Error:** ESLint `Catch parameter 'refreshError' is caught but never used`
- **Root Cause:** The catch block in the response interceptor caught the error but didn't reference it.
- **Fix:** Changed `} catch (refreshError) {` to `} catch {`.

**Fix 4: BottomSheet missing `props` definition:**
- **Error:** ESLint `'props' is not defined` at `watch(() => props.modelValue, ...)`
- **Root Cause:** In `<script setup>`, `defineProps()` does not auto-create a `props` variable — it must be assigned.
- **Fix:** Added `const props = defineProps({...})`.

**Fix 5: Component names must be multi-word:**
- **Error:** ESLint `Component name "Button" should always be multi-word` and `Component name "Card" should always be multi-word`
- **Root Cause:** Vue style guide requires multi-word names to avoid conflicts with native HTML elements.
- **Fix:** Renamed `Button.vue` → `BaseButton.vue` and `Card.vue` → `BaseCard.vue`, updated all imports and template references across 7 view files.

**Fix 6: Unused imports and variables in view files:**
- **Error:** ESLint errors for unused `StatusPill`, `rideStore`, `payment`, `receipt`, `toggleOnline`, and `err` variables
- **Root Cause:** Placeholder views imported components and defined variables not used in templates.
- **Fix:** Removed unused imports and variables from `PaymentView.vue`, `DriverView.vue`, `OtpView.vue`.

**Build passes** — Vite production build completed without warnings.

**No other ESLint errors** — Clean data layer.
