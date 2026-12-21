"""SQLAlchemy models for Cric-Scorer — aligned to new flow."""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, DateTime, Boolean, ForeignKey, Text, Numeric
from sqlalchemy.orm import relationship
from app.db import Base


def utcnow():
    return datetime.now(timezone.utc)


class Team(Base):
    __tablename__ = "team"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    match_id = Column(String, ForeignKey("match.id"), nullable=False)
    code = Column(String, nullable=False)  # 'a' or 'b'
    name = Column(String, nullable=False)
    short_name = Column(String, nullable=True)
    match = relationship("Match", back_populates="teams")
    players = relationship("Player", back_populates="team", cascade="all, delete-orphan")


class Player(Base):
    __tablename__ = "player"
    id = Column(Integer, primary_key=True, autoincrement=True)
    team_id = Column(String, ForeignKey("team.id"), nullable=False)
    name = Column(String, nullable=False)
    role = Column(String, nullable=False)
    jersey_number = Column(Integer, nullable=True)
    team = relationship("Team", back_populates="players")
    playing_xi = relationship("PlayingXI", back_populates="player")
    mvp_awards = relationship("MVP", back_populates="player")


class PlayingXI(Base):
    __tablename__ = "playing_xi"
    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("match.id"), nullable=False)
    team_id = Column(String, nullable=False)  # 'a' or 'b'
    player_id = Column(Integer, ForeignKey("player.id"), nullable=False)
    batting_order = Column(Integer, nullable=False)
    is_keeper = Column(Boolean, nullable=False, default=False)
    is_captain = Column(Boolean, nullable=False, default=False)
    match = relationship("Match", back_populates="playing_xi_records")
    player = relationship("Player", back_populates="playing_xi")


class Toss(Base):
    __tablename__ = "toss"
    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("match.id"), nullable=False)
    team_a_call = Column(String, nullable=False, default="")
    team_b_call = Column(String, nullable=False, default="")
    coin_result = Column(String, nullable=False, default="")
    winner_team_id = Column(String, nullable=True)
    toss_decision = Column(String, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    match = relationship("Match", back_populates="toss_record")


class Innings(Base):
    __tablename__ = "innings"
    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("match.id"), nullable=False)
    innings_number = Column(Integer, nullable=False)
    batting_team_id = Column(String, nullable=False)
    bowling_team_id = Column(String, nullable=False)
    target_runs = Column(Integer, nullable=True)
    status = Column(String, nullable=False, default="in_progress")
    total_runs = Column(Integer, nullable=False, default=0)
    total_wickets = Column(Integer, nullable=False, default=0)
    overs_bowled = Column(Numeric(5, 2), nullable=False, default=0.0)
    result = Column(String, nullable=True)
    result_margin = Column(Integer, nullable=True)
    # FR-4.13: authoritative current strike (persisted), advanced per delivery.
    current_striker_id = Column(Integer, nullable=True)
    current_non_striker_id = Column(Integer, nullable=True)
    # FR-4.5: server-side free-hit pending (set by a no-ball, consumed by next delivery).
    free_hit_pending = Column(Boolean, nullable=False, default=False)
    match = relationship("Match", back_populates="innings")
    balls = relationship("Ball", back_populates="innings", cascade="all, delete-orphan")
    overs = relationship("Over", back_populates="innings", cascade="all, delete-orphan")


class Over(Base):
    __tablename__ = "over"
    id = Column(Integer, primary_key=True, autoincrement=True)
    innings_id = Column(Integer, ForeignKey("innings.id"), nullable=False)
    over_number = Column(Integer, nullable=False)
    bowler_id = Column(Integer, nullable=True)
    end = Column(String, nullable=False, default="striker")
    balls_valid = Column(Integer, nullable=False, default=0)
    completed_at = Column(DateTime, nullable=True)
    innings = relationship("Innings", back_populates="overs")
    balls = relationship("Ball", back_populates="over", cascade="all, delete-orphan")


class Ball(Base):
    __tablename__ = "ball"
    id = Column(Integer, primary_key=True, autoincrement=True)
    innings_id = Column(Integer, ForeignKey("innings.id"), nullable=False)
    over_id = Column(Integer, ForeignKey("over.id"), nullable=True)
    over_number = Column(Integer, nullable=False)
    ball_number = Column(Integer, nullable=False)
    striker_id = Column(Integer, ForeignKey("player.id"), nullable=True)
    non_striker_id = Column(Integer, ForeignKey("player.id"), nullable=True)
    bowler_id = Column(Integer, ForeignKey("player.id"), nullable=True)
    runs_batter = Column(Integer, nullable=False, default=0)
    runs_extras = Column(Integer, nullable=False, default=0)
    extra_type = Column(String, nullable=True)
    penalty_runs = Column(Integer, nullable=False, default=0)
    is_wicket = Column(Boolean, nullable=False, default=False)
    dismissal_mode = Column(String, nullable=True)
    fielder_id = Column(Integer, ForeignKey("player.id"), nullable=True)
    short_runs = Column(Integer, nullable=False, default=0)
    deliberate_short_run = Column(Boolean, nullable=False, default=False)
    boundary_type = Column(String, nullable=True)
    is_free_hit = Column(Boolean, nullable=False, default=False)
    is_valid_ball = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    innings = relationship("Innings", back_populates="balls")
    over = relationship("Over", back_populates="balls")
    wicket = relationship("Wicket", back_populates="ball", uselist=False)


