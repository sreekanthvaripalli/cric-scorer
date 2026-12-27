"""Cric-Scorer — FastAPI backend."""
from fastapi import FastAPI, HTTPException, status, Depends, Header, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from typing import List, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session
from datetime import datetime, timezone, timedelta
import uuid
import time
import secrets
import json
import hashlib
import asyncio

from app.db import SessionLocal, engine, Base
from app.models import (
    Match, Team, Player, PlayingXI, Toss, Innings, Over,
    Ball, Wicket, MVP, AuditLog, AnonymousSession, MatchRole, ScoringRequest,
)
from app.models import utcnow

# Create all tables on startup
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Cric-Scorer",
    version="1.1.0",
    description="Free cricket scoring application for gully/club/school cricketers",
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    except Exception:
        # FR-4.14 / 5.1 step 10: on a failed request, roll back any partial
        # writes so the operation is atomic (no partial state persists).
        db.rollback()
        raise
    finally:
        db.close()


# ---- WebSocket live broadcast manager (FR-5.1) ----

class MatchConnectionManager:
    """Keeps one set of open WebSocket connections per match_id.

    A state-changing endpoint (balls, undo, lock, unlock, confirm, mvp/award,
    manual result) broadcasts the current match state so connected scorers and
    watchers receive instant updates. The frontend falls back to 5s polling
    when WebSocket is unavailable.
    """

    def __init__(self):
        self.connections: dict[str, set[WebSocket]] = {}

    def connect(self, match_id: str, websocket: WebSocket) -> None:
        self.connections.setdefault(match_id, set()).add(websocket)

    def disconnect(self, match_id: str, websocket: WebSocket) -> None:
        self.connections.setdefault(match_id, set()).discard(websocket)
        if not self.connections.get(match_id):
            self.connections.pop(match_id, None)

    async def broadcast_match_state(self, match_id: str) -> None:
        """Push the latest match JSON to every open connection for match_id.

        Opens its own short-lived SessionLocal so the read happens after the
        mutating endpoint's commit (call _broadcast after db.commit()).
        """
        if match_id not in self.connections:
            return
        db = SessionLocal()
        try:
            match = db.query(Match).filter(Match.id == match_id).first()
            if not match:
                return
            state = _match_to_dict(db, match)
        finally:
            db.close()

        message = json.dumps({"type": "match_update", "match": state})
        dead = []
        for ws in list(self.connections.get(match_id, set())):
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(match_id, ws)


manager = MatchConnectionManager()


def _broadcast(match_id: str) -> None:
    """Best-effort WebSocket broadcast of current match state.

    Schedules the push on the running event loop (real ASGI server). In sync
    test contexts with no running loop this is a silent no-op.
    """
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(manager.broadcast_match_state(match_id))
    except RuntimeError:
        pass


# ---- Request/Response Schemas ----

class MatchCreate(BaseModel):
    team_a_name: str = Field(..., min_length=1)
    team_b_name: str = Field(..., min_length=1)
    format: str = Field(default="T20", pattern="^(T20|ODI|Test|Custom)$")
    overs_per_innings: int = Field(default=20, ge=0, le=500)
    date: Optional[datetime] = None


class PlayerCreate(BaseModel):
    name: str = Field(..., min_length=1)
    role: str = Field(default="batter", pattern="^(batter|bowler|all-rounder|wicketkeeper)$")
    jersey_number: Optional[int] = Field(default=None, ge=1, le=99)
    team_id: str = Field(..., pattern="^[ab]$")


class PlayerResponse(BaseModel):
    id: int
    name: str
    role: str
    jersey_number: Optional[int]
    team_id: str


class PlayingXIRequest(BaseModel):
    team_id: str = Field(..., pattern="^[ab]$")
    player_ids: List[int] = Field(..., min_length=1)
    captain_id: Optional[int] = None


class TossCallRequest(BaseModel):
    team_id: str = Field(..., pattern="^[ab]$")
    call: str = Field(..., pattern="^(heads|tails)$")


class TossDecisionRequest(BaseModel):
    team_id: str = Field(..., pattern="^[ab]$")
    decision: str = Field(..., pattern="^(bat|field)$")


class SetStrikeRequest(BaseModel):
    striker_id: int
    non_striker_id: int


class BallRecord(BaseModel):
    innings_id: int
    over_number: int
    ball_number: int
    striker_id: int
    non_striker_id: int
    bowler_id: int
    runs_batter: int = Field(default=0, ge=0, le=6)
    runs_extras: int = Field(default=0, ge=0)
    extra_type: Optional[str] = Field(default=None, pattern="^(nb|wd|bye|lb|penalty)$")
    penalty_runs: int = Field(default=0, ge=0)
    is_wicket: bool = False
    # Which batter is out (defaults to striker). Needed for run-outs at the
    # non-striker end (Laws 18.11/18.12) where the striker continues.
    out_batter_id: Optional[int] = None
    dismissal_mode: Optional[str] = Field(default=None, pattern="^(caught|bowled|lbw|run out|stumped|retired hurt|hit wicket|obstructing|handled|hit the ball twice)$")
    fielder_id: Optional[int] = None
    short_runs: int = Field(default=0, ge=0)
    deliberate_short_run: bool = False
    boundary_type: Optional[int] = Field(default=None, ge=0, le=6)
    is_free_hit: bool = False
    is_valid_ball: bool = True


# ---- Helpers ----

def _now_ts() -> float:
    return time.time()


def _title_case(s: str | None) -> str | None:
    """Display helper: render names in Title Case even if stored lowercase."""
    if not s:
        return s
    return " ".join(w.capitalize() for w in str(s).split())


def _auto_close_inactive_matches(db: Session) -> int:
    """FR-10.4: auto-close matches left in_progress for >24h as 'No Result'."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    stale = (
        db.query(Match)
        .filter(Match.status == "in_progress", Match.updated_at < cutoff)
        .all()
    )
    for m in stale:
        m.status = "completed"
        m.result = "No Result"
        m.updated_at = datetime.now(timezone.utc)
        _log_audit(db, m, m.initiator_session_id, "auto_closed", None, "inactive >24h")
    db.commit()
    return len(stale)


async def _auto_close_loop():
    while True:
        try:
            db = SessionLocal()
            try:
                _auto_close_inactive_matches(db)
            finally:
                db.close()
        except Exception:
            pass
        await asyncio.sleep(3600)  # every hour


@app.on_event("startup")
async def _start_auto_close_task():
    asyncio.create_task(_auto_close_loop())
    # Recompute MVP for any already-completed matches (idempotent).
    try:
        db = SessionLocal()
        try:
            for m in db.query(Match).filter(Match.status.in_(["completed", "locked"])).all():
                _auto_award_mvp(db, m)
        finally:
            db.close()
    except Exception:
        pass


def _match_to_dict(db: Session, match: Match) -> dict:
    teams = db.query(Team).filter(Team.match_id == match.id).all()

    playing_xi = db.query(PlayingXI).filter(PlayingXI.match_id == match.id).all()
    px_a = [px for px in playing_xi if px.team_id == "a"]
    px_b = [px for px in playing_xi if px.team_id == "b"]

    toss = db.query(Toss).filter(Toss.match_id == match.id).first()

    team_code_by_id = {t.id: t.code for t in teams}
    all_players = (
        db.query(Player)
        .filter(Player.team_id.in_(team_code_by_id.keys()))
        .order_by(Player.id)
        .all()
        if team_code_by_id else []
    )

    innings_list = db.query(Innings).filter(Innings.match_id == match.id).all()
    innings_data = []
    for inn in innings_list:
        balls = db.query(Ball).filter(Ball.innings_id == inn.id).all()
        # Map ball_id -> batter_out_id so the frontend can lock the non-striker
        # after a striker dismissal and exclude out batters from strike edits.
        wickets = (
            db.query(Wicket)
            .join(Ball, Wicket.ball_id == Ball.id)
            .filter(Ball.innings_id == inn.id)
            .all()
        )
        wicket_by_ball = {w.ball_id: w.batter_out_id for w in wickets}
        innings_data.append({
            "innings_number": inn.innings_number,
            "batting_team_id": inn.batting_team_id,
            "bowling_team_id": inn.bowling_team_id,
            "target_runs": inn.target_runs,
            "status": inn.status,
            "total_runs": inn.total_runs,
            "total_wickets": inn.total_wickets,
            "overs_bowled": float(inn.overs_bowled or 0),
            "result": inn.result,
            "result_margin": inn.result_margin,
            "current_striker_id": inn.current_striker_id,
            "current_non_striker_id": inn.current_non_striker_id,
            "free_hit_pending": inn.free_hit_pending,
            "balls": [
                {
                    "id": b.id,
                    "over_number": b.over_number,
                    "ball_number": b.ball_number,
                    "striker_id": b.striker_id,
                    "non_striker_id": b.non_striker_id,
                    "bowler_id": b.bowler_id,
                    "runs_batter": b.runs_batter,
                    "runs_extras": b.runs_extras,
                    "extra_type": b.extra_type,
                    "penalty_runs": b.penalty_runs,
                    "is_wicket": b.is_wicket,
                    "out_batter_id": wicket_by_ball.get(b.id),
                    "dismissal_mode": b.dismissal_mode,
                    "fielder_id": b.fielder_id,
                    "short_runs": b.short_runs,
                    "boundary_type": b.boundary_type,
                    "is_free_hit": b.is_free_hit,
                    "is_valid_ball": b.is_valid_ball,
                }
                for b in balls
            ],
        })

    return {
        "id": match.id,
        "short_id": match.id[:8],
        "team_a_name": _title_case(match.team_a_name),
        "team_b_name": _title_case(match.team_b_name),
        "venue": match.venue,
        "date": match.date.isoformat() if match.date else None,
        "format": match.format,
        "overs_per_innings": match.overs_per_innings,
        "balls_per_over": match.balls_per_over,
        "innings_count": match.innings_count,
        "status": match.status,
        "initiator_session_id": match.initiator_session_id,
        "scoring_token": match.scoring_token or "",
        "checksum": match.checksum or "",
        "created_at": match.created_at.timestamp() if match.created_at else _now_ts(),
        "updated_at": match.updated_at.timestamp() if match.updated_at else None,
        "locked_at": match.locked_at.timestamp() if match.locked_at else None,
        "team_a_score": float(match.team_a_score or 0),
        "team_b_score": float(match.team_b_score or 0),
        "batting_team_id": match.batting_team_id,
        "bowling_team_id": match.bowling_team_id,
        "result": _title_case(match.result),
        "result_margin": match.result_margin,
        "result_note": match.result_note,
        "toss_winner_team_id": match.toss_winner_team_id,
        "toss_decision": match.toss_decision,
        "teams": [{"id": t.id, "code": t.code, "name": _title_case(t.name), "short_name": t.short_name} for t in teams],
        "players": [
            {
                "id": p.id,
                "name": _title_case(p.name),
                "role": p.role,
                "jersey_number": p.jersey_number,
                "team_code": team_code_by_id.get(p.team_id),
            }
            for p in all_players
        ],
        "playing_xi": {
            "a": [
                {
                    "player_id": px.player_id,
                    "batting_order": px.batting_order,
                    "is_keeper": px.is_keeper,
                    "is_captain": px.is_captain,
                }
                for px in sorted(px_a, key=lambda x: x.batting_order)
            ],
            "b": [
                {
                    "player_id": px.player_id,
                    "batting_order": px.batting_order,
                    "is_keeper": px.is_keeper,
                    "is_captain": px.is_captain,
                }
                for px in sorted(px_b, key=lambda x: x.batting_order)
            ],
        },
        "toss": {
            "team_a_call": toss.team_a_call if toss else None,
            "team_b_call": toss.team_b_call if toss else None,
            "coin_result": toss.coin_result if toss else None,
            "winner_team_id": toss.winner_team_id if toss else None,
            "toss_decision": toss.toss_decision if toss else None,
        } if toss else None,
        "innings": innings_data,
    }


def _compute_checksum(innings: Innings) -> str:
    """Deterministic checksum over the delivery log (Laws 2.15 / 3.2).

    Hashes the *content* of each delivery (over/ball position, participants,
    runs, extras, wicket, validity) — not the surrogate primary key — so the
    checksum is stable across undo/redo of the same deliveries and can be
    recomputed from the log to verify integrity.
    """
    import hashlib
    parts = []
    for ball in db_sorted_balls(innings):
        parts.append(
            f"{ball.over_number}.{ball.ball_number}:{ball.striker_id}:"
            f"{ball.bowler_id}:{ball.runs_batter}:{ball.runs_extras}:{ball.penalty_runs}:"
            f"{int(ball.is_wicket)}:{ball.dismissal_mode or ''}:{int(ball.is_valid_ball)}"
        )
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def db_sorted_balls(innings: Innings) -> list:
    return sorted(innings.balls, key=lambda b: (b.over_number, b.ball_number))


# Dismissal modes that credit the bowler and are therefore NOT allowed on a
# no-ball / wide / free-hit (except run out & obstructing the field, which are
# always legal regardless of extras). Laws 32-40; no-ball/wide restrictions per
# Laws 21.14/22.6 and free-hit provisions.
_BOWLER_CREDITED_MODES = {"bowled", "caught", "lbw", "stumped", "hit wicket"}


def _batting_xi_size(db: Session, match: Match, batting_team_code: str) -> int:
    """Number of batters in the batting team's Playing XI (fallback 11)."""
    team = db.query(Team).filter(Team.match_id == match.id, Team.code == batting_team_code).first()
    if not team:
        return 11
    count = (
        db.query(func.count(PlayingXI.id))
        .filter(PlayingXI.match_id == match.id, PlayingXI.team_id == batting_team_code)
        .scalar()
    ) or 0
    return int(count) if count > 0 else 11


