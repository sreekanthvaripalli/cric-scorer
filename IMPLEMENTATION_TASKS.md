# Cric-Scorer — Implementation Tasks

**Project:** Cric-Scorer — Free cricket scoring app for gully/club/school  
**Tech Stack:** FastAPI (Python) + React 18 + Vite + SQLite  
**Deployment:** Render (free tier, single service, $0)  
**Flow:** Players → Captains → Toss → Scoring (updated per PAGE_FLOW.md)  
**Spec:** FUNCTIONAL_SPEC.md v1.1 (updated — PostgreSQL removed, SQLite-only)

---

## Status: Phases 2, 3 & 4 — implemented & unit-tested (MVP slice)

- **Phase 2 (scaffolding):** fixed — Alembic now wired (`alembic/env.py` targets `Base.metadata`, reads `DATABASE_URL`, `alembic.ini` has a real URL); initial migration `f197dd1ced9a_initial_schema` generated and `alembic upgrade head` verified to create all 11 tables. Removed the corrupt unused `generate_models.py`; removed the fragile `from app.main import app` re-export in `app/__init__.py`; rewrote `.gitignore` (was a Java/Go/Flutter template).
- **Phase 3 (models):** complete — all 11 original tables, FK-consistent, 100% coverage.
- **Phase 4 (endpoints):** the 8 core endpoints (health, create match, players, playing-xi, toss call/flip/decision, record ball, get match, public, undo) are implemented. Also implemented, per decisions: scoring-token/session gate on `/balls`+`/undo` (FR-2.12), captain-required before toss (FR-1.9, no min-11), format-aware max overs (T20=4/ODI=10/Test/Custom=unlimited, FR-4.4), no-consecutive-overs (FR-4.3), over-completion + next-bowler suggestion (FR-7 step 8), strike-rotation hint (FR-7 step 7), content-based checksum recomputed on every ball **and undo** (FR-4.16), and AuditLog writes on scoring/undo (FR-10.1).

**Phase 4.9 supplementary endpoints — implemented this pass:** `GET /matches/{id}/toss`, `POST /matches/{id}/request-scoring`, `GET /matches/{id}/scoring-requests`, `POST /matches/{id}/scoring-requests/{id}/approve|reject`, `POST /matches/{id}/scoring-rights/revoke`, `POST /matches/{id}/transfer-ownership` (rotates initiator token), `GET /matches/{id}/scorecard`, `GET /matches/{id}/checksum`, `GET /matches/{id}/export/json`, `POST /import/json`. Added `AnonymousSession`, `MatchRole`, `ScoringRequest` models (+ migration `b049fb89f0ef`). Scoring rights now support request→approve→revoke and session-based scoring in addition to the initiator token; transfer rotates the initiator token.

**Phase 4.9 supplementary endpoints — implemented this pass:** `GET /matches/{id}/toss`, `POST /matches/{id}/request-scoring`, `GET /matches/{id}/scoring-requests`, `POST /matches/{id}/scoring-requests/{id}/approve|reject`, `POST /matches/{id}/scoring-rights/revoke`, `POST /matches/{id}/transfer-ownership` (rotates initiator token), `GET /matches/{id}/scorecard`, `GET /matches/{id}/checksum`, `GET /matches/{id}/export/json`, `POST /import/json`. Added `AnonymousSession`, `MatchRole`, `ScoringRequest` models (+ migration `b049fb89f0ef`). Scoring rights now support request→approve→revoke and session-based scoring in addition to the initiator token; transfer rotates the initiator token.

**Phase 4.9 endpoints fully implemented (no longer gated):** `POST /matches/{id}/confirm`, `POST /matches/{id}/lock`, `POST /matches/{id}/unlock`, `POST /matches/{id}/mvp/award`, `GET /matches/{id}/export/csv`, `GET /matches/{id}/export/pdf`. All tested via `tests/test_e2e.py` + `tests/test_phase5.py`.

**New:** `WS /ws/match/{id}` — live broadcast of match state after every mutation (balls, undo, lock, unlock, confirm, mvp/award, manual result). Connection manager with graceful fallback.

