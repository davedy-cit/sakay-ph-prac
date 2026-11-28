<script setup>
import { ref, onMounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useRouter } from 'vue-router'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseCard from '@/components/ui/BaseCard.vue'

const authStore = useAuthStore()
const router = useRouter()

const isOnline = ref(false)
const earnings = ref({ today: 0, total: 0 })
const currentRequest = ref(null)
const loading = ref(true)

onMounted(async () => {
  if (authStore.isAuthenticated && !authStore.user) {
    try {
      await authStore.fetchMe()
    } catch {
      authStore.logout()
    }
  }
  // Load driver data
  loading.value = false
})

function acceptRequest() {
  // Accept the ride request
  currentRequest.value = null
}

function declineRequest() {
  // Decline the ride request
  currentRequest.value = null
}

function goHome() {
  router.push({ name: 'home' })
}
</script>

<template>
  <div class="min-h-screen bg-sakay-background flex flex-col">
    <!-- Header -->
    <header class="bg-sakay-primary text-white px-4 py-3 flex items-center justify-between">
      <h1 class="text-xl font-bold">Driver Dashboard</h1>
      <BaseButton variant="ghost" size="sm" @click="goHome">Back</BaseButton>
    </header>

    <!-- Main Content -->
    <main class="flex-1 p-4 space-y-4 overflow-y-auto">
      <div v-if="loading" class="flex items-center justify-center h-64">
        <div class="text-sakay-text-muted">Loading...</div>
      </div>

      <div v-else class="space-y-4">
        <!-- Online Status -->
        <BaseCard variant="sheet" padding="md">
          <div class="flex items-center justify-between">
            <div>
              <p class="text-sakay-text-muted text-sm">Status</p>
              <p class="font-semibold text-sakay-text">{{ isOnline ? 'Online' : 'Offline' }}</p>
            </div>
            <label class="relative inline-flex items-center cursor-pointer">
              <input
                v-model="isOnline"
                type="checkbox"
                class="sr-only peer"
              />
              <div class="w-11 h-6 bg-sakay-border peer-focus:outline-none peer-focus:ring-2 peer-focus:ring-sakay-primary/20 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-sakay-border after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-sakay-success"></div>
            </label>
          </div>
          <p class="text-sm text-sakay-text-muted mt-2">
            {{ isOnline ? 'You are accepting ride requests' : 'Go online to receive requests' }}
          </p>
        </BaseCard>

        <!-- Earnings -->
        <BaseCard variant="sheet" padding="md">
          <h2 class="text-lg font-semibold text-sakay-text mb-4">Earnings</h2>
          <div class="grid grid-cols-2 gap-4">
            <div class="bg-sakay-success/10 p-4 rounded-lg">
              <p class="text-sakay-text-muted text-sm">Today</p>
              <p class="font-bold text-2xl text-sakay-success">₱{{ earnings.today }}</p>
            </div>
            <div class="bg-sakay-primary/10 p-4 rounded-lg">
              <p class="text-sakay-text-muted text-sm">Total</p>
              <p class="font-bold text-2xl text-sakay-primary">₱{{ earnings.total }}</p>
            </div>
          </div>
          <BaseButton variant="secondary" class="w-full mt-3" @click="$router.push({ name: 'payment' })">Request Payout</BaseButton>
        </BaseCard>

        <!-- Incoming Request (simulated) -->
        <BaseCard variant="sheet" padding="md" v-if="currentRequest">
          <h2 class="text-lg font-semibold text-sakay-text mb-4">Incoming Request</h2>
          <div class="space-y-2 mb-4">
            <div class="flex justify-between">
              <span class="text-sakay-text-muted">Passenger</span>
              <span class="font-medium">{{ currentRequest.passenger }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-sakay-text-muted">Pickup</span>
              <span class="font-medium">{{ currentRequest.pickup }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-sakay-text-muted">Drop-off</span>
              <span class="font-medium">{{ currentRequest.dropoff }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-sakay-text-muted">Est. Fare</span>
              <span class="font-bold text-sakay-primary text-lg">₱{{ currentRequest.fare }}</span>
            </div>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <BaseButton variant="danger" class="w-full" @click="declineRequest">Decline</BaseButton>
            <BaseButton variant="primary" class="w-full" @click="acceptRequest">Accept</BaseButton>
          </div>
        </BaseCard>

        <!-- No Request State -->
        <BaseCard variant="sheet" padding="md" v-if="isOnline && !currentRequest" class="text-center py-8">
          <p class="text-4xl mb-2">🚗</p>
          <p class="text-sakay-text-muted">Waiting for requests...</p>
          <BaseButton variant="secondary" class="mt-4" @click="currentRequest = { passenger: 'Juan D.', pickup: 'Manila', dropoff: 'Makati', fare: 150 }">Simulate Request</BaseButton>
        </BaseCard>

        <BaseCard variant="sheet" padding="md" v-if="!isOnline" class="text-center py-8">
          <p class="text-4xl mb-2">😴</p>
          <p class="text-sakay-text-muted">Go online to start earning</p>
        </BaseCard>
      </div>
    </main>
  </div>
</template>