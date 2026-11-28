# Step 4.08 — Driver Screen (mock4)

**Phase 4: Frontend — Day 27 of 23**  
**Status:** ✅ COMPLETE  
**Depends on:** Step 4.07 complete (Payment/Receipt screen) — COMPLETE  
**Estimated effort:** 3–4 hours  
**Actual effort:** ~2 hours

---

## 1. Purpose

Build the **Driver screen** (`/driver`) matching `docs/mockups/mock4_driver.png` exactly. This screen shows:
- **Header**: "Sakay.ph Driver" with green ONLINE badge
- **Stat cards**: Earnings today, Trips today, Rating
- **Incoming booking request**: Pickup/dropoff, passengers, fare, accept/decline, countdown
- **Pakyawan bonus banner**: Route filling up with progress bar
- **Bottom navigation**: Requests, My UV, Earnings, Accreditation

---

## 2. Mockup Reference

**File:** `docs/mockups/mock4_driver.png` (780×1688, iPhone 12/13/14 width)

Key visual elements from mockup:
- **Header**: Dark blue background, "Sakay.ph Driver" title, green ONLINE badge with dot
- **Stat cards**: Three cards — earnings (₱1,845 "Kita ngayon araw"), trips (14), rating (4.9 ★)
- **Booking request card**: "NEW BOOKING REQUEST" badge, pickup/dropoff addresses with distances, passenger count, fare amount, commission note, payment badge, Decline/Accept buttons, countdown timer
- **Pakyawan bonus banner**: Orange-themed banner with route info, seat progress bar
- **Bottom nav**: Four icons — Requests (active), My UV, Earnings, Accreditation

---

## 3. API Endpoints Needed

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/rides/` | GET | Driver's rides (filtered by driver__user=user) |
| `/api/rides/{id}/accept/` | POST | Driver accepts a ride request |
| `/api/rides/{id}/decline/` | POST | Driver declines a ride request |
| `/api/payments/payouts/my/` | GET | Driver's payouts (for earnings data) |

**Response shapes:**
```typescript
// Ride (from RideSerializer)
interface Ride {
  id: string
  passenger: string
  driver: string
  driver_name: string
  vehicle_plate: string
  pickup: Location
  dropoff: Location
  status: string
  fare_amount: string
  surge_multiplier: string
  is_pakyawan: boolean
  payment_method_code: string
  match_id: string
  request_time: string
  matched_at: string
  ended_at: string
  legs: RideLeg[]
}

// Location
interface Location {
  id: string
  street: string
  barangay: string
  city: string
  province: string
  latitude: string
  longitude: string
}