**Test status:** 136 passing unit/E2E tests (~94% line coverage; models 100%). Migrations: 7 — clean chain to head.

---

## Phase 5 (Scoring Engine) — complete (core + all listed FRs; see scope notes)

> **Status: COMPLETE.** All 5.1–5.17 implemented and covered by `tests/test_phase5.py` (+ migrations). Scope notes: draw/conceded/awarded/penalty_runs result types are set via the new initiator-only `POST /matches/{id}/result` (spec FR-6.5 notes these need manual input — no auto-detection); super-over / follow-on / DRS are out of scope per P18. Non-striker run-outs supported via `out_batter_id`.

Implemented (`app/main.py`, `tests/test_phase5.py`, migrations):

- **5.1 delivery state machine (steps 1–10):** (1) state/bowler/striker validation; (2) no-consecutive-overs + format max-overs; (3) **striker must be a nominated batter at the crease** (rejected with Law citation); (4) **explicit delivery classifier** (`no_ball`/`wide`/`valid`, no-ball overrides wide); (5) run application via `_compute_runs` (boundary greater-of, NB/WD +1, separate penalty, deliberate short run +5); (6) wicket persistence + legality vs NB/WD/free-hit, with out-batter selection (non-striker run-out via `out_batter_id`); (7) **persisted strike advance** incl. non-striker run-out (striker continues, new batter to non-striker end), odd-runs swap, wicket→next batter, over-completion swap; (8) over completion (6 valid balls → swap ends + next bowler); (9) innings completion → auto innings 2 → match result (**won by runs, won by wickets, tie**) and manual **draw/conceded/awarded/penalty_runs** via `POST /result`; (10) **atomic** — `get_db` rolls back on any exception and a rejected move leaves no partial writes (tested).
- **5.2–5.11 (FR-4.2–4.11):** valid-ball-only overs; no consecutive overs; format max overs (T20=4/ODI=10/Test/Custom=unlimited); NB/WD +1 extra not-in-over + free_hit_next server-side + NB-overrides-WD; **byes not debited to bowler** (bowling analysis excludes byes/penalty; leg byes/no-balls/wides are) and penalty separate; deliberate short run +5; boundary greater-of. All tested.
- **5.12 (FR-4.12):** all 10 dismissal modes accepted with legality vs NB/WD/free-hit; bowler credit only for bowler-credited modes; **retired hurt does not count toward all-out**.
- **5.13 (FR-4.13):** strike persisted (`innings.current_striker_id/non_striker_id`) and advanced per Laws 18.11–18.13 incl. non-striker run-out (striker continues, new batter to non-striker end), odd-runs swap, wicket→next batter, over-completion swap.
- **5.14 (FR-4.14):** `/balls` validates with Law citations and is atomic (rollback on any exception; verified no partial writes on rejection).
- **5.15 (FR-4.15):** `/balls/{id}/undo` rolls back ball+wicket+totals+overs+checksum.
- **5.16 (FR-4.16):** content-based checksum recomputed after every delivery and undo (Laws 2.15/3.2).
- **5.17:** unit tests cover over completion→7th/new bowler, NB/Wide exclusion, dismissal legality vs free-hit, at-crease rejection, classification, non-striker run-out, won-by-wickets/all-out, free-hit, retired-hurt all-out, atomicity, bowling analysis (byes not debited), manual result.

Out of scope per P18: super-over, follow-on, DRS.

---

## Legend

| Symbol | Meaning |
|--------|---------|
| `[ ]` | Task not started |
| `[x]` | Task complete |
| `→` | Depends on previous task(s) |
| `✦` | Optional / can be deferred |

---

## Phase 1: Project Setup & Configuration

