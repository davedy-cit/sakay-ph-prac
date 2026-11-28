import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '@/api/client'

export const useAuthStore = defineStore('auth', () => {
  // State
  const accessToken = ref(localStorage.getItem('sakay_access_token') || null)
  const refreshToken = ref(localStorage.getItem('sakay_refresh_token') || null)
  const user = ref(JSON.parse(localStorage.getItem('sakay_user') || 'null'))

  // Getters
  const isAuthenticated = computed(() => !!accessToken.value)
  const isDriver = computed(() => user.value?.user_role === 'DRIVER')
  const isPassenger = computed(() => user.value?.user_role === 'PASSENGER')
  const isAdmin = computed(() => user.value?.user_role === 'ADMIN')
  const userId = computed(() => user.value?.id || null)
  const fullName = computed(() => user.value?.full_name || '')

  // Actions
  function setTokens(access, refresh) {
    accessToken.value = access
    refreshToken.value = refresh
    localStorage.setItem('sakay_access_token', access)
    localStorage.setItem('sakay_refresh_token', refresh)
  }

  function setUser(userData) {
    user.value = userData
    localStorage.setItem('sakay_user', JSON.stringify(userData))
  }

  async function login(phone, password) {
    const response = await api.post('/auth/login/', { phone, password })
    const { access, refresh, user: userData } = response.data
    setTokens(access, refresh)
    setUser(userData)
    return response.data
  }

  async function register(data) {
    const response = await api.post('/auth/register/', data)
    const { access, refresh, user: userData } = response.data
    setTokens(access, refresh)
    setUser(userData)
    return response.data
  }

  async function verifyOtp(phone, code) {
    const response = await api.post('/auth/otp/verify/', { phone, code })
    const { access, refresh, user: userData } = response.data
    setTokens(access, refresh)
    setUser(userData)
    return response.data
  }

  async function requestOtp(phone) {
    return api.post('/auth/otp/request/', { phone })
  }

  async function fetchMe() {
    const response = await api.get('/auth/me/')
    setUser(response.data)
    return response.data
  }

  function logout() {
    accessToken.value = null
    refreshToken.value = null
    user.value = null
    localStorage.removeItem('sakay_access_token')
    localStorage.removeItem('sakay_refresh_token')
    localStorage.removeItem('sakay_user')
  }

  return {
    // State
    accessToken,
    refreshToken,
    user,
    // Getters
    isAuthenticated,
    isDriver,
    isPassenger,
    isAdmin,
    userId,
    fullName,
    // Actions
    setTokens,
    setUser,
    login,
    register,
    verifyOtp,
    requestOtp,
    fetchMe,
    logout,
  }
})