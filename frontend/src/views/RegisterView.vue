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
const confirmPassword = ref('')
const fullName = ref('')
const role = ref('PASSENGER')
const error = ref('')
const loading = ref(false)

const redirect = route.query.redirect || '/'

async function handleRegister() {
  error.value = ''
  if (password.value !== confirmPassword.value) {
    error.value = 'Passwords do not match'
    return
  }
  if (password.value.length < 8) {
    error.value = 'Password must be at least 8 characters'
    return
  }

  loading.value = true
  try {
    await authStore.register({
      phone: phone.value,
      password: password.value,
      full_name: fullName.value,
      user_role: role.value,
    })
    router.push({ name: 'otp', query: { phone: phone.value, redirect } })
  } catch (err) {
    error.value = err.response?.data?.detail || 'Registration failed. Please try again.'
  } finally {
    loading.value = false
  }
}

function goToLogin() {
  router.push({ name: 'login', query: { redirect } })
}
</script>

<template>
  <div class="min-h-screen bg-sakay-background flex items-center justify-center p-4">
    <BaseCard variant="sheet" padding="lg" class="w-full max-w-md">
      <div class="text-center mb-6">
        <h1 class="text-2xl font-bold text-sakay-text">Sakay.ph</h1>
        <p class="text-sakay-text-muted mt-1">Create your account</p>
      </div>

      <div v-if="error" class="mb-4 p-3 bg-red-50 text-red-700 rounded-md text-sm">
        {{ error }}
      </div>

      <form @submit.prevent="handleRegister" class="space-y-4">
        <div>
          <label class="block text-sm font-medium text-sakay-text-muted mb-1">Full Name</label>
          <input
            v-model="fullName"
            type="text"
            class="input-field"
            placeholder="Juan Dela Cruz"
            required
            autocomplete="name"
          />
        </div>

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
          <label class="block text-sm font-medium text-sakay-text-muted mb-1">Role</label>
          <select
            v-model="role"
            class="input-field"
          >
            <option value="PASSENGER">Passenger</option>
            <option value="DRIVER">Driver</option>
          </select>
        </div>

        <div>
          <label class="block text-sm font-medium text-sakay-text-muted mb-1">Password</label>
          <input
            v-model="password"
            type="password"
            class="input-field"
            placeholder="At least 8 characters"
            required
            autocomplete="new-password"
            minlength="8"
          />
        </div>

        <div>
          <label class="block text-sm font-medium text-sakay-text-muted mb-1">Confirm Password</label>
          <input
            v-model="confirmPassword"
            type="password"
            class="input-field"
            placeholder="Confirm password"
            required
            autocomplete="new-password"
          />
        </div>

        <BaseButton
          variant="primary"
          size="lg"
          class="w-full"
          :loading="loading"
          type="submit"
        >
          Register
        </BaseButton>
      </form>

      <p class="text-center text-sm text-sakay-text-muted mt-6">
        Already have an account?
        <button @click="goToLogin" class="text-sakay-primary font-medium hover:underline">
          Login
        </button>
      </p>
    </BaseCard>
  </div>
</template>