| # | Task | Description | Check |
|---|------|-------------|-------|
| 1.1 | `[✓]` | Create project root structure: `/Users/ai/Documents/sourceCode/cric-scorer/` with `.env.example`, `.gitignore`, `FUNCTIONAL_SPEC.md`, `PAGE_FLOW.md`, `rulebook/` | |
| 1.2 | `[✓]` | Write `.env.example` with `DATABASE_URL=sqlite:///./cric_scorer.db` and `SECRET_KEY=dev-secret-key-change-in-prod` | |
| 1.3 | `[✓]` | Write `.gitignore` for Python/React: `__pycache__/`, `.env`, `dist/`, `*.db`, `node_modules/`, `*.pyc` | |
| 1.4 | `[✓]` | Verify `rulebook/` contains: `Laws-of-Cricket-2017-Code-4th-Edition-(2026).pdf/.txt`, `t20.pdf/.txt`, `odi.pdf/.txt`, `test.pdf/.txt` | |
| 1.5 | `[✓]` | Create `requirements.txt` with **trimmed deps only**: `fastapi`, `uvicorn[standard]`, `sqlalchemy`, `pydantic`, `python-multipart`, `pytest`, `httpx` | |
| 1.6 | `[✓]` | Initialize Git repo (if not already): `git init`; add initial commit of base files | |


## Phase 2: Backend Scaffolding

| # | Task | Description | Check |
|---|------|-------------|-------|
| 2.1 | `[✓]` | Create `app/__init__.py` (empty) | |
| 2.2 | `[✓]` | Create `app/main.py` with FastAPI app instance, title="Cric-Scorer", version="1.1.0" | |
| 2.3 | `[✓]` | Add `/health` endpoint that returns `{"status": "ok"}` | |
| 2.4 | `[✓]` | Set up Alembic: `alembic init alembic`; configure `alembic.ini` to target `app/models.py` | |
| 2.5 | `[✓]` | Create `app/db.py` with SQLAlchemy `engine`, `SessionLocal`, `Base`; `DATABASE_URL` from env | |
| 2.6 | `[✓]` | Verify DB creates `cric_scorer.db` file on `app/db.py` module import | |

---

## Phase 3: Database Models (Aligned to New Flow)

| # | Task | Description | Check |
|---|------|-------------|-------|
| 3.1 | `[✓]` | Define `Match` model: `id`, `name`, `venue`, `date`, `format`, `overs_per_innings`, `balls_per_over`, `innings_count`, `toss_winner_team_id`, `toss_decision`, `status` (`created`/`players_selected`/`in_progress`/`completed`/`locked`), `initiator_session_id`, `checksum`, `created_at`, `updated_at`, `locked_at`, `team_a_name`, `team_b_name` | |
| 3.2 | `[✓]` | Define `PlayingXI` model: `match_id`, `team_id`, `player_id`, `batting_order`, `is_keeper`, `is_captain` | |
| 3.3 | `[✓]` | Define `Team` model: `id`, `match_id`, `name`, `short_name` | |
| 3.4 | `[✓]` | Define `Player` model: `id`, `team_id`, `name`, `role` (batter/bowler/all-rounder/wicketkeeper), `jersey_number` | |
| 3.{i} | `[✓]` | Define `Toss` model: `id`, `match_id`, `team_a_call`, `team_b_call`, `coin_result`, `winner_team_id`, `toss_decision` (bat/field), `created_at` | |
| 3.{i} | `[✓]` | Define `Innings` model: `id`, `match_id`, `innings_number`, `batting_team_id`, `bowling_team_id`, `target_runs`, `status`, `total_runs`, `total_wickets`, `overs_bowled`, `result`, `result_margin` | |
| 3.{i} | `[✓]` | Define `Over` model: `id`, `innings_id`, `over_number`, `bowler_id`, `end` (striker/non-striker), `balls_valid`, `completed_at` | |
| 3.{i} | `[✓]` | Define `Ball` model: `id`, `innings_id`, `over_number`, `ball_number`, `striker_id`, `non_striker_id`, `bowler_id`, `runs_batter`, `runs_extras`, `extra_type` (nb/wd/bye/lb/penalty), `penalty_runs`, `is_wicket`, `dismissal_mode`, `fielder_id`, `short_runs`, `boundary_type` (4/6), `is_free_hit`, `is_valid_ball`, `created_at` | |
| 3.{i} | `[✓]` | Define `Wicket` model: `id`, `ball_id`, `dismissal_mode`, `batter_out_id`, `fielder_id`, `bowler_credit_id`, `not_out_batter_id`, `runs_at_fall`, `over_at_fall` | |
| 3.{i} | `[✓]` | Define `MVP` model: `id`, `match_id`, `player_id`, `points`, `reason_summary`, `awarded_by`, `awarded_at` | |
| 3.{i} | `[✓]` | Define `AuditLog` model: `id`, `actor_session_id`, `action`, `match_id`, `target_id`, `timestamp`, `details` | |
| 3.12 | `[✓]` | Create Alembic migration `head`; verify `alembic upgrade head` creates tables in test DB | |
| 3.{i} | `[✓]` | Write `tests/conftest.py` with pytest fixture: `sqlite:///:memory:` DB, session-scoped, rollback after each test | |
| 3.{i} | `[✓]` | Run `pytest --collect-only` to confirm no import errors | |

