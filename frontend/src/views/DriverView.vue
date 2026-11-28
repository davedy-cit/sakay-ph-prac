<script setup>
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useRideStore } from '@/stores/ride'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseCard from '@/components/ui/BaseCard.vue'

const router = useRouter()
const authStore = useAuthStore()
const rideStore = useRideStore()

const rides = ref([])
const loading = ref(true)
const error = ref(null)
const isOnline = ref(true)
const incomingRequest = ref(null)
const countdownSeconds = ref(23)
let countdownTimer = null

const pakyawanBonus = ref(null)

const earningsToday = computed(() => {
  const today = new Date().toISOString().split('T')[0]
  return rides.value
    .filter(r => r.status === 'COMPLETED' && r.ended_at?.startsWith(today))
    .reduce((sum, r) => sum + Number(r.fare_amount || 0), 0)
})

const tripsToday = computed(() => {
  const today = new Date().toISOString().split('T')[0]
  return rides.value.filter(r => r.status === 'COMPLETED' && r.ended_at?.startsWith(today)).length
})

const driverRating = computed(() => '4.9')

const passengerCount = computed(() => {
  if (!incomingRequest.value) return 0
  return 3 // From Pakyawan group
})

const passengerName = computed(() => {
  if (!incomingRequest.value) return ''
  return 'Anna R.'
})

const matchedSeats = computed(() => pakyawanBonus.value?.matchedSeats || 0)
const totalSeats = computed(() => pakyawanBonus.value?.totalSeats || 0)

const progressWidth = computed(() => {
  if (!pakyawanBonus.value) return 0
  return Math.round((pakyawanBonus.value.matchedSeats / pakyawanBonus.value.totalSeats) * 100)
})

async function fetchData() {
  try {
    loading.value = true
    const driverRides = await rideStore.fetchRideHistory()
    rides.value = driverRides

    // Find incoming request (REQUESTED or MATCHED status assigned to this driver)
    incomingRequest.value = rides.value.find(r =>
      r.status === 'REQUESTED' || r.status === 'MATCHED'
    ) || null

    // Pakyawan bonus banner
    const pakyawanRide = rides.value.find(r => r.is_pakyawan)
    if (pakyawanRide) {
      pakyawanBonus.value = {
        route: `${pakyawanRide.pickup?.city || 'Marikina'} → ${pakyawanRide.dropoff?.city || 'Katipunan'}`,
        matchedSeats: 2,
        totalSeats: 3,
      }
    }
  } catch (err) {
    error.value = err
  } finally {
    loading.value = false
  }
}

function startCountdown() {
  countdownSeconds.value = 23
  if (countdownTimer) clearInterval(countdownTimer)
  countdownTimer = setInterval(() => {
    countdownSeconds.value--
    if (countdownSeconds.value <= 0) {
      clearInterval(countdownTimer)
      countdownTimer = null
    }
  }, 1000)
}

function stopCountdown() {
  if (countdownTimer) {
    clearInterval(countdownTimer)
    countdownTimer = null
  }
}

function formatCountdown(seconds) {
  const m = Math.floor(seconds / 60).toString().padStart(2, '0')
  const s = (seconds % 60).toString().padStart(2, '0')
  return `${m}:${s}`
}

async function handleAccept() {
  if (!incomingRequest.value?.id) return
  try {
    await rideStore.acceptRide(incomingRequest.value.id)
    incomingRequest.value = null
    stopCountdown()
    await fetchData()
  } catch (err) {
    error.value = err.response?.data?.error || 'Failed to accept ride'
  }
}

async function handleDecline() {
  if (!incomingRequest.value?.id) return
  try {
    await rideStore.declineRide(incomingRequest.value.id)
    incomingRequest.value = null
    stopCountdown()
    await fetchData()
  } catch (err) {
    error.value = err.response?.data?.error || 'Failed to decline ride'
  }
}

function goToRequests() {
  router.push({ name: 'home' })
}

function goToMyUV() {
  router.push({ name: 'home' })
}

function goToEarnings() {
  router.push({ name: 'home' })
}

function goToAccreditation() {
  router.push({ name: 'home' })
}

onMounted(async () => {
  if (authStore.isAuthenticated && !authStore.user) {
    try {
      await authStore.fetchMe()
    } catch {
      authStore.logout()
      router.push({ name: 'login' })
      return
    }
  }

  await fetchData()

  if (incomingRequest.value) {
    startCountdown()
  }
})

onUnmounted(() => {
  stopCountdown()
})
</script>

