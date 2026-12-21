"""Cric-Scorer — FastAPI backend."""
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Any
import uuid
import time
import secrets

app = FastAPI(
    title="Cric-Scorer",
    version="1.1.0",
    description="Free cricket scoring application for gully/club/school cricketers",
)

# In-memory match storage
matches_db: Dict[str, dict] = {}


@app.get("/health", include_in_schema=False)
async def health():
    return {"status": "ok"}


# 2. POST /matches - create match
class MatchCreate(BaseModel):
    team_a_name: str = Field(..., min_length=1)
    team_b_name: str = Field(..., min_length=1)
    format: str = Field(default="T20", pattern="^(T20|ODI|Test|Custom)$")
    overs_per_innings: int = Field(default=20, ge=1, le=500)


class MatchResponse(BaseModel):
    id: str
    team_a_name: str
    team_b_name: str
    venue: str | None = None
    date: str | None = None
    format: str
    overs_per_innings: int
    balls_per_over: int = 6
    innings_count: int = 2
    status: str
    initiator_session_id: str
    checksum: str = ""
    created_at: float
    updated_at: float | None = None
    locked_at: float | None = None
    team_a_score: float = 0
    team_b_score: float = 0


@app.post("/matches", response_model=MatchResponse, status_code=status.HTTP_201_CREATED)
async def create_match(match: MatchCreate):
    match_id = str(uuid.uuid4())
    now = time.time()
    match_data = {
        "id": match_id,
        "team_a_name": match.team_a_name,
        "team_b_name": match.team_b_name,
        "venue": None,
        "date": None,
        "format": match.format,
        "overs_per_innings": match.overs_per_innings,
        "balls_per_over": 6,
        "innings_count": 2,
        "status": "created",
        "initiator_session_id": str(uuid.uuid4()),
        "checksum": "",
        "created_at": now,
        "updated_at": now,
        "locked_at": None,
        "team_a_score": 0,
        "team_b_score": 0,
        "players": {},
        "playing_xi": {},
        "toss": None,
        "innings": [],
        "balls": [],
    }
    matches_db[match_id] = match_data
    return match_data


# 3. POST /matches/{id}/players - add players to teams
class PlayerCreate(BaseModel):
    name: str = Field(..., min_length=1)
    role: str = Field(default="batter", pattern="^(batter|bowler|all-rounder|wicketkeeper)$")
    jersey_number: int | None = Field(default=None, ge=1, le=99)


class PlayerResponse(BaseModel):
    id: int
    name: str
    role: str
    jersey_number: int | None
    team_id: str


@app.post("/matches/{match_id}/players", response_model=PlayerResponse)
async def add_player(match_id: str, player: PlayerCreate):
    if match_id not in matches_db:
        raise HTTPException(status_code=404, detail="Match not found")

    match = matches_db[match_id]
    player_id = len(match.get("players", {})) + 1

    if "players" not in match:
        match["players"] = {}

    match["players"][player_id] = {
        "name": player.name,
        "role": player.role,
        "jersey_number": player.jersey_number,
        "team_id": "a",
    }

    return PlayerResponse(
        id=player_id,
        name=player.name,
        role=player.role,
        jersey_number=player.jersey_number,
        team_id="a",
    )


# 4. POST /matches/{id}/playing-xi - select Playing XI + designate captains
class PlayingXIRequest(BaseModel):
    team_id: str = Field(..., pattern="^[ab]$")
    player_ids: List[int] = Field(..., min_length=1)
    captain_id: int | None = None


@app.post("/matches/{match_id}/playing-xi", status_code=status.HTTP_200_OK)
async def select_playing_xi(match_id: str, request: PlayingXIRequest):
    if match_id not in matches_db:
        raise HTTPException(status_code=404, detail="Match not found")

    match = matches_db[match_id]
    players = match.get("players", {})

    # Validate player IDs exist
    for pid in request.player_ids:
        if pid not in players:
            raise HTTPException(status_code=400, detail=f"Player {pid} not found")

    # Store playing XI
    match.setdefault("playing_xi", {}).update({
        request.team_id: {
            "player_ids": request.player_ids,
            "captain_id": request.captain_id,
        }
    })

    # Check if both teams have XI selected
    px = match.get("playing_xi", {})
    both_ready = "a" in px and "b" in px

    return {
        "match_id": match_id,
        "team_id": request.team_id,
        "player_ids": request.player_ids,
        "captain_id": request.captain_id,
        "both_teams_ready": both_ready,
        "status": "players_selected" if both_ready else "match_setup",
    }


# 5. POST /matches/{id}/toss/call - captain calls heads/tails
class TossCallRequest(BaseModel):
    team_id: str = Field(..., pattern="^[ab]$")
    call: str = Field(..., pattern="^(heads|tails)$")


