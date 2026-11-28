# Step 4.06 — Tracking Screen (mock2)

**Phase 4: Frontend — Day 25 of 23**  
**Status:** READY TO IMPLEMENT  
**Depends on:** Step 4.05 complete (Home/Booking screen) — COMPLETE  
**Estimated effort:** 4–5 hours

---

## 1. Purpose

Build the **Tracking screen** (`/track/:rideId`) matching `docs/mockups/mock2_tracking.png` exactly. This screen shows:
- **Leaflet map** with OpenStreetMap tiles centered on the route
- **Live driver position** updated via WebSocket
- **Driver card** with name, photo, vehicle, rating, phone
- **Ride status pill** (REQUESTED → MATCHED → DRIVER_EN_ROUTE → ONGOING → COMPLETED)
- **SOS button** (prominent, danger style)
- **Bottom sheet** with trip details (legs, fare, ETA)

---

## 2. Mockup Reference

**File:** `docs/mockups/mock2_tracking.png` (780×1688, iPhone 12/13/14 width)

Open this PNG next to the browser while building. Match it pixel-for-pixel.

Key visual elements from mockup:
- **Full-screen map** (Leaflet + OSM tiles, no API key needed)
- **Driver marker** (car icon) + **Pickup/Drop-off markers** (pin icons)
- **Route polyline** connecting pickup → driver → drop-off
- **Driver card** (bottom sheet or fixed overlay): photo, name, rating, vehicle, plate, call button
- **Status pill** in header area
- **SOS button** — large, red, bottom-right floating or in driver card
- **Bottom sheet** with trip details: legs, fare breakdown, ETA

---

## 3. API Endpoints Needed

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/rides/{id}/` | GET | Ride detail with legs, driver, status |
| `/rides/{id}/match-state/` | GET | Polling fallback for match status |
| `/ws/tracking/{rideId}/?token=` | WS | Live driver position (TripTrackingConsumer) |

**WebSocket Messages:**
```typescript
// Server → Client (driver position)
{
  "type": "driver_position",
  "lat": 14.5547,
  "lng": 121.0244,
  "heading": 45,
  "speed": 30,
  "timestamp": "2026-11-28T14:30:00Z"
}

// Server → Client (ride status change)
{
  "type": "ride_status",
  "status": "DRIVER_EN_ROUTE",
  "ride_id": "uuid"
}

// Server → Client (leg status change)
{
  "type": "leg_status",
  "leg_no": 1,
  "status": "ONGOING"
}
```

---

## 4. Implementation Tasks

### 4.1 Create `src/composables/useWebSocket.js`

Reusable composable for WebSocket connection:
- `connect(rideId, token)` — returns { send, disconnect, onMessage }
- Auto-reconnect with exponential backoff
- Handle token from auth store
- Clean up on component unmount

### 4.2 Update `src/stores/ride.js` — Add tracking state

Add to existing ride store:
- `trackingWs` — WebSocket connection ref
- `driverMarker` — { lat, lng, heading }
- `routePolyline` — array of [lat, lng] for the route
- `connectTracking(rideId)` / `disconnectTracking()`

### 4.3 Create `src/components/ui/DriverCard.vue`

Driver info card (used in tracking screen):
```vue
<script setup>
defineProps({
  driver: { type: Object, required: true }, // { id, full_name, photo_url, rating, vehicle: { mode_code, plate_number, color } }
  onCall: { type: Function, required: false },
  onSos: { type: Function, required: false },
})
</script>

<template>
  <BaseCard variant="sheet" padding="md">
    <div class="flex items-start gap-3">
      <img :src="driver.photo_url || '/placeholder-driver.png'" alt="" class="w-16 h-16 rounded-full bg-sakay-border object-cover" />
      <div class="flex-1 min-w-0">
        <h3 class="font-semibold text-sakay-text">{{ driver.full_name }}</h3>
        <div class="flex items-center gap-2 mt-1">
          <StatusPill :status="`RATING_${Math.floor(driver.rating)}`" /> <!-- or custom rating display -->
          <span class="text-sm text-sakay-text-muted">{{ driver.rating }} ({{ driver.total_ratings }} reviews)</span>
        </div>
        <p class="text-sm text-sakay-text-muted mt-1">
          {{ driver.vehicle?.mode_name || driver.vehicle?.mode_code }} · {{ driver.vehicle?.plate_number }} · {{ driver.vehicle?.color }}
        </p>
      </div>
      <div class="flex flex-col gap-2">
        <BaseButton variant="ghost" size="sm" @click="onCall" aria-label="Call driver">📞</BaseButton>
        <BaseButton variant="danger" size="sm" @click="onSos" class="w-full">SOS</BaseButton>
      </div>
    </div>
  </BaseCard>
