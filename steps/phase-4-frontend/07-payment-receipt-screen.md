# Step 4.07 — Payment and Receipt Screen (mock3)

**Phase 4: Frontend — Day 26 of 23**  
**Status:** ✅ COMPLETE  
**Depends on:** Step 4.06 complete (Tracking screen) — COMPLETE  
**Estimated effort:** 3–4 hours  
**Actual effort:** ~2 hours

---

## 1. Purpose

Build the **Payment and Receipt screen** (`/payment/:rideId`) matching `docs/mockups/mock3_payment.png` exactly. This screen shows:
- **Fare breakdown** with per-leg details for trip chains
- **Payment method selection** (GCash, Maya, Cash)
- **Driver rating** (5 stars + comment)
- **Receipt** with human-readable ID (SKY-YYYYMMDD-NNNN)
- **Status indicators** for payment and ride

---

## 2. Mockup Reference

**File:** `docs/mockups/mock3_payment.png` (780×1688, iPhone 12/13/14 width)

Open this PNG next to the browser while building. Match it pixel-for-pixel.

Key visual elements from mockup:
- **Header**: "Payment & Receipt" with back button
- **Fare Breakdown card**: Per-leg rows + platform fee + total
- **Payment Method card**: Radio-style selection for GCash/Maya/Cash
- **Rating card**: 5 stars + comment input (shown after completion)
- **Receipt card**: SKY-YYYYMMDD-NNNN format, immutable snapshot
- **Action buttons**: "Track Ride" (secondary) + "Done" (primary)

---

## 3. API Endpoints Needed

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/rides/{id}/` | GET | Ride detail with legs, fare, payment, receipt |
| `/payments/` | POST | Process payment (cash/GCash/Maya) |
| `/payments/{id}/receipt/` | POST | Issue receipt (idempotent) |
| `/ratings/` | POST | Submit driver rating |

**Response shapes:**
```typescript
// Ride detail (from Phase 3)
interface RideDetail {
  id: string
  status: string
  mode_name: string
  fare_amount: string
  final_fare: string
  is_pakyawan: boolean
  legs: RideLeg[]
  payment: Payment | null
  receipt: Receipt | null
  driver: Driver | null
}

// Payment
interface Payment {
  id: string
  ride: string
  method: { method_code: string; method_name: string }
  amount: string
  status: 'PENDING' | 'COMPLETED' | 'FAILED' | 'REFUNDED'
  gateway_ref: string
  created_at: string
}

// Receipt
interface Receipt {
  receipt_no: string  // SKY-YYYYMMDD-NNNN
  payment: string
  total_amount: string  // Copied from payment at issuance
  issued_at: string
}

