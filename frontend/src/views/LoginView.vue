<script setup>
import { ref } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useRouter, useRoute } from 'vue-router'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseCard from '@/components/ui/BaseCard.vue'

const authStore = useAuthStore()
const router = useRouter()
const route = useRoute()

const phone = ref('')
const password = ref('')
const error = ref('')
const loading = ref(false)

const redirect = route.query.redirect || '/'

async function handleLogin() {
  error.value = ''
  loading.value = true
  try {
    await authStore.login(phone.value, password.value)
    router.push(redirect)
  } catch (err) {
    error.value = err.response?.data?.detail || 'Login failed. Please check your credentials.'
  } finally {
    loading.value = false
  }
}

function goToRegister() {
  router.push({ name: 'register', query: { redirect } })
}
</script>

<template>
  <div class="min-h-screen bg-sakay-background flex items-center justify-center p-4">
    <BaseCard variant="sheet" padding="lg" class="w-full max-w-md">
      <div class="text-center mb-6">
        <h1 class="text-2xl font-bold text-sakay-text">Sakay.ph</h1>
        <p class="text-sakay-text-muted mt-1">Welcome back</p>
      </div>

      <div v-if="error" class="mb-4 p-3 bg-red-50 text-red-700 rounded-md text-sm">
        {{ error }}
      </div>

      <form @submit.prevent="handleLogin" class="space-y-4">
        <div>
          <label class="block text-sm font-medium text-sakay-text-muted mb-1">Phone Number</label>
          <input
            v-model="phone"
            type="tel"
            class="input-field"
            placeholder="09XX XXX XXXX"
            required
            autocomplete="tel"
          />
        </div>

        <div>
          <label class="block text-sm font-medium text-sakay-text-muted mb-1">Password</label>
          <input
            v-model="password"
            type="password"
            class="input-field"
            placeholder="Enter password"
            required
            autocomplete="current-password"
          />
        </div>

        <BaseButton
          variant="primary"
          size="lg"
          class="w-full"
          :loading="loading"
          type="submit"
        >
          Login
        </BaseButton>
      </form>

      <p class="text-center text-sm text-sakay-text-muted mt-6">
        Don't have an account?
        <button @click="goToRegister" class="text-sakay-primary font-medium hover:underline">
          Register
        </button>
      </p>

      <div class="mt-6 pt-4 border-t border-sakay-border text-center">
        <p class="text-xs text-sakay-text-muted">Demo credentials:</p>
        <p class="text-xs text-sakay-text-muted font-mono mt-1">09171234567 / password123</p>
      </div>
    </BaseCard>
  </div>
</template>