def _apply_delivery_effects(
    db: Session,
    match: Match,
    innings: Innings,
    ball: BallRecord,
    db_ball: Ball,
    effective_free_hit: bool = False,
) -> None:
    """FR-4.12 / 5.1 step 3 & 6: validate striker and dismissal legality, and
    persist the Wicket row. Raises HTTPException (with Law citation) if illegal.

    - A batter who is already out cannot face another delivery (Law 32/33).
    - A bowler-credited dismissal on a no-ball, wide, or free-hit is illegal
      (run out and obstructing the field remain legal; Laws 21.14/22.6/free-hit).
    """
    # The batter who is out on this delivery (striker, or non-striker for a run-out
    # at the other end; Laws 18.11/18.12).
    out_batter = ball.out_batter_id or ball.striker_id

    # Already out?
    if out_batter is not None:
        already_out = (
            db.query(Wicket)
            .join(Ball, Wicket.ball_id == Ball.id)
            .filter(Ball.innings_id == innings.id, Wicket.batter_out_id == out_batter)
            .first()
        )
        if already_out:
            raise HTTPException(
                status_code=400,
                detail=f"Batter {out_batter} is already out (Law 32: a batter may not be out twice)",
            )

    if not ball.is_wicket:
        return

    mode = (ball.dismissal_mode or "").lower()
    is_bowler_credited = mode in _BOWLER_CREDITED_MODES
    is_extra_delivery = ball.extra_type in ("nb", "wd") or effective_free_hit

    if is_bowler_credited and is_extra_delivery:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Dismissal '{mode}' is not valid on a no-ball/wide/free-hit "
                f"(Law 21.14/22.6 / free-hit; only run out or obstructing the field apply)"
            ),
        )

    # Persist the wicket (batter_out_id may be the non-striker for a run-out).
    db.add(Wicket(
        ball_id=db_ball.id,
        dismissal_mode=ball.dismissal_mode,
        batter_out_id=out_batter,
        fielder_id=ball.fielder_id,
        bowler_credit_id=ball.bowler_id if is_bowler_credited else None,
        not_out_batter_id=None,
        runs_at_fall=innings.total_runs or 0,
        over_at_fall=ball.over_number,
    ))


def _compute_runs(ball: BallRecord) -> tuple[int, int, int]:
    """FR-4.5-4.11: compute the effective (batter_runs, extras, penalty) for a
    delivery before applying it to the innings totals.

    Contract (what the scorer sends):
      - runs_batter : runs the batter completed (excluding short runs)
      - short_runs  : short runs scored by the batters (added to extras)
      - runs_extras : other extras (e.g. byes/leg byes the caller folded in)
      - penalty_runs: penalty runs already specified (e.g. 5-run deliberate short
        run if deliberate_short_run is False)
      - extra_type  : nb / wd / bye / lb / penalty
      - boundary_type: 4 or 6 -> greater-of rule applies to runs_batter

    Rules applied:
      - FR-4.11 boundary greater-of: batter runs = max(runs_batter, boundary)
      - FR-4.5 no ball: +1 extra (not in over); if caller didn't include it, add 1
      - FR-4.6 wide: +1 extra (not in over); if caller didn't include it, add 1
      - FR-4.9 penalty runs kept separate (not batter/bowler)
      - FR-4.10 deliberate short run: +5 penalty to the fielding side
    """
    batter_runs = ball.runs_batter
    if ball.boundary_type in (4, 6):
        batter_runs = max(batter_runs, ball.boundary_type)

    extras = ball.runs_extras + (ball.short_runs or 0)
    if ball.extra_type == "nb" and extras < 1:
        extras = 1  # FR-4.5: no-ball carries a 1-run extra
    elif ball.extra_type == "wd" and extras < 1:
        extras = 1  # FR-4.6: wide carries a 1-run extra

    penalty = ball.penalty_runs or 0
    if ball.deliberate_short_run:
        penalty += 5  # FR-4.10: deliberate short run = 5-run penalty

    return batter_runs, extras, penalty


def _advance_strike(db: Session, match: Match, innings: Innings, ball: BallRecord, over_completed: bool) -> tuple[int | None, int | None]:
    """FR-4.13 / Laws 18.11-18.13: persist and return the next striker/non-striker.

    - wicket: striker out -> next batter in order (not out); if over also changed,
      the new striker comes in and ends swap.
    - over completion (6 valid balls): the two batters swap ends.
    - odd runs (batter runs + short runs): ends swap.
    - otherwise: same pair.
    """
    striker = ball.striker_id
    non_striker = ball.non_striker_id
    if striker is None:
        return striker, non_striker

    new_striker, new_non_striker = striker, non_striker
    if ball.is_wicket:
        out_batter = ball.out_batter_id or striker
        # Next batter in the batting order who is not out.
        out_ids = {
            w.batter_out_id
            for w in db.query(Wicket)
            .join(Ball, Wicket.ball_id == Ball.id)
            .filter(Ball.innings_id == innings.id, Wicket.batter_out_id.is_not(None))
        }
        next_batter = None
        xi = (
            db.query(PlayingXI)
            .filter(PlayingXI.match_id == match.id, PlayingXI.team_id == innings.batting_team_id)
            .order_by(PlayingXI.batting_order)
            .all()
        )
        for px in xi:
            if px.player_id not in out_ids and px.player_id != striker and px.player_id != non_striker:
                next_batter = px.player_id
                break
        if out_batter != striker:
            # Non-striker run out (Laws 18.11/18.12): striker continues, and a new
            # batter comes in at the non-striker end.
            new_striker = striker
            new_non_striker = next_batter if next_batter else non_striker
        elif over_completed:
            # Striker out AND over ended: incoming batter takes strike, ends swap.
            new_striker = next_batter if next_batter else striker
            new_non_striker = non_striker
        else:
            # Striker out: incoming batter takes strike, non-striker stays.
            new_striker = next_batter if next_batter else striker
            new_non_striker = non_striker
    elif over_completed:
        # Over ended: batters swap ends (Law 18.11).
        new_striker, new_non_striker = non_striker, striker
    else:
        runs_causing_swap = (ball.runs_batter or 0) + (ball.short_runs or 0)
        if runs_causing_swap % 2 == 1:
            new_striker, new_non_striker = non_striker, striker

    innings.current_striker_id = new_striker
    innings.current_non_striker_id = new_non_striker
    return new_striker, new_non_striker


def _wickets_counts_toward_all_out(innings: Innings) -> int:
    """Wickets that reduce the batting side to all-out.

    FR-4.12 / 5.12: a 'retired hurt' batter is out but may return, so it does not
    count toward the all-out threshold (unlike a real dismissal).
    """
    total = 0
    for b in db_sorted_balls(innings):
        if not b.is_wicket:
            continue
        if (b.dismissal_mode or "").lower() == "retired hurt":
            continue
        total += 1
    return total


def _classify_delivery(ball: BallRecord) -> str:
    """FR-4.2/4.5/4.6/4.7: classify a delivery. No-ball overrides Wide (FR-4.7)."""
    et = (ball.extra_type or "").lower()
    if et == "nb":
        return "no_ball"
    if et == "wd":
        return "wide"
    return "valid"


def _validate_striker_at_crease(db: Session, match: Match, innings: Innings, striker_id: int | None) -> None:
    """5.1 step 3: the striker must be a batter of the batting team (at the crease).
    Reject otherwise with a Law citation.

    Note: we validate against the batting TEAM (any batter on that team) rather
    than strictly the playing XI, so a striker can be any eligible batter of the
    team (consistent with the set-strike endpoint).
    """
    if striker_id is None:
        return
    on_batting_team = (
        db.query(Player)
        .join(Team, Player.team_id == Team.id)
        .filter(Player.id == striker_id, Team.match_id == match.id, Team.code == innings.batting_team_id)
        .first()
    )
    if not on_batting_team:
        raise HTTPException(
            status_code=400,
            detail=f"Striker {striker_id} is not a nominated batter of the batting team (not at the crease; Law 32/33)",
        )


