<script setup>
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseCard from '@/components/ui/BaseCard.vue'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const rideId = route.params.rideId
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
  await fetchPayment()
})

async function fetchPayment() {
  try {
    loading.value = true
    // This would call the API for payment details
    // For now, show placeholder
  } catch (err) {
    error.value = err
  } finally {
    loading.value = false
  }
}

function goHome() {
  router.push({ name: 'home' })
}

function goTracking() {
  router.push({ name: 'tracking', params: { rideId } })
}
</script>

<template>
  <div class="min-h-screen bg-sakay-background flex flex-col">
    <!-- Header -->
    <header class="bg-sakay-primary text-white px-4 py-3 flex items-center justify-between">
      <h1 class="text-xl font-bold">Payment & Receipt</h1>
      <BaseButton variant="ghost" size="sm" @click="goHome">Back</BaseButton>
    </header>

    <!-- Main Content -->
    <main class="flex-1 p-4 space-y-4 overflow-y-auto">
      <div v-if="loading" class="flex items-center justify-center h-64">
        <div class="text-sakay-text-muted">Loading payment...</div>
      </div>

      <div v-else class="space-y-4">
        <!-- Fare Breakdown -->
        <BaseCard variant="sheet" padding="md">
          <h2 class="text-lg font-semibold text-sakay-text mb-4">Fare Breakdown</h2>
          <div class="space-y-2 text-sm">
            <div class="flex justify-between">
              <span class="text-sakay-text-muted">Base Fare</span>
              <span class="font-medium">₱100.00</span>
            </div>
            <div class="flex justify-between">
              <span class="text-sakay-text-muted">Distance</span>
              <span class="font-medium">₱40.00</span>
            </div>
            <div class="flex justify-between">
              <span class="text-sakay-text-muted">Booking Fee</span>
              <span class="font-medium">₱3.00</span>
            </div>
            <div class="flex justify-between">
              <span class="text-sakay-text-muted">Platform Fee (10%)</span>
              <span class="font-medium">₱14.30</span>
            </div>
            <div class="border-t border-sakay-border pt-2 flex justify-between text-lg font-bold">
              <span>Total</span>
              <span>₱157.30</span>
            </div>
          </div>
        </BaseCard>

        <!-- Payment Method -->
        <BaseCard variant="sheet" padding="md">
          <h2 class="text-lg font-semibold text-sakay-text mb-4">Payment Method</h2>
          <div class="space-y-2">
            <div class="flex items-center justify-between p-3 bg-sakay-surface rounded-md border border-sakay-border">
              <div class="flex items-center gap-3">
                <span class="text-2xl">📱</span>
                <span class="font-medium">GCash</span>
              </div>
              <span class="text-sakay-text-muted text-sm">•••• 1234</span>
            </div>
            <div class="flex items-center justify-between p-3 bg-sakay-surface rounded-md border border-sakay-border">
              <div class="flex items-center gap-3">
                <span class="text-2xl">💳</span>
                <span class="font-medium">Maya</span>
              </div>
              <span class="text-sakay-text-muted text-sm">•••• 5678</span>
            </div>
            <div class="flex items-center justify-between p-3 bg-sakay-surface rounded-md border border-sakay-border">
              <div class="flex items-center gap-3">
                <span class="text-2xl">💵</span>
                <span class="font-medium">Cash</span>
              </div>
              <span class="text-sakay-text-muted text-sm">Pay driver directly</span>
            </div>
          </div>
        </BaseCard>

        <!-- Receipt -->
        <BaseCard variant="sheet" padding="md">
          <h2 class="text-lg font-semibold text-sakay-text mb-4">Receipt</h2>
          <div class="bg-slate-50 rounded-md p-4 font-mono text-sm space-y-1">
            <div class="flex justify-between"><span>Receipt No:</span><span>SKY-20261128-0001</span></div>
            <div class="flex justify-between"><span>Date:</span><span>2026-11-28 14:30</span></div>
            <div class="flex justify-between"><span>Ride:</span><span>Car • Manila → Makati</span></div>
            <div class="flex justify-between"><span>Total:</span><span class="font-bold">₱157.30</span></div>
            <div class="flex justify-between"><span>Status:</span><span class="text-sakay-success">Paid</span></div>
          </div>
        </BaseCard>

        <!-- Actions -->
        <div class="grid grid-cols-2 gap-3 pt-4">
          <BaseButton variant="secondary" class="w-full" @click="goTracking">Track Ride</BaseButton>
          <BaseButton variant="primary" class="w-full" @click="goHome">Done</BaseButton>
        </div>
      </div>
    </main>
  </div>
</template>