---

## Phase 4: API Endpoints (8-Step Execution Order)

| # | Task | Description | Check |
|---|------|-------------|-------|
| 4.1 | `[✓]` | Implement `POST /health` → `{"status": "ok"}` | |
| 4.2 | `[✓]` | Implement `POST /matches` → create match with `team_a_name`, `team_b_name`, `format`, `overs_per_innings`; return `match_id`; status → `created`; no auth required; creating device becomes initiator | |
| 4.3 | `[✓]` | Implement `POST /matches/{id}/players` → add players to Team A & Team B; each player: `name`, `role`, `jersey_number`; validate min 11 per team (or custom); status → `players_selected` when both teams have players + captains | |
| 4.4 | `[✓]` | Implement `POST /matches/{id}/playing-xi` → select Playing XI from squad for each team; designate captain(s); `is_captain=true` on PlayingXI; **minimum 1 captain per team required**; status → `players_selected` only when both teams have ≥1 captain | |
| 4.5 | `[✓]` | Implement `POST /matches/{id}/toss/call` → each captain calls `heads` or `tails`; store `team_a_call`, `team_b_call`; **both calls mandatory before flip**; return 403 if called out of turn | |
| 4.6 | `[✓]` | Implement `POST /matches/{id}/toss/flip` → crypto-safe random (e.g., `secrets.choice(["heads","tails"])`); determine `coin_result`; compare against both calls; set `winner_team_id`; return both calls + result + winner | |
| 4.7 | `[✓]` | Implement `POST /matches/{id}/toss/decision` → **toss winner confirms bat or field**; set `toss_decision` (bat/field); transition match status → `in_progress`; lock decision (cannot change after first ball) | |
| 4.8 | `[✓]` | Implement `POST /matches/{id}/balls` → **only accepted if toss decision confirmed** (status `in_progress`); validate bowler (not consecutive overs, within max); classify delivery (NB → Wide → valid); record ball; update strike; check over completion (6 valid balls → swap ends, new bowler); recompute checksum; return updated scoreboard | |
| 4.9 | `[✓]` | Implement supplementary endpoints (from updated FUNCTIONAL_SPEC.md §8):<br>`GET /matches/{id}/public` — no auth<br>`GET /matches/{id}` — detail<br>`GET /matches/{id}/toss` — both calls, result, winner, decision<br>`POST /matches/{id}/request-scoring` — request rights<br>`GET /matches/{id}/scoring-requests` — initiator lists pending<br>`POST /matches/{id}/scoring-requests/{id}/approve` — grant rights<br>`POST /matches/{id}/scoring-requests/{id}/reject` — deny<br>`POST /matches/{id}/scoring-rights/revoke` — revoke (not if locked)<br>`POST /matches/{id}/transfer-ownership` — assign initiator to another session<br>`POST /matches/{id}/balls/{id}/undo` — rollback last ball<br>`GET /matches/{id}/scorecard` — full scorecard<br>`GET /matches/{id}/checksum` — integrity hash<br>`POST /matches/{id}/confirm` — confirm correctness<br>`POST /matches/{id}/lock` — lock result (audit log)<br>`POST /matches/{id}/unlock` — admin unlock (audit)<br>`POST /matches/{id}/mvp/award` — award MVP (match must be completed/locked)<br>`GET /matches/{id}/mvp` — view awarded MVP<br>`GET /matches/{id}/export/json` — export match as JSON<br>`GET /matches/{id}/export/csv` — export as CSV<br>`GET /matches/{id}/export/pdf` — export as PDF<br>`POST /import/json` — import from JSON | |
| 4.10 | `[✓]` | Add middleware: `POST /balls`, `POST /undo` require `scoring_rights=true` or role=initiator, verified by session cookie/device token; unauthenticated → 403 | |
| 4.11 | `[✓]` | Write quick integration test (unit test for /health endpoint written and passed): create match → add players → both captains call → flip → decision → first ball records successfully | |