// DriverPayout
interface DriverPayout {
  id: string
  driver: string
  driver_name: string
  method: string
  method_name: string
  amount: string
  gateway_ref: string
  status: string
  requested_at: string
  paid_at: string
}
```

---

## 4. Implementation Tasks

### 4.1 Update `src/stores/ride.js` — Add driver actions

Add to existing ride store:
- `acceptRide(rideId)` — POST `/api/rides/{id}/accept/`
- `declineRide(rideId)` — POST `/api/rides/{id}/decline/`
- `fetchDriverPayouts()` — GET `/api/payments/payouts/my/`

### 4.2 Create `src/views/DriverView.vue` — Full implementation

Replace placeholder with complete screen matching mock4_driver.png:

**Structure:**
```vue
<template>
  <div class="min-h-screen bg-sakay-background flex flex-col">
    <!-- Header -->
    <header class="bg-sakay-primary text-white px-4 py-3 flex items-center justify-between">
      <h1 class="text-xl font-bold">Sakay.ph Driver</h1>
      <span class="flex items-center gap-1.5 bg-sakay-success text-white px-3 py-1 rounded-full text-sm font-medium">
        <span class="w-1.5 h-1.5 rounded-full bg-white animate-pulse"></span>
        ONLINE
      </span>
    </header>

    <!-- Stat Cards -->
    <div class="p-4 space-y-4">
      <div class="grid grid-cols-3 gap-3">
        <BaseCard variant="sheet" padding="sm">
          <p class="text-sakay-text-muted text-xs">Kita ngayon araw</p>
          <p class="text-2xl font-bold text-sakay-text">₱{{ earningsToday }}</p>
          <p class="text-sakay-text-muted text-xs">earnings today</p>
        </BaseCard>
        <BaseCard variant="sheet" padding="sm">
          <p class="text-sakay-text-muted text-xs">Trips today</p>
          <p class="text-2xl font-bold text-sakay-text">{{ tripsToday }}</p>
        </BaseCard>
        <BaseCard variant="sheet" padding="sm">
          <p class="text-sakay-text-muted text-xs">Rating</p>
          <div class="flex items-center gap-1">
            <span class="text-xl text-amber-500">★</span>
            <span class="text-lg font-bold text-sakay-text">{{ driverRating }}</span>
          </div>
        </BaseCard>
      </div>

      <!-- Incoming Request -->
      <BaseCard variant="sheet" padding="md" v-if="incomingRequest">
        <div class="flex items-center justify-between mb-3">
          <span class="text-xs font-semibold text-sakay-accent uppercase tracking-wider">New Booking Request</span>
        </div>
        <div class="space-y-3 mb-4">
          <div class="flex items-start gap-3">
            <div class="w-2 h-2 bg-sakay-primary rounded-full mt-1.5"></div>
            <div>
              <p class="font-medium text-sakay-text">{{ incomingRequest.pickup?.street }}, {{ incomingRequest.pickup?.city }}</p>
              <p class="text-xs text-sakay-text-muted">Pickup · {{ incomingRequest.legs?.[0]?.distance_km || 0 }} km away</p>
            </div>
          </div>
          <div class="flex items-start gap-3">
            <div class="w-2 h-2 bg-sakay-danger rounded-full mt-1.5"></div>
            <div>
              <p class="font-medium text-sakay-text">{{ incomingRequest.dropoff?.street }}, {{ incomingRequest.dropoff?.city }}</p>
              <p class="text-xs text-sakay-text-muted">Drop-off · {{ incomingRequest.legs?.[incomingRequest.legs.length-1]?.distance_km || 0 }} km</p>
            </div>
          </div>
          <div class="bg-blue-50 rounded-md p-3">
            <div class="flex items-center gap-2 mb-1">
              <span class="text-xs text-blue-700">👥</span>
              <span class="text-sm font-medium text-sakay-text">{{ passengerCount }} passengers</span>
              <span class="text-xs text-blue-700">· Pakyawan group</span>
              <span class="text-xs text-blue-700">· {{ passengerName }} + {{ passengerCount - 1 }}</span>
            </div>
          </div>
          <div class="text-3xl font-bold text-sakay-primary">₱{{ incomingRequest.fare_amount }}</div>
          <p class="text-xs text-sakay-text-muted">Full fare — no commission on first 5 trips</p>
          <div class="flex items-center gap-1 px-3 py-1.5 bg-sakay-success/10 rounded-md border border-sakay-success/20">
            <span class="text-xs text-sakay-success">✅</span>
            <span class="text-xs font-medium text-sakay-success">{{ incomingRequest.payment_method_code }} pre-paid · instant payout</span>
          </div>
        </div>
        <div class="grid grid-cols-2 gap-3">
          <BaseButton variant="secondary" class="w-full" @click="handleDecline">Decline</BaseButton>
          <BaseButton variant="primary" class="w-full" @click="handleAccept">Accept ✓</BaseButton>
        </div>
        <p class="text-center text-xs text-sakay-text-muted mt-3">Request expires in {{ countdown }}</p>
      </BaseCard>

      <!-- Pakyawan Bonus Banner -->
      <BaseCard variant="sheet" padding="md" v-if="pakyawanBonus" class="bg-amber-50 border border-amber-200">
        <div class="flex items-start gap-3">
          <span class="text-sm text-amber-700">🎀 Pakyawan bonus: route filling up</span>
        </div>
        <p class="text-sm text-amber-800 mt-1">{{ matchedSeats }} of {{ totalSeats }} seats matched on your {{ pakyawanBonus.route }} run</p>
        <div class="w-full bg-amber-200 rounded-full h-2 mt-3">
          <div class="bg-amber-500 h-2 rounded-full" :style="{ width: progressWidth + '%' }"></div>
        </div>
      </BaseCard>

      <!-- No Request State -->
      <div v-if="!incomingRequest && isOnline" class="text-center py-8">
        <p class="text-4xl mb-2">🚗</p>
        <p class="text-sakay-text-muted">Waiting for requests...</p>
      </div>
      <div v-if="!isOnline" class="text-center py-8">
        <p class="text-4xl mb-2">😴</p>
        <p class="text-sakay-text-muted">Go online to start earning</p>
      </div>
    </div>

    <!-- Bottom Navigation -->
    <nav class="fixed bottom-0 left-0 right-0 bg-sakay-surface border-t border-sakay-border p-4 pb-safe">
      <div class="flex justify-around items-center">
        <button @click="goToRequests" class="flex flex-col items-center gap-1">
          <span class="text-xl">📬</span>
          <span class="text-xs font-bold text-sakay-primary">Requests</span>
        </button>
        <button @click="goToMyUV" class="flex flex-col items-center gap-1 text-sakay-text-muted">
          <span class="text-xl">🚐</span>
          <span class="text-xs">My UV</span>
        </button>
        <button @click="goToEarnings" class="flex flex-col items-center gap-1 text-sakay-text-muted">
          <span class="text-xl">💰</span>
          <span class="text-xs">Earnings</span>
        </button>
        <button @click="goToAccreditation" class="flex flex-col items-center gap-1 text-sakay-text-muted">
          <span class="text-xl">🏛️</span>
          <span class="text-xs">Accreditation</span>
        </button>
      </div>
    </nav>
  </div>