@app.post("/matches/{match_id}/toss/call", status_code=status.HTTP_200_OK)
async def toss_call(match_id: str, request: TossCallRequest):
    if match_id not in matches_db:
        raise HTTPException(status_code=404, detail="Match not found")

    match = matches_db[match_id]
    if match.get("toss") is None:
        match["toss"] = {"calls": {}}
    match["toss"]["calls"][request.team_id] = request.call

    calls = match["toss"]["calls"]
    both_called = "a" in calls and "b" in calls

    return {
        "match_id": match_id,
        "team_id": request.team_id,
        "call": request.call,
        "both_captains_called": both_called,
        "status": "toss_ready" if both_called else "awaiting_opponent",
    }


# 6. POST /matches/{id}/toss/flip - crypto-safe flip
@app.post("/matches/{match_id}/toss/flip", status_code=status.HTTP_200_OK)
async def toss_flip(match_id: str):
    if match_id not in matches_db:
        raise HTTPException(status_code=404, detail="Match not found")

    match = matches_db[match_id]
    toss = match.get("toss")
    if not toss or not toss.get("calls"):
        raise HTTPException(status_code=400, detail="No toss calls recorded")

    calls = toss["calls"]
    if "a" not in calls or "b" not in calls:
        raise HTTPException(status_code=400, detail="Both captains must call before flip")

    # Crypto-safe random flip
    coin_result = secrets.choice(["heads", "tails"])

    # Determine winner
    winner_team_id = None
    for team_id, call in calls.items():
        if call == coin_result:
            winner_team_id = team_id
            break

    toss["coin_result"] = coin_result
    toss["winner_team_id"] = winner_team_id

    return {
        "match_id": match_id,
        "coin_result": coin_result,
        "winner_team_id": winner_team_id,
        "calls": calls,
    }


# 7. POST /matches/{id}/toss/decision - toss winner decides bat/field
class TossDecisionRequest(BaseModel):
    team_id: str = Field(..., pattern="^[ab]$")
    decision: str = Field(..., pattern="^(bat|field)$")


@app.post("/matches/{match_id}/toss/decision", status_code=status.HTTP_200_OK)
async def toss_decision(match_id: str, request: TossDecisionRequest):
    if match_id not in matches_db:
        raise HTTPException(status_code=404, detail="Match not found")

    match = matches_db[match_id]
    toss = match.get("toss")
    if not toss or not toss.get("winner_team_id"):
        raise HTTPException(status_code=400, detail="Toss not yet flipped")

    if request.team_id != toss["winner_team_id"]:
        raise HTTPException(status_code=403, detail="Only toss winner can decide")

    toss["decision"] = request.decision
    match["status"] = "in_progress"

    # Set batting/bowling teams
    if request.decision == "bat":
        match["batting_team_id"] = request.team_id
        match["bowling_team_id"] = "b" if request.team_id == "a" else "a"
    else:
        match["bowling_team_id"] = request.team_id
        match["batting_team_id"] = "b" if request.team_id == "a" else "a"

    # Initialize innings 1
    match.setdefault("innings", []).append({
        "innings_number": 1,
        "batting_team_id": match["batting_team_id"],
        "bowling_team_id": match["bowling_team_id"],
        "target_runs": None,
        "status": "in_progress",
        "total_runs": 0,
        "total_wickets": 0,
        "overs_bowled": 0.0,
        "balls": [],
    })

    return {
        "match_id": match_id,
        "decision": request.decision,
        "winner_team_id": request.team_id,
        "match_status": match["status"],
        "innings_1_started": True,
    }


# 8. POST /matches/{id}/balls - record delivery
class BallRecord(BaseModel):
    innings_id: int
    over_number: int
    ball_number: int
    striker_id: int
    non_striker_id: int
    bowler_id: int
    runs_batter: int = Field(default=0, ge=0, le=6)
    runs_extras: int = Field(default=0, ge=0)
    extra_type: str | None = Field(default=None, pattern="^(nb|wd|bye|lb|penalty)$")
    penalty_runs: int = Field(default=0, ge=0)
    is_wicket: bool = False
    dismissal_mode: str | None = Field(default=None, pattern="^(caught|bowled|lbw|run out|stumped|retired hurt|hit wicket|obstructing|handled)$")
    fielder_id: int | None = None
    short_runs: int = Field(default=0, ge=0)
    boundary_type: int | None = Field(default=None, pattern="^(4|6)$")
    is_free_hit: bool = False
    is_valid_ball: bool = True


