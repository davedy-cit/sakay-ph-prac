# Step 4.03 — Shared Components and Design Tokens

**Phase 4: Frontend — Day 23 of 23**  
**Status:** ✅ COMPLETE  
**Depends on:** Step 4.01 complete (Vue scaffold + Tailwind 4 @theme tokens in main.css) — COMPLETE  
**Estimated effort:** 2–3 hours  
**Actual effort:** ~1.5 hours

---

## 1. Purpose

Build the shared UI component kit that every screen in Phase 4 reuses:

- **BaseButton** — primary, secondary, danger, ghost variants; sm/md/lg sizes; disabled/loading states
- **BaseCard** — default and sheet variants; none/sm/md/lg padding
- **ModeChip** — ride mode selector with icon, name, fare estimate, active state
- **StatusPill** — ride status indicator with colored dot (REQUESTED, MATCHED, DRIVER_EN_ROUTE, ONGOING, COMPLETED, CANCELLED, SURGING)
- **BottomSheet** — teleport-based slide-up sheet with modelValue, title, handle, Escape key, body scroll lock
- **DriverCard** — driver photo/initials, rating stars, vehicle info, call/SOS action buttons

Design tokens live in `src/assets/main.css` as `@theme` custom properties (`--color-sakay-*`, `--radius-*`, `--shadow-*`) — Tailwind 4 has no `tailwind.config.js`.

---

## 2. Design Tokens (from mockups)

| Token | Value | Usage |
|-------|-------|-------|
| `--color-sakay-primary` | `#0F766E` | Primary buttons, header bar, active states |
| `--color-sakay-accent` | `#F59E0B` | Surge badge, earnings highlight |
| `--color-sakay-danger` | `#DC2626` | SOS button, cancel, destructive actions |
| `--color-sakay-success` | `#16A34A` | Online indicator, completed status |
| `--color-sakay-background` | `#F8FAFC` | Screen background |
| `--color-sakay-surface` | `#FFFFFF` | Cards, sheets |
| `--color-sakay-text` | `#0F172A` | Primary text |
| `--color-sakay-text-muted` | `#64748B` | Secondary text |
| `--color-sakay-border` | `--color-sakay-border` | Dividers, input borders |
| `--radius-sm` | `0.375rem` | Buttons, inputs |
| `--radius-md` | `0.5rem` | Cards |
| `--radius-lg` | `0.75rem` | Bottom sheet |
| `--shadow-sm` | `0 1px 2px rgba(0,0,0,0.05)` | Cards |
| `--shadow-lg` | `0 10px 15px rgba(0,0,0,0.1)` | Bottom sheet |

Spacing scale: 4px base. Mobile-first; mockups are 390×844.

---

## 3. Implementation Tasks

### 3.1 Create `src/components/ui/BaseButton.vue`

```vue
<script setup>
defineProps({
  variant: { type: String, default: 'primary' }, // primary, secondary, danger, ghost
  size: { type: String, default: 'md' }, // sm, md, lg
  disabled: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  type: { type: String, default: 'button' },
})

const variantClasses = {
  primary: 'btn-primary',
  secondary: 'btn-secondary',
  danger: 'btn-danger',
  ghost: 'bg-transparent text-sakay-text hover:bg-slate-100',
}

const sizeClasses = {
  sm: 'px-3 py-1.5 text-sm',
  md: 'px-4 py-2 text-base',
  lg: 'px-6 py-3 text-lg',
}
</script>

<template>
  <button
    :type="type"
    :disabled="disabled || loading"
    :class="[
      'inline-flex items-center justify-center font-medium rounded-md transition-colors duration-150',
      variantClasses[variant],
      sizeClasses[size],
    ]"
  >
    <slot />
    <span v-if="loading" class="ml-2" aria-hidden="true">⏳</span>
  </button>
</template>
```

Uses `@apply` utility classes (`btn-primary`, `btn-secondary`, `btn-danger`) defined in `main.css`.

### 3.2 Create `src/components/ui/BaseCard.vue`

```vue
<script setup>
defineProps({
  variant: { type: String, default: 'default' }, // default, sheet
  padding: { type: String, default: 'md' }, // none, sm, md, lg
})

const variantClasses = { default: 'card', sheet: 'sheet' }
const paddingClasses = { none: '', sm: 'p-3', md: 'p-4', lg: 'p-6' }
</script>

<template>
  <div :class="[variantClasses[variant], paddingClasses[padding]]">
    <slot />
  </div>
</template>
```

### 3.3 Create `src/components/ui/ModeChip.vue`

Ride mode selector with emoji icon, mode name, and optional fare estimate. Active state flips to `sakay-primary` colors.

```vue
<script setup>
defineProps({
  mode: { type: Object, required: true },
  active: { type: Boolean, default: false },
  onClick: { type: Function, required: false },
})

const modeIcons = { CAR: '🚗', TAXI: '🚕', TRICYCLE: '🛺', JEEPNEY: '🚍', BUS: '🚌', MOTORCYCLE: '🏍️' }
</script>

<template>
  <button @click="onClick?.(mode)" :class="['mode-chip', { 'mode-chip-active': active }]" type="button">
    <span>{{ modeIcons[mode.mode_code] || '🚗' }}</span>
    <span>{{ mode.mode_name }}</span>
    <span v-if="mode.fare_estimate" class="text-sakay-primary font-semibold">₱{{ mode.fare_estimate }}</span>
  </button>
</template>
```

