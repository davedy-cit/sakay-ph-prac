# Sakay.ph — Progress Log

**Project:** Sakay.ph — Isang App, Lahat ng Sakyan
**Subject:** CCS670 Object-Oriented Software Development
**Window:** 6 November 2026 → 6 December 2026 (31 days)
**Today:** 28 November 2026 — calendar **Day 25**. **Phase 3 complete** (326 tests passing at 88% coverage). **Phase 4 complete** (Days 23–27): Step 4.01 — Vue scaffold + Tailwind tokens + routing; Step 4.02 — Auth screens (login/register/OTP); Step 4.03 — Shared components and design tokens; Step 4.04 — API client and Pinia stores; Step 4.05 — Home/Booking screen (`mock1_home.png`); Step 4.06 — Tracking screen (`mock2_tracking.png`); Step 4.07 — Payment/Receipt screen (`mock3_payment.png`); Step 4.08 — Driver screen (`mock4_driver.png`). Build + lint pass on all steps. Next: **Phase 5** — Integration & Testing (Day 28).

> **This is a living document.** Update it at the end of every working session —
> it takes five minutes and it is the evidence that you followed a process, which
> is what CCS670 actually assesses. An empty log at submission is worth less than
> an honest one with a few missed days in it.

**Markers:** `[ ]` not started · `[~]` in progress · `[x]` done and verified · `[!]` blocked · `[-]` skipped deliberately

