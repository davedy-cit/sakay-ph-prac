# Step 4.05 — Home and Booking Screen (mock1)

**Phase 4: Frontend — Day 24 of 23**  
**Status:** READY TO IMPLEMENT  
**Depends on:** Step 4.01 complete (scaffold, tokens, routing, stores, components) — COMPLETE  
**Estimated effort:** 3–4 hours

---

## 1. Purpose

Build the **Home/Booking screen** (`/`) matching `docs/mockups/mock1_home.png` exactly. This is the passenger's main screen where they:
- Set pickup and drop-off locations
- Select ride mode (CAR, TAXI, TRICYCLE, JEEPNEY, BUS, MOTORCYCLE)
- See fare estimate
- See "Isang Biyahe" (single trip) suggestion for multi-leg trips
- See Bagyo Mode (surge pricing) banner when active
- Request a ride or ride chain

---

## 2. Mockup Reference

**File:** `docs/mockups/mock1_home.png` (780×1688, iPhone 12/13/14 width)

Open this PNG next to the browser while building. Match it pixel-for-pixel — this phase is translation, not design.

Key visual elements from mockup:
- **Header**: "Sakay.ph" logo + profile avatar
- **Location input card**: Pickup (with current location button) + Drop-off fields
- **Mode selector**: Horizontal scrollable chips for each ride mode
- **Fare estimate**: Shows selected mode's estimated fare
- **Isang Biyahe banner**: When multi-leg route detected, shows "Combine into one trip?" with fare savings
- **Bagyo Mode banner**: When surge active, shows "Surge pricing in effect" with multiplier
- **Request button**: Full-width primary button at bottom

---

## 3. API Endpoints Needed

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/rides/modes/` | GET | List available ride modes with fare estimates |
| `/rides/estimate/` | POST | Get fare estimate for pickup/dropoff + mode |
| `/rides/` | POST | Request single ride |
| `/rides/chain/` | POST | Request multi-leg ride chain |
| `/rides/current/` | GET | Check for active ride (redirect to tracking) |

**Request/Response shapes** (from Phase 3 serializers):

```typescript
// RideMode
interface RideMode {
  mode_code: 'CAR' | 'TAXI' | 'TRICYCLE' | 'JEEPNEY' | 'BUS' | 'MOTORCYCLE'
  mode_name: string
  icon: string
  base_fare: string
  per_km_rate: string
  per_min_rate: string
  min_fare: string
  max_passengers: number
  is_active: boolean
  fare_estimate?: string  // Added by estimate endpoint
}

// FareEstimateRequest
interface FareEstimateRequest {
  pickup_lat: number
  pickup_lng: number
  dropoff_lat: number
  dropoff_lng: number
  mode_code: string
}