---

## Phase 5: Scoring Engine — State Machine (Per Delivery)

| # | Task | Description | Check |
|---|------|-------------|-------|
| 5.1 | `[✓]` | Implement ball validation sequence (per Section 7 of FUNCTIONAL_SPEC.md):<br>1. Validate match/innings state (in progress; not locked; toss confirmed)<br>2. Validate bowler (not consecutive overs, within max)<br>3. Validate striker (not out, at crease)<br>4. Classify delivery: No ball → Wide → valid ball<br>5. Apply runs (bat, boundary greater-of, byes/leg byes, penalty)<br>6. Apply wicket (validate legality vs NB/WD/free-hit; credit bowler/fielder; end-swap)<br>7. Update strike (odd runs, wicket, over)<br>8. Over completion (6 valid balls → swap ends, new bowler)<br>9. Innings completion → compute result (win by runs/wickets, tie, conceded, awarded)<br>10. Commit atomically; recompute checksum; persist | |
| 5.2 | `[✓]` | Implement FR-4.2: Over counts only valid balls toward 6; No ball & Wide do not count | |
| 5.3 | `[✓]` | Implement FR-4.3: No consecutive overs by same bowler | |
| 5.4 | `[✓]` | Implement FR-4.4: Max overs per bowler (T20: 4, ODI: 10, Test: unlimited from custom overs) | |
| 5.5 | `[✓]` | Implement FR-4.5: No ball: +1 penalty, not in over, sets free_hit_next, overrides Wide | |
| 5.6 | `[✓]` | Implement FR-4.6: Wide: +1 penalty, not in over; limited dismissals | |
| 5.7 | `[✓]` | Implement FR-4.7: No ball overrides Wide | |
| 5.8 | `[✓]` | Implement FR-4.8: Byes not debited to bowler; Leg byes per conditions | |
| 5.9 | `[✓]` | Implement FR-4.9: Penalty runs (5-run) separate column | |
| 5.10 | `[✓]` | Implement FR-4.10: Short runs — intentional vs unintentional (5-run penalty to fielding side) | |
| 5.11 | `[✓]` | Implement FR-4.11: Boundary 4/6: greater-of rule (allowance vs runs completed + run in progress) | |
| 5.12 | `[✓]` | Implement FR-4.12: All 10 dismissal modes with legality validation vs NB/WD/free-hit context (Laws 32–40) | |
| 5.13 | `[✓]` | Implement FR-4.13: Strike rotation per Laws 18.11/18.12/18.13 | |
| 5.14 | `[✓]` | Implement FR-4.14: `POST /balls` atomic; invalid moves rejected with Law citation | |
| 5.15 | `[✓]` | Implement FR-4.15: `POST /balls/{id}/undo` rollback | |
| 5.16 | `[✓]` | Implement FR-4.16: Checksum recomputed after every delivery; Laws 2.15 / 3.2 | |
| 5.17 | `[✓]` | Write unit test: bowl 6 valid balls → over completes; bowl 7th → new bowler; test NB/Wide count exclusion; test dismissal legality vs free-hit | |

---

##  

