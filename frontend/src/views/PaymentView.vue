<script setup>
import { ref, onMounted, computed } from 'vue'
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
const payment = ref(null)
const receipt = ref(null)
const loading = ref(true)
const error = ref(null)
const processingPayment = ref(false)
const submittingRating = ref(false)
const rating = ref(0)
const ratingComment = ref('')
const ratingSubmitted = ref(false)

const selectedPaymentMethod = ref('GCASH')

const paymentMethods = [
  { code: 'GCASH', name: 'GCash', icon: '📱', masked: '•••• 1234' },
  { code: 'MAYA', name: 'Maya', icon: '💳', masked: '•••• 5678' },
  { code: 'CASH', name: 'Cash', icon: '💵', masked: 'Pay driver directly' },
]

const platformFee = computed(() => {
  const fare = Number(ride.value?.fare_amount || 0)
  return (fare * 0.1).toFixed(2)
})

const totalFare = computed(() => {
  return ride.value?.final_fare || ride.value?.fare_amount || '0'
})

const pakyawanDiscount = computed(() => {
  if (!ride.value?.is_pakyawan) return '0.00'
  const fare = Number(ride.value.fare_amount || 0)
  return (fare * 0.1).toFixed(2)
})

const canShowRating = computed(() =>
  ride.value?.status === 'COMPLETED' && !ratingSubmitted.value
)

const canShowReceipt = computed(() => receipt.value)

const paymentCompleted = computed(() => payment.value?.status === 'COMPLETED')

async function fetchData() {
  try {
    loading.value = true

    // Fetch ride detail
    const rideResponse = await rideStore.fetchRideDetail(rideId)
    ride.value = rideResponse

    // Fetch payment if exists
    if (rideResponse.payment) {
      payment.value = rideResponse.payment

      // Fetch receipt if payment completed
      if (payment.value.status === 'COMPLETED') {
        try {
          const receiptResponse = await rideStore.fetchPayment(rideId)
          if (receiptResponse.receipt) {
            receipt.value = receiptResponse.receipt
          }
        } catch {
          // Receipt not issued yet
        }
      }
    }

    // Check if rating already submitted
    if (rideResponse.rating) {
      ratingSubmitted.value = true
      rating.value = rideResponse.rating.stars
      ratingComment.value = rideResponse.rating.comment || ''
    }

  } catch (err) {
    error.value = err
  } finally {
    loading.value = false
  }
}

async function handleProcessPayment() {
  if (!ride.value) return

  processingPayment.value = true
  error.value = null

  try {
    const response = await rideStore.processPayment(rideId, selectedPaymentMethod.value)
    payment.value = response

    // For cash, payment completes immediately
    // For GCash/Maya, status might be PENDING initially
    if (response.status === 'COMPLETED') {
      // Issue receipt
      try {
        const receiptResponse = await rideStore.issueReceipt(response.id)
        receipt.value = receiptResponse
      } catch {
        // Receipt will be issued later
      }
    }
  } catch (err) {
    error.value = err.response?.data?.detail || 'Payment failed. Please try again.'
  } finally {
    processingPayment.value = false
  }
}

async function handleSubmitRating() {
  if (!ride.value?.driver?.id || rating.value === 0) return

  submittingRating.value = true
  error.value = null

  try {
    await rideStore.submitRating(
      rideId,
      ride.value.driver.id,
      rating.value,
      ratingComment.value
    )
    ratingSubmitted.value = true
  } catch (err) {
    error.value = err.response?.data?.detail || 'Failed to submit rating. Please try again.'
  } finally {
    submittingRating.value = false
  }
}

function formatDate(dateString) {
  if (!dateString) return ''
  const date = new Date(dateString)
  return date.toLocaleDateString('en-PH', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function goHome() {
  router.push({ name: 'home' })
}

function goTracking() {
  router.push({ name: 'tracking', params: { rideId } })
}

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

  await fetchData()
})
</script>

