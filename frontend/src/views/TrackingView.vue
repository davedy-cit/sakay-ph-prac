<script setup>
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useRideStore } from '@/stores/ride'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseCard from '@/components/ui/BaseCard.vue'
import StatusPill from '@/components/ui/StatusPill.vue'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const rideStore = useRideStore()

const rideId = route.params.rideId
const ride = ref(null)
const loading = ref(true)
const error = ref(null)

onMounted(async () => {
  if (authStore.isAuthenticated && !authStore.user) {
    try {
      await authStore.fetchMe()
    } catch {
      authStore.logout()
    }
  }
  await fetchRide()
})

async function fetchRide() {
  try {
    loading.value = true
    const response = await rideStore.fetchRideDetail(rideId)
    ride.value = response
  } catch (err) {
    error.value = err
  } finally {
    loading.value = false
  }
}

function goToPayment() {
  router.push({ name: 'payment', params: { rideId } })
}

function goHome() {
  router.push({ name: 'home' })
}
</script>

<template>
  <div class="min-h-screen bg-sakay-background flex flex-col">
    <!-- Header -->
    <header class="bg-sakay-primary text-white px-4 py-3 flex items-center justify-between">
      <h1 class="text-xl font-bold">Tracking</h1>
      <BaseButton variant="ghost" size="sm" @click="goHome">Back</BaseButton>
    </header>

    <!-- Main Content -->
    <main class="flex-1 p-4 space-y-4 overflow-y-auto">
      <div v-if="loading" class="flex items-center justify-center h-64">
        <div class="text-sakay-text-muted">Loading ride details...</div>
      </div>

      <div v-else-if="error" class="card p-6 text-center">
        <p class="text-sakay-danger mb-4">Failed to load ride</p>
        <BaseButton variant="primary" @click="fetchRide">Retry</BaseButton>
      </div>

      <div v-else-if="ride" class="space-y-4">
        <!-- Ride Status -->
        <BaseCard variant="sheet" padding="md">
          <div class="flex items-center justify-between mb-3">
            <h2 class="text-lg font-semibold text-sakay-text">Ride Status</h2>
            <StatusPill :status="ride.status" />
          </div>
          <div class="grid grid-cols-2 gap-4 text-sm">
            <div>
              <p class="text-sakay-text-muted">Ride ID</p>
              <p class="font-mono text-sakay-text">{{ ride.id }}</p>
            </div>
            <div>
              <p class="text-sakay-text-muted">Mode</p>
              <p class="font-medium text-sakay-text">{{ ride.mode_name }}</p>
            </div>
            <div>
              <p class="text-sakay-text-muted">Fare</p>
              <p class="font-semibold text-sakay-text text-lg">₱{{ ride.fare_amount }}</p>
            </div>
            <div>
              <p class="text-sakay-text-muted">Driver</p>
              <p class="font-medium text-sakay-text">{{ ride.driver?.user?.full_name || 'Not assigned' }}</p>
            </div>
          </div>
        </BaseCard>

        <!-- Map Placeholder -->
        <BaseCard variant="sheet" padding="none" class="aspect-[4/3]">
          <div class="w-full h-full bg-slate-100 flex items-center justify-center">
            <div class="text-center text-sakay-text-muted">
              <p class="text-4xl mb-2">🗺️</p>
              <p>Map View (Leaflet)</p>
              <p class="text-sm">Driver position will appear here</p>
            </div>
          </div>
        </BaseCard>

        <!-- Driver Info -->
        <BaseCard variant="sheet" padding="md" v-if="ride.driver">
          <h3 class="text-md font-semibold text-sakay-text mb-3">Driver Details</h3>
          <div class="flex items-center gap-3">
            <div class="w-12 h-12 bg-sakay-primary/10 rounded-full flex items-center justify-center text-2xl">
              👤
            </div>
            <div class="flex-1">
              <p class="font-medium text-sakay-text">{{ ride.driver.user.full_name }}</p>
              <p class="text-sm text-sakay-text-muted">{{ ride.driver.vehicle?.plate_number }}</p>
              <p class="text-sm text-sakay-text-muted">{{ ride.driver.vehicle?.model }}</p>
            </div>
          </div>
        </BaseCard>

        <!-- SOS Button -->
        <BaseButton
          variant="danger"
          size="lg"
          class="w-full"
        >
          🚨 SOS Emergency
        </BaseButton>

        <!-- Navigation -->
        <div class="grid grid-cols-2 gap-3 pt-4">
          <BaseButton variant="secondary" class="w-full" @click="goHome">Home</BaseButton>
          <BaseButton variant="primary" class="w-full" @click="goToPayment">View Payment</BaseButton>
        </div>
      </div>
    </main>
  </div>
</template>