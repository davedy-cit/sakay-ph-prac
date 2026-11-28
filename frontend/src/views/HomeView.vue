<script setup>
import { ref, onMounted, watch, computed } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useRideStore } from '@/stores/ride'
import { useRouter } from 'vue-router'
import { useGeolocation } from '@/composables/useGeolocation'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseCard from '@/components/ui/BaseCard.vue'
import ModeChip from '@/components/ui/ModeChip.vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'

const authStore = useAuthStore()
const rideStore = useRideStore()
const router = useRouter()
const { getCurrentLocationWithAddress, isLoading } = useGeolocation()

// Local state
const pickupAddress = ref('')
const dropoffAddress = ref('')
const requesting = ref(false)
const error = ref('')
const showLocationSheet = ref(false)
const locationSheetType = ref('') // 'pickup' or 'dropoff'
const recentPlaces = ref([
  { name: 'Home', lat: 14.5995, lng: 120.9842, address: 'Manila, Metro Manila' },
  { name: 'Work', lat: 14.5547, lng: 121.0244, address: 'Makati, Metro Manila' },
  { name: 'SM Mall of Asia', lat: 14.5349, lng: 120.9822, address: 'Pasay, Metro Manila' },
])

// Debounced fare estimate
let estimateTimeout = null

// Computed from ride store
const modes = computed(() => rideStore.modes)
const selectedMode = computed(() => rideStore.selectedMode)
const fareEstimate = computed(() => rideStore.fareEstimate)
const isFetchingEstimate = computed(() => rideStore.isFetchingEstimate)
const canRequest = computed(() => rideStore.canRequest)
const isMultiLeg = computed(() => rideStore.isMultiLeg)
const legCount = computed(() => rideStore.legCount)
const savings = computed(() => rideStore.savings)
const isSurging = computed(() => rideStore.isSurging)
const surgeMultiplier = computed(() => rideStore.surgeMultiplier)

const requestButtonText = computed(() =>
  isMultiLeg.value ? 'Request Ride Chain' : 'Request Ride'
)

const userInitials = computed(() => {
  const name = authStore.fullName || 'User'
  return name.split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2)
})

// Debounced fare estimate fetch
function triggerFareEstimate() {
  if (estimateTimeout) clearTimeout(estimateTimeout)
  estimateTimeout = setTimeout(() => {
    rideStore.fetchFareEstimate()
  }, 300)
}

// Watch for changes that should trigger fare estimate
watch(
  () => [rideStore.pickup.lat, rideStore.dropoff.lat, rideStore.selectedMode],
  () => {
    triggerFareEstimate()
  }
)

onMounted(async () => {
  // Initialize auth
  if (authStore.isAuthenticated && !authStore.user) {
    try {
      await authStore.fetchMe()
    } catch {
      authStore.logout()
    }
  }

  // Check for active ride - redirect to tracking if exists
  try {
    await rideStore.fetchCurrentRide()
    if (rideStore.hasActiveRide && rideStore.currentRide.value?.id) {
      router.push({ name: 'tracking', params: { rideId: rideStore.currentRide.value.id } })
      return
    }
  } catch {
    // No active ride, continue
  }

  // Fetch ride modes
  try {
    await rideStore.fetchModes()
  } catch (err) {
    console.error('Failed to fetch modes:', err)
    error.value = 'Failed to load ride modes'
  }
})

async function useCurrentLocation() {
  try {
    error.value = ''
    const location = await getCurrentLocationWithAddress()
    rideStore.setPickup(location.lat, location.lng, location.address)
    pickupAddress.value = location.address
  } catch (err) {
    error.value = 'Unable to get current location. Please enable location access.'
    console.error('Geolocation error:', err)
  }
}

function openPickupSearch() {
  locationSheetType.value = 'pickup'
  showLocationSheet.value = true
}

function openDropoffSearch() {
  locationSheetType.value = 'dropoff'
  showLocationSheet.value = true
}

function selectRecentPlace(place) {
  if (locationSheetType.value === 'pickup') {
    rideStore.setPickup(place.lat, place.lng, place.address)
    pickupAddress.value = place.address
  } else {
    rideStore.setDropoff(place.lat, place.lng, place.address)
    dropoffAddress.value = place.address
  }
  showLocationSheet.value = false
}

