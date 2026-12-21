"""SQLAlchemy models for Cric-Scorer — aligned to new flow."""
from sqlalchemy import Column, String, Integer, DateTime, Boolean, ForeignKey, Text, Numeric
from sqlalchemy.orm import relationship
from app.db import Base


# 3.2 PlayingXI model
class PlayingXI(Base):
    __tablename__ = "playing_xi"
    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("match.id"), nullable=False)
    team_id = Column(String, nullable=False)
    player_id = Column(Integer, nullable=False)
    batting_order = Column(Integer, nullable=False)
    is_keeper = Column(Boolean, nullable=False, default=False)
    is_captain = Column(Boolean, nullable=False, default=False)
    match_a = relationship("Match", foreign_keys=[match_id], back_populates="playing_xi_a")
    match_b = relationship("Match", foreign_keys=[match_id], back_populates="playing_xi_b")
    player = relationship("Player", back_populates="playing_xi")
# 3.3 Team model
# 3.4 Player model
# 3.1 Match model (after PlayingXI/Team/Player)
# 3.5 Toss model
# 3.6 Innings model
# 3.7 Over model
# 3.8 Ball model
# 3.9 Wicket model
# 3.10 MVP model
# 3.11 AuditLog model
class AuditLog(Base):
    __tablename__ = "audit_log"
    id = Column(Integer, primary_key=True, autoincrement=True)
    actor_session_id = Column(String, nullable=True)
    action = Column(String, nullable=False)
    match_id = Column(String, nullable=True)
    target_id = Column(String, nullable=True)
    timestamp = Column(DateTime, nullable=False)
    details = Column(Text, nullable=True)
    match = relationship("Match", back_populates="audit_log")
class MVP(Base):
    __tablename__ = "mvp"
    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("match.id"), nullable=False)
    player_id = Column(Integer, nullable=False)
    points = Column(Integer, nullable=False, default=0)
    reason_summary = Column(Text, nullable=True)
    awarded_by = Column(String, nullable=True)
    awarded_at = Column(DateTime, nullable=False)
    match = relationship("Match", back_populates="mvp_record")
    player = relationship("Player", back_populates="mvp_awards")
class Wicket(Base):
    __tablename__ = "wicket"
    id = Column(Integer, primary_key=True, autoincrement=True)
    ball_id = Column(Integer, ForeignKey("ball.id"), nullable=True)
    dismissal_mode = Column(String, nullable=True)
    batter_out_id = Column(Integer, nullable=True)  # references player.id
    fielder_id = Column(Integer, nullable=True)  # references player.id
    bowler_credit_id = Column(Integer, nullable=True)  # references player.id
    not_out_batter_id = Column(Integer, nullable=True)  # references player.id
    runs_at_fall = Column(Integer, nullable=False, default=0)
    over_at_fall = Column(Integer, nullable=True)  # references over.id
    ball = relationship("Ball", back_populates="wicket")
class Ball(Base):
    __tablename__ = "ball"
    id = Column(Integer, primary_key=True, autoincrement=True)
    innings_id = Column(Integer, ForeignKey("innings.id"), nullable=False)
    over_number = Column(Integer, nullable=False)
    ball_number = Column(Integer, nullable=False)  # 1-6
    striker_id = Column(Integer, nullable=True)  # references player.id
    non_striker_id = Column(Integer, nullable=True)  # references player.id
    bowler_id = Column(Integer, nullable=True)  # references player.id
    runs_batter = Column(Integer, nullable=False, default=0)
    runs_extras = Column(Integer, nullable=False, default=0)
    extra_type = Column(String, nullable=True)  # nb, wd, bye, lb, penalty
    penalty_runs = Column(Integer, nullable=False, default=0)
    is_wicket = Column(Boolean, nullable=False, default=False)
    dismissal_mode = Column(String, nullable=True)
    fielder_id = Column(Integer, nullable=True)  # references player.id who took the catch/etc
    short_runs = Column(Integer, nullable=False, default=0)
    boundary_type = Column(String, nullable=True)  # 4, 6, None
    is_free_hit = Column(Boolean, nullable=False, default=False)
    is_valid_ball = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False)
    innings = relationship("Innings", back_populates="balls")
    wicket = relationship("Wicket", back_populates="ball", uselist=False)