// FareEstimateResponse
interface FareEstimateResponse {
  fare_estimate: string
  distance_km: string
  duration_min: number
  surge_multiplier: string
  is_surging: boolean
  legs?: Array<{...}>  // For multi-leg (Isang Biyahe)
}
```

---

## 4. Implementation Tasks

### 4.1 Update `src/stores/ride.js` — Add fare estimate & modes

Add to the existing ride store:
- `modes` state + `fetchModes()` action
- `fareEstimate` state + `fetchFareEstimate(data)` action
- `selectedMode` state
- `pickup` / `dropoff` location state (lat, lng, address)

### 4.2 Create `src/composables/useGeolocation.js`

Reusable composable for:
- `getCurrentPosition()` — returns { lat, lng }
- `watchPosition()` — for live location updates
- Reverse geocode via API (or use browser's Geolocation + manual address input)

### 4.3 Update `src/views/HomeView.vue` — Full implementation

Replace placeholder with complete screen:

**Structure:**
```vue
<template>
  <div class="min-h-screen bg-sakay-background flex flex-col">
    <!-- Header -->
    <header class="bg-sakay-surface border-b border-sakay-border px-4 py-3 flex items-center justify-between sticky top-0 z-10">
      <h1 class="text-xl font-bold text-sakay-primary">Sakay.ph</h1>
      <router-link to="/profile" class="w-10 h-10 rounded-full bg-sakay-primary/10 flex items-center justify-center text-sakay-primary font-medium">
        {{ userInitials }}
      </router-link>
    </header>

    <!-- Main Content -->
    <main class="flex-1 overflow-y-auto p-4 space-y-4 pb-24">
      <!-- Bagyo Mode Banner (conditional) -->
      <div v-if="isSurging" class="bg-amber-50 border border-amber-200 rounded-lg p-3 flex items-center gap-3">
        <span class="text-amber-700 font-medium">⚡ Bagyo Mode Active</span>
        <span class="text-amber-700 text-sm">Fare multiplier: {{ surgeMultiplier }}x</span>
      </div>

      <!-- Location Input Card -->
      <BaseCard variant="sheet" padding="md">
        <div class="space-y-3">
          <!-- Pickup -->
          <div class="relative">
            <label class="block text-xs text-sakay-text-muted mb-1">Pickup</label>
            <div class="flex items-center gap-2">
              <input
                v-model="pickupAddress"
                type="text"
                class="input-field flex-1"
                placeholder="Current location"
                @click="openPickupSearch"
                readonly
              />
              <BaseButton variant="ghost" size="sm" @click="useCurrentLocation" aria-label="Use current location">
                📍
              </BaseButton>
            </div>
          </div>

          <!-- Divider line -->
          <div class="relative">
            <div class="absolute left-3 top-0 bottom-0 w-0.5 bg-sakay-border" />
            <div class="absolute left-3 top-0 w-2 h-2 rounded-full bg-sakay-primary border-2 border-white" />
            <div class="absolute left-3 bottom-0 w-2 h-2 rounded-full bg-sakay-primary border-2 border-white" />
          </div>

          <!-- Drop-off -->
          <div>
            <label class="block text-xs text-sakay-text-muted mb-1">Drop-off</label>
            <input
              v-model="dropoffAddress"
              type="text"
              class="input-field"
              placeholder="Where to?"
              @click="openDropoffSearch"
              readonly
            />
          </div>
        </div>
      </BaseCard>

      <!-- Mode Selector -->
      <BaseCard variant="sheet" padding="md">
        <h3 class="text-sm font-semibold text-sakay-text-muted mb-3">Select Ride Mode</h3>
        <div class="flex gap-2 overflow-x-auto pb-2 -mx-4 px-4 snap-x snap-mandatory">
          <ModeChip
            v-for="mode in modes"
            :key="mode.mode_code"
            :mode="mode"
            :active="selectedMode === mode.mode_code"
            @click="selectMode(mode)"
            class="snap-start shrink-0"
          />
        </div>
      </BaseCard>

      <!-- Fare Estimate -->
      <BaseCard variant="sheet" padding="md" v-if="fareEstimate">
        <div class="flex items-center justify-between">
          <div>
            <p class="text-sakay-text-muted text-sm">Estimated Fare</p>
            <p class="text-2xl font-bold text-sakay-text">₱{{ fareEstimate.fare_estimate }}</p>
          </div>
          <div v-if="fareEstimate.is_surging" class="text-right">
            <p class="text-xs text-sakay-text-muted">Surge</p>
            <p class="font-bold text-sakay-accent">{{ fareEstimate.surge_multiplier }}x</p>
          </div>
        </div>
        <div class="mt-2 text-xs text-sakay-text-muted">
          ~{{ fareEstimate.distance_km }} km · {{ fareEstimate.duration_min }} min
        </div>
      </BaseCard>

      <!-- Isang Biyahe Banner (conditional - multi-leg) -->
      <div v-if="isMultiLeg" class="bg-sakay-primary/5 border border-sakay-primary/20 rounded-lg p-4">
        <div class="flex items-start gap-3">
          <span class="text-sakay-primary text-2xl">🔗</span>
          <div class="flex-1">
            <p class="font-semibold text-sakay-text">Isang Biyahe Available</p>
            <p class="text-sm text-sakay-text-muted mt-1">
              Combine {{ legCount }} legs into one trip — save ₱{{ savings }}
            </p>
          </div>
          <BaseButton variant="secondary" size="sm" @click="requestRideChain">Combine</BaseButton>
        </div>
      </div>
    </main>

    <!-- Bottom Action Bar -->
    <div class="fixed bottom-0 left-0 right-0 bg-sakay-surface border-t border-sakay-border p-4 pb-safe">
      <BaseButton
        variant="primary"
        size="lg"
        class="w-full"
        :loading="requesting"
        :disabled="!canRequest"
        @click="handleRequest"
      >
        {{ requestButtonText }}
      </BaseButton>
    </div>
  </div>