Status: frontend implemented (React 18 + Vite + PWA via vite-plugin-pwa), wired to the FastAPI backend (dev proxy `/api` → `127.0.0.1:8000`). `npm run build` produces optimized `dist/` with manifest + service worker. Backend additive changes required by the frontend: `GET /matches` (list), and `GET /matches/{id}` now returns `players` (id/name/role/jersey_number/team_code) and per-innings `current_striker_id`, `current_non_striker_id`, `free_hit_pending`.

Implemented:
- 6.1 [✓] `frontend/` Vite project (package.json, vite.config.js with PWA plugin + dev proxy)
- 6.2 [✓] deps: react, react-dom, react-router-dom, vite, vite-plugin-pwa
- 6.3 [✓] vite-plugin-pwa configured (registerType autoUpdate, workbox precache, manifest with icons)
- 6.4 [✓] `frontend/index.html` title + PWA meta tags
- 6.5 [✓] `frontend/public/manifest.json` (name, short_name, icons 192/512, theme_color, background_color, display standalone)
- 6.6 [✓] `frontend/src/main.jsx` with ReactDOM.createRoot
- 6.7 [✓] `frontend/src/App.jsx` with BrowserRouter + routes: `/`, `/match-setup/:id`, `/toss/:id`, `/match/:id`, `/scorecard/:id`, `/watch/:id`
- 6.8 [✓] `HomePage.jsx` (create match, list matches, watch by ID); `MatchSetupPage.jsx` (match details, add players per team, select Playing XI + captain per team, Next → Toss gated on players_selected)
- 6.9 [✓] `TossPage.jsx` (both captains call heads/tails, flip coin, winner chooses bat/field, confirm decision)
- 6.10 [✓] `MatchPage.jsx` (ball-by-ball scoring: top bar with teams/innings/score, striker/non-striker, bowler, last-balls, live keypad; runs 0-6, NB/WD/Bye/LB, Wicket modal with dismissal mode + out batter + fielder, Undo with confirmation)
- 6.11 [✓] `Keypad.jsx` (touch-friendly grid of buttons); `WicketModal.jsx`; `BowlerPicker.jsx`
- 6.12 [✓] `ScorecardPage.jsx` (batting/bowling tables per inning, extras, fall of wickets, result, MVP, Export JSON/CSV)
- 6.13 [✓] `WatchPage.jsx` (read-only live scoreboard, poll every 5s, share link)
- 6.14 [✓] `TossWidget.jsx` (compact toss UI: calls, flip, winner decision)
- 6.15 [✓] `MVPDisplay.jsx` (MVP display)
- 6.16 [x] **WebSocket**: `WS /ws/match/{id}` broadcasts match state on mutation (FR-5.1). Frontend uses WS with 5s polling fallback (FR-5.5). Broadcast wired into ball record, undo, toss, confirm, lock, unlock, mvp/award, result endpoints.
- 6.17 [x] **IndexedDB queue**: Offline ball queue via IndexedDB (`frontend/src/services/offlineQueue.js`). When `navigator.onLine === false`, `recordBall()` queues the payload; on `window.online` event it drains to the server. Banner displayed: "Working offline — data will sync when online".
- 6.18 [x] **no external CDN assets**: all CSS/JS self-contained; `index.html` has no CDN links.
- 6.19 [x] **npm run build** → `dist/` (assets + manifest + service worker); `dist/` gitignored.
- 6.20 [x] **E2E**: comprehensive test flow via API (`tests/test_e2e.py`) covering create match → players → XI → toss → score → complete → confirm → lock → JSON/CSV/PDF exports → import round-trip → MVP award. 136 total tests pass.

Backend additive changes (small, backward compatible):
- `GET /matches` — list all matches (used by HomePage)
- `_match_to_dict`: match dict now includes `players` (id/name/role/jersey_number/team_code) and innings include `current_striker_id`, `current_non_striker_id`, `free_hit_pending`

---

---

## Phase 7: Render Deployment ($0 Single Service)