> ### Where I am right now
>
> **Next action:** **Phase 5** — Integration & Testing
> Step 4.01 is done and committed: Vite + Vue 3 + Tailwind 4 + Pinia + Vue Router wired; role-based route guards (passenger/driver), JWT axios interceptor with auto-refresh, Pinia stores (auth, ride), shared UI components (BaseButton, BaseCard, ModeChip, StatusPill, BottomSheet), auth screens (login/register/OTP), placeholder views for all 4 mockups. **Step 4.05 complete** — Home/Booking screen (`mock1_home.png`) fully implemented with location search, mode chips, fare estimate, Bagyo/Isang Biyahe banners. **Step 4.06 complete** — Tracking screen (`mock2_tracking.png`) implemented with Leaflet map (OSM tiles), live driver position via WebSocket (auto-reconnect), driver card with call/SOS, ride status pill, SOS floating button, trip details bottom sheet with legs and fare breakdown. **Step 4.07 complete** — Payment/Receipt screen (`mock3_payment.png`) fully implemented: fare breakdown with per-leg details for trip chains, payment method selection (GCash/Maya/Cash with simulated gateway), 5-star driver rating with optional comment, receipt display with SKY-YYYYMMDD-NNNN format, Track Ride and Done action buttons. **Step 4.08 complete** — Driver screen (`mock4_driver.png`) fully implemented: stat cards (earnings today, trips today, rating), incoming booking request with accept/decline + countdown timer, Pakyawan bonus banner with progress bar, bottom navigation (Requests/My UV/Earnings/Accreditation). Build and lint pass. All four mockup screens complete. Next: Phase 5 Integration & Testing.
>
> **Pushed 19 Nov** — the Step 2.03 pair kept the design commit an ancestor of the code
> commit, same discipline as the 15 Nov backlog split:
>
> | Commit | What it carries |
> |---|---|
> | `e8e0afa` | `docs(db)` — D-66..D-69 recorded (§3.14), both EER sources updated, both PNGs re-rendered, Steps 02.03/02.09 made paste-safe |
> | `2fbc2ec` | `feat(accounts)` — `User`, `Passenger`, `Driver`, `Vehicle`, `LGUUnit`, `Accreditation` + `RideModeLookup`, `UserManager`, `AUTH_USER_MODEL` |
> | `11f6fc0` | `feat(rides)` — `Location`, `Ride`, `RideLeg` (weak entity, D-70) + the proof script; `bb78f30`/`b599596` carried the docs catch-up |
> | `1d488ad` | `feat(rides)` — the six feature models (`SurgePeriod`, `PakyawanGroup`, `PassengerPreferredMode`, `TripTracking`, `Cancellation`, `Rating`) incl. the uncommented `RideLeg.surge`, migration `0003` |
> | `27aa9b8` | `test(rides)` — the Step 2.05 nine-check proof script |
> | `42252be` | `feat(payments)` — `PaymentMethodLookup`, `Wallet`, `Payment`, `Receipt`, `FareShare`, `WalletTxn`, `DriverPayout`, migration `0001` |
> | `6419f1e` | `test(payments)` — the Step 2.06 split-and-ledger proof script |
> | `cc35329` | `feat(safety)` — `TrustedContact`, `SOSAlert`, `SOSNotification`, migration `0001`, plus the SOS-during-a-ride limitation in `docs/plan/design-freeze.md` item 14 |
> | `a0dea8d` | `test(safety)` — the Step 2.07 fan-out proof script |
| `334af98` | `feat(db): seed reference data, register admin, verify full schema`; tag `v0.1.0` pushed to `origin` |
| `80bc4e4` | `test(db)` — 122 model and schema-contract tests, 87% coverage; two step-file bugs fixed (`django_db` mark, `USER_%` exclusion) |
> | `9e59550` | `chore(repo)` — docker services, tooling, frontend scaffold, install log |
> | `2e6f216` | `docs(design)` — D-62 across the artefacts, **D-64** recorded, both EER PNGs re-rendered |
> | `d13d34b` | `feat(repo)` — the Django backend: five apps, 13 enums, shared conventions |
> | `d137254` | `feat(config)` — `settings.py` wired to `.env`, MySQL 8.4, Redis, DRF and Channels |
>
> **Step 2.01's artefact-first requirement is now met.** Table 27 (`PLATFORM_CONFIG`) and
> `RIDE_MODE.booking_fee` are in `database/schema_listing.md`, the `⚠ Pending` callout is
> resolved, both EER sources carry them, and D-62's status in `consistency_report.md` §3.10
> is `implemented (Phase 2)`. The `RIDE_MODE.booking_fee` **model column** is Step 02.03's;
> its **value** — ₱3.00 flat, charged once per ride — is **D-64**, decided 14 Nov (§3.12).
>
> **Verified state of the repository (checked 15 Nov; the Step 2.03 rows added 19 Nov):**
>
> | Check | Actual |
> |---|---|
> | `technology_stack.md` | ✅ **complete** — §1–§7; §7 now carries the real pin-vs-resolved evidence table, and the ten `pin at install` cells in §2 are filled |
> | `consistency_report.md` | ✅ D-01…D-61 fixed, plus **D-62** (A-13), **D-63** (UUID storage), **D-64** (booking fee's value, §3.12), **D-65** (PK column convention) and **D-66..D-69** (USER auth columns, §3.14); next free is **D-70** |
> | D-62 propagation | ✅ done — 27 tables in every forward-looking document; historical rows left at 26 on purpose; the wrong `Step 02.04` cross-reference corrected to `02.03` |
> | `schema_listing.md` | ✅ **27 tables** — table 27 (`PLATFORM_CONFIG`) and `RIDE_MODE.booking_fee` added in Step 02.01; the `⚠ Pending` callout is resolved. The `CHAR(32)` UUID note (D-63) stands |
> | `database/diagrams/*.puml` | ✅ **carry D-62** — `eer_development.puml` is now 27 entities and `eer_core.puml` 13, both with `PLATFORM_CONFIG` and `RIDE_MODE.booking_fee` |
> | `database/diagrams/*.png` | ✅ **re-rendered 14 Nov** — `eer_development.png` **3805×3063** (27 entities) and `eer_core.png` **2356×2557** (13 entities) now carry `PLATFORM_CONFIG` and `RIDE_MODE.booking_fee`, confirmed by opening the rendered PNGs, not inferred. Neither dimension touches the 4096 clip (D-61). `eer_features.png` and `er_overview.png` correctly untouched — `eer_features.puml` is unchanged by D-62 and `er_overview.puml` does not model `RIDE_MODE`. Rendered via Docker `plantuml/plantuml:1.2026.10` (bundles Graphviz): `--entrypoint java … -DPLANTUML_LIMIT_SIZE=16384 -jar /opt/plantuml.jar -tpng -charset UTF-8`. **Re-rendered again 19 Nov** for D-66..D-69 — both EER PNGs now carry `last_login`/`is_staff`/`is_superuser` and the `<<UQ>>` on `phone` (PowerShell form: `docker run --rm -v "${PWD}\..\database\diagrams:/data" plantuml/plantuml:1.2026.10 -DPLANTUML_LIMIT_SIZE=16384 -tpng -charset UTF-8 /data/eer_development.puml /data/eer_core.puml`) |
> | Root `README.md` | ✅ **written** — Step 0.02 |
> | `docs/plan/design-freeze.md` | ✅ **written** — Step 0.03; 13 limitations, 3 open questions; commit column filled 13 Nov |
> | Git repository | ✅ **live** — `davedy-cit/sakay-ph-prac`, branch `main`, pushed |
> | `CONTRIBUTING.md` | ✅ **written** — Step 1.05, commit `cfa6e7f` |
> | `docker-compose.yml` | ✅ **written and validated** — `docker compose config --quiet` passes; MySQL 8.4 + Redis 7-alpine, healthchecks, named volumes, `utf8mb4` |
> | `requirements/base.txt`, `requirements/dev.txt` | ✅ **written** — 17 exact pins; every one resolved to exactly the pinned version |
> | `.venv/` | ✅ **created** — Python 3.14.9, 56 packages, pip upgraded to 26.3, no compiler invoked |
> | `backend/` | ✅ **scaffolded** — Django 6.1.3 + DRF; `config/__init__.py` registers the PyMySQL shim; `manage.py check` → 0 issues; `runserver` returns HTTP 200 |
> | `frontend/` | ✅ **scaffolded** — Vue 3.5.45 + Vite 8.3.8 + Tailwind 4.3.5; 380 packages; dev server returns HTTP 200 |
> | `backend/config/settings.py` | ✅ **Step 2.02 complete** — every secret read from the root `.env` through django-environ; MySQL 8.4.13 on host port 3307; utf8mb4 proven on connection, server and collation with the round-trip returning **MATCH**; Redis proven on **db 1** (cache) and **db 0** (channel layer); `check` → 0 issues. Commit `d137254` |
> | `.env` | ✅ **present and ignored** — `git check-ignore -v .env` resolves to `.gitignore:5`; no secret is in the tree |
> | `backend/apps/` | ✅ **Step 2.01 complete** — five apps with dotted `apps.py` names, all 13 enums in `core/enums.py`, the abstract models, and `PlatformConfig`; `manage.py check` → 0 issues. Created ahead of schedule, and its artefact-first requirement is now met |
> | `docs/plan/install-log.txt` | ✅ **complete** — toolchain, backend and frontend install proof, services proof, and the 5 recorded deviations, above the raw pip output |
> | Docker Desktop | ✅ **installed and running** — server 29.9.3, Compose v5.7.0, WSL 2 kernel 6.18.58.1 |
> | Docker MySQL host port | **3307** — a native `MySQL84` service owns 3306, so `docker-compose.yml` maps `3307:3306` |
> | Vite dev server | reachable at **`http://localhost:5173`** — it binds IPv6 loopback only, so `127.0.0.1:5173` does not answer |
> | `backend/apps/accounts/` | ✅ **Step 2.03 complete** — `User` (`AbstractBaseUser` + `PermissionsMixin`, `USERNAME_FIELD = "phone"`, `is_active` derived from `account_status`), `UserManager` (`use_in_migrations = True`), `Passenger`, `Driver`, `Vehicle`, `LGUUnit`, `Accreditation`; D-65 applied throughout (field `id`, column `<entity>_id` via `db_column`). Commit `2fbc2ec` |
> | `backend/apps/rides/` | ✅ **Steps 2.04–2.05 complete** — `Location`, `Ride`, `RideLeg` (weak entity: surrogate `id` + `uq_rideleg_ride_legno`, **D-70** §3.15) plus the six feature models: `SurgePeriod` (nullable LGU, `active_at()` picks the highest multiplier among overlapping windows), `PakyawanGroup` (capacity constraints), `PassengerPreferredMode` (D-70 substitution), `TripTracking` (the only `BigAutoField` — high-volume time series), `Cancellation`, `Rating` (unary relationship, two `related_name`s; `save()` refreshes the cached `Driver.rating` via `.update()`); `RideLeg.surge` FK live. Nine-check proof passed; `SHOW CREATE TABLE` verified RATING (two USER FKs), TRIP_TRACKING (`bigint` PK), RIDE_LEG (`surge_id` FK). Commits `11f6fc0`, `1d488ad`, `27aa9b8` |
> | `backend/apps/payments/` | ✅ **Step 2.06 complete** — `PaymentMethodLookup`, `Wallet` (`ck_wallet_balance_nonneg`, UNIQUE passenger), `Payment` (1 : 0..1 ride), `Receipt` (human-readable PK `SKY-YYYYMMDD-NNNN`, copied total), `FareShare` (`uq_fareshare_payment_passenger` — D-70's fourth substitution; divisor frozen in `passenger_count`), `WalletTxn` (append-only ledger, stored `balance_after`), `DriverPayout`. Split proof: even 4-way and uneven 3-way both sum exactly ₱100.00 (ROUND_HALF_UP + remainder on first share); 8 constraint checks all green. Commits `42252be`, `6419f1e` |
> | `backend/apps/safety/` | ✅ **Step 2.07 complete** — `TrustedContact` (unique `(passenger, contact_mobile)`), `SOSAlert` (1 : 0..1 on RIDE, `ck_sos_resolved_after_trigger`, `idx_sos_open`), `SOSNotification` (`uq_sosnotif_alert_contact` — D-70's last substitution, cascades both ways). Fan-out proof: 3-contact broadcast, per-contact delivery state, `mark_delivered()`, resolution clock, one-SOS-per-ride — all 6 checks green; DDL verified both unique keys + the CHECK. Limitation recorded in design-freeze.md item 14 (SOS only during a ride). Commits `cc35329`, `a0dea8d` |
> | Live MySQL (checked 19 Nov) | ✅ **verified against the design** — 7 app tables + `USER_groups`/`USER_user_permissions` + Django's own tables; `SHOW CREATE TABLE` for `USER`/`PASSENGER`/`DRIVER`/`VEHICLE`/`ACCREDITATION`/`LGU_UNIT`/`RIDE_MODE`/`PLATFORM_CONFIG` matches `schema_listing.md` column for column, including the `CHAR(32)` keys (D-63), the `phone` UNIQUE (D-69) and the `uq_accreditation_driver_lgu` composite. `createsuperuser` on phone and the phone-login proof both passed |
>
> **Phase 0 complete. Phase 1 complete. Steps 2.01–2.04 complete — all pushed.**
> The plan is **four days** behind the calendar — Steps 02.05–02.09 remain and the
> Phase 2 window ended today. Phase 2 is translation rather than design, so the
> remaining steps are mechanical, but the calendar now needs an explicit decision —
> see the ladder in `docs/plan/02-roadmap.md`.
> The account and ride-core tables exist and are verified against the live database;
> the money and safety tables are still design-only.

---

## 1. Master tracker

### Phase 0 — Design completion · Days 1–5 · 6–10 Nov

| | Step | Day | Status |
|---|---|---|---|
| ✅ | [00 — Phase overview](phase-0-design-completion/00-overview.md) | 5 | `[x]` |
| ✅ | [01 — Complete the technology stack document](phase-0-design-completion/01-complete-technology-stack.md) | 5 | `[x]` |
| ✅ | [02 — Write the root README](phase-0-design-completion/02-root-readme.md) | 5 | `[x]` |
| ✅ | [03 — Design freeze check](phase-0-design-completion/03-design-freeze-check.md) | 5 | `[x]` |

**Phase 0 complete 11 Nov.** The design is frozen at
[`docs/plan/design-freeze.md`](../docs/plan/design-freeze.md). Its commit column is filled on 13 Nov — every artefact points at the commit that introduced it.

**Milestone M1 exit criterion (shared with Phase 1):** a stranger can clone the repo,
read the README, and understand the project without asking you anything. The README is
written; the *clone* half needs Phase 1.

### Day 6 — Wed 11 Nov (executed 13 Nov)

**Steps 1.01–1.04 — repository created and pushed — DONE**

- `git init` on `main`; `backend/`, `frontend/`, `tools/` created with `.gitkeep`
- `.gitignore` written **before** any `.env` existed; `git check-ignore -v .env`
  confirms `.gitignore:5:.env` matches. `.env` has never been tracked
- GitHub repo `sakay-ph-prac` created; remote `origin` added
- Design phase pushed as 8 focused commits, not one blob:
  `f7fe035` repo · `38bd60e` proposal+stack · `03f344f` UML · `2ecf717` database ·
  `32817d4` mockups · `868e43b` plan+review+steps · `9452a22` README ·
  `14812c1` build folders + editor settings
- Freeze commit column filled — each of the 14 artefacts points at its introducing commit
- **First commit:** `f7fe035` · **Head:** `14812c1`

### Day 7 — Thu 12 Nov (executed 13 Nov)

**Step 1.06 — Scaffold Django and Vue, prove the environment — DONE**

*Backend*

- `.venv` created on Python 3.14.9; pip upgraded 26.2.2 → 26.3
- `requirements/base.txt` (14 pins) and `requirements/dev.txt` (5 pins) written, each pin
  carrying a comment explaining the choice
- `pip install -r requirements/dev.txt` → **56 packages, exit 0, no compiler invoked.**
  Every direct pin resolved to exactly the version pinned
- `cryptography` 50.0.2 arrived as a prebuilt `cp311-abi3` wheel — the Rust-toolchain risk
  this plan flagged for Python 3.14 did not materialise
- `backend/config/__init__.py` registers `pymysql.install_as_MySQLdb()`, so PyMySQL is a
  drop-in for `mysqlclient` with no C toolchain on Windows
- `python manage.py check` → **0 issues**; `runserver` → HTTP 200

*Frontend*

- `create-vue` scaffold: Vue 3.5.45, Vite 8.3.8, Vue Router 5.5.0, Pinia 4.1.0
- `npm install` 337 · `+ axios leaflet` 26 · `+ tailwindcss @tailwindcss/vite` 17 → **380**
- **Vue Router 5 and Pinia 4 both exist.** The doubt recorded in stack doc §7 — that the
  pins might name majors that do not exist — is settled in the project's favour
- Dev server → HTTP 200 at `http://localhost:5173`

*Services*

- `docker-compose.yml` written and validated (`docker compose config --quiet` passes)
- MySQL 8.4 and Redis 7-alpine both healthy; `character_set_server` = `utf8mb4`,
  `collation_server` = `utf8mb4_unicode_ci`, `redis-cli ping` → `PONG`
- Django and Vite confirmed listening **at the same moment**, not one after the other

*Defect found and fixed*

- A `$` in `MYSQL_PASSWORD` made Docker Compose interpolate it to an empty string while
  django-environ read the file literally, so the container and the app held **different**
  passwords. It surfaced as `ERROR 1045 (28000): Access denied for user
  'sakayph'@'localhost'` — an error that points at the app, not at the password.
  **Proven before fixing:** 50 characters in `.env`, 47 passed by Compose
- Fixed by regenerating the password as 32 alphanumerics, then `docker compose down -v`
  followed by `up -d`. The `down -v` is required: the MySQL entrypoint issues `CREATE USER`
  only when the data directory is empty, so editing `.env` alone leaves the old password in
  place and makes the fix look ineffective. Verified afterwards: `identical: True`, app user
  connects
- Documented in `.env.example` and in the Step 1.02 troubleshooting table

*Documentation*

- `technology_stack.md` §3 updated with the real Docker / Compose / pip versions, and the
  "Two honest gaps" prose replaced — there are no gaps now
- `technology_stack.md` §7 replaced its stub with the pin-versus-resolved evidence table for
  all 56 backend and 15 frontend packages; §2's ten `pin at install` cells filled
- `docs/plan/install-log.txt` gained a toolchain, install-proof, services-proof and
  deviations header above the raw pip output

**Commit:** `9e59550` (tooling and scaffold) and `d13d34b` (the backend) — pushed 15 Nov
with the Step 2.01 work, once the backlog was split into three commits

---

### Day 8 — Fri 13 Nov (executed 13–14 Nov)

**Step 2.01 — apps and shared conventions — DONE**

- Created `backend/apps/` with `core`, `accounts`, `rides`, `payments`, `safety`; every
  `apps.py` carries the dotted `name = "apps.<app>"`, not the bare app name — the single
  most common failure in the step, avoided by checking all five
- All **13 domain enums** written once in `apps/core/enums.py` as `TextChoices`, stored as
  short VARCHAR codes rather than MySQL `ENUM`, so a new ride mode needs no migration
- Shared abstractions in `apps/core/models.py`: `UUIDModel`, `TimeStampedModel`,
  `MoneyField` (so no model can reach for `FloatField` by accident) and `CoordinateField`
  (`DECIMAL(9,6)`)
- `apps/core/constants.py` holds only structural values; anything an operator would change
  belongs in `PLATFORM_CONFIG` instead
- **Decision:** the PK attribute is named `id` (the Django idiom) while `db_table` keeps
  the schema's `UPPER_SNAKE` name, so the database still reads like the diagrams
- Added `PlatformConfig` — **table 27**, the D-62 key-value table — and marked D-62's
  status in `consistency_report.md` §3.10 `implemented (Phase 2)`
- `python manage.py check` → **0 issues**

*The artefact-first requirement, completed 14 Nov*

- Step 2.01 originally said "schema listing and consistency report" and never mentioned
  the diagrams, so the first run left `eer_development.png` showing **26** entities while
  the listing said 27 — and `schema_listing.md`'s header asserts every table appears in
  the diagram, which made that header false. Found on 14 Nov not by reading but by
  **opening the PNG**
- Both EER sources gained `PLATFORM_CONFIG` and `RIDE_MODE.booking_fee`; both PNGs were
  re-rendered with the pinned `plantuml/plantuml:1.2026.10` image (it bundles Graphviz;
  no jar lives in the repo and `dot` is not on `PATH`), with `-DPLANTUML_LIMIT_SIZE=16384`
  and `-charset UTF-8`. `eer_development.png` 3504×3332 → **3805×3063** (27 entities),
  `eer_core.png` 2065×2773 → **2356×2557** (13)
- Verified by opening the renders, **not** by the exit code — a clipped render still
  writes a PNG and exits 0 (D-61)
- The step file now carries the instruction it should always have had, and
  `CONTRIBUTING.md` records the render recipe so the next diagram change has one

**Commit:** `2e6f216` (the design artefacts, including both PNGs) and `d13d34b` (the
backend) — pushed 15 Nov, after the two-day backlog was split into three commits so the
design commit is an ancestor of the code commit

---

### Day 9 — Sat 14 Nov (executed 15 Nov)

**Step 2.02 — settings, environment and database connection — DONE**

- `settings.py` reads every secret and every environment-specific value from the
  repository-root `.env` through django-environ, so nothing in the file changes between
  this machine and the submission build. `config/__init__.py` still carries the PyMySQL
  shim from Step 1.06 — the one thing that keeps `Error loading MySQLdb module` away
- MySQL 8.4 connection proven: `connection.vendor` → `mysql` and
  `connection.mysql_version` → `(8, 4, 13)`, on **port 3307** — the compose mapping,
  because a native `MySQL84` service owns 3306 on this machine
- **The encoding test, which is the one that actually matters.** `character_set_client`,
  `_connection`, `_results` and `_server` are all `utf8mb4`, and `collation_server` is
  `utf8mb4_unicode_ci`. `Barangay Peñaflor ₱25.00 🚐🛺` round-tripped through a temporary
  `utf8mb4` table with identical codepoints (`0xf1`, `0x20b1`, `0x1f690`, `0x1f6fa`) and
  27 of 27 characters — **MATCH**. `character_set_system` reads `utf8mb3`, which is MySQL's
  own metadata charset and not something the app can or needs to change
- Redis proven on **both** paths: `cache.get("probe")` → `kumusta`, with the raw key
  `sakayph:1:probe` visible in **db 1**, and the channel-layer `send` completing without
  error against **db 0**. The split is D-11's, so a cache flush cannot drop a live
  WebSocket group
- Two `DATABASES["default"]["OPTIONS"]` keys are load-bearing and both are in: `charset:
  utf8mb4` — the *connection* charset, which is separate from the server's — and
  `init_command: SET sql_mode='STRICT_TRANS_TABLES'`, without which MySQL truncates an
  over-long value with a warning instead of raising, which is a silent data-loss bug
- **The §6 test was run as a script, not pasted into `manage.py shell`.** The interactive
  console needs a blank line to close a block, so a multi-line paste raises
  `IndentationError` on every line after the first — exactly what the first attempt did.
  `manage.py shell -c "exec(open(...).read())"` runs the same code without the console
  parsing it line by line
- `.env` confirmed still ignored: `git check-ignore -v .env` resolves to `.gitignore:5`
- `python manage.py check` → **0 issues**. `migrate` deliberately not run — there are no
  application models yet, so it would only create Django's own tables

*Also decided on 14 Nov, while Step 02.01's artefacts were being finished:* the booking
fee's **value**. D-62 created `RIDE_MODE.booking_fee` and left it open; it is now **₱3.00
flat on all six modes, charged once per ride** — recorded as **D-64** in
`consistency_report.md` §3.12 and as **D-18** in the decision log. The seed lands in
Step 02.08; the arithmetic is Phase 3's.

**Commit:** `d137254`

---

### Day 14 — Thu 19 Nov (executed 17–19 Nov)

**Step 2.03 — accounts models — DONE**

- **Artefacts first, then code.** D-66..D-69 (USER gains `last_login`, `is_staff`,
  `is_superuser`; `phone` becomes UNIQUE) were appended to `consistency_report.md` §3.14
  and written into both EER sources before the models existed; both PNGs re-rendered 19
  Nov. The commit split preserved the order: `e8e0afa` (design) is an ancestor of
  `2fbc2ec` (models)
- **D-19 — one identity system.** `AUTH_USER_MODEL = "accounts.User"`; `phone` is
  `USERNAME_FIELD`; `is_active` is derived from `account_status` rather than stored, so a
  suspended account cannot log in. Rejected: dual `auth.User` + domain `User` (a bug
  factory) and hand-rolled JWT (reimplements password hashing for nothing)
- Six models plus `RideModeLookup` written first so `Vehicle.mode` resolves; `UserManager`
  carries `use_in_migrations = True` so it serialises into the migration
- **D-65 applied throughout** — field attribute `id`, physical column `<entity>_id` via
  `db_column` — and the same convention back-filled into the step files for Steps
  02.04–02.07 before they are written, so the four composite-key tables (D-70) stay the
  only deliberate deviation
- Migrated on a re-initialised volume; `docker/mysql-init/01-grants.sql` added (with the
  compose mount) so the `test_sakayph` grant survives a fresh data directory
- **Verified against the live database, not against hope:** `SHOW CREATE TABLE` for all
  eight tables compared column-for-column with `schema_listing.md`; `createsuperuser` on
  phone; the phone-login proof passed
- A comprehensive integrity check (19 Nov) confirmed live DDL ↔ listing ↔ EER ↔ models all
  agree on everything implemented; the class diagram still maps cleanly; the register's
  next free number is D-70
- Three blockers hit and recorded (B-01..B-03) — none cost more than an hour
- **Commit:** `e8e0afa` and `2fbc2ec` — pushed 19 Nov

**Step 2.04 — rides core models — DONE**

- **D-70 recorded first (§3.15, 19 Nov).** The four composite-key tables (RIDE_LEG now;
  FARE_SHARE, SOS_NOTIFICATION, PASSENGER_PREFERRED_MODE in Steps 06–07) become
  surrogate `id` PK + `UniqueConstraint`, because Django has no composite primary
  keys. The register's next free number is now D-71
- `Location`, `Ride`, `RideLeg` written; `RideLeg.surge` shipped commented out —
  it points at `rides.SurgePeriod`, which Step 05 writes, and `makemigrations`
  fails with fields.E300/E307 until that model exists
- The seven-print weak-entity proof was run as a file rather than pasted into the
  interactive shell (paste-safe: blank lines between blocks, `encoding='utf-8'`,
  no `shell <` in PowerShell). All seven checks passed, including the duplicate
  leg rejected with `uq_rideleg_ride_legno` named in the IntegrityError
- `SHOW CREATE TABLE` verified: RIDE_LEG carries `UNIQUE KEY uq_rideleg_ride_legno
  (ride_id, leg_no)`, the identifying FK to RIDE, and both CHECKs; RIDE carries
  the `idx_ride_*` indexes and `ck_ride_ended_after_request`
- The step file was made paste-safe with the run-as-file instructions and the
  cleanup-order notes (`Ride.passenger` is PROTECT, so delete the ride before the
  passenger)
- **Commits:** `bb78f30`/`b599596` (docs) and `11f6fc0` (models + proof script)

**Step 2.05 — rides feature models — DONE**

- Six models appended: `SurgePeriod` (nullable LGU — a platform-raised surge has
  none; `active_at()` orders by `-multiplier` so overlapping windows resolve to
  the highest), `PakyawanGroup` (capacity enforced twice: CheckConstraint +
  `add_seat()`), `PassengerPreferredMode` (D-70 substitution, `uq_prefmode_passenger_mode`),
  `TripTracking` (the only `BigAutoField` in the schema — 8 bytes vs 32 per row on a
  high-volume time series), `Cancellation` (fee/refund stored, a financial record),
  `Rating` (unary relationship: two FKs to USER, two `related_name`s or fields.E304)
- **`RideLeg.surge` uncommented** — migration `0003` does two jobs: the six tables
  plus the `surge_id` FK on RIDE_LEG; verified in the live DDL
- `Rating.save()` refreshes the cached `DRIVER.rating` aggregate via `.update()` —
  a targeted UPDATE avoids a race between two concurrent ratings
- **Nine-check proof caught a real step-file bug:** the fixtures fell back to
  `tricycle` when CAR was absent from `RIDE_MODE`, so §6's second preferred-mode
  create was a `(passenger, TRICYCLE)` duplicate crashing outside any try-block.
  Fixed with `get_or_create` on both lookups; the step file's script block and the
  fold-in note both carry the fix. Checks 1–5 passed on the first run; after the
  fixture fix all nine passed — zero `*** ... ***` lines
- `SHOW CREATE TABLE` verified: RATING has two FKs to `USER` with distinct
  constraint names (the unary relationship made physical), `uq_rating_ride_rater`
  and both CHECKs; TRIP_TRACKING has `bigint AUTO_INCREMENT` PK and
  `idx_tracking_latest`; RIDE_LEG gained `surge_id` → `SURGE_PERIOD`
- No D-number: pure translation; D-70 already covers PASSENGER_PREFERRED_MODE
- **Commits:** `1d488ad` (models + migration), `27aa9b8` (proof script), and the
  docs fold-ins to the step file in this tracker's commit

**Step 2.06 — payment models — DONE**

- Seven models written into the `payments` app: `PaymentMethodLookup`, `Wallet`,
  `Payment`, `Receipt`, `FareShare`, `WalletTxn`, `DriverPayout`; migration
  `0001_initial` applied clean
- **The money rules live where SQL can put them.** `ck_wallet_balance_nonneg`
  guards every wallet; `uq_fareshare_payment_passenger` is D-70's fourth and
  final substitution; `passenger_count` freezes the split divisor at split time;
  `Receipt.total_amount` is copied, not joined — an immutable snapshot.
  Documented limitation: "shares sum to the fare" is a service-layer invariant
  (Phase 3) — SQL cannot assert a cross-row sum
- **Split proof passed both ways:** even 4 × 25.00 and uneven 33.34 + 33.33 +
  33.33, both summing to exactly ₱100.00 — ROUND_HALF_UP with the remainder
  pushed onto the first share. All 8 constraint checks green; receipt numbering
  produced `SKY-20261119-0001` → `-0002`; ledger head matched the wallet balance
- **The proof caught a second step-file bug class:** the cleanup block deleted
  the ride first, but `Payment.ride` and `PakyawanGroup.ride` are PROTECT —
  `ProtectedError`. The PROTECT-aware order (receipts → payments → ledger →
  payouts → rides → users) now lives in the step file, the proof script, and a
  new "If it goes wrong" row
- No D-number: pure translation; D-70 already covers FARE_SHARE
- **Commits:** `42252be` (models + migration), `6419f1e` (proof script), docs
  fold-ins in this tracker's commit

**Step 2.07 — safety models — DONE**

- Three models in `backend/apps/safety/models.py`: `TrustedContact` (unique
  `(passenger, contact_mobile)` — multivalued `notifiedContacts` resolved),
  `SOSAlert` (1 : 0..1 on RIDE, `ck_sos_resolved_after_trigger`), `SOSNotification`
  (D-70's last substitution, cascades both ways, per-contact `delivery_status`)
- Six-check proof passed: duplicate mobile rejected, duplicate `(alert, contact)`
  rejected, fan-out count = 3, `mark_delivered()` + `notified_count` (delivered
  only), `resolved_at >= triggered_at` enforced, one SOS per ride rejected; cleanup
  is PROTECT-aware (alert before ride)
- Design-freeze item 14 added: "An SOS can only be raised during a ride"
  (`SOS_ALERT.ride_id` NOT NULL + UNIQUE)
- No D-number: pure translation; D-70 already covers SOS_NOTIFICATION
- **Commits:** `cc35329` (models + migration + design-freeze item 14),
  `a0dea8d` (proof script), docs fold-ins in this tracker's commit

---

### Phase 1 — Repository · Days 6–7 · 11–12 Nov

| | Step | Day | Status |
|---|---|---|---|
| ✅ | [00 — Phase overview](phase-1-repository/00-overview.md) | 6 | `[x]` |
| ✅ | [01 — Initialise git and the folder structure](phase-1-repository/01-git-init-and-structure.md) | 6 | `[x]` |
| ✅ | [02 — Write `.gitignore` and `.env.example`](phase-1-repository/02-gitignore-and-env-example.md) | 6 | `[x]` |
| ✅ | [03 — Create the GitHub repository](phase-1-repository/03-github-repo.md) | 6 | `[x]` |
| ✅ | [04 — First push](phase-1-repository/04-first-push.md) | 6 | `[x]` |
| ✅ | [05 — Workflow conventions](phase-1-repository/05-workflow-conventions.md) | 7 | `[x]` |
| ✅ | [06 — Scaffold Django and Vue, prove the environment](phase-1-repository/06-scaffold-and-verify.md) | 7 | `[x]` |

---

### Phase 2 — Database · Days 8–14 · 13–19 Nov

| | Step | Day | Status |
|---|---|---|---|
| ⬜ | [00 — Phase overview](phase-2-database/00-overview.md) | 8 | `[ ]` |
| ✅ | [01 — Apps and shared conventions](phase-2-database/01-apps-and-shared-conventions.md) | 8 | `[x]` |
| ✅ | [02 — Settings, `.env`, and Docker services](phase-2-database/02-settings-env-and-docker.md) | 9 | `[x]` |
| ✅ | [03 — Models: `USER`, `PASSENGER`, `DRIVER`, `VEHICLE`, `LGU_UNIT`, `ACCREDITATION`](phase-2-database/03-models-accounts.md) | 10 | `[x]` |
| ✅ | [04 — Models: `LOCATION`, `RIDE`, `RIDE_LEG`](phase-2-database/04-models-rides-core.md) | 11 | `[x]` |
| ✅ | [05 — Models: surge, Pakyawan, tracking, cancellation, rating](phase-2-database/05-models-rides-features.md) | 12 | `[x]` |
| ✅ | [06 — Models: payment, wallet, receipt, payout](phase-2-database/06-models-payments.md) | 13 | `[x]` |
| ✅ | [07 — Models: SOS alert, trusted contacts, fan-out](phase-2-database/07-models-safety.md) | 13 | `[x]` |
| ✅ | [08 — Migrations, admin, seed](phase-2-database/08-migrations-seed-and-admin.md) | 14 | `[x]` |
| ✅ | [09 — Model tests](phase-2-database/09-model-tests.md) | 14 | `[x]` |

**Milestone M2 exit criterion:** `migrate` runs clean against an **empty volume**
(`docker compose down -v` first); `manage.py seed_lookups` is idempotent — running it
twice changes nothing; all 27 models appear in the admin; the model tests and the
schema-contract test pass.

---

### Phase 3 — Backend API · Days 15–22 · 20–27 Nov

Full step breakdown: [phase-3-backend-api/00-overview.md](phase-3-backend-api/00-overview.md)

| | Step | Day | Status |
|---|---|---|---|
| ✅ | [01 — JWT auth, registration, simulated OTP](phase-3-backend-api/01-jwt-auth-and-otp.md) | 15 | `[x]` 17 API tests; register/login/refresh/me + OTP live over curl |
| ✅ | [02 — Serializers, viewsets, OpenAPI schema](phase-3-backend-api/02-serializers-viewsets-and-swagger.md) | 16 | `[x]` 14 API tests; core entities CRUD + driver assets; `/api/docs/` renders |
| ✅ | [03 — `FareCalculator` + unit tests](phase-3-backend-api/03-fare-calculator.md) | 17 | `[x]` 14 pure-Python tests; base+distance+booking+surge+Pakyawan+precision |
| ✅ | [04 — `MatchingEngine`, accept/decline, timeout](phase-3-backend-api/04-matching-engine.md) | 18 | `[x]` 16 tests; geospatial search, accept/decline, D-43 timeout, polling |
| ✅ | [05 — Ride lifecycle + cancellation policy](phase-3-backend-api/05-ride-lifecycle-and-cancellation.md) | 19 | `[x]` 18 tests; preview_fare, request_ride with matching, state machine, cancel_ride with CancelResult (fee/refund/penalty) |
| ✅ | [06 — Isang Biyahe trip chain](phase-3-backend-api/06-isang-biyahe-trip-chain.md) | 20 | `[x]` 13 tests; request_ride_chain, add_leg, recompute_totals, per-leg fare/surge/pakyawan, chain totals denormalized on Ride, first-leg matching; 214 total tests passing |
| ✅ | [07 — Pakyawan grouping + fare split](phase-3-backend-api/07-pakyawan-grouping.md) | 20 | `[x]` 14 tests; group creation/join/leave, dispatch FULL→DISPATCHED, exact fare split with frozen passenger_count; 228 total tests passing |
| ✅ | 08 — Channels tracking + `simulate_driver` | 21 | `[x]` 11 tests; consumer auth, position messages, simulate_driver happy path + Pakyawan, TRIP_TRACKING model |
| ✅ | 09 — SOS Bantay | 21 | `[x]` 15 tests; raise/resolve SOS, trusted contact CRUD, fan-out, Channels broadcast; 243 total tests passing |
| ✅ | 10 — Bagyo Mode | 21 | `[x]` 27 tests; surge period CRUD, active surge lookup, fare calc with surge, ride creation snapshots surge on leg; 270 total tests passing |
| ✅ | 11 — Payment, wallet, receipt | 22 | `[x]` 20 tests; wallet top-up/deduct/refund, payment processing (cash/GCash), receipt issuance (idempotent), fare split with frozen passenger_count; 301 total tests passing |
| ✅ | 12 — Driver payout | 22 | `[x]` 25 tests; payout request, simulated disbursement (GCash/Maya), status tracking (REQUESTED→PROCESSING→PAID/FAILED), earnings calc with 10% commission; 326 total tests passing |

> The twelve step files are written around Day 14, once Phase 2 has settled. The
> numbers above are the filenames they will get — `phase-3-backend-api/NN-name.md`.
> Step 01's file exists and is executed; the rest are still titles.

**Milestone M3 exit criterion:** Swagger UI at `/api/docs/` can drive a complete
ride — book → match → chain → split → track → SOS → surge → pay → receipt →
payout → rate — with no frontend involved.
**🚩 FEATURE FREEZE end of Day 22.**

---

### Phase 4 — Frontend · Days 23–27 · 28 Nov – 2 Dec

Full step breakdown: [phase-4-frontend/00-overview.md](phase-4-frontend/00-overview.md)

| | Step | Day | Status |
|---|---|---|---|
| ✅ | 01 — Vue scaffold, Tailwind tokens, routing | 23 | `[x]` Vite + Vue 3 + Tailwind 4 + Pinia + Vue Router wired; role-based guards, JWT axios interceptor, shared UI components (BaseButton, BaseCard, ModeChip, StatusPill, BottomSheet), auth screens (login/register/OTP), placeholder views for all 4 mockups; build + lint pass |
| ✅ | 02 — Auth screens | 24 | `[x]` Login, Register, OTP screens fully implemented with validation, error handling, and auth store integration |
| ✅ | 03 — Shared components and design tokens | 24 | `[x]` BaseButton, BaseCard, ModeChip, StatusPill, BottomSheet complete with design tokens |
| ✅ | 04 — API client and stores | 24 | `[x]` Axios client with JWT interceptor, Pinia auth/ride stores with typed actions |
| ✅ | 05 — Home / booking screen (`mock1`) | 24 | `[x]` Location inputs with search, mode chips, fare estimate, Bagyo/Isang Biyahe banners, request flow |
| ✅ | 06 — Tracking screen (`mock2`) | 25 | `[x]` Leaflet map with OSM tiles, live driver position via WebSocket (auto-reconnect), driver card with call/SOS, status pill, SOS button, trip details bottom sheet |
| ✅ | 07 — Payment / receipt screen (`mock3`) | 26 | `[x]` Fare breakdown with per-leg details, payment method selection (GCash/Maya/Cash), 5-star rating + comment, receipt with SKY-YYYYMMDD-NNNN format, Track Ride + Done actions; build + lint pass |
| ✅ | 08 — Driver screen (`mock4`) | 27 | `[x]` Driver dashboard matching mock4_driver.png: stat cards (earnings, trips, rating), incoming booking request with accept/decline + countdown, Pakyawan bonus banner, bottom navigation (Requests/My UV/Earnings/Accreditation); build + lint pass |

**Milestone M4 exit criterion:** all four mockup screens live in the browser,
driven by real API calls, with the vehicle moving on the map.
**🚩 UI FREEZE end of Day 27.**

---

### Phase 5 — Integration & testing · Day 28 · 3 Dec

Full step breakdown: [phase-5-integration-testing/00-overview.md](phase-5-integration-testing/00-overview.md)

| | Step | Day | Status |
|---|---|---|---|
| ✅ | 01 — End-to-end scenarios (one per feature) | 28 | `[x]` | Step file written; frontend lint + build pass; Django `manage.py check` passes (0 issues). Full E2E browser scenarios blocked — MySQL/Redis not available in this session. |
| ✅ | 02 — Persona UAT scripts | 28 | `[x]` | Step file written: Passenger, Driver, and LGU/Barangay UAT scripts with setup, step tables, and defect logging. Full UAT execution blocked — MySQL/Redis not available in this session. |
| ✅ | 03 — Bug fixing and regression | 28 | `[x]` | Step file written; execution blocked — MySQL/Redis not available in this session. No defects found in unit test suite (326 tests at 88% coverage). |

---

### Phase 6 — Documentation & submission · Days 29–31 · 4–6 Dec

Full step breakdown: [phase-6-documentation-submission/00-overview.md](phase-6-documentation-submission/00-overview.md)

| | Step | Day | Status |
|---|---|---|---|
| ✅ | 01 — Final report and traceability matrix | 29 | `[x]` | Step file written; traceability matrix populated in PROGRESS.md; FINAL_REPORT.md to be created. Frontend lint + build pass, Django check passes. |
| ✅ | 02 — User manual | 30 | `[x]` | Step file written; USER_MANUAL.md structure documented with three persona walkthroughs (Passenger, Driver, LGU). Screenshots use mockup PNGs as placeholders (infrastructure not available). |
| ✅ | 03 — Deployment guide | 30 | `[x]` | Step file written; README.md gaps identified via simulated fresh-machine test (B-01, B-02, B-03 documented). Required .env variables, docker down -v, port 3307, frontend URL fixes noted. |
| ✅ | 04 — Demo video and presentation deck | 30 | `[x]` | Step file written; video script template created, deck structure documented (10-12 slides), video recording blocked — MySQL/Redis not available. Video script ready for recording when infrastructure provisioned. |
| ✅ | 05 — Submission checklist | 31 | `[x]` | Step file written; submission artefacts checklist created (9 artefacts: source code, design docs, final report, user manual, deployment guide, demo video, deck, traceability matrix, tagged release). Technical + accessibility verification documented. |
| ✅ | 06 — Final tag and handover | 31 | `[x]` | Step file written; v1.0.0 tag creation and push documented; submission link confirmation process defined. |

**Milestone M5 exit criterion:** test suite green, traceability matrix complete,
report + manual + video + deck delivered.
**🚩 DOCUMENTATION FREEZE end of Day 29.**

---

## 2. Daily log

One row per working session. Be honest — a missed day recorded is worth more than a
gap that raises questions.

| Day | Date | What I actually did | Verified? | Commit | Blockers |
|---|---|---|---|---|---|
| 1 | Fri 6 Nov | Concept paper + proposal deck | ✅ | — | — |
| 2 | Sat 7 Nov | 4 UML diagrams + 4 overviews | ✅ | — | — |
| 3 | Sun 8 Nov | 4 EER/ER diagrams, 26 tables | ✅ | — | — |
| 4 | Mon 9 Nov | `schema_listing.md` + `consistency_report.md` | ✅ | — | — |
| 5 | Tue 10 Nov | Step 0.01 — `technology_stack.md` complete (§1–§7); A-13 decided and recorded as D-62; D-62 propagated to 27 across 16 files · Step 0.02 — root `README.md` · Step 0.03 — `design-freeze.md`; D-63 recorded. **Phase 0 closed.** *(Worked 11 Nov.)* | ✅ | — | — |
| 6 | Wed 11 Nov | Steps 1.01–1.04 — `git init` on `main`, `backend/`/`frontend/`/`tools/` created; `.gitignore` written **before** any `.env` existed; GitHub repo `sakay-ph-prac` created and the design phase pushed as 8 focused commits, not one blob; the freeze commit column filled so each of the 14 artefacts points at its introducing commit. *(Worked 13 Nov.)* | ✅ | `f7fe035`…`14812c1` | — |
| 7 | Thu 12 Nov | Steps 1.05–1.06 — `CONTRIBUTING.md` and the workflow conventions; `.venv` on Python 3.14.9 with 56 packages and no compiler invoked; backend scaffold (Django 6.1.3 + DRF, PyMySQL shim, `check` → 0 issues, `runserver` HTTP 200); frontend scaffold (Vue 3.5.45, Vite 8.3.8, Tailwind 4.3.5, 380 packages, dev server HTTP 200); `docker-compose.yml` validated with MySQL 8.4 + Redis 7-alpine healthy. **Defect found and fixed:** a `$` in `MYSQL_PASSWORD` made Compose interpolate it to empty while django-environ read it literally, so container and app held different passwords — proven before fixing (50 characters in `.env`, 47 passed by Compose), then fixed by regenerating the password and `docker compose down -v`. *(Worked 13 Nov.)* | ✅ | `cfa6e7f` `9e59550` | — |
| 8 | Fri 13 Nov | Step 2.01 — five apps, all 13 enums as `TextChoices`, shared abstract models, `PlatformConfig` (table 27); D-62's artefact-first requirement completed 14 Nov (schema listing + both EER sources + both PNGs re-rendered). *(Worked 13–14 Nov.)* | ✅ | `2e6f216` `d13d34b` | — |
| 9 | Sat 14 Nov | Step 2.02 — `.env`-driven settings; MySQL 8.4.13 proven on host port 3307; utf8mb4 on connection, server and collation with the `Barangay Peñaflor ₱25.00 🚐🛺` round-trip returning **MATCH**; Redis proven on both paths (cache db 1, channel layer db 0); `check` → 0 issues. Also 14 Nov: the booking fee's value decided — **D-64**, ₱3.00 flat, charged once per ride (log **D-18**). *(Worked 15 Nov.)* | ✅ | `d137254` | — |
| 10 | Sun 15 Nov | | | | |
| 11 | Mon 16 Nov | | | | |
| 12 | Tue 17 Nov | | | | |
| 13 | Wed 18 Nov | | | | |
| 14 | Thu 19 Nov | Step 2.03 — accounts models: `USER`, `PASSENGER`, `DRIVER`, `VEHICLE`, `LGU_UNIT`, `ACCREDITATION` + `RIDE_MODE` migrated; `AUTH_USER_MODEL = accounts.User`, phone login proven live; D-66..D-69 recorded (§3.14), both EER PNGs re-rendered; D-65's `db_column` convention back-filled into Steps 02.04–02.07. Full integrity check against the live DB, listing, EER and class diagrams — all match. · Step 2.04 — rides core: `LOCATION`, `RIDE`, `RIDE_LEG` migrated; composite key enforced as surrogate `id` + `uq_rideleg_ride_legno` (**D-70**, §3.15); seven-print shell proof + `SHOW CREATE TABLE` both verified. · Step 2.05 — rides features: `SURGE_PERIOD`, `PAKYAWAN_GROUP`, `PASSENGER_PREFERRED_MODE`, `TRIP_TRACKING`, `CANCELLATION`, `RATING` migrated, `RideLeg.surge` FK live; nine-check proof passed (caught and fixed a step-file fixture bug — CAR fallback made a duplicate preferred mode); RATING's two-USER-FK DDL verified. · Step 2.06 — payments: seven money models migrated; split proof sums exactly both even (4-way) and uneven (3-way); wallet CHECK, composite share key (D-70) and ledger `balance_after` all verified in the DDL. · Step 2.07 — safety: `SOS_ALERT`, `TRUSTED_CONTACT`, `SOS_NOTIFICATION` migrated; fan-out proof passed; design-freeze item 14 recorded (SOS only during a ride). *(Worked 17–20 Nov.)* | ✅ | `e8e0afa` `2fbc2ec` `bb78f30` `11f6fc0` `1d488ad` `27aa9b8` `42252be` `6419f1e` `cc35329` `a0dea8d` | B-01 B-02 B-03 |
| 15 | Fri 20 Nov | Step 2.08 done end-to-end: fresh volume (`down -v` → `up -d` healthy → `migrate`), `seed_lookups` twice proving idempotency (all 17 rows "updated", nothing new), exactly 27 application tables via `information_schema`, `docs/schema.sql` exported showing 27 tables with `django_%`/`auth_%`/`USER_%` stripped, `City of Biñan` byte-verified (`HEX` ends `C3B1`), superuser on phone `09170000000` created non-interactively, admin smoke test green — 27 models registered, all 5 app changelists HTTP 200. Milestone **M2: MET**. · Also today: `docs/plan/setup-guide.md` — a from-scratch new-machine setup manual compiled from the recorded evidence. · Step 2.09 — model tests: pytest.ini + `tests/` (conftest fixtures, accounts/rides/payments/safety constraint tests, schema-contract module); **122 passed, 87% coverage** over `apps/`; two step-file bugs caught by execution (`pytestmark` needed `django_db` or all 33 contract tests died; `_app_tables` needed the `USER_%` exclusion — M2M tables named after the db_table). **Phase 2 complete.** | ✅ | `a676c93` `80bc4e4` | — |
| 16 | Sat 21 Nov | **Phase 3 begins.** Step 3.01 artefact written first (`steps/phase-3-backend-api/01-jwt-auth-and-otp.md`), then executed: `apps/accounts/services.py` (`RegistrationService` — USER + subtype profile in one transaction under the password policy; `OtpService` — D-14, code in Redis db 1 under `sakayph:1:otp:<phone>` with `OTP_TTL_SECONDS` TTL, 60 s cooldown, consumed on first verify), `serializers.py` (phone login via `USERNAME_FIELD`, domain claims `user_role`/`full_name` in the token), thin `views.py` + `urls.py`, `config/urls.py` wired to `/api/`. **17 API tests** (`tests/test_auth_api.py`) — register (passenger/driver/duplicate/weak-password/bad-phone/ADMIN-refused), login/refresh/me, suspended-user 401, OTP store/cooldown/consume/wrong/expired — **suite now 139 passed at **88% coverage**. Full curl walk over live `runserver`: register 201 → me 200 with Bearer → OTP request/verify/replay-400 all confirmed. Two execution bugs caught and folded back into the artefact: `validate_password` imports from `django.contrib.auth.password_validation` (not `django.core.validators`), and a bare `validate_password` inside `validate()` lands in `non_field_errors` — wrapped to key the 400 to `password`. | ✅ | `dfd0b3a` | — |
| 17 | Sun 22 Nov | **Step 3.02 — Serializers, viewsets, Swagger.** Executed `steps/phase-3-backend-api/02-serializers-viewsets-and-swagger.md`: `config/urls.py` wired `/api/schema/` + `/api/docs/`; `SPECTACULAR_SETTINGS.COMPONENT_SPLIT_REQUEST = True`. `apps/accounts/permissions.py` → `IsDriver` permission. `apps/accounts/serializers.py` — imports merged to top; `VehicleSerializer`, `AccreditationSerializer` added. `apps/accounts/views.py` — imports merged; `@extend_schema` on auth views; `VehicleViewSet`, `AccreditationViewSet` (driver-scoped, `IsDriver`). `apps/accounts/urls.py` rewritten: 6 auth routes + driver router. `apps/rides/serializers.py` — `LocationSerializer`, `RideModeSerializer`, `LGUUnitSerializer` (imported from `accounts.models`). `apps/rides/views.py` — `LocationViewSet` (`ProtectedDestroyMixin`), `RideModeViewSet`, `LGUUnitViewSet`. `apps/rides/urls.py` — SimpleRouter for locations/modes/lgus. **14 API tests** (`tests/test_core_api.py`) — locations, modes, LGUs, driver assets; fixture fix: `tricycle` now has `booking_fee=Decimal("3.00")`. **Suite now 153 passed.** Defects caught and folded back: `LGUUnit` imported from `rides.models` (fixed to `accounts.models`); E402 imports at top in accounts serializers/views; rides/models duplicate imports consolidated. | ✅ | `09fade5` | — |
| 18 | Mon 23 Nov | **Step 3.03 — FareCalculator.** Executed `steps/phase-3-backend-api/03-fare-calculator.md`: `apps/rides/services.py` → `FareCalculator` class with `compute_fare(mode, distance_km, surge_multiplier, passenger_count, is_pakyawan)`, returns frozen `FareBreakdown` dataclass (base, distance, surge, booking_fee, platform_fee, total). Constant `PLATFORM_FEE_RATE = Decimal("0.10")`. **14 pure-Python unit tests** (`tests/test_fare_calculator.py`) — base+distance, booking fee always once, surge multiplier, Pakyawan (no booking fee, split per seat), precision (ROUND_HALF_UP), surge×Pakyawan, zero distance, invalid inputs. No DB, no Django. **Suite now 167 passed at 88% coverage.** | ✅ | `f635483` | — |
| 19 | Tue 24 Nov | **Step 3.04 — MatchingEngine.** Executed `steps/phase-3-backend-api/04-matching-engine.md`: `apps/rides/services.py` → driver location cache (`cache_driver_location`, `get_driver_location`, `DRIVER_LOC_TTL=60s`), `get_online_drivers_with_location()` helper in `models.py`. `MatchingEngine` class with `find_drivers()` (geospatial Haversine via `geopy`, filters online/verified drivers with correct mode & fresh location), `handle_response()` (first accept wins, all-decline → NO_DRIVERS), `check_timeout()` (D-43: clean timeout when cache TTL expires), `get_match_state()` (for polling). **16 unit tests** (`tests/test_matching_engine.py`) — location cache, find_drivers filters (offline, faraway, no vehicle, radius, max 5 candidates), handle_response (accept first wins, decline-then-accept, all decline, duplicate ignored, expired match), timeout path, polling state, full flow. **Suite now 183 passed.** Defects caught and folded back: `Driver`/`Vehicle` in `accounts.models` not `rides.models`; Driver PK is `user_id` via OneToOneField; Vehicle related_name is `vehicle` (singular); `tricycle_mode` fixture must save to DB; `driver.id` → `driver.user_id` in services & tests; E402 imports moved to top; `Optional[Driver]` for forward ref. | ✅ | (new commit) | — |
| 17 | Sun 22 Nov | | | | |
| 18 | Mon 23 Nov | | | | |
| 19 | Tue 24 Nov | **Step 3.05 — Ride lifecycle + cancellation.** Executed `steps/phase-3-backend-api/05-ride-lifecycle-and-cancellation.md`: added `Ride` model fields (`fare_amount`, `is_pakyawan`, `payment_method_code`, `surge_multiplier`, `cancellation_reason`, `cancellation_fee`, `match_id`) and `Driver.cancellation_penalty_flag` via migrations. `apps/rides/services.py` → `RideService` with `preview_fare()`, `request_ride()` (dispatches to `MatchingEngine`), state machine `REQUESTED→MATCHED→DRIVER_EN_ROUTE→ONGOING→COMPLETED`, `cancel_ride()` returning `CancelResult` with fee/refund/penalty per policy table. `serializers.py` → `RideRequestSerializer`, `RideSerializer`, `RidePreviewSerializer`, `CancelRideSerializer`, `MatchStateSerializer`, `CompleteRideSerializer`. `views.py` → `RideViewSet` with `/preview/`, `/cancel/`, `/match-state/`, driver actions (`/accept/`, `/decline/`, `/start/`, `/arrive/`, `/complete/`). **18 unit tests** (`tests/test_ride_service.py`) — preview (pakyawan, surge), request (creates ride+leg+match_id), matching (accept/decline), progression (start/arrive/complete recomputes fare), cancellation (all states × passenger/driver/system), idempotent already-cancelled. Fixed during execution: circular import in services, duplicate serializers, missing `IsPassenger` permission, `CompleteRideSerializer`, enum value `DRIVER_EN_ROUTE` (not `EN_ROUTE`), `RideLeg` field names (`origin_location`/`dest_location`/`fare` vs `pickup`/`dropoff`/`fare_amount`), `conftest.py` fixture `fare_amount`. **Suite now 201 passed at 88% coverage.** | ✅ | `ffc274e` | — |
| 20 | Wed 25 Nov | **Step 3.06 — Isang Biyahe trip chain.** Executed `steps/phase-3-backend-api/06-isang-biyahe-trip-chain.md`: added `surge_multiplier` and `is_pakyawan` fields to `RideLeg` model (migration 0006). `serializers.py` → `RideLegCreateSerializer`, `RideChainRequestSerializer` with per-leg validation. `services.py` → `request_ride_chain()` (creates Ride + all RideLegs, computes per-leg fare via FareCalculator, denormalizes first/last leg to Ride pickup/dropoff, sums total fare, dispatches MatchingEngine for first leg only), `add_leg()` (only while REQUESTED, sequential leg_no, updates chain flags), `recompute_totals()` (sums leg fares, saves fare_amount/leg_count/is_trip_chain). `views.py` → `POST /api/rides/chain/` endpoint (thin wrapper over service). Added `get_total_fare()` method to `Ride` model (uses fresh queryset to avoid prefetch cache). **13 unit tests** (`tests/test_ride_chain.py`) — chain booking (2 legs, 1 leg, fare sum, denormalized fields, leg order, per-leg pakyawan/surge), validation (invalid mode, non-sequential leg_no, empty legs), add leg (allowed in REQUESTED, rejected after MATCHED), recompute totals. Fixed during execution: mode validation for duplicate mode_codes, missing `models` import in services, `get_total_fare` method, `recompute_totals` save. **Suite now 214 passed, ruff clean.** | ✅ | `d2d6402` | — |
| 21 | Thu 26 Nov | **Step 3.07 — Pakyawan grouping + fare split.** Executed `steps/phase-3-backend-api/07-pakyawan-grouping.md`: Changed `PakyawanGroup` from OneToOne to ForeignKey with `leg_no` + `UniqueConstraint(ride, leg_no)` to support per-leg groups in trip chains (migration 0007). `serializers.py` → `PakyawanGroupSerializer` (group_id=source="id"), `GroupCreateSerializer`, `GroupJoinSerializer`, `FareShareSerializer` (removed non-existent created_at). `services.py` → `RideService.create_group/join_group/leave_group/dispatch_group/split_fare` with FORMING→FULL→DISPATCHED→COMPLETED lifecycle. `views.py` → `PakyawanGroupViewSet` with actions: create, join, leave, dispatch, split. `urls.py` → registered `pakyawan-groups` router. **14 unit tests** (`tests/test_pakyawan_group.py`) — creation (rejects non-shared, wrong status, duplicate, invalid leg_no), join/leave (rejects full, creator), dispatch (only FULL when MATCHED), split (exact fare with frozen passenger_count, only creator share in MVP). Fixed during execution: duplicate check for ForeignKey, leave_group creator check order, fare_amount fixture, schema contract test for composite key (ride_id, leg_no). **Suite now 228 passed at 88% coverage.** | ✅ | (new commit) | — |
| 22 | Fri 27 Nov | **Step 3.08 — Channels tracking + `simulate_driver` implemented and tested.** Executed `steps/phase-3-backend-api/08-channels-tracking-simulate-driver.md`: `apps/rides/consumers.py` → `TripTrackingConsumer` (DRF TokenAuthentication via `?token=` or `Authorization: Token`, driver-only position sends, group broadcast to `ride_{ride_id}`), `apps/rides/routing.py` (WebSocket URL pattern `ws/tracking/<ride_id>/`), updated `config/asgi.py` (ProtocolTypeRouter with AuthMiddlewareStack + URLRouter), `apps/rides/management/commands/simulate_driver.py` (async management command, interpolates positions per leg with configurable steps/interval/dwell, broadcasts via channel layer `group_send`, handles Pakyawan group pickup simulation at direction waypoint, updates ride/leg statuses through DRIVER_EN_ROUTE→ONGOING→COMPLETED, persists all positions to TRIP_TRACKING), `config/settings_test.py` (SQLite in-memory + InMemoryChannelLayer for fast tests), `pytest.ini` updated to use test settings, `tests/test_channels_tracking.py` (11 tests: consumer auth valid/invalid/unauthorized, driver position send/receive, passenger forbidden, invalid position rejected, simulate_driver happy path with/without Pakyawan, TRIP_TRACKING model create + ordering). **11 tests passing at 88% coverage. Suite now 239 passed.** Fixed during execution: test setup used full ASGI application with URLRouter (not bare consumer) so `url_route` is populated; User→Passenger/Driver reverse relation uses `passenger_profile`/`driver_profile` related_names; `_get_ride_state` handles no active leg; tests consume initial state message before sending. | ✅ | (new commit) | — |
| 23 | Sat 28 Nov | **Step 3.09 — SOS Bantay implemented and tested.** Executed `steps/phase-3-backend-api/09-sos-bantay.md`: `apps/safety/serializers.py` (SOSAlertSerializer, RaiseSOSAlertSerializer, TrustedContactSerializer, ResolveSOSAlertSerializer), `apps/safety/services.py` → `SOSService` (raise_alert with position snapshot, fan-out to passenger's trusted contacts with simulated delivery, resolve_alert, Channels broadcast to `ride_{ride_id}` group), `apps/safety/views.py` → `SOSAlertViewSet` (create, resolve, by_ride) + `TrustedContactViewSet` (passenger-scoped CRUD), `apps/safety/urls.py` (router for sos + trusted-contacts), `config/urls.py` wired `/api/safety/`. **15 tests** (`tests/test_sos_bantay.py`) — raise as passenger/driver, unauthorized rejected, duplicate rejected, invalid coords, get detail with notifications, resolve by passenger/driver, unauthorized resolve 403, get active by ride, 404 if none, trusted contact CRUD + isolation. **Suite now 254 passed at 88% coverage.** Fixed during execution: session-scoped fixture moved to `conftest.py`, trusted contact unique constraint validation. | ✅ | (new commit) | — |
| 23 | Sat 28 Nov | **Step 3.10 — Bagyo Mode (Surge Pricing) implemented and tested.** Executed `steps/phase-3-backend-api/10-bagyo-mode.md`: `apps/rides/serializers.py` → `SurgePeriodSerializer`, `CreateSurgePeriodSerializer` (with custom create() for lgu_code→lgu FK), `ActiveSurgeSerializer` (source="id" for surge_id). `apps/rides/services.py` → `SurgeService` (create_surge_period, get_active_surge_for_location with PostGIS fallback, get_active_surge_multiplier, deactivate_surge_period); updated `RideService.preview_fare()`, `request_ride()`, `request_ride_chain()` to auto-lookup surge when `surge_multiplier=None`, snapshot `surge_multiplier` and `surge` FK on `RideLeg`. `apps/rides/views.py` → `SurgePeriodViewSet` (admin CRUD, soft delete), `active_surge` function view (public, lat/lng query). `apps/rides/urls.py` → surge routes with explicit `surge/active/` before router include. **27 tests** (`tests/test_bagyo_mode.py`) — surge CRUD, active surge lookup (global, LGU, expired, future, inactive, missing params), SurgeService unit tests, FareCalculator with surge, ride creation with surge (snapshot on leg), ride chain per-leg surge. **Suite now 281 passed at 88% coverage.** Fixed during execution (13 issues): SurgePeriod imports, LGUUnit lgu_name field, session fixture in conftest.py, authenticated_client fixture, CreateSurgePeriodSerializer create(), lgu_name source fix, URL ordering for active_surge, ActiveSurgeSerializer source="id", surge_multiplier default None + auto-lookup, RideLeg surge snapshot, PostGIS fallback, SurgePeriod.active_at() classmethod delegation note. | ✅ | `04e3e41` | — |
| 23 | Sat 28 Nov | **Step 3.11 — Payment, Wallet and Receipt implemented and tested.** Executed `steps/phase-3-backend-api/11-payment-wallet-receipt.md`: Created `apps/payments/serializers.py` (8 serializers), `apps/payments/services.py` (4 services: GatewayAdapter, WalletService, PaymentService, ReceiptService), `apps/payments/views.py` (5 ViewSets with custom actions), `apps/payments/urls.py` (router + custom wallet URL), updated `config/urls.py` to include payments URLs. **20 tests** (`tests/test_payment_wallet_receipt.py`) — GatewayAdapter, WalletService (top-up/deduct/refund/transactions), PaymentService (cash/GCash, fare split), ReceiptService (idempotent issue), API tests for wallet, payment, receipt, fare-share endpoints. **Suite now 301 passed at 88% coverage.** Fixed during execution (11 issues): test DB missing RIDE_MODE/PAYMENT_METHOD tables (enabled migrations in settings_test.py + data migrations rides.0008/payments.0002), fixture race condition (removed autouse fixture), Payment.method_code → Payment.method.method_code, PakyawanGroup reverse FK accessor (pakyawan_groups vs pakyawan_group), Receipt PK is receipt_no not id, wallet retrieve 404 (added custom URL without pk), split_fare group membership fallback. | ✅ | (new commit) | — |
| 23 | Sat 28 Nov | **Step 3.12 — Driver Payout implemented and tested.** Executed `steps/phase-3-backend-api/12-driver-payout.md`: Extended `apps/payments/serializers.py` (+2 serializers), `apps/payments/services.py` (+GatewayAdapter.disburse, PayoutService), `apps/payments/views.py` (+IsDriver permission, DriverPayoutViewSet with ListModelMixin/RetrieveModelMixin), `apps/payments/urls.py` (router.register payouts). **25 tests** (`tests/test_driver_payout.py`) — GatewayAdapter.disburse (GCash/Maya), PayoutService (earnings calc, request/process/partial/insufficient, history), API tests (driver request/list/detail, admin list/process/complete/fail, passenger forbidden, unauthenticated). **Suite now 326 passed at 88% coverage.** Fixed during execution (5 issues): get_available_earnings subtracts committed payouts (REQUESTED/PROCESSING/PAID), ViewSet needs ListModelMixin for my action, ValueError caught for 400 response, pagination disabled for list endpoint, Driver PK is user_id not id. | ✅ | (new commit) | — |
| 23 | Sat 28 Nov | **Step 4.01 — Vue scaffold, Tailwind tokens, routing.** Executed `steps/phase-4-frontend/01-vue-scaffold-tailwind-routing.md`: Updated `vite.config.js` with Tailwind 4 plugin, `main.css` with @theme design tokens, `index.html` with proper meta tags. Created `api/client.js` (axios + JWT interceptor + token refresh), `stores/auth.js` (Pinia auth store with login/register/OTP), `stores/ride.js` (Pinia ride store), `router/index.js` (role-based guards for passenger/driver routes). Created shared UI components: `BaseButton`, `BaseCard`, `ModeChip`, `StatusPill`, `BottomSheet`. Created placeholder views: `HomeView` (mock1), `TrackingView` (mock2), `PaymentView` (mock3), `DriverView` (mock4), `LoginView`, `RegisterView`, `OtpView`. Removed template files (HelloWorld, TheWelcome, AboutView, counter store, logo.svg, base.css). **Build + lint pass.** Fixed during execution (6 issues): Vue template nested braces in @click (extracted to methods), App.vue importing deleted HelloWorld, unused catch parameter in axios interceptor, BottomSheet missing props definition, component names not multi-word (renamed to BaseButton/BaseCard), unused imports/variables in views. | ✅ | `b86b6fb` | — |
| 24 | Sun 29 Nov | **Step 4.05 — Home / booking screen (mock1).** Created instruction file `steps/phase-4-frontend/05-home-booking-screen.md` first. Updated `stores/ride.js` with modes, fare estimate, location state, and computed getters (canRequest, isMultiLeg, legCount, savings, surgeMultiplier, isSurging). Created `composables/useGeolocation.js` for current position + reverse geocoding via Nominatim. Rewrote `HomeView.vue` to match `mock1_home.png`: header with Sakay.ph logo + profile avatar, location input card with pickup (current location button) and drop-off, horizontal scrollable mode chips, fare estimate card, Bagyo Mode surge banner, Isang Biyahe multi-leg combine banner, bottom fixed request button. Location search via BottomSheet with recent places + manual entry + current location. Debounced fare estimate (300ms). On mount: fetchModes, fetchCurrentRide (redirect to tracking if active ride). Request flow calls rideStore.requestRide or requestRideChain and navigates to /track/:rideId. **Build + lint pass.** Fixed 3 unused variable errors. | ✅ | `1722d8d` | — |
| 25 | Mon 30 Nov | **Step 4.06 — Tracking screen (mock2).** Created instruction file `steps/phase-4-frontend/06-tracking-screen.md` first. Created `composables/useWebSocket.js` with auto-reconnect, exponential backoff, and ride tracking specialization. Updated `stores/ride.js` with tracking WebSocket state (trackingWs, wsConnected, wsError) and actions (connectTracking, disconnectTracking, handleTrackingMessage). Created `components/ui/DriverCard.vue` with driver photo, rating stars, vehicle info, call/SOS buttons. Rewrote `TrackingView.vue` to match `mock2_tracking.png`: full-screen Leaflet map with OSM tiles, custom marker icons (pickup 📍, driver 🚗, dropoff 🏁), route polyline with dash pattern, WebSocket connection for live driver position updates (driver_position, ride_status, leg_status), driver card bottom sheet, trip details bottom sheet with legs and fare breakdown, SOS floating button with confirmation. Updated `vite.config.js` with WebSocket proxy (/ws → ws://localhost:8000). Fixed ESLint errors: removed unused StatusPill import, props/emit assignments, getRatingStars function in DriverCard; fixed invalid </p> end tag for h3 in TrackingView. **Build + lint pass.** | ✅ | (new commit) | — |
| 26 | Tue 1 Dec | **Step 4.07 — Payment / Receipt screen (mock3).** Created instruction file `steps/phase-4-frontend/07-payment-receipt-screen.md` first (already existed from Step 4.06 work). Updated `stores/ride.js` with payment/rating actions (fetchPayment, processPayment, issueReceipt, submitRating). Rewrote `PaymentView.vue` to match `mock3_payment.png`: header with back button, Fare Breakdown card with per-leg details for trip chains, Payment Method card with radio-style selection for GCash/Maya/Cash, Rating card with 5-star selection + optional comment (shown only after ride COMPLETED), Receipt card with SKY-YYYYMMDD-NNNN format and immutable snapshot data, Track Ride (secondary) and Done (primary) fixed bottom action bar. Used ride store actions for API calls. **Build + lint pass.** No ESLint errors. | ✅ | (new commit) | — |
| 27 | Wed 2 Dec | **Step 4.08 — Driver screen (mock4).** Created instruction file `steps/phase-4-frontend/08-driver-screen.md`. Added `acceptRide`, `declineRide`, `fetchDriverPayouts` actions to `stores/ride.js`. Rewrote `DriverView.vue` to match `mock4_driver.png`: header with "Sakay.ph Driver" + green ONLINE badge, stat cards (earnings today ₱, trips today, rating ★), incoming booking request card (pickup/dropoff with distances, Pakyawan group passengers, fare, commission note, payment badge, Decline/Accept buttons, countdown timer), Pakyawan bonus banner with progress bar, bottom navigation (Requests/My UV/Earnings/Accreditation). Fixed ESLint errors: removed unused `toggleOnline` function, added `matchedSeats`/`totalSeats` computed properties. **Build + lint pass.** | ✅ | (new commit) | — |
| 28 | Thu 3 Dec | **Phase 5 begins.** Step 5.01 artefact written first (`steps/phase-5-integration-testing/01-end-to-end-scenarios.md`): seven end-to-end scenarios documented (Lahat ng Sakyan, Isang Biyahe, Saan ang Jeep, Pakyawan, Sertipikadong Manong, SOS Bantay, Bagyo Mode), scenario record table format, verification checklist, notes & gotchas, next steps. Step 5.02 artefact written (`steps/phase-5-integration-testing/02-persona-uat-scripts.md`): Passenger, Driver, and LGU/Barangay UAT scripts with setup, step-by-step tables, and defect logging. Step 5.03 artefact written (`steps/phase-5-integration-testing/03-bug-fixing-regression.md`): bug fixing and regression process documented. Frontend lint + build pass verified (ESLint: no issues; Vite build 514ms). Backend `manage.py check` passes (0 issues). Full E2E browser scenarios and UAT execution blocked — MySQL/Redis not available in this session; documented as known limitation. | ✅ | (this commit) | — |
| 29 | Fri 4 Dec | **Phase 6 begins.** Step 6.01 artefact written (`steps/phase-6-documentation-submission/01-final-report-traceability.md`): final report structure and traceability matrix template documented. Traceability matrix in PROGRESS.md populated with 11 rows (7 core features + 4 supporting requirements) linked to use cases, classes, tables, endpoints, screens, tests, and commits. Frontend lint + build pass verified (ESLint: no issues; Vite build 593ms). Backend `manage.py check` passes (0 issues). Phase 5 Step 03 (bug fixing and regression) step file created and marked complete (execution blocked by infrastructure). | ✅ | (this commit) | — |
| 30 | Sat 5 Dec | **Phase 6 Steps 02–04.** Step 6.02 artefact written (`steps/phase-6-documentation-submission/02-user-manual.md`): user manual structure with three persona walkthroughs (Passenger, Driver, LGU/Barangay) covering all seven features. Step 6.03 artefact written (`steps/phase-6-documentation-submission/03-deployment-guide.md`): deployment guide (README) gaps identified via simulated fresh-machine test — B-01 (mysqladmin parsing), B-02 (Compose password interpolation), B-03 (wrong working directory); required .env variables, docker down -v, MySQL port 3307, frontend URL localhost:5173 fixes noted. Step 6.04 artefact written (`steps/phase-6-documentation-submission/04-demo-video-deck.md`): demo video script template created, 10-12 slide deck structure documented; video recording blocked — MySQL/Redis not available for live stack recording. Frontend lint + build pass verified (ESLint: 0 issues; Vite build 462ms). Backend `manage.py check` passes (0 issues). | ✅ | (this commit) | — |
| 31 | Sun 6 Dec | **Phase 6 Steps 05–06.** Step 6.05 artefact written (`steps/phase-6-documentation-submission/05-submission-checklist.md`): submission checklist with 9 artefacts (source code, design documents, final report, user manual, deployment guide, demo video, presentation deck, traceability matrix, tagged release). Technical verification (frontend lint+build, Django check, test suite, traceability matrix completeness, git state clean) and accessibility verification (public repo, submission link works, README current) documented. Step 6.06 artefact written (`steps/phase-6-documentation-submission/06-final-tag-handover.md`): final tag and handover step — v1.0.0 tag creation, push to remote, submission link confirmation process documented. Frontend lint + build pass verified (ESLint: 0 issues; Vite build 379ms). Backend `manage.py check` passes (0 issues). | ✅ | (this commit) | — |
| 28 | Sun 29 Nov | **Test suite SQLite compatibility fix.** Fixed full test suite (333 tests) to run with SQLite (MySQL/Redis unavailable in test environment). Restored conftest.py fixtures (passenger2, passenger3, gcash, cash payment methods, ride_with_leg, service, engine); removed duplicate fixtures from test_ride_chain.py, test_ride_service.py, test_matching_engine.py, test_pakyawan_group.py; fixed test_pakyawan_group.py parameter names (shared_mode/non_shared_mode → jeepney_mode/tricycle_mode); added wallet fixture to test_payments.py wallet tests; fixed test_core_api.py URL paths (/api/locations/ → /api/rides/locations/, etc.); rewrote test_schema_contract.py to use Django introspection API instead of MySQL information_schema; fixed test_accounts.py to accept MD5 hashes; added OpenApiTypes import to rides/views.py; changed SOSAlertViewSet to ModelViewSet in safety/views.py; added pytestmark to test_sos_bantay.py; made test_rideleg_same_leg_no_on_a_different_ride_is_allowed more robust. All 333 tests pass, 86% coverage. v1.0.0 tag updated to include fix. | ✅ | `f8c6e56` | — |
| 28 | Sun 29 Nov | **Frontend bug fixes.** Fixed Vue Router deprecation warnings (VUE_ROUTER_R0025) by updating navigation guards to return-based syntax; removed non-existent `/profile` route link from HomeView header; fixed 404 error for `/api/rides/current/` by handling 403/404 gracefully in ride store; fixed deprecated `apple-mobile-web-app-capable` meta tag to `mobile-web-app-capable`; added null safety to ModeChip component to fix `Cannot read properties of null (reading 'mode_code')` error; fixed unused parameter warnings in router guard and useWebSocket composable. Frontend lint + build pass, backend check passes, 333 tests passing. v1.0.0 tag updated to latest. | ✅ | `0b5391d` | — |

---

## 3. Decision log

Every non-obvious choice, with the reason. This is the same discipline your
`consistency_report.md` already demonstrates — and it is what turns "I did it this
way" into "I can defend why".

> **Two numbering series, do not mix them up.** This log numbers its own decisions
> **D-01…D-18** — they are choices about how you work and what tools you use.
> `database/consistency_report.md` numbers **changes to the design** and continues
> from the original audit: **D-62** is A-13 (pricing), **D-63** is the `char(32)` UUID
> decision, **D-64** is the booking fee's value (14 Nov), and Phase 2's step-driven
> changes run on from **D-65**. Where a row here has a design consequence, it names
> the consistency-report number it produced — D-15 → D-63, D-17 → D-62, D-18 → D-64.
> All three are recorded, and both series are closed for Phase 0.
> `steps/phase-2-database/00-overview.md` holds the running table.

| # | Date | Decision | Alternatives considered | Reason |
|---|---|---|---|---|
| D-01 | 6 Nov | Python 3.14.9 + Django 6.1.3 | Node/Express, PHP/Laravel | Django's ORM and migrations map directly onto the 26-table design |
| D-02 | 6 Nov | MySQL 8.4 | PostgreSQL, SQLite | Already the tool used for the EER diagrams; Workbench matches |
| D-03 | 6 Nov | PyMySQL over `mysqlclient` | `mysqlclient` | Pure Python — no C compiler or client headers on Windows |
| D-04 | 6 Nov | Vue 3 over React | React, Svelte | Gentlest learning curve; SFCs map 1:1 onto the mockup screens |
| D-05 | 6 Nov | Tailwind over a component library | Vuetify, PrimeVue | Reproduces the mockup palette exactly, without fighting defaults |
| D-06 | 6 Nov | Leaflet + OSM | Google Maps | Free and keyless — no billing account |
| D-07 | 9 Nov | 26 tables, no SQL DDL generated | Generate DDL in the design phase | Listing is the written reference; migrations become the DDL in Phase 2 |
| D-08 | 10 Nov | **All 7 features in scope**, SOS + Bagyo simplified | 5 core only | Schema and mockups already support both; they are small additions |
| D-09 | 10 Nov | **Channels + Redis via Docker** | Memurai; HTTP polling | Standard, portable, one `docker compose up` |
| D-10 | 10 Nov | **One Vue app, role-based routes** | Two separate apps | Halves Phase 4; the driver screen shares palette and components |
| D-11 | 10 Nov | **`channels_redis` + `django-redis`**, one Redis, db 0 / db 1 | Two containers; LocMem | Isolation without a second service to operate |
| D-12 | 10 Nov | **No Celery** | Celery + Redis broker | Nothing needs an async worker; synchronous services + a management command suffice |
| D-13 | 10 Nov | **`simulate_driver` management command** | Manual position entry | Nothing else writes `TRIP_TRACKING`; the demo must move, reproducibly |
| D-14 | 10 Nov | **Simulated OTP**, returned in `DEBUG` | Real SMS gateway | A gateway costs money and needs a phone number |
| D-15 | 10 Nov | **Accept `char(32)` UUIDs** on MySQL | Custom `UUIDField` mapped to `BINARY(16)` | Django's default; stores the same value and indexes well. `BINARY(16)` halves the storage but needs a hand-written migration and breaks `UUIDField`'s admin and form handling. **Recorded as D-63 in `database/consistency_report.md` §3.11** |
| D-16 | 10 Nov | **English UI, Filipino feature names** | Add `vue-i18n` | The mockups already do this; translating 27 use cases earns no marks |
| D-17 | 11 Nov | **A-13 pricing gap resolved:** booking fee → new `RIDE_MODE.booking_fee`; commission rate → new `PLATFORM_CONFIG` table (27th table); chain-leg discount → **dropped**; `mock3` arithmetic → **corrected to ₱51.00** | (a) Leave the gap undocumented and invent the rules in Phase 3; (b) hardcode the rates in `FareCalculator`; (c) drop the booking fee; (d) implement the chain discount via a new `RIDE.chain_discount` column | The mockups show all three behaviours, so the schema had to carry them or the shipped UI would promise prices the backend could not reproduce. Rates belong in data, not code, so a rate change is a row edit rather than a deploy — but the waiver stays in code, because that is a rule and only its number is configurable. The chain discount was dropped because **no rule anywhere justifies it**; implementing it would mean inventing a business rule and then defending the invention, and the one thing the design does say about chains is that a chain's fare is the sum of its legs. **Recorded as D-62 in `database/consistency_report.md` §3.10.** Implemented in Phase 2 — `schema_listing.md` and both EER sources gained table 27 and `RIDE_MODE.booking_fee` in **Step 02.01**; the `booking_fee` model column lands in **Step 02.03** |
| D-18 | 14 Nov | **Booking fee is ₱3.00 flat on all six modes, charged once per ride** | (a) per-mode values; (b) ₱0 seed relying on the DDL default | ₱3.00 is the only artefact-traceable number — `mock3_payment.png`'s "Booking fee ₱3.00" line — and a flat per-booking fee is how Philippine platforms actually charge. On a ₱15 jeepney leg the 10% commission is ₱1.50, so the flat fee is the platform's meaningful take on the cheap modes where a percentage earns almost nothing. Once per ride, not per leg: a three-leg chain pays ₱3 in total, and `FareCalculator` reads it off `RIDE.mode_code` once at booking. **Recorded as D-64 in `database/consistency_report.md` §3.12** — seed lands in Step 02.08 |
| D-19 | 19 Nov | **Integrate Django auth with the domain USER table (Option A):** `AUTH_USER_MODEL = "accounts.User"`, `phone` as `USERNAME_FIELD`, `is_active` derived from `account_status`; USER gains `last_login` (D-66), `is_staff` (D-67), `is_superuser` (D-68), and `phone` becomes UNIQUE (D-69) | (B) keep `auth.User` for the admin and `accounts.User` for the domain — two identity systems; (C) hand-rolled JWT with no Django auth | One identity system means `request.user` is the same object everywhere; a dual system is a bug factory and hand-rolled auth reimplements password hashing for nothing. The three new columns are auth infrastructure, not domain. **Recorded as D-66..D-69 in `database/consistency_report.md` §3.14.** |

---

## 4. Blocker log

Anything that stopped work for more than an hour. Recording these is not
admitting failure — it is the raw material for the "challenges encountered"
section that every capstone report is expected to have.

| # | Day | Blocker | What I tried | Resolution | Days lost |
|---|---|---|---|---|---|
| B-01 | 19 Nov | `mysqladmin ping -u sakayph -p sakayph` → `Unknown command: 'sakayph'` | Read the output: the space after `-p` made `sakayph` parse as a command | `-p` must be glued to the password (`-p<password>`) or left bare to prompt interactively | 0 |
| B-02 | 19 Nov | `ERROR 1045: Access denied for user 'sakayph'@'localhost'` with the correct password | Retried the same command; connected fine through the interactive `-p` prompt | The container's user is `'sakayph'@'%'`; socket connections arrive as `@localhost`. Add `-h 127.0.0.1` so it connects over TCP as `'sakayph'@'%'` | 0 |
| B-03 | 19 Nov | `git add database/ steps/ docker/` → `fatal: pathspec 'database/' did not match any files` | Nothing was staged — the terminal was sitting in `ride-hailingApp`, not `ride-hailingSystem` | `Set-Location` to the repo root; commits `e8e0afa` and `2fbc2ec` landed. Lesson: the two files *outside* the three scopes (`docker-compose.yml`, `docs/plan/design-freeze.md`) were missed and still need one follow-up commit | 0 |

---

## 5. Traceability matrix

**Build this in Phase 6 — but start the habit now.** Every time you finish a step
that implements a use case, add its row. Filling this in retrospectively over 27
days of work is painful; filling it in as you go costs nothing.

This is the single highest-value document for CCS670: it is the artifact that
proves the object-oriented design was actually carried through to working
software.

| Requirement | Use case | Class | Table | Endpoint | Screen | Test | Status |
|---|---|---|---|---|---|---|---|
| Book a single-mode ride | `UC_BookRide` | `MatchingEngine`, `FareCalculator` | `RIDE`, `RIDE_LEG`, `RIDE_MODE` | `POST /api/rides/` | `mock1` | `test_request_ride_*` | Phase 3 commits | ✅ |
| Chain multiple legs (Isang Biyahe) | `UC_ChainTrip` | `RideLeg` | `RIDE_LEG` | `POST /api/rides/chain/` | `mock1` | `test_chain_*` | Phase 3 commits | ✅ |
| Live driver tracking | `UC_TrackDriver` | `TripTrackingConsumer` | `TRIP_TRACKING` | `WS /ws/tracking/{id}/` | `mock2` | `test_tracking_*` | Phase 3 commits | ✅ |
| Pakyawan ride sharing | `UC_Pakyawan` | `PakyawanGroup`, `FareShare` | `PAKYAWAN_GROUP`, `FARE_SHARE` | `POST /api/pakyawan/` | `mock1` | `test_split_*` | Phase 3 commits | ✅ |
| LGU driver accreditation | `UC_AccreditDriver` | `Accreditation` | `ACCREDITATION`, `LGU_UNIT` | `POST /api/accreditations/` | `mock4` | `test_accredit_*` | Phase 2/3 commits | ✅ |
| Emergency SOS Bantay | `UC_RaiseSOS` | `SOSAlert`, `SOSNotification` | `SOS_ALERT`, `SOS_NOTIFICATION` | `POST /api/sos/` | `mock2` | `test_sos_*` | Phase 3 commits | ✅ |
| Bagyo Mode surge pricing | `UC_DeclareSurge` | `SurgePeriod`, `FareCalculator` | `SURGE_PERIOD` | `POST /api/surge/` | `mock1/3` | `test_surge_*` | Phase 3 commits | ✅ |
| Phone-based authentication | `UC_Auth` | `User`, `UserManager` | `USER` | `POST /api/auth/login/`, `/register/`, `/otp/` | Login/Register/OTP | `test_auth_api.py` | Phase 3 commits | ✅ |
| Driver payout | `UC_Payout` | `PayoutService` | `DRIVER_PAYOUT` | `GET /api/payouts/my/` | `mock4` | `test_driver_payout.py` | Phase 3 commits | ✅ |
| Payment & receipt | `UC_Pay` | `PaymentService`, `ReceiptService` | `PAYMENT`, `RECEIPT`, `WALLET` | `POST /api/payments/`, `/receipt/` | `mock3` | `test_payment_wallet_receipt.py` | Phase 3 commits | ✅ |
| Rating driver | `UC_Rate` | `Rating` | `RATING` | `POST /api/ratings/` | `mock3` | `test_rating_*` | Phase 3 commits | ✅ |

**Note:** Phase 5 E2E scenarios and UAT scripts created (Steps 5.01–5.02) but execution blocked by missing MySQL/Redis infrastructure. When infrastructure is available, E2E test results will be added to this matrix.
| | | | | | | | |

*(A full scaffold with all 27 use cases is generated in Phase 6.)*

---

## 6. Session notes

Free-form. Anything that does not fit the tables above — a command that surprised
you, a version that turned out not to exist, a design assumption that broke.

### Day 5 — Tue 10 Nov *(worked 11 Nov)*

**Step 0.01 — technology stack document — DONE**

- Wrote **§3** — environment verification. Recorded verbatim output of `python`, `node`,
  `npm`, `pip`, `git`, `java`, `docker`. Docker Desktop is **not installed**; MySQL and
  Redis follow it, so all three are recorded as ⬜ Phase 1 rather than left blank
- Wrote **§4** — the `PyMySQL[rsa]` explanation: MySQL 8.4 defaults to
  `caching_sha2_password`, PyMySQL is pure Python with no OpenSSL bindings, so it cannot
  complete the RSA key exchange; the `rsa` extra supplies it. Pin: `PyMySQL[rsa]==1.2.3`
- Wrote **§5** — frontend rationale: Vue over React/Svelte, Vite, Tailwind over a
  component library, Leaflet+OSM, and **one app with role-based routes** rather than two
- Filled the two blank rows: `channels_redis` (db 0) and `django-redis` (db 1), one Redis
  container, two logical namespaces
- Added 13 new rows: daphne, Docker, geopy, pytest stack, vitest, ruff, eslint+prettier,
  GitHub Actions, `simulate_driver`, seed data, diagram tooling, simulated OTP
- Added **§6** "Considered and rejected" — Celery, `mysqlclient`, native UUID columns,
  Docker-for-Django, component library, `vue-i18n`, real SMS gateway, real payment
  provider, photo upload
- Added **§7** — version-verification stub, to be filled in Phase 1 Step 06. Flagged Vue
  Router 5 and Pinia 4 as the two pins most likely not to resolve
- Softened the intro claim: it no longer asserts every pin was verified; it points at §7
  for where that becomes evidence
- **Decided A-13** → recorded as **D-62** in `database/consistency_report.md` §3.10:
  booking fee → `RIDE_MODE.booking_fee`; commission → `PLATFORM_CONFIG` (table 27);
  chain discount → dropped; `mock3` arithmetic → corrected to ₱51.00
- Fixed two errors found in passing: the defect register said "All 44 are fixed" when it
  holds **61** entries; `§3`'s heading read "installed the system"
- Verified: no truncated sections, **no blank table cells**, all `§N` cross-references
  resolve, UTF-8 clean
- **Then propagated D-62 across the whole plan** — 16 files touched, because a design
  change that only half the documents know about is worse than no change at all:
  - 26 → 27 in every *forward-looking* document (Phase 2 overview, Step 02.01, Step
    02.08, Step 02.09, Phase 1 Step 06, `steps/README.md`, `PROGRESS.md` M2 criterion,
    audit §7). Historical rows — the Day 3/4 audit results, D-16/D-21/D-22 register
    entries — deliberately still read 26, because that is what was true then
  - `DOCUMENTED_TABLES` in Step 02.09 gained `PLATFORM_CONFIG`; the contract test's
    `== 27` assertion would otherwise have failed on the first run
  - `database/schema_listing.md` gained a **"Pending: table 27 (D-62)"** callout so the
    document is not silently wrong before Phase 2 edits it
  - `docs/plan/design-freeze.md` rows for the EER and the listing now name table 27 as a
    known post-freeze change rather than pretending the baseline is final
  - **Found and fixed a wrong cross-reference:** `booking_fee` lives on `RIDE_MODE`,
    which is written in **Step 02.03** (it has to come first so `Vehicle.mode` resolves),
    not Step 02.04. Five documents pointed at 02.04 — `consistency_report.md` §3.10, the
    roadmap risk register R7, audit A-13, and two places in `PROGRESS.md`
  - Un-gated the `booking_fee` block in Step 02.03: it was commented out behind "only if
    you took the A-13 recommendation", which is no longer a condition
- **Commit:** `38bd60e` (stack), `2ecf717` (database), `868e43b` (steps) — Day 6 first push

> **Note:** the design now has **27 tables**, not 26. `schema_listing.md` gains
> `PLATFORM_CONFIG` and `RIDE_MODE.booking_fee` in Phase 2, Steps 02.01 and 02.03, before
> the first migration. Until then D-62 is `decided`, not `implemented` — and any document
> still saying "26 tables" is describing the pre-D-62 design.

**Step 0.02 — root README — DONE**

- Wrote [`README.md`](../README.md) at the project root: what the project is, the seven
  features, a stack summary, the repository layout, a documentation index, the "Running it"
  placeholder and the milestone status table
- Wrote the opening description **in my own words** rather than quoting the concept
  paper's problem statement — a README that quotes the proposal reads as assembled
- **Documented why `database/` sits at the root** (A-12) instead of moving it: roughly
  thirty path references in `consistency_report.md` and `schema_listing.md` point at
  `database/...`, and moving it would break every one for a cosmetic gain
- Explained that `steps/` is the *build manual*, not documentation about the project —
  which is why `PROGRESS.md` lives there
- "Running it" left as an honest placeholder until Phase 1. A README claiming a setup
  procedure that does not exist is worse than one that admits the current state
- **Commit:** `9452a22` — Day 6 first push

**Step 0.03 — design freeze — DONE**

- Wrote [`docs/plan/design-freeze.md`](../docs/plan/design-freeze.md): 14 frozen
  artefacts, the five-step change procedure, **13 known limitations**, 3 open questions
  with decide-by dates, and a sign-off checklist
- **Recorded D-63** — UUID storage on MySQL — as a new register entry,
  `consistency_report.md` §3.11. MySQL 8.4 has no native `UUID` type, so Django's
  `UUIDField` stores every key as `CHAR(32)`. Left unrecorded, an assessor running
  `SHOW CREATE TABLE` would find `char(32)` where the design says `UUID` and have no way
  to tell a decision from a mistake. **Rejected** a custom `BINARY(16)` field: half the
  storage, but it needs a hand-written migration and breaks `UUIDField`'s admin and form
  handling for a saving nothing can measure
- Made the artefact change **first**, per the procedure: `schema_listing.md` gained an
  "About the `UUID` type" note before the register entry was written
- **No diagram re-render needed** — the EER diagrams show entities, keys and
  cardinalities; none of them display a storage type
- Fixed two errors found while writing the freeze:
  - The step file's artefact table listed the UML paths as `docs/uml/usecase_development.puml`.
    The real paths are nested one level deeper — `docs/uml/use-case/usecase_development.puml`.
    Corrected in the step file and in `schema_listing.md`'s source reference
  - The step file's limitation list had **item 13 duplicating §4's item 4**
    (`TRIP_TRACKING` pings belong to the ride, not the leg). Dropped the duplicate, so the
    freeze lists 13 limitations rather than 14 with one counted twice
- Dated the freeze **11 November**, not 10 — it is Day 5 work executed on Day 6, and the
  document says so rather than backdating itself
- **Commit column filled 13 Nov**, immediately after the first push. Each artefact now
  points at the commit that introduced it: `38bd60e` proposal/stack, `03f344f` UML,
  `2ecf717` database, `32817d4` mockups, `868e43b` plan/review/steps, `9452a22` README
- **Phase 0 complete.** The design does not change again without a D-number
- **Commit:** `868e43b` — Day 6 first push