def _compute_match_result(db: Session, match: Match, innings_list: list[Innings]) -> tuple[str | None, int | None]:
    """FR-6.5: determine the match result from the two completed innings.

    Supports win by runs, win by wickets, and tie. (Conceded/Awarded/Penalty/Draw
    require manual result input, which no API endpoint exposes yet — see FR-6.5.)

    Returns (result_text, margin). Margin is runs or wickets depending on type.
    """
    if len(innings_list) < 2:
        return None, None
    inn1, inn2 = innings_list[0], innings_list[1]
    runs1 = inn1.total_runs or 0
    runs2 = inn2.total_runs or 0
    xi_size = _batting_xi_size(db, match, inn2.batting_team_id)
    wickets_lost = inn2.total_wickets or 0
    wickets_in_hand = max(0, (xi_size - 1) - wickets_lost)
    team_a_name = match.team_a_name or "Team A"
    team_b_name = match.team_b_name or "Team B"
    name_by_code = {"a": team_a_name, "b": team_b_name}

    if runs2 >= runs1:
        if runs2 == runs1:
            return "Tie", 0
        # Chasing team reached/exceeded the target -> won by wickets (wickets still standing).
        return f"{name_by_code.get(inn2.batting_team_id, inn2.batting_team_id)} won by {wickets_in_hand} wickets", wickets_in_hand

    # Chasing team fell short -> won by runs (whether all out or overs exhausted).
    return f"{name_by_code.get(inn1.batting_team_id, inn1.batting_team_id)} won by {runs1 - runs2} runs", runs1 - runs2


def _auto_award_mvp(db: Session, match: Match) -> None:
    """Auto-award MVP on match completion: runs*1 + wickets*20 + fours*1 + sixes*2 across both innings."""
    innings_list = (
        db.query(Innings)
        .filter(Innings.match_id == match.id)
        .order_by(Innings.innings_number)
        .all()
    )
    points: dict[int, int] = {}
    detail: dict[int, str] = {}
    batter_runs: dict[int, int] = {}
    batter_fours: dict[int, int] = {}
    batter_sixes: dict[int, int] = {}
    bowler_runs: dict[int, int] = {}
    bowler_wkts: dict[int, int] = {}
    bowler_extras: dict[int, int] = {}
    for inn in innings_list:
        balls = db_sorted_balls(inn)
        for b in balls:
            if b.striker_id:
                batter_runs[b.striker_id] = batter_runs.get(b.striker_id, 0) + b.runs_batter
                if b.boundary_type == "4":
                    batter_fours[b.striker_id] = batter_fours.get(b.striker_id, 0) + 1
                elif b.boundary_type == "6":
                    batter_sixes[b.striker_id] = batter_sixes.get(b.striker_id, 0) + 1
            if b.bowler_id:
                charged = b.runs_batter
                if b.extra_type != "bye":
                    charged += b.runs_extras or 0
                bowler_runs[b.bowler_id] = bowler_runs.get(b.bowler_id, 0) + charged
                if b.extra_type:
                    bowler_extras[b.bowler_id] = bowler_extras.get(b.bowler_id, 0) + (b.runs_extras or 0)
                if b.is_wicket and (b.dismissal_mode or "") in _BOWLER_CREDITED_MODES:
                    bowler_wkts[b.bowler_id] = bowler_wkts.get(b.bowler_id, 0) + 1
    all_players = set(list(batter_runs.keys()) + list(bowler_runs.keys()))
    best_id = None
    best_pts = -1
    best_reason = ""
    for pid in all_players:
        pts = batter_runs.get(pid, 0) * 1 + bowler_wkts.get(pid, 0) * 20 + batter_fours.get(pid, 0) * 1 + batter_sixes.get(pid, 0) * 2
        parts = []
        if batter_runs.get(pid, 0):
            parts.append(f"{batter_runs[pid]} runs")
        if bowler_wkts.get(pid, 0):
            parts.append(f"{bowler_wkts[pid]} wkts")
        reason = ", ".join(parts) if parts else "performance"
        if pts > best_pts:
            best_pts = pts
            best_id = pid
            best_reason = reason
    if best_id is None:
        return
    existing = db.query(MVP).filter(MVP.match_id == match.id).first()
    if existing:
        existing.player_id = best_id
        existing.points = best_pts
        existing.reason_summary = f"Auto: {best_reason}"
        existing.awarded_by = match.initiator_session_id
        existing.awarded_at = utcnow()
    else:
        db.add(MVP(
            match_id=match.id,
            player_id=best_id,
            points=best_pts,
            reason_summary=f"Auto: {best_reason}",
            awarded_by=match.initiator_session_id,
        ))
    db.commit()


def _maybe_complete_innings(db: Session, match: Match, innings: Innings, force: bool = False) -> bool:
    """FR-7 step 9 / 5.1: complete an innings when all-out or overs exhausted,
    create innings 2, and (when innings 2 completes) compute the match result and
    set the match to completed. Returns True if the innings was just completed.
    """
    if innings.status != "in_progress":
        return False

    balls = db_sorted_balls(innings)
    valid_balls = sum(1 for b in balls if b.is_valid_ball)
    overs_limit = (match.overs_per_innings or 0) * (match.balls_per_over or 6)
    batting_code = innings.batting_team_id
    xi_size = _batting_xi_size(db, match, batting_code)
    # Retired hurt does not count toward all-out (batter may return).
    # A batting XI of <2 is degenerate: do not auto-complete on 0 wickets
    # (xi_size - 1 would be 0, falsely treating 0 wickets as "all out").
    wickets_all_out = _wickets_counts_toward_all_out(innings)
    all_out = xi_size >= 2 and wickets_all_out >= (xi_size - 1)

    overs_limit = (match.overs_per_innings or 0) * (match.balls_per_over or 6)
    overs_exhausted = overs_limit > 0 and valid_balls >= overs_limit
    target_reached = (
        innings.innings_number == 2
        and innings.target_runs is not None
        and (innings.total_runs or 0) >= innings.target_runs
    )
    if not (force or all_out or overs_exhausted or target_reached):
        return False

    innings.status = "completed"
    innings.overs_bowled = min(float(innings.overs_bowled or 0), float(match.overs_per_innings or 0))

    innings_list = (
        db.query(Innings)
        .filter(Innings.match_id == match.id)
        .order_by(Innings.innings_number)
        .all()
    )

    if innings.innings_number == 1:
        # Create innings 2: teams swap, target = inn1 total + 1.
        next_num = 2
        exists = db.query(Innings).filter(Innings.match_id == match.id, Innings.innings_number == next_num).first()
        if not exists:
            inn2 = Innings(
                match_id=match.id,
                innings_number=next_num,
                batting_team_id=innings.bowling_team_id,
                bowling_team_id=innings.batting_team_id,
                target_runs=(innings.total_runs or 0) + 1,
                status="in_progress",
            )
            # Default the new innings' strike to the first two batters of the new
            # batting team (teams swapped), so the first delivery has valid striker/non-striker.
            new_bat_xi = (
                db.query(PlayingXI)
                .filter(PlayingXI.match_id == match.id, PlayingXI.team_id == inn2.batting_team_id)
                .order_by(PlayingXI.id)
                .all()
            )
            inn2.current_striker_id = new_bat_xi[0].player_id if len(new_bat_xi) > 0 else None
            inn2.current_non_striker_id = new_bat_xi[1].player_id if len(new_bat_xi) > 1 else None
            db.add(inn2)
        db.flush()
    else:
        # Innings 2 complete -> compute match result and complete the match.
        innings_list = (
            db.query(Innings)
            .filter(Innings.match_id == match.id)
            .order_by(Innings.innings_number)
            .all()
        )
        result_text, margin = _compute_match_result(db, match, innings_list)
        innings.result = result_text
        innings.result_margin = margin
        match.result = result_text
        match.result_margin = margin
        match.status = "completed"
        match.updated_at = datetime.now(timezone.utc)
        _log_audit(db, match, match.initiator_session_id, "match_completed", None, result_text or "")
        _auto_award_mvp(db, match)
        return True

    return True


def _team_has_captain(db: Session, match_id: str, code: str) -> bool:
    px = (
        db.query(PlayingXI)
        .filter(PlayingXI.match_id == match_id, PlayingXI.team_id == code, PlayingXI.is_captain.is_(True))
        .first()
    )
    return px is not None


def _both_teams_have_captain(db: Session, match_id: str) -> bool:
    return _team_has_captain(db, match_id, "a") and _team_has_captain(db, match_id, "b")


def _require_scoring_token(match: Match, token: str | None) -> None:
    """FR-2.12: scoring endpoints require the match's scoring token (initiator/scorer)."""
    if not token or not match.scoring_token or token != match.scoring_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing or invalid scoring token",
        )


def _get_or_create_session(db: Session, session_id: str, device_name: str | None = None) -> AnonymousSession:
    """FR-2.1: return the AnonymousSession for session_id, creating it if new."""
    sess = db.query(AnonymousSession).filter(AnonymousSession.session_id == session_id).first()
    if not sess:
        sess = AnonymousSession(session_id=session_id, device_name=device_name)
        db.add(sess)
        db.flush()
    else:
        if device_name:
            sess.device_name = device_name
        sess.last_seen_at = utcnow()
    return sess


def _get_match_role(db: Session, match_id: str, session_id: str) -> MatchRole | None:
    return (
        db.query(MatchRole)
        .filter(MatchRole.match_id == match_id, MatchRole.session_id == session_id)
        .first()
    )


def _require_scoring_rights(
    db: Session,
    match: Match,
    session_id: str | None,
    token: str | None,
) -> None:
    """FR-2.12 / P4: caller may score if they are the initiator (token) or hold an
    approved MatchRole with scoring_rights=true. 403 otherwise.

    Raises 403 if the match is locked and the caller is not the initiator.
    """
    is_initiator = bool(token) and match.scoring_token is not None and token == match.scoring_token

    if is_initiator:
        return

    if session_id:
        role = _get_match_role(db, match.id, session_id)
        if role and role.scoring_rights and role.role in ("initiator", "scorer"):
            return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Missing or invalid scoring credentials (need initiator token or an approved scorer session)",
    )


def _max_overs_for_format(match: Match) -> int | None:
    """FR-4.4: max overs per bowler. T20=4, ODI=10; Test/Custom = unlimited (None)."""
    fmt = (match.format or "").lower()
    if fmt == "t20":
        return 4
    if fmt == "odi":
        return 10
    # Test / Custom / unknown: no per-bowler cap enforced.
    return None


def _log_audit(db: Session, match: Match, actor_session_id: str | None, action: str, target_id: str | None, details: str | None) -> None:
    db.add(AuditLog(
        actor_session_id=actor_session_id,
        action=action,
        match_id=match.id,
        target_id=target_id,
        details=details,
    ))


# ---- Endpoints ----

@app.get("/health", include_in_schema=False)
async def health():
    return {"status": "ok"}


