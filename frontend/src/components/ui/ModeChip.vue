<script setup>
import { computed } from 'vue'

const props = defineProps({
  mode: { type: Object, required: false, default: () => ({}) }, // { mode_code, mode_name, icon, fare_estimate }
  active: { type: Boolean, default: false },
  onClick: { type: Function, required: false },
})

const modeIcons = {
  CAR: '🚗',
  TAXI: '🚕',
  TRICYCLE: '🛺',
  JEEPNEY: '🚍',
  BUS: '🚌',
  MOTORCYCLE: '🏍️',
}

// Safe getters to prevent null reference errors
const modeCode = computed(() => props.mode?.mode_code || '')
const modeName = computed(() => props.mode?.mode_name || '')
const fareEstimate = computed(() => props.mode?.fare_estimate)
const icon = computed(() => modeIcons[modeCode.value] || '🚗')
</script>

<template>
  <button
    v-if="modeCode"
    @click="props.onClick?.(props.mode)"
    :class="[
      'mode-chip',
      { 'mode-chip-active': props.active },
    ]"
    type="button"
  >
    <span>{{ icon }}</span>
    <span>{{ modeName }}</span>
    <span v-if="fareEstimate" class="text-sakay-primary font-semibold">
      ₱{{ fareEstimate }}
    </span>
  </button>
</template>