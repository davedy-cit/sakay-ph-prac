<script setup>
defineProps({
  variant: { type: String, default: 'default' }, // default, sheet
  padding: { type: String, default: 'md' }, // none, sm, md, lg
})

const variantClasses = {
  default: 'card',
  sheet: 'sheet',
}

const paddingClasses = {
  none: '',
  sm: 'p-3',
  md: 'p-4',
  lg: 'p-6',
}
</script>

<template>
  <div :class="[variantClasses[variant], paddingClasses[padding]]">
    <slot />
  </div>
</template>