@app.get("/matches", status_code=status.HTTP_200_OK)
async def list_matches(db: Session = Depends(get_db)):
    """List all matches (summary) — used by the HomePage match list."""
    _auto_close_inactive_matches(db)
    matches = db.query(Match).order_by(Match.created_at.desc()).all()
    return {
        "matches": [
            {
                "id": m.id,
                "team_a_name": _title_case(m.team_a_name),
                "team_b_name": _title_case(m.team_b_name),
                "format": m.format,
                "overs_per_innings": m.overs_per_innings,
                "status": m.status,
                "result": _title_case(m.result),
                "date": m.date.isoformat() if m.date else m.created_at.isoformat() if m.created_at else None,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in matches
        ]
    }


@app.post("/matches", status_code=status.HTTP_201_CREATED)
async def create_match(match: MatchCreate, db: Session = Depends(get_db)):
    match_id = str(uuid.uuid4())
    initiator_session_id = str(uuid.uuid4())
    scoring_token = str(uuid.uuid4())
    now = datetime.now(timezone.utc)

    db_match = Match(
        id=match_id,
        team_a_name=match.team_a_name,
        team_b_name=match.team_b_name,
        format=match.format,
        overs_per_innings=match.overs_per_innings,
        date=match.date or now,
        status="created",
        initiator_session_id=initiator_session_id,
        scoring_token=scoring_token,
        created_at=now,
        updated_at=now,
    )
    db.add(db_match)
    db.flush()

    team_a = Team(
        match_id=match_id,
        code="a",
        name=match.team_a_name,
        short_name=match.team_a_name[:3].upper(),
    )
    team_b = Team(
        match_id=match_id,
        code="b",
        name=match.team_b_name,
        short_name=match.team_b_name[:3].upper(),
    )
    db.add(team_a)
    db.add(team_b)
    db.commit()
    db.refresh(db_match)
    _broadcast(match_id)

    return _match_to_dict(db, db_match)


@app.post("/matches/{match_id}/players", response_model=PlayerResponse)
async def add_player(match_id: str, player: PlayerCreate, db: Session = Depends(get_db)):
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")

    team = db.query(Team).filter(Team.match_id == match_id, Team.code == player.team_id).first()
    if not team:
        raise HTTPException(status_code=400, detail=f"Team {player.team_id} not found for match")

    db_player = Player(
        team_id=team.id,
        name=player.name,
        role=player.role,
        jersey_number=player.jersey_number,
    )
    db.add(db_player)
    db.commit()
    db.refresh(db_player)

    return PlayerResponse(
        id=db_player.id,
        name=_title_case(db_player.name),
        role=db_player.role,
        jersey_number=db_player.jersey_number,
        team_id=player.team_id,
    )


@app.post("/matches/{match_id}/playing-xi", status_code=status.HTTP_200_OK)
async def select_playing_xi(match_id: str, request: PlayingXIRequest, db: Session = Depends(get_db)):
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")

    team = db.query(Team).filter(Team.match_id == match_id, Team.code == request.team_id).first()
    if not team:
        raise HTTPException(status_code=400, detail=f"Team {request.team_id} not found")

    players = db.query(Player).filter(Player.team_id == team.id, Player.id.in_(request.player_ids)).all()
    if len(players) != len(request.player_ids):
        raise HTTPException(status_code=400, detail="One or more players not found or not on this team")

    db.query(PlayingXI).filter(PlayingXI.match_id == match_id, PlayingXI.team_id == request.team_id).delete()

    for order, pid in enumerate(request.player_ids, start=1):
        is_captain = (pid == request.captain_id)
        db_px = PlayingXI(
            match_id=match_id,
            team_id=request.team_id,
            player_id=pid,
            batting_order=order,
            is_keeper=False,
            is_captain=is_captain,
        )
        db.add(db_px)

    db.commit()

    px_all = db.query(PlayingXI).filter(PlayingXI.match_id == match_id).all()
    teams_ready = set(px.team_id for px in px_all)
    both_ready = "a" in teams_ready and "b" in teams_ready

    captains_ok = True
    for tid in ["a", "b"]:
        team_px = [px for px in px_all if px.team_id == tid]
        if not any(px.is_captain for px in team_px):
            captains_ok = False
            break

    new_status = "players_selected" if (both_ready and captains_ok) else db_match.status
    if new_status != db_match.status:
        db_match.status = new_status
        db_match.updated_at = datetime.now(timezone.utc)
        db.commit()

    return {
        "match_id": match_id,
        "team_id": request.team_id,
        "player_ids": request.player_ids,
        "captain_id": request.captain_id,
        "both_teams_ready": both_ready,
        "status": new_status,
    }


@app.post("/matches/{match_id}/toss/call", status_code=status.HTTP_200_OK)
async def toss_call(match_id: str, request: TossCallRequest, db: Session = Depends(get_db)):
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")

    # FR-1.9/FR-6: toss is conducted by captains, so both teams must have a
    # designated captain before any call is accepted. (No minimum player count —
    # gully cricket is supported.)
    if not _both_teams_have_captain(db, match_id):
        raise HTTPException(
            status_code=400,
            detail="Both teams must have a designated captain before the toss",
        )

    toss = db.query(Toss).filter(Toss.match_id == match_id).first()
    if not toss:
        toss = Toss(match_id=match_id)
        db.add(toss)
        db.flush()

    if request.team_id == "a":
        toss.team_a_call = request.call
    else:
        toss.team_b_call = request.call

    both_called = bool(toss.team_a_call) and bool(toss.team_b_call)
    db.commit()
    _broadcast(match_id)

    return {
        "match_id": match_id,
        "team_id": request.team_id,
        "call": request.call,
        "both_captains_called": both_called,
        "status": "toss_ready" if both_called else "awaiting_opponent",
    }


class TossFlipRequest(BaseModel):
    coin_result: Optional[str] = None  # optional: "heads" or "tails" (frontend-determined)


@app.post("/matches/{match_id}/toss/flip", status_code=status.HTTP_200_OK)
async def toss_flip(match_id: str, request: Optional[TossFlipRequest] = None, db: Session = Depends(get_db)):
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")

    toss = db.query(Toss).filter(Toss.match_id == match_id).first()
    if not toss or not (toss.team_a_call or toss.team_b_call):
        raise HTTPException(status_code=400, detail="One captain must call before flip")

    # If the frontend specifies the result (where the coin stopped), use it; otherwise flip randomly
    coin_result = (request.coin_result if request and request.coin_result in ("heads", "tails") else None) or secrets.choice(["heads", "tails"])
    if toss.team_a_call:
        winner_team_id = "a" if toss.team_a_call == coin_result else "b"
    else:
        winner_team_id = "b" if toss.team_b_call == coin_result else "a"

    toss.coin_result = coin_result
    toss.winner_team_id = winner_team_id
    db.commit()
    _broadcast(match_id)

    return {
        "match_id": match_id,
        "coin_result": coin_result,
        "winner_team_id": winner_team_id,
        "calls": {"a": toss.team_a_call, "b": toss.team_b_call},
    }


@app.post("/matches/{match_id}/toss/decision", status_code=status.HTTP_200_OK)
async def toss_decision(match_id: str, request: TossDecisionRequest, db: Session = Depends(get_db)):
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")

    toss = db.query(Toss).filter(Toss.match_id == match_id).first()
    if not toss or not toss.winner_team_id:
        raise HTTPException(status_code=400, detail="Toss not yet flipped")

    if request.team_id != toss.winner_team_id:
        raise HTTPException(status_code=403, detail="Only toss winner can decide")

    toss.toss_decision = request.decision
    db_match.toss_decision = request.decision
    db_match.toss_winner_team_id = request.team_id
    db_match.status = "in_progress"
    db_match.updated_at = datetime.now(timezone.utc)

    if request.decision == "bat":
        db_match.batting_team_id = request.team_id
        db_match.bowling_team_id = "b" if request.team_id == "a" else "a"
    else:
        db_match.bowling_team_id = request.team_id
        db_match.batting_team_id = "b" if request.team_id == "a" else "a"

    # Default the first delivery: striker/non-striker = first 2 batters of the
    # batting team, and a default bowler from the bowling team. This prevents
    # recording the first ball with null striker/non-striker/bowler (422).
    batting_xi = (
        db.query(PlayingXI)
        .filter(PlayingXI.match_id == match_id, PlayingXI.team_id == db_match.batting_team_id)
        .order_by(PlayingXI.id)
        .all()
    )
    bowling_xi = (
        db.query(PlayingXI)
        .filter(PlayingXI.match_id == match_id, PlayingXI.team_id == db_match.bowling_team_id)
        .order_by(PlayingXI.id)
        .all()
    )
    first_striker = batting_xi[0].player_id if len(batting_xi) > 0 else None
    first_non_striker = batting_xi[1].player_id if len(batting_xi) > 1 else None
    default_bowler = bowling_xi[0].player_id if len(bowling_xi) > 0 else None

    innings = Innings(
        match_id=match_id,
        innings_number=1,
        batting_team_id=db_match.batting_team_id,
        bowling_team_id=db_match.bowling_team_id,
        target_runs=None,
        status="in_progress",
        current_striker_id=first_striker,
        current_non_striker_id=first_non_striker,
    )
    db.add(innings)
    db.commit()
    db.refresh(innings)
    _broadcast(match_id)

    return {
        "match_id": match_id,
        "decision": request.decision,
        "winner_team_id": request.team_id,
        "match_status": db_match.status,
        "innings_1_started": True,
    }


@app.post("/matches/{match_id}/toss/reset", status_code=status.HTTP_200_OK)
async def reset_toss(match_id: str, db: Session = Depends(get_db)):
    """Reset the toss so captains can call heads/tails again (only before a decision starts innings)."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")

    # Don't allow reset once innings have started (decision already confirmed)
    if db_match.status == "in_progress" and db_match.batting_team_id:
        raise HTTPException(status_code=400, detail="Cannot reset toss after the match has started")

    toss = db.query(Toss).filter(Toss.match_id == match_id).first()
    if toss:
        toss.team_a_call = ""
        toss.team_b_call = ""
        toss.coin_result = ""
        toss.winner_team_id = None
        toss.toss_decision = None
        db.commit()
        _broadcast(match_id)

    return {"match_id": match_id, "reset": True}


@app.post("/matches/{match_id}/strike", status_code=status.HTTP_200_OK)
async def set_strike(match_id: str, request: SetStrikeRequest, db: Session = Depends(get_db)):
    """Set the current striker/non-striker for the in-progress innings (manual correction)."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    innings = (
        db.query(Innings)
        .filter(Innings.match_id == match_id, Innings.status == "in_progress")
        .order_by(Innings.innings_number.desc())
        .first()
    )
    if not innings:
        raise HTTPException(status_code=400, detail="No in-progress innings")
    # Validate both players belong to the batting TEAM (eligible batters).
    batting_team = innings.batting_team_id
    for pid in (request.striker_id, request.non_striker_id):
        ok = (
            db.query(Player)
            .filter(Player.id == pid, Player.team_id.in_(
                db.query(Team.id).filter(Team.match_id == match_id, Team.code == batting_team)
            ))
            .first()
        )
        if not ok:
            raise HTTPException(status_code=400, detail=f"Player {pid} is not in the batting team")
    if request.striker_id == request.non_striker_id:
        raise HTTPException(status_code=400, detail="Striker and non-striker must be different")
    innings.current_striker_id = request.striker_id
    innings.current_non_striker_id = request.non_striker_id
    db.commit()
    _broadcast(match_id)
    return {
        "match_id": match_id,
        "innings_number": innings.innings_number,
        "striker_id": request.striker_id,
        "non_striker_id": request.non_striker_id,
    }