<template>
  <div class="min-h-screen bg-sakay-background flex flex-col">
    <!-- Header -->
    <header class="bg-sakay-primary text-white px-4 py-3 flex items-center justify-between">
      <h1 class="text-xl font-bold">Payment & Receipt</h1>
      <BaseButton variant="ghost" size="sm" @click="goHome">Back</BaseButton>
    </header>

    <!-- Main Content -->
    <main class="flex-1 p-4 space-y-4 overflow-y-auto pb-28">
      <div v-if="loading" class="flex items-center justify-center h-64">
        <div class="text-sakay-text-muted">Loading payment...</div>
      </div>

      <div v-else-if="error" class="bg-red-50 border border-red-200 rounded-lg p-4 text-center">
        <p class="text-red-600 mb-2">Failed to load payment details</p>
        <p class="text-sm text-red-700 mb-4">{{ error.response?.data?.detail || 'Unknown error' }}</p>
        <BaseButton variant="primary" @click="fetchData">Retry</BaseButton>
      </div>

      <div v-else-if="ride" class="space-y-4">
        <!-- Fare Breakdown -->
        <BaseCard variant="sheet" padding="md">
          <h2 class="text-lg font-semibold text-sakay-text mb-4">Fare Breakdown</h2>

          <!-- Per-leg breakdown for trip chains -->
          <div v-if="ride.legs && ride.legs.length > 1" class="space-y-3 mb-4">
            <div v-for="leg in ride.legs" :key="leg.leg_no" class="bg-sakay-surface rounded-md p-3 border border-sakay-border">
              <div class="flex items-center justify-between mb-2">
                <span class="font-medium text-sakay-text">Leg {{ leg.leg_no }}: {{ leg.mode_name }}</span>
                <StatusPill :status="leg.status" />
              </div>
              <div class="grid grid-cols-2 gap-2 text-sm">
                <div class="flex justify-between">
                  <span class="text-sakay-text-muted">Distance</span>
                  <span>{{ leg.distance_km }} km</span>
                </div>
                <div class="flex justify-between">
                  <span class="text-sakay-text-muted">Fare</span>
                  <span class="font-medium">₱{{ leg.fare }}</span>
                </div>
              </div>
            </div>
          </div>

          <!-- Summary -->
          <div class="space-y-2 text-sm">
            <div class="flex justify-between">
              <span class="text-sakay-text-muted">Base Fare</span>
              <span class="font-medium">₱{{ ride.fare_amount }}</span>
            </div>
            <div v-if="ride.is_pakyawan" class="flex justify-between text-sakay-accent">
              <span>Pakyawan Discount</span>
              <span>-₱{{ pakyawanDiscount }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-sakay-text-muted">Platform Fee (10%)</span>
              <span class="font-medium">₱{{ platformFee }}</span>
            </div>
            <div class="border-t border-sakay-border pt-2 flex justify-between text-lg font-bold">
              <span>Total</span>
              <span>₱{{ totalFare }}</span>
            </div>
          </div>
        </BaseCard>

        <!-- Payment Method -->
        <BaseCard variant="sheet" padding="md">
          <h2 class="text-lg font-semibold text-sakay-text mb-4">Payment Method</h2>
          <div class="space-y-2">
            <label v-for="method in paymentMethods" :key="method.code"
              class="flex items-center justify-between p-3 bg-sakay-surface rounded-md border border-sakay-border cursor-pointer hover:bg-sakay-background transition-colors"
            >
              <div class="flex items-center gap-3">
                <input
                  type="radio"
                  :value="method.code"
                  v-model="selectedPaymentMethod"
                  class="w-5 h-5 text-sakay-primary border-sakay-border focus:ring-2 focus:ring-sakay-primary/20"
                  :disabled="paymentCompleted"
                />
                <div class="flex items-center gap-3">
                  <span class="text-2xl">{{ method.icon }}</span>
                  <span class="font-medium">{{ method.name }}</span>
                </div>
              </div>
              <span class="text-sakay-text-muted text-sm">{{ method.masked }}</span>
            </label>
          </div>

          <!-- Process Payment Button (if not paid) -->
          <BaseButton
            v-if="!paymentCompleted"
            variant="primary"
            class="w-full mt-4"
            :loading="processingPayment"
            @click="handleProcessPayment"
          >
            Pay ₱{{ totalFare }}
          </BaseButton>

          <!-- Payment Completed -->
          <div v-else class="mt-4 p-3 bg-sakay-success/10 rounded-md border border-sakay-success/30">
            <div class="flex items-center gap-2 text-sakay-success">
              <span>✅</span>
              <span class="font-medium">Payment Completed</span>
            </div>
            <p class="text-sm text-sakay-text-muted mt-1">
              Paid via {{ payment?.method?.method_name }} on {{ formatDate(payment?.created_at) }}
            </p>
          </div>
        </BaseCard>

        <!-- Rating (show after ride completed) -->
        <BaseCard variant="sheet" padding="md" v-if="canShowRating">
          <h2 class="text-lg font-semibold text-sakay-text mb-4">Rate Your Driver</h2>
          <div class="space-y-4">
            <div class="flex items-center justify-center gap-1">
              <span v-for="i in 5" :key="i"
                class="text-4xl cursor-pointer transition-colors select-none"
                :class="i <= rating ? 'text-amber-500' : 'text-sakay-border'"
                @click="rating = i"
              >
                ★
              </span>
            </div>
            <textarea
              v-model="ratingComment"
              placeholder="Add a comment (optional)..."
              rows="3"
              class="input-field"
            />
            <BaseButton
              variant="primary"
              class="w-full"
              :loading="submittingRating"
              @click="handleSubmitRating"
              :disabled="rating === 0"
            >
              Submit Rating
            </BaseButton>
          </div>
        </BaseCard>

        <!-- Rating Submitted -->
        <BaseCard variant="sheet" padding="md" v-else-if="ratingSubmitted && ride.rating">
          <h2 class="text-lg font-semibold text-sakay-text mb-4">Your Rating</h2>
          <div class="flex items-center gap-2">
            <span class="text-3xl text-amber-500">★★★★★</span>
            <span class="font-bold text-sakay-text">{{ ride.rating.stars }}/5</span>
          </div>
          <p v-if="ride.rating.comment" class="text-sakay-text-muted mt-2">{{ ride.rating.comment }}</p>
        </BaseCard>

        <!-- Receipt -->
        <BaseCard variant="sheet" padding="md" v-if="canShowReceipt">
          <h2 class="text-lg font-semibold text-sakay-text mb-4">Receipt</h2>
          <div class="bg-slate-50 rounded-md p-4 font-mono text-sm space-y-1">
            <div class="flex justify-between"><span>Receipt No:</span><span class="font-bold">{{ receipt.receipt_no }}</span></div>
            <div class="flex justify-between"><span>Date:</span><span>{{ formatDate(receipt.issued_at) }}</span></div>
            <div class="flex justify-between"><span>Ride:</span><span>{{ ride.mode_name }} · {{ ride.pickup_address }} → {{ ride.dropoff_address }}</span></div>
            <div class="flex justify-between"><span>Payment:</span><span>{{ payment?.method?.method_name }}</span></div>
            <div class="flex justify-between"><span>Total:</span><span class="font-bold">₱{{ receipt.total_amount }}</span></div>
            <div class="flex justify-between"><span>Status:</span><span class="text-sakay-success">Paid</span></div>
          </div>
        </BaseCard>

        <!-- No Receipt Yet -->
        <div v-else-if="paymentCompleted && !canShowReceipt" class="text-center py-8 text-sakay-text-muted">
          <p class="text-lg mb-1">Receipt not yet issued</p>
          <p class="text-sm">It will appear here once the payment is confirmed</p>
        </div>

        <!-- Payment Required -->
        <div v-else-if="!payment" class="text-center py-8 text-sakay-text-muted">
          <p class="text-lg mb-1">Payment required</p>
          <p class="text-sm">Select a payment method and tap Pay</p>
        </div>
      </div>
    </main>

    <!-- Bottom Actions -->
    <div class="fixed bottom-0 left-0 right-0 bg-sakay-surface border-t border-sakay-border p-4 pb-safe">
      <div class="grid grid-cols-2 gap-3">
        <BaseButton
          variant="secondary"
          class="w-full"
          @click="goTracking"
          :disabled="!ride?.id"
        >
          Track Ride
        </BaseButton>
        <BaseButton
          variant="primary"
          class="w-full"
          @click="goHome"
        >
          Done
        </BaseButton>
      </div>
    </div>
  </div>
</template>