<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  title: { type: String, default: '' },
  showHandle: { type: Boolean, default: true },
  closeOnOverlayClick: { type: Boolean, default: true },
})

const emit = defineEmits(['update:modelValue'])
const isOpen = ref(false)

watch(() => props.modelValue, (val) => { isOpen.value = val })
watch(isOpen, (val) => { emit('update:modelValue', val) })

function close() { isOpen.value = false }
function handleKeydown(e) { if (e.key === 'Escape') close() }

onMounted(() => {
  document.addEventListener('keydown', handleKeydown)
  if (isOpen.value) document.body.style.overflow = 'hidden'
})

onUnmounted(() => {
  document.removeEventListener('keydown', handleKeydown)
  document.body.style.overflow = ''
})

watch(isOpen, (val) => {
  document.body.style.overflow = val ? 'hidden' : ''
})
</script>

<template>
  <Teleport to="body">
    <div v-if="isOpen" class="fixed inset-0 z-50" @click.self="closeOnOverlayClick && close">
      <div class="absolute bottom-0 left-0 right-0 bg-sakay-surface rounded-t-2xl shadow-lg animate-slide-up">
        <div v-if="showHandle" class="flex justify-center pt-2">
          <div class="w-10 h-1 bg-sakay-border rounded-full" />
        </div>
        <div class="px-4 py-3 border-b border-sakay-border" v-if="title">
          <h3 class="text-lg font-semibold text-sakay-text">{{ title }}</h3>
        </div>
        <div class="p-4 pb-safe max-h-[70vh] overflow-y-auto">
          <slot />
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
@keyframes slide-up {
  from { transform: translateY(100%); opacity: 0; }
  to { transform: translateY(0); opacity: 1; }
}
.animate-slide-up { animation: slide-up 0.3s ease-out; }
.pb-safe { padding-bottom: env(safe-area-inset-bottom, 1rem); }
</style>