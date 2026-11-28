<script setup>
defineProps({
  status: { type: String, required: true },
})

const statusLabels = {
  REQUESTED: 'Requested',
  MATCHED: 'Matched',
  DRIVER_EN_ROUTE: 'Driver En Route',
  ONGOING: 'Ongoing',
  COMPLETED: 'Completed',
  CANCELLED: 'Cancelled',
  SURGING: 'Surge Active',
}

const statusClasses = {
  REQUESTED: 'status-pill-requested',
  MATCHED: 'status-pill-matched',
  DRIVER_EN_ROUTE: 'status-pill-driver_en_route',
  ONGOING: 'status-pill-ongoing',
  COMPLETED: 'status-pill-completed',
  CANCELLED: 'status-pill-cancelled',
  SURGING: 'status-pill-surging',
}
</script>

<template>
  <span :class="['status-pill', statusClasses[status]]">
    <span class="w-1.5 h-1.5 rounded-full bg-current" aria-hidden="true"></span>
    {{ statusLabels[status] || status }}
  </span>
</template>