function handleManualAddress() {
  const address = prompt(`Enter ${locationSheetType.value} address:`)
  if (address) {
    // For MVP, just use the address string and approximate coordinates
    // In production, use a proper geocoding API
    if (locationSheetType.value === 'pickup') {
      rideStore.setPickup(0, 0, address)
      pickupAddress.value = address
    } else {
      rideStore.setDropoff(0, 0, address)
      dropoffAddress.value = address
    }
    showLocationSheet.value = false
  }
}

async function handleRequest() {
  if (!canRequest.value) return

  error.value = ''
  requesting.value = true

  try {
    const rideData = {
      pickup_lat: rideStore.pickup.lat,
      pickup_lng: rideStore.pickup.lng,
      pickup_address: rideStore.pickup.address,
      dropoff_lat: rideStore.dropoff.lat,
      dropoff_lng: rideStore.dropoff.lng,
      dropoff_address: rideStore.dropoff.address,
      mode_code: rideStore.selectedMode,
    }

    let ride
    if (isMultiLeg.value) {
      // Multi-leg: use chain endpoint with legs from fare estimate
      ride = await rideStore.requestRideChain({
        ...rideData,
        legs: fareEstimate.value.legs.map(leg => ({
          mode_code: leg.mode_code,
          pickup_lat: leg.pickup_lat,
          pickup_lng: leg.pickup_lng,
          dropoff_lat: leg.dropoff_lat,
          dropoff_lng: leg.dropoff_lng,
        })),
      })
    } else {
      // Single ride
      ride = await rideStore.requestRide(rideData)
    }

    // Navigate to tracking
    if (ride?.id) {
      router.push({ name: 'tracking', params: { rideId: ride.id } })
    }
  } catch (err) {
    error.value = err.response?.data?.detail || 'Failed to request ride. Please try again.'
    console.error('Request ride error:', err)
  } finally {
    requesting.value = false
  }
}
</script>

