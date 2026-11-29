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

  // Tracking WebSocket state
  const trackingWs = ref(null)
  const wsConnected = ref(false)
  const wsError = ref(null)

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
      // Handle 404 (no active ride) and 403 (not a passenger) gracefully
      if (error.response?.status === 404 || error.response?.status === 403) {
        currentRide.value = null
        return null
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

  // Payment/Rating actions
  async function fetchPayment(rideId) {
    const response = await api.get(`/rides/${rideId}/payment/`)
    return response.data
  }

  async function processPayment(rideId, methodCode) {
    const response = await api.post('/payments/', {
      ride: rideId,
      method_code: methodCode,
    })
    return response.data
  }

  async function issueReceipt(paymentId) {
    const response = await api.post(`/payments/${paymentId}/receipt/`)
    return response.data
  }

  async function submitRating(rideId, driverId, stars, comment) {
    const response = await api.post('/ratings/', {
      ride: rideId,
      driver: driverId,
      stars,
      comment,
    })
    return response.data
  }

  // Driver actions
  async function acceptRide(rideId) {
    const response = await api.post(`/rides/${rideId}/accept/`)
    return response.data
  }

  async function declineRide(rideId) {
    const response = await api.post(`/rides/${rideId}/decline/`)
    return response.data
  }

  async function fetchDriverPayouts() {
    const response = await api.get('/payments/payouts/my/')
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

  // Tracking WebSocket actions
  function connectTracking(rideId) {
    if (trackingWs.value?.readyState === WebSocket.OPEN) {
      return // Already connected
    }

    const wsBaseUrl = import.meta.env.VITE_WS_BASE_URL || 'ws://127.0.0.1:8000/ws'
    const token = localStorage.getItem('sakay_access_token')
    const url = `${wsBaseUrl}/tracking/${rideId}/?token=${encodeURIComponent(token)}`

    trackingWs.value = new WebSocket(url)

    trackingWs.value.onopen = () => {
      wsConnected.value = true
      wsError.value = null
    }

    trackingWs.value.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        handleTrackingMessage(data)
      } catch (err) {
        console.warn('Failed to parse tracking message:', err)
      }
    }

    trackingWs.value.onclose = () => {
      wsConnected.value = false
      // Auto-reconnect after 3 seconds if not manually disconnected
      if (trackingWs.value) {
        setTimeout(() => {
          if (currentRide.value?.id === rideId) {
            connectTracking(rideId)
          }
        }, 3000)
      }
    }

    trackingWs.value.onerror = (err) => {
      wsError.value = err
    }
  }

  function disconnectTracking() {
    if (trackingWs.value) {
      trackingWs.value.onclose = null // Prevent auto-reconnect
      trackingWs.value.close(1000, 'Client disconnect')
      trackingWs.value = null
    }
    wsConnected.value = false
  }

  function handleTrackingMessage(data) {
    switch (data.type) {
      case 'driver_position':
        trackingData.value.driver = {
          ...trackingData.value.driver,
          location: { lat: data.lat, lng: data.lng },
          heading: data.heading,
          speed: data.speed,
          last_update: data.timestamp,
        }
        addDriverPosition({ lat: data.lat, lng: data.lng, timestamp: data.timestamp })
        break
      case 'ride_status':
        if (currentRide.value) {
          currentRide.value.status = data.status
        }
        break
      case 'leg_status':
        if (currentRide.value?.legs) {
          const leg = currentRide.value.legs.find(l => l.leg_no === data.leg_no)
          if (leg) leg.status = data.status
        }
        break
    }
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
    disconnectTracking()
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
    // Tracking WebSocket state
    trackingWs,
    wsConnected,
    wsError,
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
    // Payment/Rating actions
    fetchPayment,
    processPayment,
    issueReceipt,
    submitRating,
    // Driver actions
    acceptRide,
    declineRide,
    fetchDriverPayouts,
    // Tracking WebSocket actions
    connectTracking,
    disconnectTracking,
    // Tracking
    setTrackingData,
    addDriverPosition,
    setDriverInfo,
    clearTracking,
    setCurrentRide,
    clearCurrentRide,
  }
})