class Over(Base):
    __tablename__ = "over"
    id = Column(Integer, primary_key=True, autoincrement=True)
    innings_id = Column(Integer, ForeignKey("innings.id"), nullable=False)
    over_number = Column(Integer, nullable=False)  # 1, 2, 3, ...
    bowler_id = Column(Integer, nullable=True)  # references player.id
    end = Column(String, nullable=False, default="striker")  # striker/non-striker
    balls_valid = Column(Integer, nullable=False, default=0)
    completed_at = Column(DateTime, nullable=True)
    innings = relationship("Innings", back_populates="overs")
    balls = relationship("Ball", back_populates="over", cascade="all, delete-orphan")
class Innings(Base):
    __tablename__ = "innings"
    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("match.id"), nullable=False)
    innings_number = Column(Integer, nullable=False)  # 1 or 2
    batting_team_id = Column(String, nullable=False)
    bowling_team_id = Column(String, nullable=False)
    target_runs = Column(Integer, nullable=True)
    status = Column(String, nullable=False, default="in_progress")  # in_progress/completed
    total_runs = Column(Integer, nullable=False, default=0)
    total_wickets = Column(Integer, nullable=False, default=0)
    overs_bowled = Column(Numeric(3, 1), nullable=False, default=0.0)
    result = Column(String, nullable=True)  # win by runs/wickets, tie, conceded, etc.
    result_margin = Column(Integer, nullable=True)
    match = relationship("Match", back_populates="innings_1")
    balls = relationship("Ball", back_populates="innings", cascade="all, delete-orphan")
    overs = relationship("Over", back_populates="innings")
class Toss(Base):
    __tablename__ = "toss"
    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("match.id"), nullable=False)
    team_a_call = Column(String, nullable=False)
    team_b_call = Column(String, nullable=False)
    coin_result = Column(String, nullable=False)
    winner_team_id = Column(String, nullable=True)
    toss_decision = Column(String, nullable=True)  # bat/field
    created_at = Column(DateTime, nullable=False)
    match = relationship("Match", back_populates="toss_record")
class Match(Base):
    __tablename__ = "match"
    id = Column(String, primary_key=True, default=lambda: f"m-{Integer(10**8 + __import__('os').urandom(2).hex())}")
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
    checksum = Column(String, nullable=True, default="")
    created_at = Column(DateTime, nullable=False)
    updated_at = Column(DateTime, nullable=True)
    locked_at = Column(DateTime, nullable=True)
    team_a_score = Column(Numeric(5, 2), nullable=True, default=0)
    team_b_score = Column(Numeric(5, 2), nullable=True, default=0)
    playing_xi_a = relationship("PlayingXI", foreign_keys=[PlayingXI.match_id], back_populates="match_a")
    playing_xi_b = relationship("PlayingXI", foreign_keys=[PlayingXI.match_id], back_populates="match_b")
    innings_1 = relationship("Innings", foreign_keys=[Innings.match_id], back_populates="match_1")
    innings_2 = relationship("Innings", foreign_keys=[Innings.match_id], back_populates="match_2")
    toss_record = relationship("Toss", uselist=False, back_populates="match")
class Player(Base):
    __tablename__ = "player"
    id = Column(Integer, primary_key=True, autoincrement=True)
    team_id = Column(String, nullable=False)
    name = Column(String, nullable=False)
    role = Column(String, nullable=False)
    jersey_number = Column(Integer, nullable=True)
    team = relationship("Team", back_populates="players")
    playing_xi = relationship("PlayingXI", back_populates="player")
class Team(Base):
    __tablename__ = "team"
    id = Column(String, primary_key=True)
    match_id = Column(String, ForeignKey("match.id"), nullable=False)
    name = Column(String, nullable=False)
    short_name = Column(String, nullable=True)
    match = relationship("Match", back_populates="teams")
    players = relationship("Player", back_populates="team", cascade="all, delete-orphan")