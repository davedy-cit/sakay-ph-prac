<script setup>
import { defineProps, defineEmits } from 'vue'
import BaseButton from './BaseButton.vue'
import BaseCard from './BaseCard.vue'

defineProps({
  driver: { type: Object, required: true },
})

defineEmits(['call', 'sos'])

const modeIcons = {
  CAR: '🚗',
  TAXI: '🚕',
  TRICYCLE: '🛺',
  JEEPNEY: '🚍',
  BUS: '🚌',
  MOTORCYCLE: '🏍️',
}

function getVehicleIcon(modeCode) {
  return modeIcons[modeCode] || '🚗'
}
</script>

<template>
  <BaseCard variant="sheet" padding="md">
    <div class="flex items-start gap-3">
      <!-- Driver Photo -->
      <div class="relative flex-shrink-0">
        <img
          v-if="driver.photo_url"
          :src="driver.photo_url"
          :alt="driver.full_name"
          class="w-16 h-16 rounded-full bg-sakay-border object-cover"
        />
        <div
          v-else
          class="w-16 h-16 rounded-full bg-sakay-primary/10 flex items-center justify-center text-sakay-primary font-bold text-xl"
        >
          {{ driver.full_name?.charAt(0) || '?' }}
        </div>
      </div>

      <!-- Driver Info -->
      <div class="flex-1 min-w-0">
        <h3 class="font-semibold text-sakay-text truncate">{{ driver.full_name }}</h3>

        <!-- Rating -->
        <div class="flex items-center gap-2 mt-1">
          <span class="flex items-center gap-0.5">
            <span v-for="i in 5" :key="i" class="text-amber-500 text-sm">
              {{ i <= Math.floor(driver.rating || 0) ? '★' : '☆' }}
            </span>
            <span class="text-sm font-medium text-sakay-text">{{ (driver.rating || 0).toFixed(1) }}</span>
            <span class="text-xs text-sakay-text-muted">({{ driver.total_ratings || 0 }} reviews)</span>
          </span>
        </div>

        <!-- Vehicle Info -->
        <p class="text-sm text-sakay-text-muted mt-1 flex items-center gap-1">
          <span>{{ getVehicleIcon(driver.vehicle?.mode_code) }}</span>
          <span>{{ driver.vehicle?.mode_name || driver.vehicle?.mode_code }}</span>
          <span class="text-sakay-border mx-1">·</span>
          <span>{{ driver.vehicle?.plate_number }}</span>
          <span class="text-sakay-border mx-1">·</span>
          <span>{{ driver.vehicle?.color }}</span>
        </p>
      </div>

      <!-- Action Buttons -->
      <div class="flex flex-col gap-2">
        <BaseButton
          variant="ghost"
          size="sm"
          @click="$emit('call')"
          aria-label="Call driver"
          class="w-full"
        >
          <span class="flex items-center justify-center gap-1">
            <span class="text-lg">📞</span>
            <span>Call</span>
          </span>
        </BaseButton>
        <BaseButton
          variant="danger"
          size="sm"
          @click="$emit('sos')"
          class="w-full"
        >
          <span class="flex items-center justify-center gap-1">
            <span class="text-lg">🚨</span>
            <span class="font-semibold">SOS</span>
          </span>
        </BaseButton>
      </div>
    </div>
  </BaseCard>
</template>