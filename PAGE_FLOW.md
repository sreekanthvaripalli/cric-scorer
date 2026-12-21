# Cric-Scorer — Page Flow & Sample Screens

## 1. Page Flow Diagram

┌─────────────────┐
│   App Launch    │
└────────┬────────┘
         ▼
┌─────────────────┐
│  HomePage       │  List existing matches + "Create New Match"
│  [Match List]   │
│  [Create Match] │
└────────┬────────┘
         ▼ (create)
┌─────────────────┐
│  MatchSetup     │  Match details + select players for both teams
│  Page           │  Each team: minimum 1 captain
│  [Team A: P1..Pn]│
│  [Team B: P1..Pn]│
│  [Captain A: ☑] │
│  [Next → Toss]  │
└────────┬────────┘
         ▼
┌─────────────────┐
│  TossPage       │  Both captains call heads/tails → flip → winner
│                 │  decides Bat / Field
│  [Call: Heads]  │
│  [Flip Coin]    │
│  [Bat First ▼]  │
└────────┬────────┘
         ▼ (toss complete)
┌─────────────────┐
│  MatchPage      │  Scoring starts — ball by ball
│  (Scorer UI)    │  Touch buttons 0-6, NB, WD, Bye, Wicket
│  [Scoreboard]   │
│  [Keypad]       │
└────────┬────────┘
         ▼ (match complete)
┌─────────────────┐
│  ScorecardPage  │  Full scorecard + result + MVP + Export
│  [MVP Section]  │
│  [Export]       │
└────────┬────────┘
         ▼
┌─────────────────┐
│  WatchPage      │  Read-only live scoreboard (public, by Match ID)
│  (Public)       │
└─────────────────┘



## 2. Sample Screens (Wireframes)

---

### Screen 1: HomePage — Launch & Match List

┌─────────────────────────────────────────────────────────┐
│  🏏 Cric-Scorer                                         │
│  Free cricket scoring for gully / club / school         │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  ┌──────────────────────────────────────────────────┐  │
│  │  Create New Match                                │  │
│  │  [__________________________]  [Create Match ▶]  │  │
│  └──────────────────────────────────────────────────┘  │
│                                                         │
│  ┌──────────────────────────────────────────────────┐  │
│  │  Existing Matches                                │  │
│  │                                                  │  │
│  │  🆔 ABC-123   Team A vs Team B   T20   20 ov     │  │
│  │     Status: in_progress     [Watch] [Score]      │  │
│  │                                                  │  │
│  │  🆔 XYZ-789   Tigers vs Lions    Custom  12 ov    │  │
│  │     Status: completed     [Watch] [Scorecard]    │  │
│  │                                                  │  │
│  │  🆔 DEF-456   Colts vs Royals    ODI    50 ov     │  │
│  │     Status: created       [Watch]                │  │
│  │                                                  │  │
│  └──────────────────────────────────────────────────┘  │
│                                                         │
└─────────────────────────────────────────────────────────┘

**Purpose:** Entry point. User can create a new match or join/watch an existing one by Match ID.



### Screen 2: MatchSetupPage — Match Details & Player Selection

┌─────────────────────────────────────────────────────────┐
│  🏏 Create Match — Step 1 of 3                          │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  Match Name: [Gully Cup Final________________]         │
│  Venue:      [Local Ground__________________]         │
│  Format:     [T20 ▼]    Overs: [20__]               │
│                                                         │
│  ┌─────────────────┐             ┌─────────────────┐  │
│  │  TEAM A         │             │  TEAM B         │  │
│  │  Name: [Tigers__]│             │  Name: [Lions__]│  │
│  │                 │             │                 │  │
│  │  Players:       │             │  Players:       │  │
│  │  ☐ Player 1 ☑ C │             │  ☐ Player 1 ☐   │  │
│  │  ☐ Player 2 ☐   │             │  ☐ Player 2 ☑ C │  │
│  │  ☐ Player 3 ☐   │             │  ☐ Player 3 ☐   │  │
│  │  ☐ Player 4 ☐   │             │  ☐ Player 4 ☐   │  │
│  │  ☐ Player 5 ☐   │             │  ☐ Player 5 ☐   │  │
│  │  ☐ Player 6 ☐   │             │  ☐ Player 6 ☐   │  │
│  │  ☐ Player 7 ☐   │             │  ☐ Player 7 ☐   │  │
│  │  ☐ Player 8 ☐   │             │  ☐ Player 8 ☐   │  │
│  │  ☐ Player 9 ☐   │             │  ☐ Player 9 ☐   │  │
│  │  ☐ Player 10 ☐  │             │  ☐ Player 10 ☐  │  │
│  │  ☐ Player 11 ☐  │             │  ☐ Player 11 ☐  │  │
│  │                 │             │                 │  │
│  │  Min 1 captain  │             │  Min 1 captain  │  │
│  │  required ✓     │             │  required ✓     │  │
│  └─────────────────┘             └─────────────────┘  │
│                                                         │
│           [Back]                    [Next: Toss ▶]     │
│                                                         │
└─────────────────────────────────────────────────────────┘
                          C = Captain