### 3.4 Create `src/components/ui/StatusPill.vue`

Ride status indicator: colored dot + human-readable label. Maps status strings to Tailwind color classes.

```vue
<script setup>
defineProps({ status: { type: String, required: true } })

const statusLabels = {
  REQUESTED: 'Requested', MATCHED: 'Matched', DRIVER_EN_ROUTE: 'Driver En Route',
  ONGOING: 'Ongoing', COMPLETED: 'Completed', CANCELLED: 'Cancelled', SURGING: 'Surge Active',
}

const statusClasses = {
  REQUESTED: 'status-pill-requested', MATCHED: 'status-pill-matched',
  DRIVER_EN_ROUTE: 'status-pill-driver_en_route', ONGOING: 'status-pill-ongoing',
  COMPLETED: 'status-pill-completed', CANCELLED: 'status-pill-cancelled', SURGING: 'status-pill-surging',
}
</script>

<template>
  <span :class="['status-pill', statusClasses[status]]">
    <span class="w-1.5 h-1.5 rounded-full bg-current" aria-hidden="true"></span>
    {{ statusLabels[status] || status }}
  </span>
</template>
```

### 3.5 Create `src/components/ui/BottomSheet.vue`

Teleport-based slide-up bottom sheet. Key behaviors:
- `modelValue` / `emit('update:modelValue')` for v-model binding
- `title` renders a header row; `showHandle` renders the grabber pill
- `closeOnOverlayClick` — clicking outside closes; `@click.self` on the overlay
- Escape key closes; body scroll locked while open
- `pb-safe` for iPhone home indicator safe area

```vue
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
```

### 3.6 Create `src/components/ui/DriverCard.vue`

Driver info card used by the tracking screen. Shows photo (or initials fallback), name, rating stars with review count, vehicle mode/plate/color, and Call + SOS action buttons.

Emits `call` and `sos` events. Uses BaseButton for both actions (ghost for Call, danger for SOS).

---

## 4. Verification Checklist

```bash
# 1. Start frontend
cd frontend && npm run dev

# 2. Verify:
# - BaseButton renders all 4 variants (primary, secondary, danger, ghost)
# - BaseButton loading state shows spinner + disables
# - BaseCard default and sheet variants render with correct padding
# - ModeChip shows icon + name + fare estimate; active state flips colors
# - StatusPill shows correct color for each status (REQUESTED=blue, COMPLETED=green, etc.)
# - BottomSheet slides up on modelValue=true, closes on Escape, locks body scroll
# - DriverCard shows photo/initials, rating stars, vehicle info, Call + SOS buttons
# - All tailwind sakay-* classes resolve (no missing utility classes)
# - Mobile viewport (390px) — components scale correctly
# - No console errors

# 3. Run linter
npm run lint

# 4. Run tests
npm run test:unit
```

---

## 5. Files Created / Modified

| File | Action |
|------|--------|
| `frontend/src/components/ui/BaseButton.vue` | **Create** |
| `frontend/src/components/ui/BaseCard.vue` | **Create** |
| `frontend/src/components/ui/ModeChip.vue` | **Create** |
| `frontend/src/components/ui/StatusPill.vue` | **Create** |
| `frontend/src/components/ui/BottomSheet.vue` | **Create** |
| `frontend/src/components/ui/DriverCard.vue` | **Create** |

---

## 6. Notes & Gotchas

1. **Component names must be multi-word** — ESLint's `vue/multi-word-component-names` rule rejects `Button` and `Card` (conflict with native HTML elements). Renamed to `BaseButton` and `BaseCard`. This was Fix #5 in Step 4.01.
2. **`@apply` only works with Tailwind utilities** — The `btn-*`, `card`, `sheet`, `mode-chip`, `status-pill` classes are defined in `main.css` using `@apply` on Tailwind's own utilities. Custom classes defined in the same `@apply` block are not resolvable — this is why the utility classes live in `main.css`, not in component `<style>` blocks.
3. **Tailwind 4 has no `tailwind.config.js`** — All tokens go in `@theme` inside `main.css`. The `sakay-*` color utilities (`bg-sakay-primary`, `text-sakay-text`, etc.) are auto-generated from the `@theme` custom properties.
4. **BottomSheet scroll lock** — `document.body.style.overflow = 'hidden'` on open, restored on unmount and when `isOpen` changes. Prevents background scrolling while the sheet is open.
5. **Safe area insets** — `pb-safe` uses `env(safe-area-inset-bottom, 1rem)` for iPhone notch/home indicator. Applied to BottomSheet content and bottom nav bars across all screens.

---

## 7. Next Steps

After Step 4.03:
- **Step 4.04** — API client and stores (complete typed modules per API area)

---

## 8. Fixes & Errors Encountered

### During Implementation

**ESLint — component names not multi-word (Step 4.01 carry-over):**
- `Button.vue` → `BaseButton.vue`, `Card.vue` → `BaseCard.vue`. All imports and template references updated across 7 view files.

**ESLint — BottomSheet missing `props` definition:**
- `defineProps()` in `<script setup>` does not auto-create a `props` variable. Added `const props = defineProps({...})` before `watch(() => props.modelValue, ...)`.

**ESLint — unused catch parameter in axios interceptor (Step 4.01 carry-over):**
- `} catch (refreshError) {` → `} catch {`. The parameter was never used.

**Build passes** — Vite production build completed without warnings.

**No other ESLint errors** — Clean component kit.
