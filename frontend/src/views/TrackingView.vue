<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useRideStore } from '@/stores/ride'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseCard from '@/components/ui/BaseCard.vue'
import StatusPill from '@/components/ui/StatusPill.vue'
import DriverCard from '@/components/ui/DriverCard.vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const rideStore = useRideStore()

const rideId = route.params.rideId
const ride = ref(null)
const loading = ref(true)
const error = ref(null)
const showDriverCard = ref(true)
const showTripDetails = ref(false)

const mapContainer = ref(null)
const map = ref(null)
const markers = ref({ pickup: null, dropoff: null, driver: null })
const routePolyline = ref(null)
const driverIcon = ref(null)
const pickupIcon = ref(null)
const dropoffIcon = ref(null)

// Watch for ride updates to refresh map
watch(
  () => rideStore.currentRide,
  (newRide) => {
    if (newRide) {
      ride.value = newRide
      updateMapMarkers()
    }
  },
  { deep: true }
)

onMounted(async () => {
  // Initialize auth
  if (authStore.isAuthenticated && !authStore.user) {
    try {
      await authStore.fetchMe()
    } catch {
      authStore.logout()
      router.push({ name: 'login' })
      return
    }
  }

  // Initialize Leaflet marker icons (fix for Vite)
  initLeafletIcons()

  // Fetch ride detail
  try {
    loading.value = true
    const response = await rideStore.fetchRideDetail(rideId)
    ride.value = response

    // Initialize map after DOM is ready
    await nextTick()
    initMap()
    updateMapMarkers()

    // Connect WebSocket for live tracking
    rideStore.connectTracking(rideId)
  } catch (err) {
    error.value = err
  } finally {
    loading.value = false
  }
})

onUnmounted(() => {
  // Cleanup
  if (map.value) {
    map.value.remove()
    map.value = null
  }
  rideStore.disconnectTracking()
})

function initLeafletIcons() {
  // Fix default marker icons for Vite
  delete L.Icon.Default.prototype._getIconUrl

  const iconUrl = new URL('leaflet/dist/images/marker-icon.png', import.meta.url).href
  const iconRetinaUrl = new URL('leaflet/dist/images/marker-icon-2x.png', import.meta.url).href
  const shadowUrl = new URL('leaflet/dist/images/marker-shadow.png', import.meta.url).href

  L.Icon.Default.mergeOptions({
    iconUrl,
    iconRetinaUrl,
    shadowUrl,
  })
}

function initMap() {
  if (!mapContainer.value || map.value) return

  map.value = L.map(mapContainer.value, {
    zoomControl: false,
    attributionControl: false,
    zoomAnimation: true,
    fadeAnimation: true,
  })

  // Add OSM tile layer
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap contributors',
  }).addTo(map.value)

  // Create custom icons
  driverIcon.value = L.divIcon({
    className: 'custom-driver-icon',
    html: '<div class="driver-marker">🚗</div>',
    iconSize: [40, 40],
    iconAnchor: [20, 20],
  })

  pickupIcon.value = L.divIcon({
    className: 'custom-pickup-icon',
    html: '<div class="pickup-marker">📍</div>',
    iconSize: [36, 36],
    iconAnchor: [18, 36],
  })

  dropoffIcon.value = L.divIcon({
    className: 'custom-dropoff-icon',
    html: '<div class="dropoff-marker">🏁</div>',
    iconSize: [36, 36],
    iconAnchor: [18, 36],
  })
}

function updateMapMarkers() {
  if (!map.value || !ride.value) return

  const bounds = []

  // Pickup marker
  if (ride.value.pickup_lat && ride.value.pickup_lng) {
    const latLng = [ride.value.pickup_lat, ride.value.pickup_lng]
    bounds.push(latLng)

    if (markers.value.pickup) {
      markers.value.pickup.setLatLng(latLng)
    } else {
      markers.value.pickup = L.marker(latLng, { icon: pickupIcon.value })
        .addTo(map.value)
        .bindPopup('Pickup: ' + (ride.value.pickup_address || ''))
    }
  }

  // Drop-off marker
  if (ride.value.dropoff_lat && ride.value.dropoff_lng) {
    const latLng = [ride.value.dropoff_lat, ride.value.dropoff_lng]
    bounds.push(latLng)

    if (markers.value.dropoff) {
      markers.value.dropoff.setLatLng(latLng)
    } else {
      markers.value.dropoff = L.marker(latLng, { icon: dropoffIcon.value })
        .addTo(map.value)
        .bindPopup('Drop-off: ' + (ride.value.dropoff_address || ''))
    }
  }

  // Driver marker (from WebSocket)
  if (rideStore.trackingData.driver?.location) {
    const driverLoc = rideStore.trackingData.driver.location
    const latLng = [driverLoc.lat, driverLoc.lng]
    bounds.push(latLng)

    if (markers.value.driver) {
      // Smooth animation to new position
      markers.value.driver.setLatLng(latLng)
      if (driverLoc.heading) {
        // Rotate marker based on heading
        markers.value.driver.setRotationAngle?.(driverLoc.heading)
      }
    } else {
      markers.value.driver = L.marker(latLng, {
        icon: driverIcon.value,
        rotationAngle: driverLoc.heading || 0,
        rotationOrigin: 'center center',
      }).addTo(map.value)
    }
  }

  // Fit bounds to show all markers
  if (bounds.length > 0) {
    map.value.fitBounds(bounds, { padding: [50, 50], maxZoom: 16 })
  }

  // Update route polyline if we have legs
  updateRoutePolyline()
}