**Rules enforced:**
- Each team must have minimum 1 captain selected
- Minimum 11 players per team (or custom for gully cricket)
- Both teams must be selected before proceeding to toss



### Screen 3: TossPage — Online Toss (Heads/Tails)

┌─────────────────────────────────────────────────────────┐
│  🪙 Toss — Tigers vs Lions                              │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  Captain A (Tigers): Rahul's phone                      │
│  Captain B (Lions):  Priya's phone                      │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │                                                 │   │
│  │              🪙 COIN                            │   │
│  │                                                 │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  Rahul, call heads or tails:                            │
│                                                         │
│  [ Heads ☐ ]    [ Tails ☐ ]                             │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  Wait for both captains to call...              │   │
│  │                                                 │   │
│  │  [Flip Coin ▶]  (only after both calls)         │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  (After flip)                                           │
│                                                         │
│  🪙 Result: HEADS                                       │
│  🏆 Winner: Tigers (Rahul called Heads)                 │
│                                                         │
│  Tigers won the toss — choose:                          │
│  [ Bat First ☐ ]   [ Bowl First ☐ ]                     │
│                                                         │
│           [Confirm Decision ▶]                          │
│                                                         │
└─────────────────────────────────────────────────────────┘

**Rules enforced:**
- Both captains must call before flip
- Crypto-safe random flip
- Winner chooses bat or field
- Decision locked before first ball

---

### Screen 4: MatchPage — Ball-by-Ball Scoring (Scorer UI)

┌─────────────────────────────────────────────────────────┐
│  🏏 Tigers vs Lions  │  Innings 1  │  5.3 ov  │  48/2   │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  🏏 BATTING                                             │
│                                                         │
│  Striker:   Player 1  ☐  24 (18b)  3x4  1x6           │
│  Non-Striker: Player 2 ☐  12 (10b)  2x4                │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  Fall of Wickets: 1-15 (3.2), 2-28 (4.1)        │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  🏃 BOWLING                                             │
│                                                         │
│  Bowler: Player 5 (Lions)  3 ov  18/0                  │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  SCOREBOARD                                       │   │
│  │  Tigers: 48/2 (5.3)  Target: —                    │   │
│  │  Last 6 balls: 1, 4, W, 1, 0, 6                   │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  SCORING KEYPAD                                   │   │
│  │                                                 │   │
│  │  [0] [1] [2] [3] [4] [5] [6]                      │   │
│  │  [NB] [WD] [Bye] [LegBye] [Wicket]                │   │
│  │  [Undo Last Ball] [Over Complete]                 │   │
│  │                                                 │   │
│  │  [Change Striker] [Change Bowler]                 │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  🔐 Scoring rights: Active  |  🔗 Match ID: ABC-123     │
│                                                         │
└─────────────────────────────────────────────────────────┘

**Features:**
- Touch-friendly big buttons for mobile
- Real-time scoreboard updates
- Undo last delivery (with confirmation)
- Over completion auto-triggered after 6 valid balls
- Strike rotation handled automatically



### Screen 5: WatchPage — Read-Only Live Scoreboard (Public)

┌─────────────────────────────────────────────────────────┐
│  🏏 Watch Match — ABC-123                               │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  Tigers vs Lions                                        │
│  Format: T20  |  Status: In Progress                    │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  SCOREBOARD                                       │   │
│  │                                                 │   │
│  │  Batting: Tigers  48/2  (5.3 overs)             │   │
│  │                                                 │   │
│  │  Player 1  24 (18b)  3x4  1x6                   │   │
│  │  Player 2  12 (10b)  2x4                        │   │
│  │                                                 │   │
│  │  Bowling: Player 5  3-0-18-0                    │   │
│  │                                                 │   │
│  │  Fall of Wickets:                               │   │
│  │  1-15 (3.2)  2-28 (4.1)                         │   │
│  │                                                 │   │
│  │  Last Over: 1 4 W 1 0 6                         │   │
│  │                                                 │   │
│  │  Toss: Tigers won — chose to Bat                │   │
│  │  Match ID: ABC-123                              │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  🔄 Auto-updating...  (last updated: 2s ago)            │
│                                                         │
│  [Share Match Link]  [Refresh]                          │
│                                                         │
└─────────────────────────────────────────────────────────┘