@app.post("/matches/{match_id}/innings/end", status_code=status.HTTP_200_OK)
async def end_innings(match_id: str, db: Session = Depends(get_db), x_scoring_token: str | None = Header(default=None), x_session_id: str | None = Header(default=None)):
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    _require_scoring_rights(db, db_match, x_session_id, x_scoring_token)
    innings = db.query(Innings).filter(Innings.match_id == match_id, Innings.status == "in_progress").order_by(Innings.innings_number.desc()).first()
    if not innings:
        raise HTTPException(status_code=400, detail="No in-progress innings")
    completed = _maybe_complete_innings(db, db_match, innings, force=True)
    db.commit()
    _broadcast(match_id)
    return {"match_id": match_id, "innings_number": innings.innings_number, "completed": completed, "match_status": db_match.status}


@app.post("/matches/{match_id}/balls", status_code=status.HTTP_201_CREATED)
async def record_ball(
    match_id: str,
    ball: BallRecord,
    db: Session = Depends(get_db),
    x_scoring_token: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
):
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")

    # FR-2.12 / P4: initiator (token) or an approved scorer session may record balls.
    _require_scoring_rights(db, db_match, x_session_id, x_scoring_token)

    # FR-10.2: a locked match rejects scoring edits.
    if db_match.status == "locked":
        raise HTTPException(status_code=403, detail="Match is locked")

    if db_match.status != "in_progress":
        raise HTTPException(status_code=400, detail="Match not in progress")

    innings = db.query(Innings).filter(
        Innings.match_id == match_id,
        Innings.innings_number == ball.innings_id,
    ).first()
    if not innings:
        raise HTTPException(status_code=400, detail="Innings not found")

    if innings.status != "in_progress":
        raise HTTPException(status_code=400, detail="Innings not in progress")

    # 5.1 step 3: striker must be a nominated batter at the crease (batting XI).
    _validate_striker_at_crease(db, db_match, innings, ball.striker_id)

    balls = sorted(innings.balls, key=lambda b: (b.over_number, b.ball_number))

    # FR-4.4: max overs per bowler per innings, per format (T20=4, ODI=10).
    max_overs = _max_overs_for_format(db_match)
    if max_overs is not None:
        bowler_valid_balls = sum(
            1 for b in balls if b.bowler_id == ball.bowler_id and b.is_valid_ball
        )
        if bowler_valid_balls >= max_overs * db_match.balls_per_over:
            raise HTTPException(status_code=400, detail="Bowler has bowled maximum overs")

    # FR-4.3: no consecutive overs by the same bowler.
    if balls:
        last_over = max(b.over_number for b in balls)
        last_over_bowler = next(
            (b.bowler_id for b in balls if b.over_number == last_over),
            None,
        )
        if ball.bowler_id == last_over_bowler and ball.over_number == last_over + 1:
            raise HTTPException(
                status_code=400,
                detail="Bowler cannot bowl consecutive overs",
            )

    # Get or create the over.
    over = db.query(Over).filter(
        Over.innings_id == innings.id,
        Over.over_number == ball.over_number,
    ).first()
    if not over:
        over = Over(
            innings_id=innings.id,
            over_number=ball.over_number,
            bowler_id=ball.bowler_id,
        )
        db.add(over)
        db.flush()
    elif over.bowler_id != ball.bowler_id and over.balls_valid == 0:
        # First ball of a new over sets the bowler.
        over.bowler_id = ball.bowler_id

    # Phase 5 / FR-4.5-4.11: compute effective runs (boundary greater-of,
    # nb/wd +1 extras, deliberate short-run 5-run penalty) BEFORE persisting.
    eff_batter, eff_extras, eff_penalty = _compute_runs(ball)

    # FR-4.5 / 5.5: server-side free-hit. A no-ball sets free_hit_pending; the
    # NEXT delivery is a free hit (client may not set it). Consume the flag here.
    is_free_hit_eff = ball.is_free_hit or innings.free_hit_pending
    if innings.free_hit_pending:
        innings.free_hit_pending = False
    if (ball.extra_type or "").lower() == "nb":
        # A no-ball sets free_hit for the next delivery (FR-4.5 / 5.5).
        innings.free_hit_pending = True

    db_ball = Ball(
        innings_id=innings.id,
        over_id=over.id,
        over_number=ball.over_number,
        ball_number=ball.ball_number,
        striker_id=ball.striker_id,
        non_striker_id=ball.non_striker_id,
        bowler_id=ball.bowler_id,
        runs_batter=eff_batter,
        runs_extras=eff_extras,
        extra_type=ball.extra_type,
        penalty_runs=eff_penalty,
        is_wicket=ball.is_wicket,
        dismissal_mode=ball.dismissal_mode,
        fielder_id=ball.fielder_id,
        short_runs=ball.short_runs,
        deliberate_short_run=ball.deliberate_short_run,
        boundary_type=str(ball.boundary_type) if ball.boundary_type else None,
        is_free_hit=is_free_hit_eff,
        is_valid_ball=ball.is_valid_ball,
        created_at=datetime.now(timezone.utc),
    )
    # Assign the relationship (not just innings_id) so the in-session
    # `innings.balls` collection includes this delivery before we checksum.
    db_ball.innings = innings
    db.add(db_ball)

    # Phase 5: validate striker/dismissal legality and persist the Wicket row.
    # Flushes so db_ball.id is available for the Wicket FK. If this raises, the
    # transaction is discarded (no commit below) and the client gets a 400.
    db.flush()
    _apply_delivery_effects(db, db_match, innings, ball, db_ball, effective_free_hit=is_free_hit_eff)

    # Flush again so the Wicket row (and any new batter) is visible to
    # _advance_strike's out-batter query below.
    db.flush()

    if ball.is_valid_ball:
        over.balls_valid = (over.balls_valid or 0) + 1

    innings.total_runs = (innings.total_runs or 0) + eff_batter + eff_extras + eff_penalty
    if ball.is_wicket:
        innings.total_wickets = (innings.total_wickets or 0) + 1
    # Recompute overs bowled from the valid-ball count (NOT incremental rounding,
    # which drifts on Numeric columns). NB/Wide (invalid) do not count.
    valid_count = sum(1 for b in balls if b.is_valid_ball) + (1 if ball.is_valid_ball else 0)
    innings.overs_bowled = round(valid_count / float(db_match.balls_per_over or 6), 2)

    # Phase 5 / FR-7 step 9: complete the innings (all-out or overs exhausted),
    # auto-create innings 2, and when innings 2 finishes compute the match result.
    innings_just_completed = _maybe_complete_innings(db, db_match, innings)

    # Over completion: when the current over reaches 6 valid balls, mark it
    # complete and signal that a new over should begin with a new bowler (FR-7 step 8).
    over_completed = False
    next_bowler_id = None
    if ball.is_valid_ball and (over.balls_valid or 0) >= db_match.balls_per_over:
        over.completed_at = datetime.now(timezone.utc)
        over_completed = True
        # Suggest a bowler from the bowling team who did not bowl the previous over.
        bowling_players = (
            db.query(Player)
            .join(Team, Player.team_id == Team.id)
            .filter(Team.match_id == match_id, Team.code == db_match.bowling_team_id)
            .all()
        )
        recent_bowlers = {b.bowler_id for b in balls[-6:] if b.is_valid_ball}
        candidates = [p.id for p in bowling_players if p.id not in recent_bowlers]
        next_bowler_id = candidates[0] if candidates else (bowling_players[0].id if bowling_players else None)

    # Strike rotation (FR-4.13 / Laws 18.11-18.13): persist and return the
    # authoritative next striker/non-striker (odd runs swap, wicket -> next
    # batter, over completion -> swap ends).
    next_striker_id, next_non_striker_id = _advance_strike(
        db, db_match, innings, ball, over_completed
    )

    # Flush so the new delivery is in the relationship collection before
    # hashing (the checksum must include the ball just recorded).
    db.flush()

    # Recompute checksum after the delivery (FR-4.16).
    db_match.checksum = _compute_checksum(innings)

    # Audit trail (FR-10.1).
    _log_audit(
        db, db_match, None, "ball_recorded", str(db_ball.id),
        f"over {ball.over_number}.{ball.ball_number} runs={ball.runs_batter}+{ball.runs_extras} wicket={ball.is_wicket}",
    )

    db_match.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(db_ball)
    _broadcast(match_id)

    return {
        "ball_id": db_ball.id,
        "innings_id": ball.innings_id,
        "over_number": ball.over_number,
        "ball_number": ball.ball_number,
        "runs_batter": ball.runs_batter,
        "runs_extras": ball.runs_extras,
        "is_wicket": ball.is_wicket,
        "innings_total_runs": innings.total_runs,
        "innings_total_wickets": innings.total_wickets,
        "delivery": _classify_delivery(ball),
        "over_completed": over_completed,
        "next_bowler_id": next_bowler_id,
        "striker_id": next_striker_id,
        "non_striker_id": next_non_striker_id,
        "innings_completed": innings_just_completed,
        "match_status": db_match.status,
        "checksum": db_match.checksum,
    }


def resolve_match(db: Session, match_id: str) -> Match | None:
    """Resolve a match by full UUID or short ID (first 8 chars of the UUID)."""
    if not match_id:
        return None
    db_match = db.query(Match).filter(Match.id == match_id).first()
    if db_match:
        return db_match
    # Prefix match for short IDs (e.g. "38ee0927" matches the full UUID).
    return db.query(Match).filter(Match.id.like(match_id + "%")).first()


@app.get("/matches/{match_id}", status_code=status.HTTP_200_OK)
async def get_match(match_id: str, db: Session = Depends(get_db)):
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    _auto_close_inactive_matches(db)
    db_match = resolve_match(db, match_id)
    return _match_to_dict(db, db_match)