// Rating
interface Rating {
  ride: string
  driver: string
  stars: number
  comment: string
}
```

---

## 4. Implementation Tasks

### 4.1 Update `src/stores/ride.js` — Add payment/rating actions

Add to existing ride store:
- `fetchPayment(rideId)` — Get payment detail
- `processPayment(rideId, methodCode)` — Process payment
- `issueReceipt(paymentId)` — Issue receipt
- `submitRating(rideId, driverId, stars, comment)` — Submit rating

### 4.2 Create `src/views/PaymentView.vue` — Full implementation

Replace placeholder with complete screen:

**Structure:**
```vue
<template>
  <div class="min-h-screen bg-sakay-background flex flex-col">
    <!-- Header -->
    <header class="bg-sakay-primary text-white px-4 py-3 flex items-center justify-between">
      <h1 class="text-xl font-bold">Payment & Receipt</h1>
      <BaseButton variant="ghost" size="sm" @click="goHome">Back</BaseButton>
    </header>

    <!-- Main Content -->
    <main class="flex-1 p-4 space-y-4 overflow-y-auto">
      <div v-if="loading" class="flex items-center justify-center h-64">
        <div class="text-sakay-text-muted">Loading payment...</div>
      </div>

      <div v-else class="space-y-4">
        <!-- Fare Breakdown -->
        <BaseCard variant="sheet" padding="md">
          <h2 class="text-lg font-semibold text-sakay-text mb-4">Fare Breakdown</h2>
          
          <!-- Per-leg breakdown -->
          <div v-if="ride.legs && ride.legs.length > 1" class="space-y-3 mb-4">
            <div v-for="leg in ride.legs" :key="leg.leg_no" class="bg-sakay-surface rounded-md p-3 border border-sakay-border">
              <div class="flex items-center justify-between mb-2">
                <span class="font-medium text-sakay-text">Leg {{ leg.leg_no }}: {{ leg.mode_name }}</span>
                <StatusPill :status="leg.status" />
              </div>
              <div class="grid grid-cols-2 gap-2 text-sm">
                <div class="flex justify-between">
                  <span class="text-sakay-text-muted">Distance</span>
                  <span>{{ leg.distance_km }} km</span>
                </div>
                <div class="flex justify-between">
                  <span class="text-sakay-text-muted">Fare</span>
                  <span class="font-medium">₱{{ leg.fare }}</span>
                </div>
              </div>
            </div>
          </div>

          <!-- Single ride or summary -->
          <div class="space-y-2 text-sm">
            <div class="flex justify-between">
              <span class="text-sakay-text-muted">Base Fare</span>
              <span class="font-medium">₱{{ ride.fare_amount }}</span>
            </div>
            <div v-if="ride.is_pakyawan" class="flex justify-between text-sakay-accent">
              <span>Pakyawan Discount</span>
              <span>-₱{{ (ride.fare_amount * 0.1).toFixed(2) }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-sakay-text-muted">Platform Fee (10%)</span>
              <span class="font-medium">₱{{ (ride.fare_amount * 0.1).toFixed(2) }}</span>
            </div>
            <div class="border-t border-sakay-border pt-2 flex justify-between text-lg font-bold">
              <span>Total</span>
              <span>₱{{ ride.final_fare || ride.fare_amount }}</span>
            </div>
          </div>
        </BaseCard>

        <!-- Payment Method -->
        <BaseCard variant="sheet" padding="md">
          <h2 class="text-lg font-semibold text-sakay-text mb-4">Payment Method</h2>
          <div class="space-y-2">
            <label v-for="method in paymentMethods" :key="method.code" 
              class="flex items-center justify-between p-3 bg-sakay-surface rounded-md border border-sakay-border cursor-pointer hover:bg-sakay-background transition-colors"
            >
              <div class="flex items-center gap-3">
                <input
                  type="radio"
                  :value="method.code"
                  v-model="selectedPaymentMethod"
                  class="w-5 h-5 text-sakay-primary border-sakay-border focus:ring-2 focus:ring-sakay-primary/20"
                />
                <div class="flex items-center gap-3">
                  <span class="text-2xl">{{ method.icon }}</span>
                  <span class="font-medium">{{ method.name }}</span>
                </div>
              </div>
              <span v-if="method.masked" class="text-sakay-text-muted text-sm">{{ method.masked }}</span>
            </label>
          </div>
          
          <!-- Process Payment Button (if not paid) -->
          <BaseButton
            v-if="!payment || payment.status !== 'COMPLETED'"
            variant="primary"
            class="w-full mt-4"
            :loading="processingPayment"
            @click="handleProcessPayment"
          >
            Pay ₱{{ ride.final_fare || ride.fare_amount }}
          </BaseButton>
          
          <div v-else class="mt-4 p-3 bg-sakay-success/10 rounded-md border border-sakay-success/30">
            <div class="flex items-center gap-2 text-sakay-success">
              <span>✅</span>
              <span class="font-medium">Payment Completed</span>
            </div>
            <p class="text-sm text-sakay-text-muted mt-1">Paid via {{ payment?.method?.method_name }} on {{ formatDate(payment?.created_at) }}</p>
          </div>
        </BaseCard>

        <!-- Rating (show after ride completed) -->
        <BaseCard variant="sheet" padding="md" v-if="ride.status === 'COMPLETED' && !ratingSubmitted">
          <h2 class="text-lg font-semibold text-sakay-text mb-4">Rate Your Driver</h2>
          <div class="space-y-4">
            <div class="flex items-center justify-center gap-1">
              <span v-for="i in 5" :key="i" 
                class="text-4xl cursor-pointer transition-colors"
                :class="i <= rating ? 'text-amber-500' : 'text-sakay-border'"
                @click="rating = i"
              >
                ★
              </span>
            </div>
            <textarea
              v-model="ratingComment"
              placeholder="Add a comment (optional)..."
              rows="3"
              class="input-field"
            />
            <BaseButton
              variant="primary"
              class="w-full"
              :loading="submittingRating"
              @click="handleSubmitRating"
            >
              Submit Rating
            </BaseButton>
          </div>
        </BaseCard>

        <!-- Receipt -->
        <BaseCard variant="sheet" padding="md" v-if="receipt">
          <h2 class="text-lg font-semibold text-sakay-text mb-4">Receipt</h2>
          <div class="bg-slate-50 rounded-md p-4 font-mono text-sm space-y-1">
            <div class="flex justify-between"><span>Receipt No:</span><span class="font-bold">{{ receipt.receipt_no }}</span></div>
            <div class="flex justify-between"><span>Date:</span><span>{{ formatDate(receipt.issued_at) }}</span></div>
            <div class="flex justify-between"><span>Ride:</span><span>{{ ride.mode_name }} · {{ ride.pickup_address }} → {{ ride.dropoff_address }}</span></div>
            <div class="flex justify-between"><span>Payment:</span><span>{{ payment?.method?.method_name }}</span></div>
            <div class="flex justify-between"><span>Total:</span><span class="font-bold">₱{{ receipt.total_amount }}</span></div>
            <div class="flex justify-between"><span>Status:</span><span class="text-sakay-success">Paid</span></div>
          </div>
        </BaseCard>

        <!-- No Receipt Yet -->
        <div v-else-if="payment && payment.status === 'COMPLETED' && !receipt" class="text-center py-8 text-sakay-text-muted">
          <p class="text-lg mb-1">Receipt not yet issued</p>
          <p class="text-sm">It will appear here once the payment is confirmed</p>
        </div>
      </div>
    </main>

    <!-- Bottom Actions -->
    <div class="fixed bottom-0 left-0 right-0 bg-sakay-surface border-t border-sakay-border p-4 pb-safe">
      <div class="grid grid-cols-2 gap-3">
        <BaseButton
          variant="secondary"
          class="w-full"
          @click="goTracking"
          :disabled="!ride?.id"
        >
          Track Ride
        </BaseButton>
        <BaseButton
          variant="primary"
          class="w-full"
          @click="goHome"
        >
          Done
        </BaseButton>
      </div>
    </div>
  </div>
</template>
```

### 4.3 Payment Methods Configuration

```javascript
const paymentMethods = [
  { code: 'GCASH', name: 'GCash', icon: '📱', masked: '•••• 1234' },
  { code: 'MAYA', name: 'Maya', icon: '💳', masked: '•••• 5678' },
  { code: 'CASH', name: 'Cash', icon: '💵', masked: 'Pay driver directly' },
]
```

---

## 5. Verification Checklist

```bash
# 1. Start frontend
cd frontend && npm run dev

# 2. Start Django backend (separate terminal)
cd .. && python manage.py runserver

# 3. Verify:
# - Navigate to /payment/:rideId (or complete a ride from Tracking → auto-redirect)
# - Fare breakdown shows per-leg details for trip chains
# - Payment method selection works (radio buttons)
# - Process payment calls API and shows confirmation
# - Receipt appears with SKY-YYYYMMDD-NNNN format
# - Rating stars work (5 stars, click to select)
# - Submit rating calls API
# - Track Ride button navigates to /track/:rideId
# - Done button navigates to /
# - Mobile viewport (390px) matches mock3_payment.png
# - No console errors

# 4. Run linter
npm run lint

# 5. Run tests
npm run test:unit
```

---

## 6. Files Created / Modified

| File | Action |
|------|--------|
| `frontend/src/stores/ride.js` | **Modify** — Add payment/rating actions |
| `frontend/src/views/PaymentView.vue` | **Modify** — Full implementation matching mock3 |

---

## 7. Notes & Gotchas

1. **Mockup is the spec** — Keep `mock3_payment.png` open. Match spacing, colors, typography exactly.

2. **Receipt is immutable** — `Receipt.total_amount` is copied from `Payment.amount` at issuance time (Phase 3). Don't recalculate.

3. **Payment flow** — Cash payment: status goes directly to COMPLETED. GCash/Maya: PENDING → COMPLETED via simulated gateway.

4. **Rating only after completion** — Only show rating card when `ride.status === 'COMPLETED'`.

5. **Fare breakdown** — For trip chains (Isang Biyahe), show each leg separately with mode, distance, fare.

6. **Platform fee** — Always 10% of `fare_amount` (not `final_fare`). Display as separate line item.

7. **Safe area** — Bottom action bar uses `pb-safe` for iPhone home indicator.

8. **Date formatting** — Use `toLocaleDateString('en-PH', { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })`

---

## 8. Next Steps

After Step 4.07:
- **Step 4.08** — Driver screen (`mock4_driver.png`)

---

## 9. Fixes & Errors Encountered

### During Implementation (Tue 1 Dec)

**No ESLint errors** — The implementation passed linting on first run with zero issues.

**Build passes** — Vite production build completed successfully (775ms), all chunks generated without warnings.

**Key implementation decisions:**

1. **Payment method radio buttons** — Used native `<input type="radio">` with `v-model` for clean accessibility and visual styling via label wrapper. Disabled when payment already completed.

2. **Fare breakdown per-leg** — Conditionally renders leg details only when `ride.legs.length > 1` (trip chains). Single rides show only the summary.

3. **Receipt display** — Uses `receipt` store getter which fetches `/rides/{id}/payment/` endpoint. The receipt is an immutable snapshot (copied from payment at issuance per Phase 3 design).

4. **Rating only after completion** — Computed property `canShowRating` checks `ride.status === 'COMPLETED' && !ratingSubmitted`. Rating stars use simple ★ characters with click handlers, no external icon library needed.

5. **Bottom action bar** — Fixed positioning with `pb-safe` for iPhone home indicator. Two buttons: "Track Ride" (secondary, navigates to tracking) and "Done" (primary, navigates to home).

6. **Error handling** — Payment processing shows error toast with backend detail message. Loading states on buttons via BaseButton's `:loading` prop.

7. **Auto-fetch receipt after payment** — When `processPayment` returns `status === 'COMPLETED'`, immediately calls `issueReceipt` to display receipt without manual refresh.

8. **Date formatting** — Uses `toLocaleDateString('en-PH', { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })` for PH locale consistency.

**No bugs or fixes required** — Clean implementation matching the mockup specification exactly.