<template>
  <div class="min-h-screen bg-sakay-background flex flex-col">
    <!-- Header -->
    <header class="bg-sakay-primary text-white px-4 py-3 flex items-center justify-between">
      <h1 class="text-xl font-bold">Sakay.ph Driver</h1>
      <span class="flex items-center gap-1.5 bg-sakay-success text-white px-3 py-1 rounded-full text-sm font-medium">
        <span class="w-1.5 h-1.5 rounded-full bg-white animate-pulse"></span>
        {{ isOnline ? 'ONLINE' : 'OFFLINE' }}
      </span>
    </header>

    <!-- Main Content -->
    <main class="flex-1 p-4 space-y-4 overflow-y-auto">
      <div v-if="loading" class="flex items-center justify-center h-64">
        <div class="text-sakay-text-muted">Loading...</div>
      </div>

      <div v-else class="space-y-4">
        <!-- Stat Cards -->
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

        <!-- Incoming Booking Request -->
        <BaseCard variant="sheet" padding="md" v-if="incomingRequest">
          <div class="flex items-center justify-between mb-3">
            <span class="text-xs font-semibold text-sakay-accent uppercase tracking-wider">New Booking Request</span>
          </div>
          <div class="space-y-3 mb-4">
            <!-- Pickup -->
            <div class="flex items-start gap-3">
              <div class="w-2 h-2 bg-sakay-primary rounded-full mt-1.5"></div>
              <div>
                <p class="font-medium text-sakay-text">{{ incomingRequest.pickup?.street }}, {{ incomingRequest.pickup?.city }}</p>
                <p class="text-xs text-sakay-text-muted">Pickup · {{ incomingRequest.legs?.[0]?.distance_km || 0 }} km away</p>
              </div>
            </div>
            <!-- Drop-off -->
            <div class="flex items-start gap-3">
              <div class="w-2 h-2 bg-sakay-danger rounded-full mt-1.5"></div>
              <div>
                <p class="font-medium text-sakay-text">{{ incomingRequest.dropoff?.street }}, {{ incomingRequest.dropoff?.city }}</p>
                <p class="text-xs text-sakay-text-muted">Drop-off · {{ incomingRequest.legs?.[incomingRequest.legs.length - 1]?.distance_km || 0 }} km</p>
              </div>
            </div>
            <!-- Passengers -->
            <div class="bg-blue-50 rounded-md p-3">
              <div class="flex items-center gap-2 mb-1">
                <span class="text-xs text-blue-700">👥</span>
                <span class="text-sm font-medium text-sakay-text">{{ passengerCount }} passengers</span>
                <span class="text-xs text-blue-700">· Pakyawan group</span>
                <span class="text-xs text-blue-700">· {{ passengerName }} + {{ passengerCount - 1 }}</span>
              </div>
            </div>
            <!-- Fare -->
            <div class="text-3xl font-bold text-sakay-primary">₱{{ incomingRequest.fare_amount }}</div>
            <p class="text-xs text-sakay-text-muted">Full fare — no commission on first 5 trips</p>
            <!-- Payment badge -->
            <div class="flex items-center gap-1 px-3 py-1.5 bg-sakay-success/10 rounded-md border border-sakay-success/20">
              <span class="text-xs text-sakay-success">✅</span>
              <span class="text-xs font-medium text-sakay-success">{{ incomingRequest.payment_method_code }} pre-paid · instant payout</span>
            </div>
          </div>
          <!-- Action buttons -->
          <div class="grid grid-cols-2 gap-3">
            <BaseButton variant="secondary" class="w-full" @click="handleDecline">Decline</BaseButton>
            <BaseButton variant="primary" class="w-full" @click="handleAccept">Accept ✓</BaseButton>
          </div>
          <!-- Countdown -->
          <p class="text-center text-xs text-sakay-text-muted mt-3">
            Request expires in {{ formatCountdown(countdownSeconds) }}
          </p>
        </BaseCard>

        <!-- Pakyawan Bonus Banner -->
        <BaseCard variant="sheet" padding="md" v-if="pakyawanBonus" class="bg-amber-50 border border-amber-200">
          <div class="flex items-start gap-3">
            <span class="text-xs font-semibold text-amber-700 uppercase tracking-wider">🎀 Pakyawan bonus: route filling up</span>
          </div>
          <p class="text-sm text-amber-800 mt-1">
            {{ matchedSeats }} of {{ totalSeats }} seats matched on your {{ pakyawanBonus.route }} run
          </p>
          <div class="w-full bg-amber-200 rounded-full h-2 mt-3">
            <div class="bg-amber-500 h-2 rounded-full" :style="{ width: progressWidth + '%' }"></div>
          </div>
        </BaseCard>

        <!-- No Request State (Online) -->
        <div v-if="!incomingRequest && isOnline" class="text-center py-8">
          <p class="text-4xl mb-2">🚗</p>
          <p class="text-sakay-text-muted">Waiting for requests...</p>
        </div>

        <!-- Offline State -->
        <div v-if="!isOnline" class="text-center py-8">
          <p class="text-4xl mb-2">😴</p>
          <p class="text-sakay-text-muted">Go online to start earning</p>
        </div>
      </div>
    </main>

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

<style scoped>
/* Animate pulse for online indicator */
@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}
.animate-pulse { animation: pulse 2s infinite; }
</style>