@app.get("/matches/{match_id}/public", status_code=status.HTTP_200_OK)
async def get_match_public(match_id: str, db: Session = Depends(get_db)):
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    toss = db.query(Toss).filter(Toss.match_id == match_id).first()
    return {
        "id": db_match.id,
        "team_a_name": db_match.team_a_name,
        "team_b_name": db_match.team_b_name,
        "format": db_match.format,
        "overs_per_innings": db_match.overs_per_innings,
        "status": db_match.status,
        "total_runs": float(db_match.team_a_score or 0),
        "total_wickets": float(db_match.team_b_score or 0),
        "toss_result": {
            "team_a_call": toss.team_a_call if toss else None,
            "team_b_call": toss.team_b_call if toss else None,
            "coin_result": toss.coin_result if toss else None,
            "winner_team_id": toss.winner_team_id if toss else None,
            "decision": toss.toss_decision if toss else None,
        } if toss else None,
    }


@app.post("/matches/{match_id}/balls/{ball_id}/undo", status_code=status.HTTP_200_OK)
async def undo_ball(
    match_id: str,
    ball_id: int,
    db: Session = Depends(get_db),
    x_scoring_token: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
):
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")

    _require_scoring_rights(db, db_match, x_session_id, x_scoring_token)

    # FR-10.2: a locked match rejects scoring edits (including undo).
    if db_match.status == "locked":
        raise HTTPException(status_code=403, detail="Match is locked")

    ball = db.query(Ball).filter(Ball.id == ball_id).first()
    if not ball:
        raise HTTPException(status_code=404, detail="Ball not found")

    innings = db.query(Innings).filter(Innings.id == ball.innings_id).first()
    if not innings or innings.match_id != match_id:
        raise HTTPException(status_code=404, detail="Ball not found in this match")

    # Remove any wicket row tied to this delivery so the striker can bat again.
    wicket = db.query(Wicket).filter(Wicket.ball_id == ball.id).first()
    if wicket:
        db.delete(wicket)

    db.delete(ball)

    innings.total_runs = max(0, (innings.total_runs or 0) - ball.runs_batter - ball.runs_extras - ball.penalty_runs)
    if ball.is_wicket:
        innings.total_wickets = max(0, (innings.total_wickets or 0) - 1)
    # Recompute overs bowled from remaining valid balls (exclude the undone one).
    remaining_valid = sum(
        1 for b in innings.balls if b.is_valid_ball and b.id != ball.id
    )
    innings.overs_bowled = round(remaining_valid / float(db_match.balls_per_over or 6), 2)

    # Recompute checksum so it always reflects the current delivery log (FR-4.16).
    db_match.checksum = _compute_checksum(innings)

    # Audit trail (FR-10.1).
    _log_audit(
        db, db_match, None, "ball_undone", str(ball.id),
        f"undo over {ball.over_number}.{ball.ball_number}",
    )

    db_match.updated_at = datetime.now(timezone.utc)
    db.commit()
    _broadcast(match_id)

    return {
        "message": "Ball undone",
        "removed_ball": {
            "id": ball.id,
            "innings_id": ball.innings_id,
            "over_number": ball.over_number,
            "ball_number": ball.ball_number,
        },
    }


# ---- Request/response schemas for Phase 4.9 endpoints ----

class ScoringRequestCreate(BaseModel):
    session_id: str = Field(..., min_length=1)
    device_name: Optional[str] = None


class ScoringRejectRequest(BaseModel):
    pass  # no body required


# ---- Phase 4.9 supplementary endpoints (not gated on Phase 5 innings completion) ----

def _initiator_or_403(db: Session, match: Match, token: str | None) -> None:
    """Initiator-only endpoints require the match scoring token."""
    if not token or not match.scoring_token or token != match.scoring_token:
        raise HTTPException(status_code=403, detail="Only the initiator can perform this action")


