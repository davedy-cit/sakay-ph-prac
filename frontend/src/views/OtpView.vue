<script setup>
import { ref, onMounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useRouter, useRoute } from 'vue-router'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseCard from '@/components/ui/BaseCard.vue'

const authStore = useAuthStore()
const router = useRouter()
const route = useRoute()

const phone = route.query.phone || ''
const code = ref(['', '', '', '', '', ''])
const error = ref('')
const loading = ref(false)
const resendCooldown = ref(0)

const redirect = route.query.redirect || '/'

onMounted(() => {
  if (!phone) {
    router.push({ name: 'register', query: { redirect } })
  }
  startCooldown()
})

function startCooldown() {
  resendCooldown.value = 60
  const interval = setInterval(() => {
    resendCooldown.value--
    if (resendCooldown.value <= 0) {
      clearInterval(interval)
    }
  }, 1000)
}

async function handleVerify() {
  error.value = ''
  const otpCode = code.value.join('')
  if (otpCode.length !== 6) {
    error.value = 'Please enter the 6-digit code'
    return
  }

  loading.value = true
  try {
    await authStore.verifyOtp(phone, otpCode)
    router.push(redirect)
  } catch (err) {
    error.value = err.response?.data?.detail || 'Invalid code. Please try again.'
  } finally {
    loading.value = false
  }
}

async function handleResend() {
  if (resendCooldown.value > 0) return
  error.value = ''
  loading.value = true
  try {
    await authStore.requestOtp(phone)
    startCooldown()
  } catch {
    error.value = 'Failed to resend code. Please try again.'
  } finally {
    loading.value = false
  }
}

function handleInput(index, event) {
  const value = event.target.value
  if (value.length === 1 && index < 5) {
    code.value[index] = value
    // Focus next input
    event.target.nextElementSibling?.focus()
  } else if (value.length === 0 && index > 0) {
    code.value[index] = ''
    // Focus previous input
    event.target.previousElementSibling?.focus()
  }
  code.value[index] = value
}

function handlePaste(event) {
  const pasted = event.clipboardData.getData('text')
  if (pasted.length === 6) {
    code.value = pasted.split('')
    // Focus last input to trigger verification
    event.target.focus()
  }
}
</script>

<template>
  <div class="min-h-screen bg-sakay-background flex items-center justify-center p-4">
    <BaseCard variant="sheet" padding="lg" class="w-full max-w-md">
      <div class="text-center mb-6">
        <h1 class="text-2xl font-bold text-sakay-text">Verify Phone</h1>
        <p class="text-sakay-text-muted mt-1">
          We sent a 6-digit code to <span class="font-medium">{{ phone }}</span>
        </p>
      </div>

      <div v-if="error" class="mb-4 p-3 bg-red-50 text-red-700 rounded-md text-sm">
        {{ error }}
      </div>

      <form @submit.prevent="handleVerify" class="space-y-4">
        <div class="flex justify-center gap-2">
          <input
            v-for="(digit, index) in code"
            :key="index"
            :value="digit"
            @input="handleInput(index, $event)"
            @paste="handlePaste"
            type="text"
            maxlength="1"
            class="w-10 h-12 text-center text-2xl font-medium border-2 border-sakay-border rounded-lg focus:border-sakay-primary focus:outline-none focus:ring-2 focus:ring-sakay-primary/20 bg-sakay-surface"
            inputmode="numeric"
            autocomplete="one-time-code"
            required
          />
        </div>

        <BaseButton
          variant="primary"
          size="lg"
          class="w-full"
          :loading="loading"
          type="submit"
        >
          Verify
        </BaseButton>
      </form>

      <div class="text-center mt-6">
        <button
          @click="handleResend"
          :disabled="resendCooldown.value > 0 || loading"
          class="text-sm text-sakay-primary hover:underline disabled:text-sakay-text-muted disabled:cursor-not-allowed"
        >
          <span v-if="resendCooldown.value > 0">Resend code in {{ resendCooldown.value }}s</span>
          <span v-else>Resend code</span>
        </button>
      </div>
    </BaseCard>
  </div>
</template>