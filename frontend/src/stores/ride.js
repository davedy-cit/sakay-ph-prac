import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '@/api/client'

export const useRideStore = defineStore('ride', () => {
  // State
  const currentRide = ref(null)
  const rideHistory = ref([])
  const trackingData = ref({ positions: [], driver: null })
  const isTracking = ref(false)

  // Home/Booking state
  const modes = ref([])
  const selectedMode = ref(null)
  const fareEstimate = ref(null)
  const pickup = ref({ lat: null, lng: null, address: '' })
  const dropoff = ref({ lat: null, lng: null, address: '' })
  const isFetchingEstimate = ref(false)

  // Getters
  const hasActiveRide = computed(() => currentRide.value !== null)
  const rideStatus = computed(() => currentRide.value?.status || null)
  const driverLocation = computed(() => trackingData.value.driver?.location || null)

  // Home/Booking getters
  const canRequest = computed(() =>
    pickup.value.lat && pickup.value.lng &&
    dropoff.value.lat && dropoff.value.lng &&
    selectedMode.value
  )
  const isMultiLeg = computed(() => fareEstimate.value?.legs && fareEstimate.value.legs.length > 1)
  const legCount = computed(() => fareEstimate.value?.legs?.length || 0)
  const savings = computed(() => {
    if (!fareEstimate.value?.legs) return 0
    const individualTotal = fareEstimate.value.legs.reduce((sum, leg) => sum + Number(leg.fare_estimate || 0), 0)
    const combined = Number(fareEstimate.value.fare_estimate || 0)
    return Math.max(0, individualTotal - combined).toFixed(2)
  })
  const surgeMultiplier = computed(() => fareEstimate.value?.surge_multiplier || '1.00')
  const isSurging = computed(() => fareEstimate.value?.is_surging || false)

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

  // Home/Booking actions
  async function fetchModes() {
    const response = await api.get('/rides/modes/')
    modes.value = response.data
    // Auto-select first active mode
    if (modes.value.length > 0 && !selectedMode.value) {
      const firstActive = modes.value.find(m => m.is_active)
      selectedMode.value = firstActive?.mode_code || modes.value[0].mode_code
    }
    return response.data
  }

  async function fetchFareEstimate() {
    if (!pickup.value.lat || !pickup.value.lng || !dropoff.value.lat || !dropoff.value.lng || !selectedMode.value) {
      return null
    }

    isFetchingEstimate.value = true
    try {
      const response = await api.post('/rides/estimate/', {
        pickup_lat: pickup.value.lat,
        pickup_lng: pickup.value.lng,
        dropoff_lat: dropoff.value.lat,
        dropoff_lng: dropoff.value.lng,
        mode_code: selectedMode.value,
      })
      fareEstimate.value = response.data
      return response.data
    } catch (error) {
      fareEstimate.value = null
      throw error
    } finally {
      isFetchingEstimate.value = false
    }
  }

  function selectMode(modeCode) {
    selectedMode.value = modeCode
    // Re-fetch estimate when mode changes
    if (pickup.value.lat && dropoff.value.lat) {
      fetchFareEstimate()
    }
  }

  function setPickup(lat, lng, address) {
    pickup.value = { lat, lng, address }
    if (dropoff.value.lat && selectedMode.value) {
      fetchFareEstimate()
    }
  }

  function setDropoff(lat, lng, address) {
    dropoff.value = { lat, lng, address }
    if (pickup.value.lat && selectedMode.value) {
      fetchFareEstimate()
    }
  }

  function clearBooking() {
    pickup.value = { lat: null, lng: null, address: '' }
    dropoff.value = { lat: null, lng: null, address: '' }
    selectedMode.value = null
    fareEstimate.value = null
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
    // Home/Booking state
    modes,
    selectedMode,
    fareEstimate,
    pickup,
    dropoff,
    isFetchingEstimate,
    // Getters
    hasActiveRide,
    rideStatus,
    driverLocation,
    // Home/Booking getters
    canRequest,
    isMultiLeg,
    legCount,
    savings,
    surgeMultiplier,
    isSurging,
    // Actions
    fetchCurrentRide,
    fetchRideHistory,
    requestRide,
    requestRideChain,
    cancelRide,
    fetchRideDetail,
    // Home/Booking actions
    fetchModes,
    fetchFareEstimate,
    selectMode,
    setPickup,
    setDropoff,
    clearBooking,
    // Tracking
    setTrackingData,
    addDriverPosition,
    setDriverInfo,
    clearTracking,
    setCurrentRide,
    clearCurrentRide,
  }
})