function updateRoutePolyline() {
  if (!map.value || !ride.value?.legs) return

  const latLngs = []

  // Add pickup
  if (ride.value.pickup_lat && ride.value.pickup_lng) {
    latLngs.push([ride.value.pickup_lat, ride.value.pickup_lng])
  }

  // Add leg waypoints
  ride.value.legs.forEach(leg => {
    if (leg.origin_lat && leg.origin_lng) {
      latLngs.push([leg.origin_lat, leg.origin_lng])
    }
    if (leg.dest_lat && leg.dest_lng) {
      latLngs.push([leg.dest_lat, leg.dest_lng])
    }
  })

  if (latLngs.length >= 2) {
    if (routePolyline.value) {
      routePolyline.value.setLatLngs(latLngs)
    } else {
      routePolyline.value = L.polyline(latLngs, {
        color: '#0F766E',
        weight: 4,
        opacity: 0.8,
        dashArray: '10, 10',
        lineCap: 'round',
        lineJoin: 'round',
      }).addTo(map.value)
    }
  }
}

async function handleSos() {
  const confirmed = window.confirm(
    'This will alert emergency contacts and authorities. Are you sure you want to trigger SOS?'
  )
  if (!confirmed) return

  try {
    // Call SOS API
    await rideStore.api?.post('/safety/sos/', {
      ride_id: rideId,
      lat: rideStore.trackingData.driver?.location?.lat || ride.value?.pickup_lat,
      lng: rideStore.trackingData.driver?.location?.lng || ride.value?.pickup_lng,
    })
    alert('SOS triggered. Emergency contacts have been notified.')
  } catch (err) {
    console.error('SOS failed:', err)
    alert('Failed to trigger SOS. Please try again or call emergency services directly.')
  }
}

function goHome() {
  router.push({ name: 'home' })
}

function goToPayment() {
  router.push({ name: 'payment', params: { rideId } })
}

function callDriver() {
  if (ride.value?.driver?.user?.phone) {
    window.open(`tel:${ride.value.driver.user.phone}`)
  }
}
</script>

