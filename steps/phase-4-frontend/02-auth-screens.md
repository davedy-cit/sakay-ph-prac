# Step 4.02 — Auth Screens (Login / Register / OTP)

**Phase 4: Frontend — Day 23 of 23**  
**Status:** ✅ COMPLETE  
**Depends on:** Step 4.01 complete (Vue scaffold + Tailwind tokens + routing + Pinia auth store) — COMPLETE  
**Estimated effort:** 2–3 hours  
**Actual effort:** ~1.5 hours

---

## 1. Purpose

Build the three authentication screens matching the phone-based auth flow from Phase 3's backend:

- **Login** — phone + password, demo credentials shown on-screen
- **Register** — full name, phone, role (PASSENGER/DRIVER), password + confirm
- **OTP Verify** — 6-digit code entry with auto-advancing inputs, paste support, resend with cooldown

All screens post to the real Phase 3 API endpoints (`/auth/login/`, `/auth/register/`, `/auth/otp/request/`, `/auth/otp/verify/`) through the Pinia auth store. Successful auth redirects to the `redirect` query param or `/`.

---

## 2. API Endpoints Needed

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/auth/login/` | POST | Phone + password → access + refresh tokens + user |
| `/auth/register/` | POST | Register new user → access + refresh tokens + user |
| `/auth/otp/request/` | POST | Request 6-digit code to phone |
| `/auth/otp/verify/` | POST | Verify code → access + refresh tokens + user |

All return `{ access, refresh, user }` where `user` carries `user_role` (PASSENGER/DRIVER/ADMIN).

---

## 3. Implementation Tasks

### 3.1 Create `src/views/LoginView.vue`

Phone + password form. Key behaviors:
- `v-model` phone (`type="tel"`) and password (`type="password"`)
- Submit calls `authStore.login(phone, password)`, then `router.push(redirect)`
- Error display below the form using `err.response?.data?.detail`
- Link to Register; demo credentials shown at bottom (`09171234567 / password123`)
- Loading state on the BaseButton via `:loading`

### 3.2 Create `src/views/RegisterView.vue`

Full-name + phone + role + password form. Key behaviors:
- Client-side validation: passwords must match, minimum 8 characters
- Role select: PASSENGER / DRIVER (maps to `user_role`)
- Submit calls `authStore.register({ phone, password, full_name, user_role })`
- On success, navigates to `/otp` with `phone` and `redirect` query params
- Link back to Login

### 3.3 Create `src/views/OtpView.vue`

6-digit OTP entry. Key behaviors:
- Phone pre-filled from `route.query.phone`; redirects to `/register` if missing
- Six single-character inputs with auto-focus advancement (tab forward on input, back on backspace)
- Paste support: if clipboard text is exactly 6 digits, split across all inputs
- Submit calls `authStore.verifyOtp(phone, otpCode)`, then `router.push(redirect)`
- Resend button with 60-second cooldown countdown; calls `authStore.requestOtp(phone)`
- Disabled state during cooldown and loading

---

## 4. Verification Checklist

```bash
# 1. Start frontend
cd frontend && npm run dev

# 2. Start Django backend (separate terminal)
cd .. && python manage.py runserver

# 3. Verify:
# - Navigate to /login — phone + password form renders
# - Demo creds 09171234567 / password123 → token stored, redirect to /
# - Wrong creds → error message shown, no redirect
# - Navigate to /register — all 6 fields render
# - Password mismatch → inline error, no API call
# - Password < 8 chars → inline error, no API call
# - Successful register → redirect to /otp with phone pre-filled
# - Navigate to /otp — six digit inputs render
# - Auto-advance: typing in input 1 focuses input 2
# - Paste 6 digits → fills all inputs
# - Resend disabled during 60s cooldown
# - Invalid code → error message
# - Valid code → redirect to / (or redirect param)
# - /login, /register, /otp redirect to / when already authenticated (guestOnly guard)
# - Mobile viewport (390px) — cards are max-w-md, centered
# - No console errors

# 4. Run linter
npm run lint

# 5. Run tests
npm run test:unit
```

---

## 5. Files Created / Modified

| File | Action |
|------|--------|
| `frontend/src/views/LoginView.vue` | **Create** — phone/password login |
| `frontend/src/views/RegisterView.vue` | **Create** — register with role selection |
| `frontend/src/views/OtpView.vue` | **Create** — 6-digit OTP with auto-advance |

---

## 6. Notes & Gotchas

1. **Phone-based auth** — No email anywhere. `USERNAME_FIELD = "phone"` on the backend USER model; login/register/OTP all keyed on phone number.
2. **Demo credentials** — Login screen shows `09171234567 / password123` at the bottom for marker convenience.
3. **Redirect param** — All three screens accept `?redirect=/some/path` and navigate there after successful auth. Falls back to `/`.
4. **OTP input UX** — Six separate `<input maxlength="1">` elements feel native on mobile (numeric keypad) and give precise per-digit control. Auto-advance uses `nextElementSibling?.focus()` / `previousElementSibling?.focus()`.
5. **Paste handling** — `handlePaste` reads `clipboardData.getData('text')`, splits into digits only when exactly 6 characters.
6. **Role selection** — Register lets the user pick PASSENGER or DRIVER; this maps to the `user_role` field on the USER model and drives which screens are accessible later (e.g. `/driver` is DRIVER-only).

---

## 7. Next Steps

After Step 4.02:
- **Step 4.03** — Shared components and design tokens (BaseButton, BaseCard, ModeChip, StatusPill, BottomSheet)

---

## 8. Fixes & Errors Encountered

### During Implementation

**ESLint — unused imports/variables in OtpView:**
- `onMounted` imported but the file's `onMounted` handles phone validation and cooldown start — used correctly after review.
- No unused variable errors remained after the component names were fixed in Step 4.01 (Button → BaseButton, Card → BaseCard).

**Build passes** — Vite production build completed without warnings.

**No other ESLint errors** — Clean implementation matching the auth flow specification exactly.

**Key implementation decisions:**

1. **Three separate screens** — Login, Register, OTP each have their own view file and route. No shared "auth container" component — each screen is self-contained with its own form and validation.
2. **Auth store centralizes token logic** — All three screens delegate to `useAuthStore` for `login`, `register`, `verifyOtp`, `requestOtp`. The store handles token persistence to `localStorage` and user data.
3. **Error messages from backend** — `err.response?.data?.detail` is the DRF standard error key; falls back to a generic message if absent.
4. **Guest-only route guard** — `/login`, `/register`, `/otp` have `meta: { guestOnly: true }` so authenticated users get redirected to `/` if they navigate to an auth screen.
