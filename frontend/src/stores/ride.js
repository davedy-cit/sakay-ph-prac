import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '@/api/client'

export const useRideStore = defineStore('ride', () => {
  // State
  const currentRide = ref(null)
  const rideHistory = ref([])
  const trackingData = ref({ positions: [], driver: null })
  const isTracking = ref(false)

  // Getters
  const hasActiveRide = computed(() => currentRide.value !== null)
  const rideStatus = computed(() => currentRide.value?.status || null)
  const driverLocation = computed(() => trackingData.value.driver?.location || null)

  // Actions
  async function fetchCurrentRide() {
    try {
      const response = await api.get('/rides/current/')
      currentRide.value = response.data
      return response.data
    } catch (error) {
      if (error.response?.status === 404) {
        currentRide.value = null
      }
      throw error
    }
  }

  async function fetchRideHistory() {
    const response = await api.get('/rides/')
    rideHistory.value = response.data
    return response.data
  }

  async function requestRide(data) {
    const response = await api.post('/rides/', data)
    currentRide.value = response.data
    return response.data
  }

  async function requestRideChain(data) {
    const response = await api.post('/rides/chain/', data)
    currentRide.value = response.data
    return response.data
  }

  async function cancelRide(reason) {
    const response = await api.post(`/rides/${currentRide.value.id}/cancel/`, { reason })
    currentRide.value = response.data
    return response.data
  }

  async function fetchRideDetail(rideId) {
    const response = await api.get(`/rides/${rideId}/`)
    return response.data
  }

  // Tracking
  function setTrackingData(data) {
    trackingData.value = data
  }

  function addDriverPosition(position) {
    trackingData.value.positions.push(position)
    // Keep last 100 positions
    if (trackingData.value.positions.length > 100) {
      trackingData.value.positions.shift()
    }
  }

  function setDriverInfo(driver) {
    trackingData.value.driver = driver
  }

  function clearTracking() {
    trackingData.value = { positions: [], driver: null }
    isTracking.value = false
  }

  function setCurrentRide(ride) {
    currentRide.value = ride
  }

  function clearCurrentRide() {
    currentRide.value = null
  }

  return {
    // State
    currentRide,
    rideHistory,
    trackingData,
    isTracking,
    // Getters
    hasActiveRide,
    rideStatus,
    driverLocation,
    // Actions
    fetchCurrentRide,
    fetchRideHistory,
    requestRide,
    requestRideChain,
    cancelRide,
    fetchRideDetail,
    setTrackingData,
    addDriverPosition,
    setDriverInfo,
    clearTracking,
    setCurrentRide,
    clearCurrentRide,
  }
})