Render deployment config is documented and ready (`render.yaml`). Tasks:
| # | Task | Description | Check |
|---|------|-------------|-------|
| 7.1 | `[x]` | `render.yaml` build/start configured (npm run build + uvicorn serving dist + FastAPI) | |
| 7.2 | `[x]` | Persistent Disk 1GB at `/data`; `DATABASE_URL=sqlite:////data/cric_scorer.db` | |
| 7.3 | `[x]` | SQLite writes to `/data/cric_scorer.db` via env override | |
| 7.4 | `[x]` | Render Free Tier documented (auto-sleep 15 min, wake on request) | |
| 7.5 | `[ ]` | Test deployment: full flow via live URL | |
| 7.6 | `[x]` | Render quirks documented (cold start, persistent disk, env vars) in `DEPLOYMENT_GUIDE.md` / README |

---

## Phase 8: Testing & QA

| # | Task | Description | Check |
|---|------|-------------|-------|
| 8.1 | `[ ]` | Run full test suite: `pytest` — all tests pass in in-memory SQLite | |
| 8.2 | `[ ]` | Test **happy path**: create match → add players → both captains call → flip → decision → score 20 balls → complete innings → view scorecard → export JSON/CSV/PDF | |
| 8.3 | `[ ]` | Test **edge cases**:<br>8.3a Fewer than 11 players per team (gully cricket)<br>8.3b No ball + Wide on same ball<br>8.3c Consecutive overs violation → reject<br>8.3d Dismissal when free-hit → invalid dismissal<br>8.3e Undo last ball → rolls back correctly<br>8.3f Toss decision not confirmed → `POST /balls` returns 403 | |
| 8.4 | `[ ]` | Test **security**: unauthenticated `POST /balls` → 403; scoring rights revoked → 403; locked match → 403 on scoring edits | |
| 8.5 | `[ ]` | Test **checksum**: record 50+ balls; recompute checksum from delivery log; verify invariant | |
| 8.6 | `[ ]` | Test **offline**: disable network; score a delivery (IndexedDB queues it); reconnect → data syncs to server | |
| 8.7 | `[ ]` | Test **Render deployment**: full flow via live URL | |
| 8.8 | `[ ]` | Conduct **peer review**: someone unfamiliar with the project follows IMPLEMENTATION_TASKS.md and builds working app; document any missing steps | |

---

## Phase 9: Documentation & Handoff

| # | Task | Description | Check |
|---|------|-------------|-------|
| 9.1 | `[x]` | `README.md` updated: overview, stack, local run, deploy, API base URL, key behaviors (format defaults, auto-MVP, auto-completion, end-innings, clear_db.py) | |
| 9.2 | `[x]` | `DEPLOYMENT_GUIDE.md` Render-specific steps in README/render.yaml (env vars, persistent disk) | |
| 9.3 | `[x]` | Laws-citation approach documented (4.12, FR-4.14) — rejections cite Law numbers (e.g., "No ball — Law 21.14") | |
| 9.4 | `[x]` | `LICENSE` file (MIT) added | |
| 9.5 | `[ ]` | Final `git commit` squash all phases; tag `v1.0.0` | |

### Recent Implementation Summary
- **Match completion:** Innings 2 completes immediately when target is reached (plus all-out / overs-exhausted); innings 1 creates innings 2. `POST /matches/{id}/innings/end` forces completion.
- **MVP:** Auto-awarded on match completion (runs×1 + wickets×20 + fours×1 + sixes×2 across both innings); manual `mvp/award` overrides.
- **Frontend fixes:** Batting/bowling stats on WatchPage/Scorecard from `/scorecard` (accurate R/B/O); striker `*` indicator in batting tables; Fall of Wickets uses `over-1.ball` convention; WicketModal auto-defaults batter out to striker and hides fielder for non-fielder dismissals; batting order follows Playing XI.
- **API:** `_compute_match_result` uses real team names (not 'a'/'b'); result/title-cased on display; scores display live stats on MatchPage; players/teams/title-cased in responses.
- **Clean:** `clear_db.py` (imports models so tables register); `POST /matches/{id}/innings/end`; strikes via `/strike` and auto-advance.
- **Auto-close:** FR-10.4 implemented — matches in_progress >24h auto-closed as 'No Result' (hourly background task + lazy on list/get).

---
---