@app.post("/matches/{match_id}/balls", status_code=status.HTTP_201_CREATED)
async def record_ball(match_id: str, ball: BallRecord):
    if match_id not in matches_db:
        raise HTTPException(status_code=404, detail="Match not found")

    match = matches_db[match_id]
    if match["status"] != "in_progress":
        raise HTTPException(status_code=400, detail="Match not in progress")

    innings = match.get("innings", [])
    innings_idx = None
    for i, inn in enumerate(innings):
        if inn["innings_number"] == ball.innings_id:
            innings_idx = i
            break

    if innings_idx is None:
        raise HTTPException(status_code=400, detail="Innings not found")

    innings_data = innings[innings_idx]
    if innings_data["status"] != "in_progress":
        raise HTTPException(status_code=400, detail="Innings not in progress")

    # Validate bowler max overs
    bowler_balls = sum(
        1 for b in innings_data["balls"]
        if b.get("bowler_id") == ball.bowler_id
    )
    max_balls = match["overs_per_innings"] * 6 // 5
    max_balls = max_balls * 6

    if bowler_balls >= max_balls:
        raise HTTPException(status_code=400, detail="Bowler has bowled maximum overs")

    ball_data = {
        "id": len(match.get("balls", [])) + 1,
        "innings_id": ball.innings_id,
        "over_number": ball.over_number,
        "ball_number": ball.ball_number,
        "striker_id": ball.striker_id,
        "non_striker_id": ball.non_striker_id,
        "bowler_id": ball.bowler_id,
        "runs_batter": ball.runs_batter,
        "runs_extras": ball.runs_extras,
        "extra_type": ball.extra_type,
        "penalty_runs": ball.penalty_runs,
        "is_wicket": ball.is_wicket,
        "dismissal_mode": ball.dismissal_mode,
        "fielder_id": ball.fielder_id,
        "short_runs": ball.short_runs,
        "boundary_type": ball.boundary_type,
        "is_free_hit": ball.is_free_hit,
        "is_valid_ball": ball.is_valid_ball,
        "created_at": time.time(),
    }

    match.setdefault("balls", []).append(ball_data)
    innings_data["balls"].append(ball_data)

    # Update totals
    innings_data["total_runs"] += ball.runs_batter + ball.runs_extras + ball.penalty_runs
    if ball.is_wicket:
        innings_data["total_wickets"] += 1
    if ball.is_valid_ball:
        innings_data["overs_bowled"] = round(
            innings_data["overs_bowled"] + (1 / 6), 1
        )

    return {
        "ball_id": ball_data["id"],
        "innings_id": ball.innings_id,
        "over_number": ball.over_number,
        "ball_number": ball.ball_number,
        "runs_batter": ball.runs_batter,
        "runs_extras": ball.runs_extras,
        "is_wicket": ball.is_wicket,
        "innings_total_runs": innings_data["total_runs"],
        "innings_total_wickets": innings_data["total_wickets"],
    }


# 9. GET /matches/{id} - match detail
@app.get("/matches/{match_id}", status_code=status.HTTP_200_OK)
async def get_match(match_id: str):
    if match_id not in matches_db:
        raise HTTPException(status_code=404, detail="Match not found")

    return matches_db[match_id]


# 10. GET /matches/{id}/public - public match summary
@app.get("/matches/{match_id}/public", status_code=status.HTTP_200_OK)
async def get_match_public(match_id: str):
    if match_id not in matches_db:
        raise HTTPException(status_code=404, detail="Match not found")

    match = matches_db[match_id]
    return {
        "id": match["id"],
        "team_a_name": match["team_a_name"],
        "team_b_name": match["team_b_name"],
        "format": match["format"],
        "overs_per_innings": match["overs_per_innings"],
        "status": match["status"],
        "total_runs": match.get("team_a_score", 0),
        "total_wickets": match.get("team_b_score", 0),
        "toss_result": match.get("toss"),
    }


# 11. POST /matches/{id}/balls/{ball_id}/undo - undo last delivery
@app.post("/matches/{match_id}/balls/{ball_id}/undo", status_code=status.HTTP_200_OK)
async def undo_ball(match_id: str, ball_id: int):
    if match_id not in matches_db:
        raise HTTPException(status_code=404, detail="Match not found")

    match = matches_db[match_id]
    balls = match.get("balls", [])

    # Find and remove the ball
    for i, ball in enumerate(balls):
        if ball["id"] == ball_id:
            removed = balls.pop(i)

            # Update innings totals
            innings_id = ball["innings_id"]
            innings = match.get("innings", [])
            for inn in innings:
                if inn["innings_number"] == innings_id:
                    inn["total_runs"] -= ball["runs_batter"] + ball["runs_extras"] + ball["penalty_runs"]
                    if ball["is_wicket"]:
                        inn["total_wickets"] -= 1
                    if ball["is_valid_ball"]:
                        inn["overs_bowled"] = max(0, round(inn["overs_bowled"] - (1 / 6), 1))
                    break

            return {
                "message": "Ball undone",
                "removed_ball": removed,
            }

    raise HTTPException(status_code=404, detail="Ball not found")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