class Wicket(Base):
    __tablename__ = "wicket"
    id = Column(Integer, primary_key=True, autoincrement=True)
    ball_id = Column(Integer, ForeignKey("ball.id"), nullable=True)
    dismissal_mode = Column(String, nullable=True)
    batter_out_id = Column(Integer, ForeignKey("player.id"), nullable=True)
    fielder_id = Column(Integer, ForeignKey("player.id"), nullable=True)
    bowler_credit_id = Column(Integer, ForeignKey("player.id"), nullable=True)
    not_out_batter_id = Column(Integer, ForeignKey("player.id"), nullable=True)
    runs_at_fall = Column(Integer, nullable=False, default=0)
    over_at_fall = Column(Integer, nullable=True)
    ball = relationship("Ball", back_populates="wicket")


class MVP(Base):
    __tablename__ = "mvp"
    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("match.id"), nullable=False)
    player_id = Column(Integer, ForeignKey("player.id"), nullable=False)
    points = Column(Integer, nullable=False, default=0)
    reason_summary = Column(Text, nullable=True)
    awarded_by = Column(String, nullable=True)
    awarded_at = Column(DateTime, nullable=False, default=utcnow)
    match = relationship("Match", back_populates="mvp_record")
    player = relationship("Player", back_populates="mvp_awards")


class AuditLog(Base):
    __tablename__ = "audit_log"
    id = Column(Integer, primary_key=True, autoincrement=True)
    actor_session_id = Column(String, nullable=True)
    action = Column(String, nullable=False)
    match_id = Column(String, ForeignKey("match.id"), nullable=True)
    target_id = Column(String, nullable=True)
    timestamp = Column(DateTime, nullable=False, default=utcnow)
    details = Column(Text, nullable=True)
    match = relationship("Match", back_populates="audit_log")


class AnonymousSession(Base):
    """FR-2.1: anonymous device/session — no accounts, no passwords."""
    __tablename__ = "anonymous_session"
    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String, nullable=False, unique=True, default=lambda: str(uuid.uuid4()))
    device_name = Column(String, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    last_seen_at = Column(DateTime, nullable=True)


class MatchRole(Base):
    """FR-2.2: links an anonymous session to a match with a role and scoring rights."""
    __tablename__ = "match_role"
    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("match.id"), nullable=False)
    session_id = Column(String, nullable=False)
    role = Column(String, nullable=False, default="scorer")  # initiator/scorer/watcher/captain
    scoring_rights = Column(Boolean, nullable=False, default=False)
    approved_by_session_id = Column(String, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    match = relationship("Match", back_populates="roles")


class ScoringRequest(Base):
    """FR-2.6/2.8/2.9: a request for scoring rights, pending/approved/rejected."""
    __tablename__ = "scoring_request"
    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("match.id"), nullable=False)
    session_id = Column(String, nullable=False)
    device_name = Column(String, nullable=True)
    status = Column(String, nullable=False, default="pending")  # pending/approved/rejected
    created_at = Column(DateTime, nullable=False, default=utcnow)
    decided_at = Column(DateTime, nullable=True)
    decided_by_session_id = Column(String, nullable=True)
    match = relationship("Match", back_populates="scoring_requests")


class Match(Base):
    __tablename__ = "match"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    team_a_name = Column(String, nullable=False)
    team_b_name = Column(String, nullable=False)
    venue = Column(String, nullable=True)
    date = Column(DateTime, nullable=True)
    format = Column(String, nullable=False)
    overs_per_innings = Column(Integer, nullable=False, default=20)
    balls_per_over = Column(Integer, nullable=False, default=6)
    innings_count = Column(Integer, nullable=False, default=2)
    toss_winner_team_id = Column(String, nullable=True)
    toss_decision = Column(String, nullable=True)
    status = Column(String, nullable=False, default="created")
    initiator_session_id = Column(String, nullable=False)
    scoring_token = Column(String, nullable=True, default="")
    checksum = Column(String, nullable=True, default="")
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=True)
    locked_at = Column(DateTime, nullable=True)
    team_a_score = Column(Numeric(5, 2), nullable=True, default=0)
    team_b_score = Column(Numeric(5, 2), nullable=True, default=0)
    batting_team_id = Column(String, nullable=True)
    bowling_team_id = Column(String, nullable=True)
    # FR-6.5: final result (auto-computed on innings-2 completion, or manually
    # set via POST /result for draw/conceded/awarded/penalty_runs).
    result = Column(String, nullable=True)
    result_margin = Column(Integer, nullable=True)
    result_note = Column(Text, nullable=True)

    teams = relationship("Team", back_populates="match", cascade="all, delete-orphan")
    playing_xi_records = relationship("PlayingXI", back_populates="match", cascade="all, delete-orphan")
    innings = relationship("Innings", back_populates="match", cascade="all, delete-orphan")
    toss_record = relationship("Toss", uselist=False, back_populates="match", cascade="all, delete-orphan")
    audit_log = relationship("AuditLog", back_populates="match", cascade="all, delete-orphan")
    mvp_record = relationship("MVP", uselist=False, back_populates="match", cascade="all, delete-orphan")
    roles = relationship("MatchRole", back_populates="match", cascade="all, delete-orphan")
    scoring_requests = relationship("ScoringRequest", back_populates="match", cascade="all, delete-orphan")
