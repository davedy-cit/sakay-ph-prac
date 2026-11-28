<script setup>
defineProps({
  mode: { type: Object, required: true }, // { mode_code, mode_name, icon, fare_estimate }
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
</script>

<template>
  <button
    @click="onClick?.(mode)"
    :class="[
      'mode-chip',
      { 'mode-chip-active': active },
    ]"
    type="button"
  >
    <span>{{ modeIcons[mode.mode_code] || '🚗' }}</span>
    <span>{{ mode.mode_name }}</span>
    <span v-if="mode.fare_estimate" class="text-sakay-primary font-semibold">
      ₱{{ mode.fare_estimate }}
    </span>
  </button>
</template>