<template>
  <div class="min-h-screen bg-sakay-background flex flex-col">
    <!-- Header with Status -->
    <header class="bg-sakay-surface border-b border-sakay-border px-4 py-3 sticky top-0 z-10">
      <div class="flex items-center justify-between">
        <div>
          <p class="text-xs text-sakay-text-muted">Tracking Ride</p>
          <div class="flex items-center gap-2 mt-0.5">
            <StatusPill :status="ride?.status || rideStore.rideStatus" />
            <span v-if="rideStore.wsConnected" class="flex items-center gap-1 text-xs text-sakay-success">
              <span class="w-1.5 h-1.5 rounded-full bg-sakay-success animate-pulse"></span>
              Live
            </span>
            <span v-else class="text-xs text-sakay-text-muted">Connecting...</span>
          </div>
        </div>
        <router-link to="/" class="text-sakay-primary text-sm font-medium">Cancel</router-link>
      </div>
    </header>

    <!-- Map (full height) -->
    <main class="flex-1 relative min-h-0">
      <div ref="mapContainer" class="absolute inset-0" />

      <!-- SOS Floating Button -->
      <BaseButton
        variant="danger"
        size="lg"
        class="absolute bottom-24 right-4 z-20 shadow-lg animate-pulse"
        @click="handleSos"
      >
        <span class="flex items-center gap-2 px-4">
          <span class="text-xl">🚨</span>
          <span class="font-semibold hidden sm:inline">SOS</span>
        </span>
      </BaseButton>

      <!-- Ride Info Overlay (top-left) -->
      <div class="absolute top-4 left-4 z-10 bg-sakay-surface/95 backdrop-blur rounded-lg shadow-lg p-3 max-w-xs">
        <div class="flex items-center gap-2 mb-2">
          <span class="text-lg">📍</span>
          <span class="font-medium text-sakay-text">{{ ride?.mode_name || 'Ride' }}</span>
        </div>
        <div class="text-xs text-sakay-text-muted space-y-1">
          <p><span class="font-medium">Fare:</span> ₱{{ ride?.fare_amount || '—' }}</p>
          <p v-if="ride?.legs && ride.legs.length > 1"><span class="font-medium">{{ ride.legs.length }} legs</span> · Isang Biyahe</p>
        </div>
      </div>
    </main>

    <!-- Driver Card Bottom Sheet -->
    <BottomSheet
      v-model="showDriverCard"
      :title="ride?.driver?.user?.full_name || 'Driver'"
      showHandle
      :closeOnOverlayClick="false"
    >
      <DriverCard
        :driver="ride?.driver"
        @call="callDriver"
        @sos="handleSos"
      />
    </BottomSheet>

    <!-- Trip Details Bottom Sheet -->
    <BottomSheet
      v-model="showTripDetails"
      title="Trip Details"
      showHandle
    >
      <div class="space-y-4">
        <!-- Legs -->
        <div v-if="ride?.legs" class="space-y-3">
          <h4 class="text-sm font-semibold text-sakay-text-muted">Trip Legs</h4>
          <div v-for="leg in ride.legs" :key="leg.leg_no" class="border-b border-sakay-border pb-3 last:border-0">
            <div class="flex items-center justify-between mb-2">
              <span class="font-medium text-sakay-text">Leg {{ leg.leg_no }}</span>
              <StatusPill :status="leg.status" />
            </div>
            <div class="text-sm text-sakay-text-muted space-y-1">
              <p>{{ leg.origin_address || leg.pickup_address }} → {{ leg.dest_address || leg.dropoff_address }}</p>
              <p>₱{{ leg.fare }} · {{ leg.distance_km }} km</p>
              <p v-if="leg.mode_name" class="flex items-center gap-1">
                <span>{{ leg.mode_code === 'CAR' ? '🚗' : leg.mode_code === 'TAXI' ? '🚕' : leg.mode_code === 'TRICYCLE' ? '🛺' : leg.mode_code === 'JEEPNEY' ? '🚍' : leg.mode_code === 'BUS' ? '🚌' : '🏍️' }}</span>
                <span>{{ leg.mode_name }}</span>
              </p>
            </div>
          </div>
        </div>

        <!-- Fare Summary -->
        <div class="border-t border-sakay-border pt-3 space-y-2">
          <h4 class="text-sm font-semibold text-sakay-text-muted">Fare Breakdown</h4>
          <div class="flex justify-between text-sm">
            <span class="text-sakay-text-muted">Base Fare</span>
            <span>₱{{ ride?.fare_amount || 0 }}</span>
          </div>
          <div class="flex justify-between text-sm">
            <span class="text-sakay-text-muted">Platform Fee (10%)</span>
            <span>₱{{ ((ride?.fare_amount || 0) * 0.1).toFixed(2) }}</span>
          </div>
          <div v-if="ride?.is_pakyawan" class="flex justify-between text-sm text-sakay-accent">
            <span>Pakyawan Discount</span>
            <span>-₱{{ ((ride?.fare_amount || 0) * 0.1).toFixed(2) }}</span>
          </div>
          <div class="flex justify-between text-lg font-bold border-t border-sakay-border pt-2">
            <span>Total</span>
            <span>₱{{ ride?.final_fare || ride?.fare_amount || 0 }}</span>
          </div>
        </div>

        <!-- Actions -->
        <div class="grid grid-cols-2 gap-3 pt-2 border-t border-sakay-border">
          <BaseButton variant="secondary" class="w-full" @click="goHome">Home</BaseButton>
          <BaseButton variant="primary" class="w-full" @click="goToPayment">View Receipt</BaseButton>
        </div>
      </div>
    </BottomSheet>

    <!-- Loading/Error Overlay -->
    <div v-if="loading" class="absolute inset-0 bg-sakay-background/90 flex items-center justify-center z-50">
      <div class="text-center">
        <div class="text-4xl mb-2">🗺️</div>
        <p class="text-sakay-text-muted">Loading map...</p>
      </div>
    </div>

    <div v-else-if="error" class="absolute inset-0 bg-sakay-background/90 flex items-center justify-center z-50 p-4">
      <BaseCard variant="sheet" padding="lg" class="w-full max-w-md text-center">
        <div class="text-4xl mb-2">⚠️</div>
        <h3 class="text-lg font-semibold text-sakay-text mb-2">Failed to Load Ride</h3>
        <p class="text-sakay-text-muted mb-4">{{ error.response?.data?.detail || 'Unable to load ride details' }}</p>
        <BaseButton variant="primary" @click="window.location.reload()">Retry</BaseButton>
      </BaseCard>
    </div>
  </div>
</template>

<style scoped>
/* Custom marker animations */
.custom-driver-icon .driver-marker {
  font-size: 28px;
  transform: rotate(0deg);
  transition: transform 0.5s ease-out;
  filter: drop-shadow(0 2px 4px rgba(0,0,0,0.2));
}

.custom-pickup-icon .pickup-marker {
  font-size: 24px;
  animation: bounce 2s infinite;
}

.custom-dropoff-icon .dropoff-marker {
  font-size: 24px;
}

@keyframes bounce {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-4px); }
}

/* Leaflet map fixes */
.leaflet-container {
  font-family: Inter, system-ui, sans-serif;
  background: #F8FAFC;
}

.leaflet-popup-content-wrapper {
  border-radius: 8px;
  box-shadow: 0 4px 6px rgba(0,0,0,0.1);
}

.leaflet-popup-content {
  margin: 8px 12px;
  font-size: 13px;
  color: #0F172A;
}

/* Polyline animation */
.leaflet-interactive {
  transition: stroke-dashoffset 0.5s ease;
}

/* Pulse animation for live indicator */
@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}
.animate-pulse { animation: pulse 2s infinite; }
</style>