**Features:**
- Read-only — no scoring buttons
- Auto-updates via WebSocket or polling fallback
- Public access by Match ID (no login)
- Shareable link

---

### Screen 6: ScorecardPage — Full Scorecard & Result

┌─────────────────────────────────────────────────────────┐
│  📊 Scorecard — Tigers vs Lions                         │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  Match ID: ABC-123  |  Status: Completed | Locked      │
│  Toss: Tigers won — chose to Bat                        │
│  Result: Tigers won by 4 wickets                        │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  INNINGS 1 — Tigers (Batting First)             │   │
│  │  Target: —                                        │   │
│  │                                                 │   │
│  │  Batsman      R   B   4   6   SR    Dismissal   │   │
│  │  ───────────────────────────────────────────    │   │
│  │  Player 1    45   32   5   1  140.6  c Player 8 │   │
│  │  Player 2    22   18   3   0  122.2  b Player 5 │   │
│  │  Player 3     8   10   1   0   80.0  lbw Player 6│   │
│  │  Player 4    30   25   4   0  120.0  not out    │   │
│  │  Player 5     5    8   0   0   62.5  run out    │   │
│  │                                                 │   │
│  │  Extras: 8 (nb:2, wd:4, bye:2, lb:0)            │   │
│  │  Total: 118/5 (20.0 overs)                      │   │
│  │                                                 │   │
│  │  Bowling:                                       │   │
│  │  Player 6   4-0-25-1   Player 7   4-0-30-2      │   │
│  │  Player 8   4-0-28-1   Player 9   4-0-25-0      │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  INNINGS 2 — Lions (Chasing 119)                │   │
│  │  Target: 119                                        │   │
│  │                                                 │   │
│  │  ... (similar batting/bowling table)            │   │
│  │  Total: 119/4 (18.2 overs)                      │   │
│  │  Result: Lions won by 6 wickets                   │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  🏆 MVP: Player 4 (30 runs, 2 catches)          │   │
│  │  Points: 85.5                                       │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  [Export JSON] [Export CSV] [Export PDF] [Share]        │
│                                                         │
└─────────────────────────────────────────────────────────┘

**Features:**
- Complete batting & bowling scorecard
- Fall of wickets, extras, match result
- MVP display with points breakdown
- Export options (JSON, CSV, PDF)



## 3. Updated Functional Spec Changes Required

The original spec had toss **before** player selection. Your flow requires:

1. **Players & captains selected first** (MatchSetupPage)
2. **Toss after player selection** (TossPage)
3. **Toss winner decides bat/field**, then scoring starts

Sections of `FUNCTIONAL_SPEC.md` that need updating:

| Section | Current | Needs Change |
|---------|---------|--------------|
| 4.1 Match Initiation | Match created with team names only | Add: players, captains selected at match setup |
| 4.3 Online Toss | Toss before first ball | Toss after both captains selected; toss winner chooses bat/field |
| 4.4 Ball-by-Ball | Starts after toss | Starts after toss decision confirmed |
| 4.5 Live Watching | Watch by Match ID | Same — unchanged |
| 6 Data Model | Match has team names | Add: PlayingXI with captain flags, toss after XI selection |
| 8 API Endpoints | POST /matches → teams only | Add: POST /matches/{id}/players, POST /matches/{id}/playing-xi |

Revised API sequence:
1. `POST /matches` — create match with team names, format, overs
2. `POST /matches/{id}/players` — add players to Team A & Team B
3. `POST /matches/{id}/playing-xi` — select Playing XI + mark captains
4. `POST /matches/{id}/toss/call` — captain A calls heads/tails
5. `POST /matches/{id}/toss/call` — captain B calls heads/tails
6. `POST /matches/{id}/toss/flip` — system flips, determines winner
7. Toss winner chooses bat/field (via API)
8. `POST /matches/{id}/balls` — scoring starts

---

## 4. Next Step

Would you like me to:

1. **Update FUNCTIONAL_SPEC.md** to reflect this new flow (players → captains → toss → scoring)?
2. **Start implementing** the backend (FastAPI + SQLite)?
3. **Start implementing** the frontend (React + Vite)?

Confirm and I'll proceed accordingly.