@app.get("/matches/{match_id}/toss", status_code=status.HTTP_200_OK)
async def get_toss(match_id: str, db: Session = Depends(get_db)):
    """FR-3.4: public toss result (both calls, coin result, winner, decision)."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    toss = db.query(Toss).filter(Toss.match_id == match_id).first()
    if not toss:
        return {"match_id": match_id, "toss": None}
    return {
        "match_id": match_id,
        "team_a_call": toss.team_a_call or None,
        "team_b_call": toss.team_b_call or None,
        "coin_result": toss.coin_result or None,
        "winner_team_id": toss.winner_team_id,
        "toss_decision": toss.toss_decision,
    }


@app.post("/matches/{match_id}/request-scoring", status_code=status.HTTP_201_CREATED)
async def request_scoring(match_id: str, request: ScoringRequestCreate, db: Session = Depends(get_db)):
    """FR-2.6: an anonymous session requests scoring rights."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")

    _get_or_create_session(db, request.session_id, request.device_name)

    # Duplicate pending request for the same session/match -> return it.
    existing = (
        db.query(ScoringRequest)
        .filter(ScoringRequest.match_id == match_id,
                ScoringRequest.session_id == request.session_id,
                ScoringRequest.status == "pending")
        .first()
    )
    if existing:
        return {"request_id": existing.id, "status": existing.status, "duplicate": True}

    req = ScoringRequest(
        match_id=match_id,
        session_id=request.session_id,
        device_name=request.device_name,
        status="pending",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    _log_audit(db, db_match, request.session_id, "scoring_requested", str(req.id), request.device_name)
    db.commit()
    return {"request_id": req.id, "status": req.status, "duplicate": False}


@app.get("/matches/{match_id}/scoring-requests", status_code=status.HTTP_200_OK)
async def list_scoring_requests(
    match_id: str,
    db: Session = Depends(get_db),
    x_scoring_token: str | None = Header(default=None),
):
    """FR-2.7: initiator lists pending scoring requests."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    _initiator_or_403(db, db_match, x_scoring_token)

    requests = (
        db.query(ScoringRequest)
        .filter(ScoringRequest.match_id == match_id, ScoringRequest.status == "pending")
        .order_by(ScoringRequest.id)
        .all()
    )
    return {
        "match_id": match_id,
        "requests": [
            {
                "request_id": r.id,
                "session_id": r.session_id,
                "device_name": r.device_name,
                "status": r.status,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in requests
        ],
    }


@app.post("/matches/{match_id}/scoring-requests/{request_id}/approve", status_code=status.HTTP_200_OK)
async def approve_scoring_request(
    match_id: str,
    request_id: int,
    db: Session = Depends(get_db),
    x_scoring_token: str | None = Header(default=None),
):
    """FR-2.8: initiator approves; grants scoring_rights + role=scorer to the requestor."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    _initiator_or_403(db, db_match, x_scoring_token)

    req = (
        db.query(ScoringRequest)
        .filter(ScoringRequest.id == request_id, ScoringRequest.match_id == match_id)
        .first()
    )
    if not req:
        raise HTTPException(status_code=404, detail="Scoring request not found")
    if req.status != "pending":
        raise HTTPException(status_code=400, detail=f"Request is not pending (status={req.status})")

    # Grant the scorer role + rights.
    existing_role = _get_match_role(db, match_id, req.session_id)
    if existing_role:
        existing_role.role = "scorer"
        existing_role.scoring_rights = True
        existing_role.approved_by_session_id = db_match.initiator_session_id
        existing_role.approved_at = utcnow()
    else:
        db.add(MatchRole(
            match_id=match_id,
            session_id=req.session_id,
            role="scorer",
            scoring_rights=True,
            approved_by_session_id=db_match.initiator_session_id,
            approved_at=utcnow(),
        ))

    req.status = "approved"
    req.decided_at = utcnow()
    req.decided_by_session_id = db_match.initiator_session_id
    db.commit()
    _log_audit(db, db_match, db_match.initiator_session_id, "scoring_request_approved", str(req.id), req.session_id)
    db.commit()
    return {"request_id": req.id, "status": req.status, "session_id": req.session_id}


@app.post("/matches/{match_id}/scoring-requests/{request_id}/reject", status_code=status.HTTP_200_OK)
async def reject_scoring_request(
    match_id: str,
    request_id: int,
    db: Session = Depends(get_db),
    x_scoring_token: str | None = Header(default=None),
):
    """FR-2.9: initiator rejects a pending scoring request."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    _initiator_or_403(db, db_match, x_scoring_token)

    req = (
        db.query(ScoringRequest)
        .filter(ScoringRequest.id == request_id, ScoringRequest.match_id == match_id)
        .first()
    )
    if not req:
        raise HTTPException(status_code=404, detail="Scoring request not found")
    if req.status != "pending":
        raise HTTPException(status_code=400, detail=f"Request is not pending (status={req.status})")

    req.status = "rejected"
    req.decided_at = utcnow()
    req.decided_by_session_id = db_match.initiator_session_id
    db.commit()
    _log_audit(db, db_match, db_match.initiator_session_id, "scoring_request_rejected", str(req.id), req.session_id)
    db.commit()
    return {"request_id": req.id, "status": req.status}


@app.post("/matches/{match_id}/scoring-rights/revoke", status_code=status.HTTP_200_OK)
async def revoke_scoring_rights(
    match_id: str,
    payload: ScoringRequestCreate,
    db: Session = Depends(get_db),
    x_scoring_token: str | None = Header(default=None),
):
    """FR-2.10: initiator revokes a scorer's rights (not if match locked)."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    _initiator_or_403(db, db_match, x_scoring_token)
    if db_match.status == "locked":
        raise HTTPException(status_code=400, detail="Cannot revoke rights on a locked match")

    role = _get_match_role(db, match_id, payload.session_id)
    if not role or not role.scoring_rights:
        raise HTTPException(status_code=404, detail="No scoring rights found for that session")
    role.scoring_rights = False
    db.commit()
    _log_audit(db, db_match, db_match.initiator_session_id, "scoring_rights_revoked", payload.session_id, None)
    db.commit()
    return {"match_id": match_id, "session_id": payload.session_id, "scoring_rights": False}


@app.post("/matches/{match_id}/transfer-ownership", status_code=status.HTTP_200_OK)
async def transfer_ownership(
    match_id: str,
    payload: ScoringRequestCreate,
    db: Session = Depends(get_db),
    x_scoring_token: str | None = Header(default=None),
):
    """FR-2.11: initiator transfers ownership (initiator role) to another session."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    _initiator_or_403(db, db_match, x_scoring_token)

    _get_or_create_session(db, payload.session_id, payload.device_name)
    new_role = _get_match_role(db, match_id, payload.session_id)
    if not new_role:
        db.add(MatchRole(
            match_id=match_id,
            session_id=payload.session_id,
            role="initiator",
            scoring_rights=True,
            approved_by_session_id=db_match.initiator_session_id,
            approved_at=utcnow(),
        ))
    else:
        new_role.role = "initiator"
        new_role.scoring_rights = True

    old_role = _get_match_role(db, match_id, db_match.initiator_session_id)
    if old_role:
        old_role.role = "scorer"
        old_role.scoring_rights = False

    previous_initiator = db_match.initiator_session_id
    # Rotate the scoring token so the previous initiator loses initiator privileges.
    # The new initiator receives the rotated token in the response.
    new_token = str(uuid.uuid4())
    db_match.initiator_session_id = payload.session_id
    db_match.scoring_token = new_token
    db.commit()
    _log_audit(db, db_match, previous_initiator, "ownership_transferred", payload.session_id, None)
    db.commit()
    return {
        "match_id": match_id,
        "new_initiator_session_id": payload.session_id,
        "new_scoring_token": new_token,
    }


# ---- Scorecard / checksum / export (read-only, buildable from logged deliveries) ----

def _build_scorecard(db: Session, match: Match) -> dict:
    """Build a scorecard from logged innings/balls. Match result (win-by) is
    computed in Phase 5; here we present the per-innings tables."""
    innings_list = db.query(Innings).filter(Innings.match_id == match.id).order_by(Innings.innings_number).all()
    innings_data = []
    for inn in innings_list:
        balls = sorted(inn.balls, key=lambda b: (b.over_number, b.ball_number))

        # Batting aggregation per striker.
        batter_runs: dict[int, int] = {}
        batter_balls: dict[int, int] = {}
        batter_fours: dict[int, int] = {}
        batter_sixes: dict[int, int] = {}
        batter_out: dict[int, bool] = {}
        for b in balls:
            key = b.striker_id
            if key is None:
                continue
            batter_runs[key] = batter_runs.get(key, 0) + b.runs_batter
            if b.is_valid_ball:
                batter_balls[key] = batter_balls.get(key, 0) + 1
            if b.boundary_type == "4":
                batter_fours[key] = batter_fours.get(key, 0) + 1
            elif b.boundary_type == "6":
                batter_sixes[key] = batter_sixes.get(key, 0) + 1
            if b.is_wicket:
                batter_out[key] = True

        # Bowling aggregation per bowler.
        bowl_overs: dict[int, int] = {}
        bowl_runs: dict[int, int] = {}
        bowl_wkts: dict[int, int] = {}
        bowl_balls: dict[int, int] = {}
        bowl_extras: dict[int, int] = {}
        for b in balls:
            key = b.bowler_id
            if key is None:
                continue
            if b.is_valid_ball:
                bowl_overs[key] = bowl_overs.get(key, 0) + 1
            bowl_balls[key] = bowl_balls.get(key, 0) + 1
            # extras given by bowler
            if b.extra_type in ("nb", "wd"):
                bowl_extras[key] = bowl_extras.get(key, 0) + (b.runs_extras or 0)
            # Bowling-analysis runs charged to the bowler (FR-4.8/FR-4.9):
            # batter runs + extras, BUT byes are NOT debited to the bowler and
            # penalty runs are NOT debited to the bowler (they go to the fielding
            # side). Leg byes / no-balls / wides ARE debited to the bowler.
            bowler_charged = b.runs_batter
            if b.extra_type != "bye":
                bowler_charged += b.runs_extras
            bowl_runs[key] = bowl_runs.get(key, 0) + bowler_charged
            # Credit wickets to the bowler only for bowler-credited dismissals
            # (run out, hit the ball twice, obstructing, handled, retired hurt
            # are not bowler credits). Laws 32-40.
            if b.is_wicket and (b.dismissal_mode or "") in _BOWLER_CREDITED_MODES:
                bowl_wkts[key] = bowl_wkts.get(key, 0) + 1

        # Extras breakdown.
        extras = {"nb": 0, "wd": 0, "bye": 0, "lb": 0, "penalty": 0}
        for b in balls:
            if b.extra_type in extras:
                extras[b.extra_type] += b.runs_extras or 0
            extras["penalty"] += b.penalty_runs or 0

        # Batting order per player (from Playing XI), fallback to first striker appearance order.
        px_batting = (
            db.query(PlayingXI)
            .filter(PlayingXI.match_id == match.id, PlayingXI.team_id == inn.batting_team_id)
            .all()
        )
        px_order = {px.player_id: px.batting_order for px in px_batting}
        first_striker_order: dict[int, int] = {}
        for idx, b in enumerate(balls):
            if b.striker_id and b.striker_id not in first_striker_order:
                first_striker_order[b.striker_id] = idx

        batting = [
            {
                "striker_id": sid,
                "runs": runs,
                "balls": batter_balls.get(sid, 0),
                "fours": batter_fours.get(sid, 0),
                "sixes": batter_sixes.get(sid, 0),
                "dismissed": batter_out.get(sid, False),
            }
            for sid, runs in sorted(
                batter_runs.items(),
                key=lambda kv: (px_order.get(kv[0], 9999), first_striker_order.get(kv[0], 9999)),
            )
        ]
        bowling = [
            {
                "bowler_id": bid,
                "overs": bowl_overs.get(bid, 0),
                "balls": bowl_balls.get(bid, 0),
                "runs": bowl_runs.get(bid, 0),
                "wickets": bowl_wkts.get(bid, 0),
                "extras": bowl_extras.get(bid, 0),
            }
            for bid, _ in sorted(bowl_runs.items())
        ]

        innings_data.append({
            "innings_number": inn.innings_number,
            "batting_team_id": inn.batting_team_id,
            "bowling_team_id": inn.bowling_team_id,
            "total_runs": inn.total_runs,
            "total_wickets": inn.total_wickets,
            "overs_bowled": float(inn.overs_bowled or 0),
            "extras": extras,
            "batting": batting,
            "bowling": bowling,
        })

    return {
        "match_id": match.id,
        "team_a_name": _title_case(match.team_a_name),
        "team_b_name": _title_case(match.team_b_name),
        "format": match.format,
        "innings": innings_data,
        # Result/super-over/fow are finalized in Phase 5; present what is logged.
        "result": _title_case(match.result),
    }


@app.get("/matches/{match_id}/scorecard", status_code=status.HTTP_200_OK)
async def get_scorecard(match_id: str, db: Session = Depends(get_db)):
    """Full scorecard built from logged deliveries (result finalized in Phase 5)."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    return _build_scorecard(db, db_match)


@app.get("/matches/{match_id}/checksum", status_code=status.HTTP_200_OK)
async def get_checksum(match_id: str, db: Session = Depends(get_db)):
    """FR-4.16: recompute the integrity hash from the current delivery log."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    innings = db.query(Innings).filter(Innings.match_id == match_id).all()
    # Combine per-innings checksums into a match-level hash (stable, content-based).
    import hashlib
    parts = []
    for inn in sorted(innings, key=lambda i: i.innings_number):
        parts.append(f"{inn.innings_number}:{_compute_checksum(inn)}")
    combined = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
    return {"match_id": match_id, "checksum": combined, "stored_checksum": db_match.checksum}


@app.get("/matches/{match_id}/export/json", status_code=status.HTTP_200_OK)
async def export_json(match_id: str, db: Session = Depends(get_db)):
    """FR-8.2: export the full match as JSON."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    return _match_to_dict(db, db_match)


@app.post("/import/json", status_code=status.HTTP_201_CREATED)
async def import_json(payload: dict, db: Session = Depends(get_db)):
    """FR-8.5: import a match from JSON (export.json round-trip)."""
    if not isinstance(payload, dict) or "id" not in payload or "team_a_name" not in payload:
        raise HTTPException(status_code=422, detail="Invalid match JSON")

    existing = db.query(Match).filter(Match.id == payload["id"]).first()
    if existing:
        raise HTTPException(status_code=409, detail="Match with this id already exists")

    now = datetime.now(timezone.utc)
    db_match = Match(
        id=payload["id"],
        team_a_name=payload["team_a_name"],
        team_b_name=payload["team_b_name"],
        format=payload.get("format", "T20"),
        overs_per_innings=payload.get("overs_per_innings", 20),
        status=payload.get("status", "created"),
        initiator_session_id=payload.get("initiator_session_id") or str(uuid.uuid4()),
        scoring_token=payload.get("scoring_token") or str(uuid.uuid4()),
        created_at=now,
        updated_at=now,
    )
    db.add(db_match)
    db.flush()

    for t in payload.get("teams", []):
        db.add(Team(
            match_id=db_match.id,
            code=t.get("code", "a"),
            name=t.get("name", ""),
            short_name=t.get("short_name"),
        ))
    db.commit()
    return {"id": db_match.id, "status": db_match.status, "imported": True}


# ---- Phase 4.9 endpoints gated on Phase 5 innings-completion / result ----

def _require_completed_or_locked(match: Match) -> None:
    if match.status not in ("completed", "locked"):
        raise HTTPException(status_code=400, detail=f"Match is not completed (status={match.status})")


@app.post("/matches/{match_id}/confirm", status_code=status.HTTP_200_OK)
async def confirm_scores(
    match_id: str,
    db: Session = Depends(get_db),
    x_scoring_token: str | None = Header(default=None),
):
    """FR-6.9: initiator confirms the correctness of the scores (requires completed)."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    _initiator_or_403(db, db_match, x_scoring_token)
    _require_completed_or_locked(db_match)
    _log_audit(db, db_match, db_match.initiator_session_id, "scores_confirmed", None, None)
    db.commit()
    _broadcast(match_id)
    return {"match_id": match_id, "confirmed": True, "status": db_match.status}


@app.post("/matches/{match_id}/lock", status_code=status.HTTP_200_OK)
async def lock_match(
    match_id: str,
    db: Session = Depends(get_db),
    x_scoring_token: str | None = Header(default=None),
):
    """FR-6.9 / FR-10.2: lock the completed result (audit logged)."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    _initiator_or_403(db, db_match, x_scoring_token)
    _require_completed_or_locked(db_match)
    if db_match.status == "locked":
        raise HTTPException(status_code=400, detail="Match already locked")
    db_match.status = "locked"
    db_match.locked_at = utcnow()
    db_match.updated_at = utcnow()
    db.commit()
    _log_audit(db, db_match, db_match.initiator_session_id, "match_locked", None, db_match.status)
    db.commit()
    _broadcast(match_id)
    return {"match_id": match_id, "locked": True, "status": db_match.status}


@app.post("/matches/{match_id}/unlock", status_code=status.HTTP_200_OK)
async def unlock_match(
    match_id: str,
    db: Session = Depends(get_db),
    x_scoring_token: str | None = Header(default=None),
):
    """FR-10.2: initiator unlocks a locked match (audit logged)."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    _initiator_or_403(db, db_match, x_scoring_token)
    if db_match.status != "locked":
        raise HTTPException(status_code=400, detail="Match is not locked")
    db_match.status = "completed"
    db_match.locked_at = None
    db_match.updated_at = utcnow()
    db.commit()
    _log_audit(db, db_match, db_match.initiator_session_id, "match_unlocked", None, None)
    db.commit()
    _broadcast(match_id)
    return {"match_id": match_id, "locked": False, "status": db_match.status}


class MvpAwardRequest(BaseModel):
    player_id: int
    points: int = 0
    reason_summary: Optional[str] = None


@app.post("/matches/{match_id}/mvp/award", status_code=status.HTTP_201_CREATED)
async def award_mvp(
    match_id: str,
    payload: MvpAwardRequest,
    db: Session = Depends(get_db),
    x_scoring_token: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
):
    """FR-7.4: award MVP (match must be completed/locked). Initiator or approved scorer."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    _require_scoring_rights(db, db_match, x_session_id, x_scoring_token)
    _require_completed_or_locked(db_match)

    existing = db.query(MVP).filter(MVP.match_id == match_id).first()
    if existing:
        existing.player_id = payload.player_id
        existing.points = payload.points
        existing.reason_summary = payload.reason_summary
        existing.awarded_by = x_session_id or db_match.initiator_session_id
        existing.awarded_at = utcnow()
        db.commit()
        _broadcast(match_id)
        return {"id": existing.id, "player_id": existing.player_id, "points": existing.points, "updated": True}

    mvp = MVP(
        match_id=match_id,
        player_id=payload.player_id,
        points=payload.points,
        reason_summary=payload.reason_summary,
        awarded_by=x_session_id or db_match.initiator_session_id,
        awarded_at=utcnow(),
    )
    db.add(mvp)
    db.commit()
    db.refresh(mvp)
    _log_audit(db, db_match, x_session_id, "mvp_awarded", str(payload.player_id), payload.reason_summary)
    db.commit()
    _broadcast(match_id)
    return {"id": mvp.id, "player_id": mvp.player_id, "points": mvp.points, "updated": False}


@app.get("/matches/{match_id}/mvp", status_code=status.HTTP_200_OK)
async def get_mvp(match_id: str, db: Session = Depends(get_db)):
    """FR-7.5: public view of the awarded MVP."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    mvp = db.query(MVP).filter(MVP.match_id == match_id).first()
    if not mvp:
        return {"match_id": match_id, "mvp": None}
    player = db.query(Player).filter(Player.id == mvp.player_id).first()
    team_name = None
    if player:
        team = db.query(Team).filter(Team.id == player.team_id).first()
        team_name = _title_case(team.name) if team else None
    return {
        "match_id": match_id,
        "mvp": {
            "player_id": mvp.player_id,
            "name": _title_case(player.name) if player else None,
            "team_name": team_name,
            "points": mvp.points,
            "reason_summary": mvp.reason_summary,
        },
    }


@app.get("/matches/{match_id}/export/csv", status_code=status.HTTP_200_OK)
async def export_csv(match_id: str, db: Session = Depends(get_db)):
    """FR-8.3: export the scorecard as CSV."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    import csv as _csv
    import io as _io

    scorecard = _build_scorecard(db, db_match)
    buf = _io.StringIO()
    writer = _csv.writer(buf)
    writer.writerow(["Match", f"{db_match.team_a_name} vs {db_match.team_b_name}"])
    writer.writerow(["Format", db_match.format])
    for inn in scorecard["innings"]:
        writer.writerow([f"Innings {inn['innings_number']}", f"Batting: {inn['batting_team_id']}",
                         f"Total: {inn['total_runs']}/{inn['total_wickets']}",
                         f"Overs: {inn['overs_bowled']}"])
        writer.writerow(["Batsman", "Runs", "Balls", "4s", "6s", "Dismissed"])
        for b in inn["batting"]:
            writer.writerow([b["striker_id"], b["runs"], b["balls"], b["fours"], b["sixes"], b["dismissed"]])
        writer.writerow(["Bowler", "Overs", "Runs", "Wickets"])
        for b in inn["bowling"]:
            writer.writerow([b["bowler_id"], b["overs"], b["runs"], b["wickets"]])
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse(buf.getvalue(), media_type="text/csv")


class ManualResultRequest(BaseModel):
    # FR-6.5: draw / conceded / awarded / penalty_runs (manual result types).
    type: str = Field(..., pattern="^(draw|conceded|awarded|penalty_runs)$")
    note: Optional[str] = None


@app.post("/matches/{match_id}/result", status_code=status.HTTP_200_OK)
async def set_manual_result(
    match_id: str,
    payload: ManualResultRequest,
    db: Session = Depends(get_db),
    x_scoring_token: str | None = Header(default=None),
):
    """FR-6.5: set a manual result type (draw/conceded/awarded/penalty_runs)
    with an optional note. Initiator-only. Overrides the auto-computed result."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    _initiator_or_403(db, db_match, x_scoring_token)
    if db_match.status not in ("completed", "locked"):
        raise HTTPException(status_code=400, detail=f"Match is not completed (status={db_match.status})")

    label = {
        "draw": "Draw",
        "conceded": "Conceded",
        "awarded": "Awarded",
        "penalty_runs": "Won by penalty runs",
    }[payload.type]
    db_match.result = label
    db_match.result_margin = None
    db_match.result_note = payload.note
    db_match.updated_at = utcnow()
    db.commit()
    _log_audit(db, db_match, db_match.initiator_session_id, "manual_result_set", None, payload.type)
    db.commit()
    _broadcast(match_id)
    return {"match_id": match_id, "result": label, "note": payload.note, "type": payload.type}


# ---- WebSocket live broadcast (FR-5.1) ----

@app.websocket("/ws/match/{match_id}")
async def websocket_match(match_id: str, websocket: WebSocket):
    """WebSocket endpoint for live match updates (FR-5.1).

    On connect: verify match exists, send current match state.
    On disconnect: clean up connection registry.
    Broadcasts are pushed by mutation endpoints via manager.
    """
    db = SessionLocal()
    try:
        match = db.query(Match).filter(Match.id == match_id).first()
        if not match:
            await websocket.close(code=4004)
            return
    finally:
        db.close()

    await websocket.accept()
    manager.connect(match_id, websocket)

    # Send initial state
    try:
        db = SessionLocal()
        try:
            match = db.query(Match).filter(Match.id == match_id).first()
            if match:
                state = _match_to_dict(db, match)
                await websocket.send_text(json.dumps({"type": "match_update", "match": state}))
        finally:
            db.close()
    except WebSocketDisconnect:
        pass

    try:
        while True:
            # Keep connection alive; clients may send pings.
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(match_id, websocket)


# ---- PDF Export (FR-8.4) ----

def _make_pdf(lines: list[str]) -> bytes:
    """Assemble a valid multi-page PDF from text lines (stdlib only).

    Helvetica 10pt, one line per row starting at y=720, 14pt leading.
    """
    import zlib

    page_h = 792
    top_y = 720
    line_h = 14
    max_lines_per_page = 48

    chunks = [lines[i:i + max_lines_per_page] for i in range(0, max(len(lines), 1), max_lines_per_page)] or [[]]
    pages_content = []
    for chunk in chunks:
        ops = ["BT", "/F1 10 Tf", f"72 {top_y} Td"]
        for ln in chunk:
            esc = ln.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
            ops.append(f"({esc}) Tj")
            ops.append(f"0 -{line_h} Td")
        ops.append("ET")
        pages_content.append("\n".join(ops))

    n_pages = len(pages_content)
    font_id = 3 + 2 * n_pages
    objects: dict[int, bytes] = {}
    objects[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    kids = " ".join(f"{3 + i} 0 R" for i in range(n_pages))
    objects[2] = f"<< /Type /Pages /Kids [{kids}] /Count {n_pages} >>".encode()
    for i, content in enumerate(pages_content):
        page_id = 3 + i
        content_id = 3 + n_pages + i
        objects[page_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 {page_h}] "
            f"/Contents {content_id} 0 R /Resources << /Font << /F1 {font_id} 0 R >> >> >>"
        ).encode()
        data = content.encode("latin-1", "replace")
        objects[content_id] = b"<< /Length " + str(len(data)).encode() + b" >>\nstream\n" + data + b"\nendstream"
    objects[font_id] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"

    buf = bytearray(b"%PDF-1.4\n")
    offsets: dict[int, int] = {}
    for oid in sorted(objects):
        offsets[oid] = len(buf)
        buf += f"{oid} 0 obj\n".encode() + objects[oid] + b"\nendobj\n"
    xref_pos = len(buf)
    buf += f"xref\n0 {font_id + 1}\n".encode()
    buf += b"0000000000 65535 f \n"
    for oid in range(1, font_id + 1):
        buf += f"{offsets[oid]:010d} 00000 n \n".encode()
    buf += f"trailer\n<< /Size {font_id + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF".encode()
    return bytes(buf)


def _build_pdf_export(match_id: str, db: Session) -> bytes:
    """Generate a printable PDF scorecard from logged deliveries (no deps)."""
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        return b""
    scorecard = _build_scorecard(db, match)

    # Map player ids to names for a printable card.
    players = {p.id: p.name for p in db.query(Player).all()}
    team_names = {"a": match.team_a_name, "b": match.team_b_name}

    lines = []
    lines.append(f"Cric-Scorer - {match.team_a_name} vs {match.team_b_name}")
    lines.append(f"Format: {match.format}  |  Overs per innings: {match.overs_per_innings}")
    lines.append(f"Match ID: {match.id}  |  Status: {match.status}")
    lines.append("")
    for inn in scorecard["innings"]:
        batting_team = team_names.get(inn["batting_team_id"], inn["batting_team_id"])
        lines.append(f"Innings {inn['innings_number']} - {batting_team} batting: {inn['total_runs']}/{inn['total_wickets']} ({inn['overs_bowled']} overs)")
        lines.append("Batter                    R    B    4s   6s  Out")
        lines.append("-" * 52)
        for b in inn["batting"]:
            name = players.get(b["striker_id"], f"Player {b['striker_id']}")
            out = "yes" if b["dismissed"] else "no"
            lines.append(f"{name[:24]:<24}  {b['runs']:>3}  {b['balls']:>3}  {b['fours']:>3}  {b['sixes']:>3}  {out}")
        lines.append("")
        lines.append("Bowler                    O    R    W")
        lines.append("-" * 40)
        for b in inn["bowling"]:
            name = players.get(b["bowler_id"], f"Player {b['bowler_id']}")
            overs = b["overs"]
            lines.append(f"{name[:24]:<24}  {overs:>3}  {b['runs']:>3}  {b['wickets']:>3}")
        lines.append("")
        extras = inn["extras"]
        lines.append(f"Extras: (nb {extras['nb']}, wd {extras['wd']}, bye {extras['bye']}, lb {extras['lb']}, pen {extras['penalty']})")
        lines.append("")
    if scorecard.get("result"):
        lines.append(f"Result: {scorecard['result']}")
    if match.result:
        lines.append(f"Result: {match.result}")

    return _make_pdf(lines)


@app.get("/matches/{match_id}/export/pdf", status_code=status.HTTP_200_OK)
async def export_pdf(
    match_id: str,
    db: Session = Depends(get_db),
):
    """FR-8.4: export the match as a printable PDF scorecard."""
    db_match = resolve_match(db, match_id)
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    pdf_bytes = _build_pdf_export(match_id, db)
    from fastapi.responses import Response
    return Response(content=pdf_bytes, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{match_id}.pdf"'
    })


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