</template>
```

### 4.4 Update `src/views/TrackingView.vue` — Full implementation

Replace placeholder with complete screen:

**Structure:**
```vue
<template>
  <div class="min-h-screen bg-sakay-background flex flex-col">
    <!-- Header with status -->
    <header class="bg-sakay-surface border-b border-sakay-border px-4 py-3 sticky top-0 z-10">
      <div class="flex items-center justify-between">
        <div>
          <p class="text-xs text-sakay-text-muted">Tracking Ride</p>
          <StatusPill :status="rideStore.rideStatus" class="mt-0.5" />
        </div>
        <router-link to="/" class="text-sakay-primary text-sm font-medium">Cancel</router-link>
      </div>
    </header>

    <!-- Map (full height minus header) -->
    <main class="flex-1 relative min-h-0">
      <div ref="mapContainer" class="absolute inset-0" />
      
      <!-- SOS Floating Button -->
      <BaseButton
        variant="danger"
        size="lg"
        class="absolute bottom-24 right-4 z-20 shadow-lg"
        @click="handleSos"
      >
        <span class="flex items-center gap-2">
          <span class="text-xl">🚨</span>
          <span class="font-semibold">SOS</span>
        </span>
      </BaseButton>
    </main>

    <!-- Driver Card (bottom sheet) -->
    <BottomSheet v-model="showDriverCard" :title="driver?.full_name" showHandle>
      <DriverCard :driver="driver" @call="callDriver" @sos="handleSos" />
    </BottomSheet>

    <!-- Trip Details Bottom Sheet -->
    <BottomSheet v-model="showTripDetails" title="Trip Details" showHandle>
      <div class="space-y-4">
        <!-- Legs -->
        <div v-for="leg in ride.legs" :key="leg.leg_no" class="border-b border-sakay-border pb-3 last:border-0">
          <div class="flex items-center justify-between mb-2">
            <span class="font-medium text-sakay-text">Leg {{ leg.leg_no }}</span>
            <StatusPill :status="leg.status" />
          </div>
          <div class="text-sm text-sakay-text-muted space-y-1">
            <p>{{ leg.origin_address }} → {{ leg.dest_address }}</p>
            <p>₱{{ leg.fare }} · {{ leg.distance_km }} km</p>
          </div>
        </div>

        <!-- Fare Summary -->
        <div class="border-t border-sakay-border pt-3 space-y-2">
          <div class="flex justify-between text-sm">
            <span class="text-sakay-text-muted">Fare</span>
            <span>₱{{ ride.fare_amount }}</span>
          </div>
          <div class="flex justify-between text-sm">
            <span class="text-sakay-text-muted">Platform Fee (10%)</span>
            <span>₱{{ (ride.fare_amount * 0.1).toFixed(2) }}</span>
          </div>
          <div class="flex justify-between text-lg font-bold border-t border-sakay-border pt-2">
            <span>Total</span>
            <span>₱{{ ride.final_fare || ride.fare_amount }}</span>
          </div>
        </div>
      </div>
    </BottomSheet>
  </div>
</template>
```

**Key behaviors:**
1. On mount: `fetchRideDetail(rideId)` → initialize map with route
2. Connect WebSocket: `useWebSocket` with auth token
3. On `driver_position` message → update driver marker position with smooth animation
4. On `ride_status` / `leg_status` → update status pill, refresh ride detail if needed
5. Map: Leaflet with OSM tiles, fitBounds to show pickup + driver + dropoff
6. SOS button: opens SOS confirmation, then calls `/api/safety/sos/` POST
7. Driver card: click driver name/photo to expand bottom sheet
8. Trip details: click fare/status area to expand bottom sheet
9. Cleanup WebSocket on unmount / route leave

### 4.5 Leaflet Map Setup

In `onMounted`:
```javascript
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