<template>
  <div class="min-h-screen bg-sakay-background flex flex-col">
    <!-- Header -->
    <header class="bg-sakay-surface border-b border-sakay-border px-4 py-3 flex items-center justify-between sticky top-0 z-10">
      <h1 class="text-xl font-bold text-sakay-primary">Sakay.ph</h1>
      <router-link
        to="/profile"
        class="w-10 h-10 rounded-full bg-sakay-primary/10 flex items-center justify-center text-sakay-primary font-medium text-sm"
      >
        {{ userInitials }}
      </router-link>
    </header>

    <!-- Main Content -->
    <main class="flex-1 overflow-y-auto p-4 space-y-4 pb-28">
      <!-- Error Banner -->
      <div v-if="error" class="bg-red-50 border border-red-200 rounded-lg p-3 flex items-start gap-3 animate-slide-down">
        <span class="text-red-600 text-lg">⚠️</span>
        <span class="text-red-700 text-sm flex-1">{{ error }}</span>
        <button @click="error = ''" class="text-red-500 hover:text-red-700">✕</button>
      </div>

      <!-- Bagyo Mode Banner (Surge) -->
      <div v-if="isSurging" class="bg-amber-50 border border-amber-200 rounded-lg p-3 flex items-center justify-between animate-slide-down">
        <div class="flex items-center gap-2">
          <span class="text-amber-600 text-xl">⚡</span>
          <div>
            <p class="font-semibold text-amber-800">Bagyo Mode Active</p>
            <p class="text-xs text-amber-700">Surge pricing in effect</p>
          </div>
        </div>
        <span class="bg-amber-100 text-amber-800 text-xs font-bold px-2 py-1 rounded">
          {{ surgeMultiplier }}x fare
        </span>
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
                autocomplete="off"
              />
              <BaseButton variant="ghost" size="sm" @click="useCurrentLocation" aria-label="Use current location" class="flex-shrink-0">
                <span class="text-lg">📍</span>
              </BaseButton>
            </div>
          </div>

          <!-- Divider line with dots -->
          <div class="relative pl-8">
            <div class="absolute left-2 top-0 bottom-0 w-0.5 bg-sakay-border" />
            <div class="absolute left-2 top-0 w-2 h-2 rounded-full bg-sakay-primary border-2 border-white" />
            <div class="absolute left-2 bottom-0 w-2 h-2 rounded-full bg-sakay-primary border-2 border-white" />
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
              autocomplete="off"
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
            @click="rideStore.selectMode(mode.mode_code)"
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
          <div v-if="isSurging" class="text-right">
            <p class="text-xs text-sakay-text-muted">Surge</p>
            <p class="font-bold text-sakay-accent">{{ surgeMultiplier }}x</p>
          </div>
        </div>
        <div class="mt-2 text-xs text-sakay-text-muted">
          ~{{ fareEstimate.distance_km }} km · {{ fareEstimate.duration_min }} min
          <span v-if="isFetchingEstimate" class="ml-2 text-sakay-primary">⟳</span>
        </div>
      </BaseCard>

      <!-- Isang Biyahe Banner (Multi-leg) -->
      <div v-if="isMultiLeg" class="bg-sakay-primary/5 border border-sakay-primary/20 rounded-lg p-4 animate-slide-down">
        <div class="flex items-start gap-3">
          <span class="text-sakay-primary text-2xl mt-0.5">🔗</span>
          <div class="flex-1">
            <p class="font-semibold text-sakay-text">Isang Biyahe Available</p>
            <p class="text-sm text-sakay-text-muted mt-1">
              Combine {{ legCount }} legs into one trip — save ₱{{ savings }}
            </p>
          </div>
          <BaseButton variant="secondary" size="sm" @click="handleRequest">Combine & Request</BaseButton>
        </div>
      </div>

      <!-- Empty state for fare estimate -->
      <div v-else-if="selectedMode && (!pickupAddress || !dropoffAddress)" class="text-center py-8 text-sakay-text-muted">
        <p class="text-lg mb-1">Set pickup and drop-off to see fare estimate</p>
        <p class="text-sm">Select your ride mode above</p>
      </div>
    </main>

    <!-- Bottom Action Bar -->
    <div class="fixed bottom-0 left-0 right-0 bg-sakay-surface border-t border-sakay-border p-4 pb-safe">
      <BaseButton
        variant="primary"
        size="lg"
        class="w-full"
        :loading="requesting || isFetchingEstimate"
        :disabled="!canRequest || requesting"
        @click="handleRequest"
      >
        {{ requestButtonText }}
      </BaseButton>
    </div>

    <!-- Location Search Bottom Sheet -->
    <BottomSheet
      v-model="showLocationSheet"
      :title="locationSheetType === 'pickup' ? 'Set Pickup Location' : 'Set Drop-off Location'"
      showHandle
    >
      <div class="space-y-4">
        <!-- Recent Places -->
        <div>
          <h4 class="text-sm font-semibold text-sakay-text-muted mb-3">Recent Places</h4>
          <div class="space-y-2">
            <div
              v-for="place in recentPlaces"
              :key="place.name"
              @click="selectRecentPlace(place)"
              class="flex items-center gap-3 p-3 bg-sakay-surface rounded-lg border border-sakay-border hover:bg-sakay-background cursor-pointer transition-colors"
            >
              <span class="text-xl">📍</span>
              <div class="flex-1 min-w-0">
                <p class="font-medium text-sakay-text truncate">{{ place.name }}</p>
                <p class="text-xs text-sakay-text-muted truncate">{{ place.address }}</p>
              </div>
            </div>
          </div>
        </div>

        <div class="border-t border-sakay-border pt-4" />

        <!-- Manual Entry -->
        <div>
          <h4 class="text-sm font-semibold text-sakay-text-muted mb-3">Enter Manually</h4>
          <BaseButton variant="secondary" class="w-full" @click="handleManualAddress">
            Type address instead
          </BaseButton>
        </div>

        <!-- Use Current Location (only for pickup) -->
        <div v-if="locationSheetType === 'pickup'" class="border-t border-sakay-border pt-4">
          <BaseButton variant="primary" class="w-full" @click="useCurrentLocation" :loading="isLoading">
            <span class="flex items-center justify-center gap-2">
              <span>📍</span>
              <span>Use Current Location</span>
            </span>
          </BaseButton>
        </div>
      </div>
    </BottomSheet>
  </div>
</template>

<style scoped>
@keyframes slide-down {
  from { opacity: 0; transform: translateY(-10px); }
  to { opacity: 1; transform: translateY(0); }
}
.animate-slide-down { animation: slide-down 0.2s ease-out; }
.pb-safe { padding-bottom: env(safe-area-inset-bottom, 1rem); }
</style>