</template>
```

**Key behaviors:**
1. On mount: `fetchModes()`, `fetchCurrentRide()` (redirect to tracking if active)
2. When pickup/dropoff + mode selected → `fetchFareEstimate()`
3. Debounce fare estimate calls (300ms)
4. "Isang Biyahe" shows when `fareEstimate.legs` exists and length > 1
5. Bagyo banner shows when `fareEstimate.is_surging` is true
6. Request button text: "Request Ride" (single) or "Request Ride Chain" (multi-leg)

### 4.4 Location Search (simplified for Step 05)

For now, use a simple prompt/modal for address input. Full place search can come later.
- Click pickup/dropoff input → show BottomSheet with recent places + manual entry
- Or use browser `prompt()` for MVP, replace with proper search in Step 06

---

## 5. Verification Checklist

```bash
# 1. Start frontend
cd frontend && npm run dev

# 2. Start Django backend (separate terminal)
cd .. && python manage.py runserver

# 3. Verify:
# - Home screen loads at http://localhost:5173/
# - Redirects to /login if not authenticated
# - Shows ride modes as horizontal chips
# - Pickup/dropoff inputs work
# - Fare estimate updates when mode/locations change
# - Bagyo banner appears when surge active (test with surge test data)
# - Isang Biyahe banner appears for multi-leg routes
# - Request button enables only when all required fields filled
# - Clicking Request calls API and navigates to /track/:rideId
# - Mobile viewport (390px) matches mock1_home.png
# - No console errors

# 4. Run linter
npm run lint

# 5. Run tests (when added)
npm run test:unit
```

---

## 6. Files Created / Modified

| File | Action |
|------|--------|
| `frontend/src/stores/ride.js` | **Modify** — Add modes, fare estimate, location state |
| `frontend/src/composables/useGeolocation.js` | **Create** — Geolocation composable |
| `frontend/src/views/HomeView.vue` | **Modify** — Full implementation matching mock1 |
| `frontend/src/components/ui/BottomSheet.vue` | **Use** — For location search (already exists) |

---

## 7. Notes & Gotchas

1. **Mockup is the spec** — Keep `mock1_home.png` open. Match spacing, colors, typography exactly.

2. **Mobile-first** — Mockup is 390×844. Test at 375px and 390px. Use `max-w-screen-sm` centering for desktop.

3. **Safe area** — Bottom action bar uses `pb-safe` (defined in BottomSheet) for iPhone home indicator.

4. **Debounce fare estimate** — Don't call API on every keystroke. Use 300ms debounce.

5. **Redirect on active ride** — `fetchCurrentRide()` in `onMounted` should redirect to `/track/:rideId` if ride exists.

6. **VITE_API_BASE_URL** — Ensure `.env` has `VITE_API_BASE_URL=http://127.0.0.1:8000/api`

7. **Role guard** — Home route has `requiresAuth: true` — only authenticated passengers can access.

8. **Mode icons** — Use the emoji mapping from `ModeChip.vue`: CAR=🚗, TAXI=🚕, TRICYCLE=🛺, JEEPNEY=🚍, BUS=🚌, MOTORCYCLE=🏍️

---

## 8. Next Steps

After Step 4.05:
- **Step 4.06** — Tracking screen (`mock2_tracking.png`) — Leaflet map, live driver position, WebSocket
- **Step 4.07** — Payment and receipt screen (`mock3_payment.png`)
- **Step 4.08** — Driver screen (`mock4_driver.png`)

---

## 9. Fixes & Errors Encountered

*To be filled during implementation*