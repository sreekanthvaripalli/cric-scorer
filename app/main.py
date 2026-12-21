"""Cric-Scorer — FastAPI backend."""
from fastapi import FastAPI, HTTPException, status, Depends, Header
from pydantic import BaseModel, Field
from typing import List, Optional
from sqlalchemy.orm import Session
from datetime import datetime, timezone
import uuid
import time
import secrets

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
    finally:
        db.close()


# ---- Request/Response Schemas ----

class MatchCreate(BaseModel):
    team_a_name: str = Field(..., min_length=1)
    team_b_name: str = Field(..., min_length=1)
    format: str = Field(default="T20", pattern="^(T20|ODI|Test|Custom)$")
    overs_per_innings: int = Field(default=20, ge=1, le=500)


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
    dismissal_mode: Optional[str] = Field(default=None, pattern="^(caught|bowled|lbw|run out|stumped|retired hurt|hit wicket|obstructing|handled)$")
    fielder_id: Optional[int] = None
    short_runs: int = Field(default=0, ge=0)
    boundary_type: Optional[int] = Field(default=None, pattern="^(4|6)$")
    is_free_hit: bool = False
    is_valid_ball: bool = True


# ---- Helpers ----

def _now_ts() -> float:
    return time.time()


def _match_to_dict(db: Session, match: Match) -> dict:
    teams = db.query(Team).filter(Team.match_id == match.id).all()

    playing_xi = db.query(PlayingXI).filter(PlayingXI.match_id == match.id).all()
    px_a = [px for px in playing_xi if px.team_id == "a"]
    px_b = [px for px in playing_xi if px.team_id == "b"]

    toss = db.query(Toss).filter(Toss.match_id == match.id).first()

    innings_list = db.query(Innings).filter(Innings.match_id == match.id).all()
    innings_data = []
    for inn in innings_list:
        balls = db.query(Ball).filter(Ball.innings_id == inn.id).all()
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
        "team_a_name": match.team_a_name,
        "team_b_name": match.team_b_name,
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
        "toss_winner_team_id": match.toss_winner_team_id,
        "toss_decision": match.toss_decision,
        "teams": [{"id": t.id, "code": t.code, "name": t.name, "short_name": t.short_name} for t in teams],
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
        if match.status == "locked":
            raise HTTPException(status_code=403, detail="Match is locked")
        return

    if session_id:
        role = _get_match_role(db, match.id, session_id)
        if role and role.scoring_rights and role.role in ("initiator", "scorer"):
            if match.status == "locked" and role.role != "initiator":
                raise HTTPException(status_code=403, detail="Match is locked")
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

    return _match_to_dict(db, db_match)


@app.post("/matches/{match_id}/players", response_model=PlayerResponse)
async def add_player(match_id: str, player: PlayerCreate, db: Session = Depends(get_db)):
    db_match = db.query(Match).filter(Match.id == match_id).first()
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
        name=db_player.name,
        role=db_player.role,
        jersey_number=db_player.jersey_number,
        team_id=player.team_id,
    )


@app.post("/matches/{match_id}/playing-xi", status_code=status.HTTP_200_OK)
async def select_playing_xi(match_id: str, request: PlayingXIRequest, db: Session = Depends(get_db)):
    db_match = db.query(Match).filter(Match.id == match_id).first()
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
    db_match = db.query(Match).filter(Match.id == match_id).first()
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

    return {
        "match_id": match_id,
        "team_id": request.team_id,
        "call": request.call,
        "both_captains_called": both_called,
        "status": "toss_ready" if both_called else "awaiting_opponent",
    }


@app.post("/matches/{match_id}/toss/flip", status_code=status.HTTP_200_OK)
async def toss_flip(match_id: str, db: Session = Depends(get_db)):
    db_match = db.query(Match).filter(Match.id == match_id).first()
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")

    toss = db.query(Toss).filter(Toss.match_id == match_id).first()
    if not toss or not toss.team_a_call or not toss.team_b_call:
        raise HTTPException(status_code=400, detail="Both captains must call before flip")

    coin_result = secrets.choice(["heads", "tails"])
    winner_team_id = "a" if toss.team_a_call == coin_result else "b"

    toss.coin_result = coin_result
    toss.winner_team_id = winner_team_id
    db.commit()

    return {
        "match_id": match_id,
        "coin_result": coin_result,
        "winner_team_id": winner_team_id,
        "calls": {"a": toss.team_a_call, "b": toss.team_b_call},
    }


