<script setup>
import { ref, onMounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useRideStore } from '@/stores/ride'
import { useRouter } from 'vue-router'
import BaseButton from '@/components/ui/BaseButton.vue'
import ModeChip from '@/components/ui/ModeChip.vue'
import BaseCard from '@/components/ui/BaseCard.vue'

const authStore = useAuthStore()
const rideStore = useRideStore()
const router = useRouter()

const modes = ref([
  { mode_code: 'CAR', mode_name: 'Car', fare_estimate: '150' },
  { mode_code: 'TAXI', mode_name: 'Taxi', fare_estimate: '120' },
  { mode_code: 'TRICYCLE', mode_name: 'Tricycle', fare_estimate: '50' },
  { mode_code: 'JEEPNEY', mode_name: 'Jeepney', fare_estimate: '30' },
  { mode_code: 'BUS', mode_name: 'Bus', fare_estimate: '40' },
  { mode_code: 'MOTORCYCLE', mode_name: 'Motorcycle', fare_estimate: '80' },
])

const selectedMode = ref(null)
const pickup = ref('')
const dropoff = ref('')
const isPakyawan = ref(false)
const passengerCount = ref(1)
const loading = ref(false)
const showModeSheet = ref(false)

onMounted(async () => {
  if (authStore.isAuthenticated && !authStore.user) {
    try {
      await authStore.fetchMe()
    } catch {
      authStore.logout()
    }
  }
  // Check for active ride
  try {
    await rideStore.fetchCurrentRide()
    if (rideStore.hasActiveRide) {
      router.push({ name: 'tracking', params: { rideId: rideStore.currentRide.id } })
    }
  } catch {
    // No active ride
  }
})

function selectMode(mode) {
  selectedMode.value = mode
  showModeSheet.value = false
}

function openModeSheet() {
  showModeSheet.value = true
}

async function bookRide() {
  if (!selectedMode.value || !pickup.value || !dropoff.value) return

  loading.value = true
  try {
    const data = {
      mode: selectedMode.value.mode_code,
      pickup_location: pickup.value,
      dropoff_location: dropoff.value,
      is_pakyawan: isPakyawan.value,
      passenger_count: isPakyawan.value ? passengerCount.value : 1,
    }
    await rideStore.requestRide(data)
    router.push({ name: 'tracking', params: { rideId: rideStore.currentRide.id } })
  } catch (error) {
    console.error('Booking failed:', error)
    alert('Failed to book ride. Please try again.')
  } finally {
    loading.value = false
  }
}

function goToPayment() {
  router.push({ name: 'payment', params: { rideId: 'demo' } })
}

function goToTracking() {
  router.push({ name: 'tracking', params: { rideId: 'demo' } })
}

function goToDriver() {
  router.push({ name: 'driver' })
}

function logout() {
  authStore.logout()
  router.push({ name: 'login' })
}
</script>

<template>
  <div class="min-h-screen bg-sakay-background flex flex-col">
    <!-- Header -->
    <header class="bg-sakay-primary text-white px-4 py-3 flex items-center justify-between">
      <h1 class="text-xl font-bold">Sakay.ph</h1>
      <BaseButton variant="ghost" size="sm" @click="logout">Logout</BaseButton>
    </header>

    <!-- Main Content -->
    <main class="flex-1 p-4 space-y-4 overflow-y-auto">
      <!-- User Info -->
      <BaseCard variant="sheet" padding="md">
        <div class="flex items-center justify-between">
          <div>
            <p class="text-sakay-text-muted text-sm">Logged in as</p>
            <p class="font-semibold text-sakay-text">{{ authStore.fullName || 'Passenger' }}</p>
            <p class="text-xs text-sakay-text-muted">{{ authStore.userId }}</p>
          </div>
          <div class="text-right">
            <span class="status-pill status-pill-completed">Online</span>
          </div>
        </div>
      </BaseCard>

      <!-- Mode Selection -->
      <BaseCard variant="sheet" padding="md">
        <h2 class="text-lg font-semibold text-sakay-text mb-3">Choose Your Ride</h2>
        <BaseButton
          variant="secondary"
          class="w-full"
          @click="openModeSheet"
        >
          <span class="flex items-center justify-between w-full">
            <span>{{ selectedMode ? selectedMode.mode_name : 'Select a mode' }}</span>
            <span>🔽</span>
          </span>
        </BaseButton>
      </BaseCard>

      <!-- Pickup/Dropoff -->
      <BaseCard variant="sheet" padding="md">
        <div class="space-y-3">
          <div>
            <label class="block text-sm font-medium text-sakay-text-muted mb-1">Pickup Location</label>
            <input
              v-model="pickup"
              type="text"
              class="input-field"
              placeholder="Enter pickup location"
            />
          </div>
          <div>
            <label class="block text-sm font-medium text-sakay-text-muted mb-1">Drop-off Location</label>
            <input
              v-model="dropoff"
              type="text"
              class="input-field"
              placeholder="Enter drop-off location"
            />
          </div>
        </div>
      </BaseCard>

      <!-- Pakyawan Option -->
      <BaseCard variant="sheet" padding="md">
        <div class="flex items-center justify-between">
          <div>
            <p class="font-medium text-sakay-text">Pakyawan (Shared Ride)</p>
            <p class="text-sm text-sakay-text-muted">Split fare with other passengers</p>
          </div>
          <label class="relative inline-flex items-center cursor-pointer">
            <input
              v-model="isPakyawan"
              type="checkbox"
              class="sr-only peer"
            />
            <div class="w-11 h-6 bg-sakay-border peer-focus:outline-none peer-focus:ring-2 peer-focus:ring-sakay-primary/20 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-sakay-border after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-sakay-primary"></div>
          </label>
        </div>
        <div v-if="isPakyawan" class="mt-3">
          <label class="block text-sm font-medium text-sakay-text-muted mb-1">Number of Passengers</label>
          <input
            v-model.number="passengerCount"
            type="number"
            min="2"
            max="4"
            class="input-field w-32"
          />
        </div>
      </BaseCard>

      <!-- Book Button -->
      <BaseButton
        variant="primary"
        size="lg"
        class="w-full"
        :disabled="loading || !selectedMode.value || !pickup.value || !dropoff.value"
        :loading="loading"
        @click="bookRide"
      >
        Book Ride
      </BaseButton>

      <!-- Quick Actions -->
      <div class="pt-4 border-t border-sakay-border">
        <p class="text-sm text-sakay-text-muted text-center mb-3">Quick Actions</p>
        <div class="grid grid-cols-3 gap-3">
          <BaseButton variant="secondary" @click="goToPayment">Payment</BaseButton>
          <BaseButton variant="secondary" @click="goToTracking">Tracking</BaseButton>
          <BaseButton variant="secondary" @click="goToDriver" v-if="authStore.isDriver">Driver</BaseButton>
        </div>
      </div>
    </main>

    <!-- Mode Selection Bottom Sheet -->
    <BottomSheet
      v-model="showModeSheet"
      title="Select Ride Mode"
    >
      <div class="grid grid-cols-3 gap-3">
        <ModeChip
          v-for="mode in modes"
          :key="mode.mode_code"
          :mode="mode"
          :active="selectedMode?.mode_code === mode.mode_code"
          @click="selectMode"
        />
      </div>
    </BottomSheet>
  </div>
</template>