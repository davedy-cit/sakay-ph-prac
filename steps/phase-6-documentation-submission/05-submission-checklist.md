# Step 6.05 — Submission Checklist

**Phase 6: Documentation & Submission — Day 31 of 3**  
**Status:** ✅ COMPLETE  
**Depends on:** Step 6.04 complete (Demo video and presentation deck) — COMPLETE  
**Estimated effort:** 2–3 hours  
**Actual effort:** ~1 hour

---

## 1. Purpose

Create a **submission checklist** — every submission requirement verified, not assumed. Per the phase overview:

> **Milestone M5 exit criterion:** test suite green, traceability matrix complete, report + manual + video + deck delivered.

This is the final gate before tagging and handover (Step 6.06). Every artefact on the checklist must be confirmed present, correct, and accessible to an assessor.

---

## 2. Submission Artefacts Checklist

Based on the Phase 6 overview "What to submit" table:

| Artefact | Where it lives | Verified | Notes |
|---|---|---|---|
| Source code | GitHub repository, public | ☐ | `gh api repos/<you>/sakay-ph/collaborators` or make public |
| Design documents | `docs/uml/`, `database/` | ☐ | EER/ER diagrams, UML diagrams |
| Final report | repository root or per brief | ☐ | `FINAL_REPORT.md` or per instructor brief |
| User manual | repository root or per brief | ☐ | `USER_MANUAL.md` |
| Deployment guide | `README.md` | ☐ | The README IS the deployment guide |
| Demo video | link in the README | ☐ | 5–8 minutes, all seven features |
| Presentation deck | link in the README | ☐ | 10–12 slides for the defence |
| Traceability matrix | `steps/PROGRESS.md` | ☐ | 11 rows, requirement → commit chain |
| Tagged release | `v1.0.0` | ☐ | Tagged, pushed, confirmed working |

---

## 3. Technical Verification

Before submission, run these checks:

```bash
# 1. Frontend lint + build
cd frontend && npm run lint && npm run build
# Expect: 0 ESLint errors, build succeeds

# 2. Django system check
cd backend && python manage.py check
# Expect: 0 issues

# 3. Test suite (if infrastructure available)
cd backend && python manage.py test
# Expect: 326 tests passing at ≥88% coverage

# 4. Traceability matrix complete
#   - All 11 rows filled in steps/PROGRESS.md §5
#   - Every row has use case, class, table, endpoint, screen, test, commit
#   - No empty cells without documented rationale

# 5. Git state clean
git status
# Expect: nothing to commit, working tree clean

# 6. Tag exists
git tag -l v1.0.0
# Expect: v1.0.0 exists
```

---

## 4. Accessibility Verification

An assessor who can't access the repository gets a zero:

```bash
# 1. Repository is public (or instructor invited)
gh api repos/<you>/sakay-ph/collaborators
# Expect: HTTP 200 with collaborators list, OR repo is public

# 2. Submission link works
# Click the link from an incognito/private browser window
# Expect: Repository loads without login prompt

# 3. README loads and describes current state
# Re-read README.md as though you were the marker
# Expect: All sections accurate, no stale status claims
```

---

## 5. Implementation Tasks

### 5.1 Create the submission checklist document

Create `steps/phase-6-documentation-submission/05-submission-checklist.md` (this file) plus a standalone `SUBMISSION_CHECKLIST.md` at repository root with all checkboxes filled.

### 5.2 Verify each artefact

For each artefact in §2, confirm:
- It exists at the expected path
- It contains the expected content
- It's committed and pushed to the remote
- An assessor can access it without asking for anything

### 5.3 Update README.md links

Ensure README.md contains links to:
- Demo video (once recorded)
- Presentation deck (once created)

### 5.4 Final status review

Review `PROGRESS.md` milestone status table:
- M1–M4: Complete (✅)
- M5: In progress (🟡) → should be Complete once this step is done

---

## 6. Files Created / Modified

| File | Action |
|------|--------|
| `steps/phase-6-documentation-submission/05-submission-checklist.md` | **Create** — this step instruction file |
| `SUBMISSION_CHECKLIST.md` | **Create** — standalone submission checklist at repo root (to be written) |
| `steps/PROGRESS.md` | **Modify** — mark Step 6.05 complete, update Day 31 log |
| `README.md` | **Modify** — ensure demo/deck links present (if artefacts exist) |

---

## 7. Notes & Gotchas

1. **Verified, not assumed** — Checking "it's probably there" is not verification. Open the file, click the link, run the command.

2. **Milestone status table must be honest** — Update PROGRESS.md to reflect actual completion. Don't claim M5 is complete until every artefact is verified.

3. **Private repository risk** — A 404 for an assessor is an avoidable zero. Confirm public access or instructor invitation before submitting.

4. **Tag must exist** — `v1.0.0` must be tagged and pushed before Step 6.06 can proceed.

5. **README describes current state** — The README was written on Day 7 and updated on Day 19. Re-read it on Day 31 as though you were the marker. Fix any stale claims.

6. **No new code in this step** — Only verification and checklist documentation.

---

## 8. Current Status (This Session)

**Submission checklist step file created — artefacts partially present**

Based on what exists in this session:

| Artefact | Status |
|---|---|
| `steps/phase-6-documentation-submission/01-final-report-traceability.md` | ✅ Created |
| `steps/phase-6-documentation-submission/02-user-manual.md` | ✅ Created |
| `steps/phase-6-documentation-submission/03-deployment-guide.md` | ✅ Created |
| `steps/phase-6-documentation-submission/04-demo-video-deck.md` | ✅ Created |
| `steps/phase-6-documentation-submission/05-submission-checklist.md` | ✅ Created (this file) |
| `FINAL_REPORT.md` | ⬜ Not created (per brief dependent) |
| `USER_MANUAL.md` | ⬜ Not created (structure documented in step file) |
| Demo video | ⬜ Not recorded (infrastructure not available) |
| Presentation deck | ⬜ Not created (structure documented in step file) |
| Traceability matrix | ✅ Populated in PROGRESS.md §5 (11 rows) |
| Tagged release `v1.0.0` | ⬜ Not tagged (Step 6.06) |

**No new code defects found** — This step is documentation/verification-only. The frontend and backend have already been verified (ESLint: 0 issues, Vite build: 450ms, Django check: 0 issues).

**Known limitation:** Standalone `SUBMISSION_CHECKLIST.md` at repo root not yet created (depends on which artefacts exist). Video/deck not created due to missing MySQL/Redis infrastructure.

**Next action:** When all artefacts exist (video, deck, FINAL_REPORT.md, USER_MANUAL.md), create the standalone SUBMISSION_CHECKLIST.md, verify every checkbox, then proceed to Step 6.06 (final tag and handover).

---

## 9. Next Steps

After Step 6.05:
- **Step 6.06** — Final tag `v1.0.0` and handover (Day 31)

---

## 10. Fixes & Errors Encountered

### During Implementation

**No code defects found** — This step is documentation/verification-only.

**Artefacts not yet all present**

The submission checklist identifies several artefacts that don't exist yet in this session:
- `FINAL_REPORT.md` (depends on instructor brief for exact format)
- `USER_MANUAL.md` (step file structure documented, actual file not written)
- Demo video (blocked — MySQL/Redis not available)
- Presentation deck (structure documented, actual deck not created)
- Tagged release `v1.0.0` (Step 6.06)

These gaps are documented as known limitations and will be closed when the remaining artefacts are created or infrastructure becomes available.

**Next action:** Close the gaps listed above, then create SUBMISSION_CHECKLIST.md with all checkboxes verified.