@app.post("/matches/{match_id}/toss/decision", status_code=status.HTTP_200_OK)
async def toss_decision(match_id: str, request: TossDecisionRequest, db: Session = Depends(get_db)):
    db_match = db.query(Match).filter(Match.id == match_id).first()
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

    innings = Innings(
        match_id=match_id,
        innings_number=1,
        batting_team_id=db_match.batting_team_id,
        bowling_team_id=db_match.bowling_team_id,
        target_runs=None,
        status="in_progress",
    )
    db.add(innings)
    db.commit()
    db.refresh(innings)

    return {
        "match_id": match_id,
        "decision": request.decision,
        "winner_team_id": request.team_id,
        "match_status": db_match.status,
        "innings_1_started": True,
    }


@app.post("/matches/{match_id}/balls", status_code=status.HTTP_201_CREATED)
async def record_ball(
    match_id: str,
    ball: BallRecord,
    db: Session = Depends(get_db),
    x_scoring_token: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
):
    db_match = db.query(Match).filter(Match.id == match_id).first()
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")

    # FR-2.12 / P4: initiator (token) or an approved scorer session may record balls.
    _require_scoring_rights(db, db_match, x_session_id, x_scoring_token)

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

    db_ball = Ball(
        innings_id=innings.id,
        over_id=over.id,
        over_number=ball.over_number,
        ball_number=ball.ball_number,
        striker_id=ball.striker_id,
        non_striker_id=ball.non_striker_id,
        bowler_id=ball.bowler_id,
        runs_batter=ball.runs_batter,
        runs_extras=ball.runs_extras,
        extra_type=ball.extra_type,
        penalty_runs=ball.penalty_runs,
        is_wicket=ball.is_wicket,
        dismissal_mode=ball.dismissal_mode,
        fielder_id=ball.fielder_id,
        short_runs=ball.short_runs,
        boundary_type=str(ball.boundary_type) if ball.boundary_type else None,
        is_free_hit=ball.is_free_hit,
        is_valid_ball=ball.is_valid_ball,
        created_at=datetime.now(timezone.utc),
    )
    # Assign the relationship (not just innings_id) so the in-session
    # `innings.balls` collection includes this delivery before we checksum.
    db_ball.innings = innings
    db.add(db_ball)

    if ball.is_valid_ball:
        over.balls_valid = (over.balls_valid or 0) + 1

    innings.total_runs = (innings.total_runs or 0) + ball.runs_batter + ball.runs_extras + ball.penalty_runs
    if ball.is_wicket:
        innings.total_wickets = (innings.total_wickets or 0) + 1
    if ball.is_valid_ball:
        innings.overs_bowled = round(float(innings.overs_bowled or 0) + (1 / 6), 1)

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

    # Strike rotation (FR-7 step 7): on odd runs (and not a wicket), the striker
    # and non-striker swap ends. We expose the rotated pair so the scorer UI
    # can reflect it automatically; the ball itself still records the intent.
    next_striker_id = ball.striker_id
    next_non_striker_id = ball.non_striker_id
    if ball.is_valid_ball and not ball.is_wicket and (ball.runs_batter + ball.runs_extras) % 2 == 1:
        next_striker_id, next_non_striker_id = ball.non_striker_id, ball.striker_id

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
        "over_completed": over_completed,
        "next_bowler_id": next_bowler_id,
        "striker_id": next_striker_id,
        "non_striker_id": next_non_striker_id,
        "checksum": db_match.checksum,
    }


@app.get("/matches/{match_id}", status_code=status.HTTP_200_OK)
async def get_match(match_id: str, db: Session = Depends(get_db)):
    db_match = db.query(Match).filter(Match.id == match_id).first()
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    return _match_to_dict(db, db_match)