// Fix default marker icons (Vite needs explicit import)
import markerIcon from 'leaflet/dist/images/marker-icon.png'
import markerShadow from 'leaflet/dist/images/marker-shadow.png'
delete L.Icon.Default.prototype._getIconUrl
L.Icon.Default.mergeOptions({
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
})

const map = L.map(mapContainer.value, {
  zoomControl: false,
  attributionControl: false,
})
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
  maxZoom: 19,
}).addTo(map)

// Add markers: pickup, dropoff, driver
// Add polyline for route
// fitBounds to show all markers
```

---

## 5. Verification Checklist

```bash
# 1. Start frontend
cd frontend && npm run dev

# 2. Start Django backend (separate terminal)
cd .. && python manage.py runserver

# 3. Start Daphne for WebSocket (separate terminal)
cd .. && daphne -b 0.0.0.0 -p 8001 config.asgi:application

# 4. Verify:
# - Navigate to /track/:rideId (or book a ride from Home → auto-redirect)
# - Leaflet map loads with OSM tiles
# - Pickup, driver, dropoff markers visible
# - Route polyline drawn
# - Driver card shows at bottom with name, vehicle, rating, call/SOS
# - Status pill updates in real-time
# - WebSocket connects (check console for "WebSocket connected")
# - Simulate driver: python manage.py simulate_driver <ride_id>
# - Driver marker moves smoothly on map
# - SOS button shows confirmation → calls API
# - Mobile viewport (390px) matches mock2_tracking.png
# - No console errors

# 5. Run linter
npm run lint

# 6. Run tests
npm run test:unit
```

---

## 6. Files Created / Modified

| File | Action |
|------|--------|
| `frontend/src/composables/useWebSocket.js` | **Create** — WebSocket composable with auto-reconnect |
| `frontend/src/stores/ride.js` | **Modify** — Add tracking WebSocket state and actions |
| `frontend/src/components/ui/DriverCard.vue` | **Create** — Driver info card component |
| `frontend/src/views/TrackingView.vue` | **Modify** — Full implementation matching mock2 |
| `frontend/package.json` | **Modify** — Add leaflet dependency (if not present) |

---

## 7. Notes & Gotchas

1. **Mockup is the spec** — Keep `mock2_tracking.png` open. Match spacing, colors, typography exactly.

2. **Leaflet CSS** — Must import `leaflet/dist/leaflet.css` in the component or in `main.css`.

3. **Marker icons in Vite** — Leaflet's default marker icons don't work with Vite's asset handling. Must explicitly import and configure `L.Icon.Default`.

4. **WebSocket auth** — Pass token as query param: `ws://127.0.0.1:8000/ws/tracking/{rideId}/?token=<access_token>`

5. **Daphne required** — Django's `runserver` doesn't support WebSockets. Run `daphne -b 0.0.0.0 -p 8001 config.asgi:application` on port 8001, and configure Vite proxy for `/ws` → `ws://localhost:8001`.

6. **Vite proxy for WebSocket** — Add to `vite.config.js`:
   ```javascript
   server: {
     proxy: {
       '/ws': {
         target: 'ws://localhost:8001',
         ws: true,
       },
     },
   }
   ```

7. **Smooth marker animation** — Use `marker.moveTo([lat, lng], { duration: 1000 })` with `leaflet-animated-marker` or manual interpolation.

8. **Safe area** — Bottom sheets use `pb-safe` for iPhone home indicator.

9. **Cleanup** — Always disconnect WebSocket in `onUnmounted` and `onBeforeRouteLeave`.

10. **VITE_WS_BASE_URL** — Ensure `.env` has `VITE_WS_BASE_URL=ws://127.0.0.1:8000/ws`

---

## 8. Next Steps

After Step 4.06:
- **Step 4.07** — Payment and receipt screen (`mock3_payment.png`)
- **Step 4.08** — Driver screen (`mock4_driver.png`)

---

## 9. Fixes & Errors Encountered

*To be filled during implementation*