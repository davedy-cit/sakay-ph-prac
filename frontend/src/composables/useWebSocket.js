import { ref, onUnmounted } from 'vue'
import { useAuthStore } from '@/stores/auth'

/**
 * WebSocket composable with auto-reconnect and message handling
 * @param {string} url - WebSocket URL (without token)
 * @param {Object} options - Configuration options
 * @returns {Object} { connect, disconnect, send, isConnected, lastMessage, error }
 */
export function useWebSocket(url, options = {}) {
  const {
    reconnect = true,
    reconnectInterval = 3000,
    maxReconnectAttempts = 10,
    onMessage,
    onOpen,
    onClose,
    onError,
  } = options

  const ws = ref(null)
  const isConnected = ref(false)
  const lastMessage = ref(null)
  const error = ref(null)
  const reconnectAttempts = ref(0)
  const reconnectTimer = ref(null)

  const authStore = useAuthStore()

  /**
   * Build WebSocket URL with auth token
   */
  function buildUrl(baseUrl) {
    const token = authStore.accessToken
    const separator = baseUrl.includes('?') ? '&' : '?'
    return `${baseUrl}${separator}token=${encodeURIComponent(token)}`
  }

  /**
   * Connect to WebSocket
   */
  function connect(customUrl = null) {
    if (ws.value?.readyState === WebSocket.OPEN) {
      return // Already connected
    }

    const targetUrl = customUrl ? buildUrl(customUrl) : buildUrl(url)

    try {
      ws.value = new WebSocket(targetUrl)
    } catch (err) {
      error.value = err
      scheduleReconnect()
      return
    }

    ws.value.onopen = (event) => {
      isConnected.value = true
      reconnectAttempts.value = 0
      error.value = null
      onOpen?.(event)
    }

    ws.value.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        lastMessage.value = data
        onMessage?.(data)
      } catch (err) {
        console.warn('Failed to parse WebSocket message:', err)
      }
    }

    ws.value.onclose = (event) => {
      isConnected.value = false
      onClose?.(event)

      if (reconnect && !event.wasClean && reconnectAttempts.value < maxReconnectAttempts) {
        scheduleReconnect()
      }
    }

    ws.value.onerror = (event) => {
      error.value = new Error('WebSocket error')
      onError?.(event)
    }
  }

  /**
   * Schedule reconnection with exponential backoff
   */
  function scheduleReconnect() {
    if (reconnectTimer.value) {
      clearTimeout(reconnectTimer.value)
    }

    const delay = Math.min(
      reconnectInterval * Math.pow(1.5, reconnectAttempts.value),
      30000 // Max 30 seconds
    )

    reconnectAttempts.value++
    reconnectTimer.value = setTimeout(() => {
      connect()
    }, delay)
  }

  /**
   * Disconnect WebSocket
   */
  function disconnect() {
    if (reconnectTimer.value) {
      clearTimeout(reconnectTimer.value)
      reconnectTimer.value = null
    }

    if (ws.value) {
      ws.value.onclose = null // Prevent reconnect on manual disconnect
      ws.value.close(1000, 'Client disconnect')
      ws.value = null
    }
    isConnected.value = false
  }

  /**
   * Send message
   */
  function send(data) {
    if (ws.value?.readyState === WebSocket.OPEN) {
      ws.value.send(JSON.stringify(data))
      return true
    }
    return false
  }

  // Cleanup on unmount
  onUnmounted(() => {
    disconnect()
  })

  return {
    connect,
    disconnect,
    send,
    isConnected,
    lastMessage,
    error,
    reconnectAttempts,
  }
}

/**
 * Specialized composable for ride tracking WebSocket
 * @param {string} rideId - Ride ID to track
 * @returns {Object} WebSocket controls + tracking-specific handlers
 */
export function useRideTracking(rideId) {
  const wsBaseUrl = import.meta.env.VITE_WS_BASE_URL || 'ws://127.0.0.1:8000/ws'
  const url = `${wsBaseUrl}/tracking/${rideId}/`

  const {
    connect,
    disconnect,
    send,
    isConnected,
    lastMessage,
    error,
    reconnectAttempts,
  } = useWebSocket(url, {
    reconnect: true,
    reconnectInterval: 2000,
    maxReconnectAttempts: 15,
    onMessage: handleMessage,
  })

  // Tracking-specific state
  const driverPosition = ref(null)
  const rideStatus = ref(null)
  const legStatus = ref(null)

  function handleMessage(data) {
    switch (data.type) {
      case 'driver_position':
        driverPosition.value = {
          lat: data.lat,
          lng: data.lng,
          heading: data.heading,
          speed: data.speed,
          timestamp: data.timestamp,
        }
        break
      case 'ride_status':
        rideStatus.value = data.status
        break
      case 'leg_status':
        legStatus.value = {
          leg_no: data.leg_no,
          status: data.status,
        }
        break
      case 'sos_triggered':
        // Handle SOS broadcast
        break
      default:
        console.debug('Unknown WS message type:', data.type)
    }
  }

  function connectTracking() {
    connect()
  }

  function disconnectTracking() {
    disconnect()
  }

  return {
    connect: connectTracking,
    disconnect: disconnectTracking,
    send,
    isConnected,
    lastMessage,
    error,
    reconnectAttempts,
    // Tracking state
    driverPosition,
    rideStatus,
    legStatus,
  }
}