@app.get("/matches/{match_id}/public", status_code=status.HTTP_200_OK)
async def get_match_public(match_id: str, db: Session = Depends(get_db)):
    db_match = db.query(Match).filter(Match.id == match_id).first()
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
    db_match = db.query(Match).filter(Match.id == match_id).first()
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")

    _require_scoring_rights(db, db_match, x_session_id, x_scoring_token)

    ball = db.query(Ball).filter(Ball.id == ball_id).first()
    if not ball:
        raise HTTPException(status_code=404, detail="Ball not found")

    innings = db.query(Innings).filter(Innings.id == ball.innings_id).first()
    if not innings or innings.match_id != match_id:
        raise HTTPException(status_code=404, detail="Ball not found in this match")

    db.delete(ball)

    innings.total_runs = max(0, (innings.total_runs or 0) - ball.runs_batter - ball.runs_extras - ball.penalty_runs)
    if ball.is_wicket:
        innings.total_wickets = max(0, (innings.total_wickets or 0) - 1)
    if ball.is_valid_ball:
        innings.overs_bowled = max(0, round(float(innings.overs_bowled or 0) - (1 / 6), 1))

    # Recompute checksum so it always reflects the current delivery log (FR-4.16).
    db_match.checksum = _compute_checksum(innings)

    # Audit trail (FR-10.1).
    _log_audit(
        db, db_match, None, "ball_undone", str(ball.id),
        f"undo over {ball.over_number}.{ball.ball_number}",
    )

    db_match.updated_at = datetime.now(timezone.utc)
    db.commit()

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
    db_match = db.query(Match).filter(Match.id == match_id).first()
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
    db_match = db.query(Match).filter(Match.id == match_id).first()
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
    db_match = db.query(Match).filter(Match.id == match_id).first()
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
    db_match = db.query(Match).filter(Match.id == match_id).first()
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
    db_match = db.query(Match).filter(Match.id == match_id).first()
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
    db_match = db.query(Match).filter(Match.id == match_id).first()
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
    db_match = db.query(Match).filter(Match.id == match_id).first()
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
        for b in balls:
            key = b.bowler_id
            if key is None:
                continue
            if b.is_valid_ball:
                bowl_overs[key] = bowl_overs.get(key, 0) + 1
            bowl_runs[key] = bowl_runs.get(key, 0) + b.runs_batter + b.runs_extras + b.penalty_runs
            if b.is_wicket:
                bowl_wkts[key] = bowl_wkts.get(key, 0) + 1

        # Extras breakdown.
        extras = {"nb": 0, "wd": 0, "bye": 0, "lb": 0, "penalty": 0}
        for b in balls:
            if b.extra_type in extras:
                extras[b.extra_type] += b.runs_extras or 0
            extras["penalty"] += b.penalty_runs or 0

        batting = [
            {
                "striker_id": sid,
                "runs": runs,
                "balls": batter_balls.get(sid, 0),
                "fours": batter_fours.get(sid, 0),
                "sixes": batter_sixes.get(sid, 0),
                "dismissed": batter_out.get(sid, False),
            }
            for sid, runs in sorted(batter_runs.items())
        ]
        bowling = [
            {
                "bowler_id": bid,
                "overs": bowl_overs.get(bid, 0),
                "runs": bowl_runs.get(bid, 0),
                "wickets": bowl_wkts.get(bid, 0),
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
        "team_a_name": match.team_a_name,
        "team_b_name": match.team_b_name,
        "format": match.format,
        "innings": innings_data,
        # Result/super-over/fow are finalized in Phase 5; present what is logged.
        "result": None,
    }


@app.get("/matches/{match_id}/scorecard", status_code=status.HTTP_200_OK)
async def get_scorecard(match_id: str, db: Session = Depends(get_db)):
    """Full scorecard built from logged deliveries (result finalized in Phase 5)."""
    db_match = db.query(Match).filter(Match.id == match_id).first()
    if not db_match:
        raise HTTPException(status_code=404, detail="Match not found")
    return _build_scorecard(db, db_match)


@app.get("/matches/{match_id}/checksum", status_code=status.HTTP_200_OK)
async def get_checksum(match_id: str, db: Session = Depends(get_db)):
    """FR-4.16: recompute the integrity hash from the current delivery log."""
    db_match = db.query(Match).filter(Match.id == match_id).first()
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
    db_match = db.query(Match).filter(Match.id == match_id).first()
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


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
