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
class Team(Base):
    __tablenafrom sqlalchemy import Column, String, Integer, DateTime, Boolean, ForeignKey, Textg,from sqlalchemy.orm import relationship
from app.db import Base

# 3.2 PlayingXI model
clast_from app.db import Base

# 3.2 Playing  
# 3.2 PlayingXI model"Maclass PlayingXI(Base="    __tablename__ = " r    id = Column(Integer, primarla    match_id = Column(String, ForeignKey("match.id"), nullabl
c    team_id = Column(String, nullable=False)
    player_id = Cn(Intege    player_id = Column(Integer, nullable=Fa      batting_order = Column(Integer, nullable=Fam    is_keeper = Column(Boolean, nullable=False, demn    is_captain = Column(Boolean, nullable=False, default=Falsnu    match_a = relationship("Match", foreign_keys=[match_id], bla    match_b = relationship("Match", foreign_keys=[match_id], back_populates="playing_xi_b"de    player = relationship("Player", back_populates="playing_xi")

# 3.3 Team model
class Tlu
# 3.3 Team model
class Team(Base):
    __tablenafrom sqlalchem + class Team(Base).    __tablenafro)}from app.db import Base

# 3.2 PlayingXI model
clast_from app.db import Base

# 3.2 Playing  
# 3.2 Playinenue = Column(String, nullable=T
# 3.2 PlayingXI model(Daclast_from app.db ime)
# 3.2 Playing  
# 3.2 Playi nu# 3.2 PlayingX  c    team_id = Column(String, nullable=False)
    player_id = Cn(Intege    player_id = Column(Integer, nullable=Fa      batting_order = Column(Integer, nullable=Fer    player_id = Cn(Intege    p   toss_winner_t
# 3.3 Team model
class Tlu
# 3.3 Team model
class Team(Base):
    __tablenafrom sqlalchem + class Team(Base).    __tablenafro)}from app.db import Base

# 3.2 PlayingXI model
clast_from app.db import Base

# 3.2 Playing  
# 3.2 Playinenue = Column(String, nullable=T
# 3.2 PlayingXI model(Daclast_from app.db ime)
# 3.2 Playing  
# 3.2 Playi nu# 3.2 PlayingX  c    team_id = Column(String, nullable=False)
    player_id = Cn(Intege    player_id = Colum), class Tlu
# 3.3de# 3.3 Te
    team_b_score =    __tablenaic(5,
# 3.2 PlayingXI model
clast_from app.db import Base

# 3.2 PlayingyingXI", foreign_keys=[clast_from app.db im b
# 3.2 Playing  
# 3.2 Pl    pl# 3.2 Playinenel# 3.2 PlayingXI model, foreign_keys=[PlayingX# 3.2 Playing  
# 3.2 Playi nu# 3.2 PlayingX ni# 3.2 Plrelation    player_id = Cn(Intege    player_id = Column(Integer, nullable=Fa      
 # 3.3 Team model
class Tlu
# 3.3 Team model
class Team(Base):
    __tablenafrom sqlalchem + class Team(Base).    __tablenafro)}from app.db import Base

# 3.2 Playiteclass Tlu
# 3  te# 3.3 Telationship()