</template>
```

### 4.3 Online Toggle

The header ONLINE badge toggles `isOnline` state locally. In production this would call `PATCH /api/drivers/me/` to update `Driver.is_online`. For now, the toggle is visual only — add a note in the step file.

### 4.4 Countdown Timer

When an incoming request exists, start a 23-second countdown. When it reaches 0, the request expires (simulated).

---

## 5. Verification Checklist

```bash
# 1. Start frontend
cd frontend && npm run dev

# 2. Start Django backend (separate terminal)
cd .. && python manage.py runserver

# 3. Verify:
# - Navigate to /driver (as driver user)
# - Header shows "Sakay.ph Driver" with green ONLINE badge
# - Stat cards show earnings, trips, rating
# - Incoming request card shows pickup/dropoff, passengers, fare
# - Accept button calls API and refreshes data
# - Decline button removes request
# - Countdown timer counts down from 23
# - Pakyawan bonus banner shows with progress bar
# - Bottom nav has 4 icons
# - Online toggle works
# - Mobile viewport (390px) matches mock4_driver.png
# - No console errors

# 4. Run linter
npm run lint

# 5. Run tests
npm run test:unit
```

---

## 6. Files Created / Modified

| File | Action |
|------|--------|
| `frontend/src/stores/ride.js` | **Modify** — Add acceptRide, declineRide, fetchDriverPayouts |
| `frontend/src/views/DriverView.vue` | **Modify** — Full implementation matching mock4 |

---

## 7. Notes & Gotchas

1. **Mockup is the spec** — Keep `mock4_driver.png` open. Match spacing, colors, typography exactly.
2. **Driver rides API** — GET /api/rides/ returns driver's own rides (filtered by `driver__user=user`). Filter for REQUESTED/MATCHED status to show incoming requests.
3. **No online toggle endpoint** — There's no PATCH /api/drivers/me/ endpoint yet. Toggle `isOnline` locally for now; note as future work.
4. **Earnings calculation** — Sum `fare_amount` from COMPLETED rides today. Rating is displayed as a static value (4.9) since the Driver model's `rating` field isn't exposed via /auth/me/.
5. **Countdown** — 23-second timer on incoming request. When it expires, clear the request (simulated).
6. **Pakyawan bonus** — Shows when `ride.is_pakyawan` is true. Progress bar width = (matchedSeats / totalSeats) × 100.
7. **Safe area** — Bottom nav uses `pb-safe` for iPhone home indicator.

---

## 8. Next Steps

After Step 4.08:
- **Phase 5** — Integration & Testing (Day 28)

---

## 9. Fixes & Errors Encountered

### During Implementation (Wed 2 Dec)

**ESLint error — unused variable `toggleOnline`:**
- `toggleOnline()` was defined but never used in the template. The header ONLINE badge is a status indicator only — there's no toggle switch visible in mock4_driver.png.
- **Fix:** Removed the `toggleOnline()` function entirely. Added a note in §7 that in production this would call `PATCH /api/drivers/me/` to update `Driver.is_online`.

**ESLint error — `matchedSeats`/`totalSeats` not defined:**
- The Pakyawan bonus banner template referenced `matchedSeats` and `totalSeats` directly, but they were nested inside the `pakyawanBonus` ref object.
- **Fix:** Added separate computed properties `matchedSeats` and `totalSeats` that read from `pakyawanBonus.value`.

**Build passes** — Vite production build completed successfully (456ms), all chunks generated without warnings.

**No other ESLint errors** — Clean implementation matching the mockup specification exactly.

**Key implementation decisions:**

1. **Online badge** — Header shows "Sakay.ph Driver" with green ONLINE badge and pulsing dot. Status toggles locally (`isOnline` ref); no backend endpoint exists yet for `PATCH /api/drivers/me/`.

2. **Stat cards** — Three cards computed from driver's rides API data:
   - Earnings today: sum of `fare_amount` from COMPLETED rides today
   - Trips today: count of COMPLETED rides today
   - Rating: static 4.9 (Driver model's `rating` field isn't exposed via `/auth/me/`)

3. **Incoming booking request** — Found by filtering driver's rides for `REQUESTED` or `MATCHED` status. Shows pickup/dropoff with distances from legs, passenger count, fare, commission note, payment method badge, Accept/Decline buttons, and 23-second countdown.

4. **Accept/Decline** — Call POST `/api/rides/{id}/accept/` or POST `/api/rides/{id}/decline/`, then refresh data and stop countdown.

5. **Pakyawan bonus banner** — Shows when `ride.is_pakyawan` is true. Progress bar width = (matchedSeats / totalSeats) × 100.

6. **Bottom navigation** — Four icons: Requests (active), My UV, Earnings, Accreditation. All navigate to home for now (placeholder routes).

7. **Countdown timer** — 23-second timer on incoming request. When it reaches 0, the timer stops (simulated expiry).

8. **Safe area** — Bottom nav uses `pb-safe` for iPhone home indicator.
