import { ref } from 'vue'

/**
 * Composable for geolocation functionality
 * Provides current position, watch position, and reverse geocoding
 */
export function useGeolocation() {
  const isSupported = 'geolocation' in navigator
  const error = ref(null)
  const isLoading = ref(false)

  /**
   * Get current position as a Promise
   * @param {PositionOptions} options - Geolocation options
   * @returns {Promise<{lat: number, lng: number}>}
   */
  function getCurrentPosition(options = {}) {
    return new Promise((resolve, reject) => {
      if (!isSupported) {
        reject(new Error('Geolocation is not supported by this browser'))
        return
      }

      isLoading.value = true
      error.value = null

      navigator.geolocation.getCurrentPosition(
        (position) => {
          isLoading.value = false
          resolve({
            lat: position.coords.latitude,
            lng: position.coords.longitude,
            accuracy: position.coords.accuracy,
          })
        },
        (err) => {
          isLoading.value = false
          error.value = err
          reject(err)
        },
        {
          enableHighAccuracy: true,
          timeout: 10000,
          maximumAge: 30000,
          ...options,
        }
      )
    })
  }

  /**
   * Watch position changes
   * @param {Function} callback - Called with {lat, lng} on each update
   * @param {PositionOptions} options - Geolocation options
   * @returns {number} - Watch ID for clearing
   */
  function watchPosition(callback, options = {}) {
    if (!isSupported) {
      throw new Error('Geolocation is not supported by this browser')
    }

    return navigator.geolocation.watchPosition(
      (position) => {
        callback({
          lat: position.coords.latitude,
          lng: position.coords.longitude,
          accuracy: position.coords.accuracy,
        })
      },
      (err) => {
        error.value = err
      },
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 5000,
        ...options,
      }
    )
  }

  /**
   * Clear a position watch
   * @param {number} watchId - ID returned by watchPosition
   */
  function clearWatch(watchId) {
    if (isSupported) {
      navigator.geolocation.clearWatch(watchId)
    }
  }

  /**
   * Reverse geocode coordinates to address
   * Uses a free geocoding service (OpenStreetMap Nominatim)
   * @param {number} lat - Latitude
   * @param {number} lng - Longitude
   * @returns {Promise<string>} - Formatted address
   */
  async function reverseGeocode(lat, lng) {
    try {
      const response = await fetch(
        `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lng}&zoom=18&addressdetails=1`,
        {
          headers: {
            'Accept-Language': 'en-PH,en;q=0.9',
          },
        }
      )

      if (!response.ok) {
        throw new Error('Geocoding request failed')
      }

      const data = await response.json()

      // Build a readable address for Philippines
      const address = data.address || {}
      const parts = []

      // Add road/street
      if (address.road) parts.push(address.road)
      // Add barangay/suburb
      if (address.suburb || address.neighbourhood || address.barangay) {
        parts.push(address.suburb || address.neighbourhood || address.barangay)
      }
      // Add city/municipality
      if (address.city || address.municipality || address.town) {
        parts.push(address.city || address.municipality || address.town)
      }
      // Add province/state
      if (address.state || address.province) {
        parts.push(address.state || address.province)
      }

      return parts.join(', ') || data.display_name || `${lat.toFixed(6)}, ${lng.toFixed(6)}`
    } catch (err) {
      console.warn('Reverse geocoding failed:', err)
      return `${lat.toFixed(6)}, ${lng.toFixed(6)}`
    }
  }

  /**
   * Get current position with reverse geocoded address
   * @returns {Promise<{lat: number, lng: number, address: string}>}
   */
  async function getCurrentLocationWithAddress() {
    const position = await getCurrentPosition()
    const address = await reverseGeocode(position.lat, position.lng)
    return { ...position, address }
  }

  return {
    isSupported,
    error,
    isLoading,
    getCurrentPosition,
    watchPosition,
    clearWatch,
    reverseGeocode,
    getCurrentLocationWithAddress,
  }
}