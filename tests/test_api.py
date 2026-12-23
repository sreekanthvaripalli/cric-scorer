"""Comprehensive unit tests for Cric-Scorer API (Phase 3 + Phase 4 implemented scope)."""
from fastapi.testclient import TestClient


class TestHealth:
    def test_health_returns_ok(self, client: TestClient):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


class TestCreateMatch:
    def test_create_match_success(self, client: TestClient):
        response = client.post(
            "/matches",
            json={
                "team_a_name": "Tigers",
                "team_b_name": "Lions",
                "format": "T20",
                "overs_per_innings": 20,
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["team_a_name"] == "Tigers"
        assert data["team_b_name"] == "Lions"
        assert data["format"] == "T20"
        assert data["overs_per_innings"] == 20
        assert data["status"] == "created"
        assert data["id"] is not None
        assert data["initiator_session_id"] is not None
        assert data["checksum"] == ""
        assert "teams" in data
        assert len(data["teams"]) == 2
        assert data["playing_xi"] == {"a": [], "b": []}
        assert data["toss"] is None
        assert data["innings"] == []

    def test_create_match_defaults(self, client: TestClient):
        response = client.post(
            "/matches",
            json={"team_a_name": "A", "team_b_name": "B"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["format"] == "T20"
        assert data["overs_per_innings"] == 20
        assert data["balls_per_over"] == 6
        assert data["innings_count"] == 2

    def test_create_match_missing_team_names(self, client: TestClient):
        response = client.post("/matches", json={"team_a_name": "Tigers"})
        assert response.status_code == 422

        response = client.post("/matches", json={"team_b_name": "Lions"})
        assert response.status_code == 422

        response = client.post("/matches", json={})
        assert response.status_code == 422

    def test_create_match_empty_team_names(self, client: TestClient):
        response = client.post("/matches", json={"team_a_name": "", "team_b_name": "Lions"})
        assert response.status_code == 422

        response = client.post("/matches", json={"team_a_name": "Tigers", "team_b_name": ""})
        assert response.status_code == 422

    def test_create_match_invalid_format(self, client: TestClient):
        response = client.post(
            "/matches",
            json={
                "team_a_name": "Tigers",
                "team_b_name": "Lions",
                "format": "Invalid",
            },
        )
        assert response.status_code == 422

    def test_create_match_overs_out_of_range(self, client: TestClient):
        response = client.post(
            "/matches",
            json={
                "team_a_name": "Tigers",
                "team_b_name": "Lions",
                "overs_per_innings": -1,
            },
        )
        assert response.status_code == 422

        response = client.post(
            "/matches",
            json={
                "team_a_name": "Tigers",
                "team_b_name": "Lions",
                "overs_per_innings": 501,
            },
        )
        assert response.status_code == 422

    def test_create_match_persists_teams(self, client: TestClient, db_session):
        from app.models import Match, Team

        response = client.post(
            "/matches",
            json={
                "team_a_name": "Tigers",
                "team_b_name": "Lions",
                "format": "ODI",
                "overs_per_innings": 50,
            },
        )
        match_id = response.json()["id"]

        match = db_session.query(Match).filter(Match.id == match_id).first()
        assert match is not None
        assert match.team_a_name == "Tigers"
        assert match.overs_per_innings == 50

        teams = db_session.query(Team).filter(Team.match_id == match_id).all()
        assert len(teams) == 2
        codes = {t.code for t in teams}
        assert codes == {"a", "b"}


class TestAddPlayer:
    def _create_match(self, client: TestClient) -> str:
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        return response.json()["id"]

    def test_add_player_to_team_a(self, client: TestClient):
        match_id = self._create_match(client)
        response = client.post(
            f"/matches/{match_id}/players",
            json={"name": "Rahul", "role": "batter", "jersey_number": 1, "team_id": "a"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Rahul"
        assert data["role"] == "batter"
        assert data["jersey_number"] == 1
        assert data["team_id"] == "a"
        assert data["id"] == 1

    def test_add_player_to_team_b(self, client: TestClient):
        match_id = self._create_match(client)
        response = client.post(
            f"/matches/{match_id}/players",
            json={"name": "Priya", "role": "bowler", "jersey_number": 7, "team_id": "b"},
        )
        assert response.status_code == 200
        assert response.json()["team_id"] == "b"

    def test_add_player_default_role(self, client: TestClient):
        match_id = self._create_match(client)
        response = client.post(
            f"/matches/{match_id}/players",
            json={"name": "Rahul", "team_id": "a"},
        )
        assert response.status_code == 200
        assert response.json()["role"] == "batter"

    def test_add_player_jersey_none(self, client: TestClient):
        match_id = self._create_match(client)
        response = client.post(
            f"/matches/{match_id}/players",
            json={"name": "Rahul", "team_id": "a"},
        )
        assert response.status_code == 200
        assert response.json()["jersey_number"] is None

    def test_add_player_invalid_role(self, client: TestClient):
        match_id = self._create_match(client)
        response = client.post(
            f"/matches/{match_id}/players",
            json={"name": "Rahul", "role": "invalid", "team_id": "a"},
        )
        assert response.status_code == 422

    def test_add_player_invalid_team_id(self, client: TestClient):
        match_id = self._create_match(client)
        response = client.post(
            f"/matches/{match_id}/players",
            json={"name": "Rahul", "team_id": "c"},
        )
        assert response.status_code == 422

    def test_add_player_missing_team_id(self, client: TestClient):
        match_id = self._create_match(client)
        response = client.post(
            f"/matches/{match_id}/players",
            json={"name": "Rahul"},
        )
        assert response.status_code == 422

    def test_add_player_match_not_found(self, client: TestClient):
        response = client.post(
            "/matches/nonexistent-id/players",
            json={"name": "Rahul", "team_id": "a"},
        )
        assert response.status_code == 404

    def test_add_player_invalid_jersey(self, client: TestClient):
        match_id = self._create_match(client)
        response = client.post(
            f"/matches/{match_id}/players",
            json={"name": "Rahul", "jersey_number": 0, "team_id": "a"},
        )
        assert response.status_code == 422

        response = client.post(
            f"/matches/{match_id}/players",
            json={"name": "Rahul", "jersey_number": 100, "team_id": "a"},
        )
        assert response.status_code == 422

    def test_add_multiple_players_increments_id(self, client: TestClient):
        match_id = self._create_match(client)
        for i in range(3):
            response = client.post(
                f"/matches/{match_id}/players",
                json={"name": f"Player {i}", "team_id": "a"},
            )
            assert response.status_code == 200
            assert response.json()["id"] == i + 1


class TestPlayingXI:
    def _setup_match_with_players(self, client: TestClient) -> str:
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        match_id = response.json()["id"]
        # Team A players get IDs 1-11, team B players get IDs 12-22
        for i in range(1, 12):
            client.post(
                f"/matches/{match_id}/players",
                json={"name": f"Tigers {i}", "team_id": "a"},
            )
        for i in range(1, 12):
            client.post(
                f"/matches/{match_id}/players",
                json={"name": f"Lions {i}", "team_id": "b"},
            )
        return match_id

    def test_select_playing_xi_team_a(self, client: TestClient):
        match_id = self._setup_match_with_players(client)
        response = client.post(
            f"/matches/{match_id}/playing-xi",
            json={
                "team_id": "a",
                "player_ids": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
                "captain_id": 1,
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["team_id"] == "a"
        assert data["player_ids"] == list(range(1, 12))
        assert data["captain_id"] == 1
        assert data["both_teams_ready"] is False

    def test_select_playing_xi_both_teams_ready(self, client: TestClient):
        match_id = self._setup_match_with_players(client)
        client.post(
            f"/matches/{match_id}/playing-xi",
            json={
                "team_id": "a",
                "player_ids": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
                "captain_id": 1,
            },
        )
        response = client.post(
            f"/matches/{match_id}/playing-xi",
            json={
                "team_id": "b",
                "player_ids": [12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22],
                "captain_id": 12,
            },
        )
        assert response.status_code == 200
        assert response.json()["both_teams_ready"] is True

    def test_playing_xi_invalid_player(self, client: TestClient):
        match_id = self._setup_match_with_players(client)
        response = client.post(
            f"/matches/{match_id}/playing-xi",
            json={
                "team_id": "a",
                "player_ids": [1, 999],
                "captain_id": 1,
            },
        )
        assert response.status_code == 400

    def test_playing_xi_match_not_found(self, client: TestClient):
        response = client.post(
            "/matches/nonexistent/playing-xi",
            json={"team_id": "a", "player_ids": [1], "captain_id": 1},
        )
        assert response.status_code == 404

    def test_playing_xi_invalid_team_id(self, client: TestClient):
        match_id = self._setup_match_with_players(client)
        response = client.post(
            f"/matches/{match_id}/playing-xi",
            json={"team_id": "c", "player_ids": [1], "captain_id": 1},
        )
        assert response.status_code == 422

    def test_playing_xi_empty_player_ids(self, client: TestClient):
        match_id = self._setup_match_with_players(client)
        response = client.post(
            f"/matches/{match_id}/playing-xi",
            json={"team_id": "a", "player_ids": [], "captain_id": None},
        )
        assert response.status_code == 422


class TestTossCall:
    def _setup_match_with_xi(self, client: TestClient) -> str:
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        match_id = response.json()["id"]
        # Team A players get IDs 1-11, team B players get IDs 12-22
        for i in range(1, 12):
            client.post(f"/matches/{match_id}/players", json={"name": f"T {i}", "team_id": "a"})
        for i in range(1, 12):
            client.post(f"/matches/{match_id}/players", json={"name": f"L {i}", "team_id": "b"})
        client.post(
            f"/matches/{match_id}/playing-xi",
            json={"team_id": "a", "player_ids": list(range(1, 12)), "captain_id": 1},
        )
        client.post(
            f"/matches/{match_id}/playing-xi",
            json={"team_id": "b", "player_ids": list(range(12, 23)), "captain_id": 12},
        )
        return match_id

    def test_toss_call_team_a(self, client: TestClient):
        match_id = self._setup_match_with_xi(client)
        response = client.post(
            f"/matches/{match_id}/toss/call",
            json={"team_id": "a", "call": "heads"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["team_id"] == "a"
        assert data["call"] == "heads"
        assert data["both_captains_called"] is False

    def test_toss_call_team_b_completes(self, client: TestClient):
        match_id = self._setup_match_with_xi(client)
        client.post(f"/matches/{match_id}/toss/call", json={"team_id": "a", "call": "heads"})
        response = client.post(
            f"/matches/{match_id}/toss/call",
            json={"team_id": "b", "call": "tails"},
        )
        assert response.status_code == 200
        assert response.json()["both_captains_called"] is True

    def test_toss_call_invalid_call(self, client: TestClient):
        match_id = self._setup_match_with_xi(client)
        response = client.post(
            f"/matches/{match_id}/toss/call",
            json={"team_id": "a", "call": "invalid"},
        )
        assert response.status_code == 422

    def test_toss_call_invalid_team(self, client: TestClient):
        match_id = self._setup_match_with_xi(client)
        response = client.post(
            f"/matches/{match_id}/toss/call",
            json={"team_id": "c", "call": "heads"},
        )
        assert response.status_code == 422

    def test_toss_call_match_not_found(self, client: TestClient):
        response = client.post(
            "/matches/nonexistent/toss/call",
            json={"team_id": "a", "call": "heads"},
        )
        assert response.status_code == 404


class TestTossFlip:
    def _setup_toss_ready(self, client: TestClient) -> str:
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        match_id = response.json()["id"]
        # Team A players get IDs 1-11, team B players get IDs 12-22
        for i in range(1, 12):
            client.post(f"/matches/{match_id}/players", json={"name": f"T {i}", "team_id": "a"})
        for i in range(1, 12):
            client.post(f"/matches/{match_id}/players", json={"name": f"L {i}", "team_id": "b"})
        client.post(
            f"/matches/{match_id}/playing-xi",
            json={"team_id": "a", "player_ids": list(range(1, 12)), "captain_id": 1},
        )
        client.post(
            f"/matches/{match_id}/playing-xi",
            json={"team_id": "b", "player_ids": list(range(12, 23)), "captain_id": 12},
        )
        client.post(f"/matches/{match_id}/toss/call", json={"team_id": "a", "call": "heads"})
        client.post(f"/matches/{match_id}/toss/call", json={"team_id": "b", "call": "tails"})
        return match_id

    def test_toss_flip_returns_result_and_winner(self, client: TestClient):
        match_id = self._setup_toss_ready(client)
        response = client.post(f"/matches/{match_id}/toss/flip")
        assert response.status_code == 200
        data = response.json()
        assert data["coin_result"] in ("heads", "tails")
        assert data["winner_team_id"] in ("a", "b")
        assert data["calls"] == {"a": "heads", "b": "tails"}

    def test_toss_flip_without_calls(self, client: TestClient):
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        match_id = response.json()["id"]
        response = client.post(f"/matches/{match_id}/toss/flip")
        assert response.status_code == 400

    def test_toss_flip_match_not_found(self, client: TestClient):
        response = client.post("/matches/nonexistent/toss/flip")
        assert response.status_code == 404


class TestTossDecision:
    def _setup_toss_flipped(self, client: TestClient) -> tuple[str, str]:
        """Set up a match with a completed toss flip. Returns (match_id, actual_winner)."""
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        match_id = response.json()["id"]
        # Team A players get IDs 1-11, team B players get IDs 12-22
        for i in range(1, 12):
            client.post(f"/matches/{match_id}/players", json={"name": f"T {i}", "team_id": "a"})
        for i in range(1, 12):
            client.post(f"/matches/{match_id}/players", json={"name": f"L {i}", "team_id": "b"})
        client.post(
            f"/matches/{match_id}/playing-xi",
            json={"team_id": "a", "player_ids": list(range(1, 12)), "captain_id": 1},
        )
        client.post(
            f"/matches/{match_id}/playing-xi",
            json={"team_id": "b", "player_ids": list(range(12, 23)), "captain_id": 12},
        )
        # Both captains call heads/tails; the flip is crypto-safe so we just
        # flip and read the actual winner, then have that team call matching.
        # Simpler: use fixed calls, then read the winner from the flip response.
        client.post(f"/matches/{match_id}/toss/call", json={"team_id": "a", "call": "heads"})
        client.post(f"/matches/{match_id}/toss/call", json={"team_id": "b", "call": "tails"})
        flip = client.post(f"/matches/{match_id}/toss/flip").json()
        return match_id, flip["winner_team_id"]

    def test_toss_decision_by_winner_sets_in_progress(self, client: TestClient):
        match_id, winner = self._setup_toss_flipped(client)
        response = client.post(
            f"/matches/{match_id}/toss/decision",
            json={"team_id": winner, "decision": "bat"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["decision"] == "bat"
        assert data["match_status"] == "in_progress"
        assert data["innings_1_started"] is True

    def test_toss_decision_by_non_winner_returns_403(self, client: TestClient):
        match_id, winner = self._setup_toss_flipped(client)
        non_winner = "b" if winner == "a" else "a"
        response = client.post(
            f"/matches/{match_id}/toss/decision",
            json={"team_id": non_winner, "decision": "field"},
        )
        assert response.status_code == 403

    def test_toss_decision_without_flip(self, client: TestClient):
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        match_id = response.json()["id"]
        response = client.post(
            f"/matches/{match_id}/toss/decision",
            json={"team_id": "a", "decision": "bat"},
        )
        assert response.status_code == 400

    def test_toss_decision_invalid_decision(self, client: TestClient):
        match_id, winner = self._setup_toss_flipped(client)
        response = client.post(
            f"/matches/{match_id}/toss/decision",
            json={"team_id": winner, "decision": "invalid"},
        )
        assert response.status_code == 422

    def test_toss_decision_match_not_found(self, client: TestClient):
        response = client.post(
            "/matches/nonexistent/toss/decision",
            json={"team_id": "a", "decision": "bat"},
        )
        assert response.status_code == 404


class TestRecordBall:
    def _setup_match_in_progress(self, client: TestClient) -> tuple[str, str, str]:
        """Create a match that has completed the toss and set to in_progress.
        Returns (match_id, bowling_team_id, scoring_token)."""
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        created = response.json()
        match_id = created["id"]
        scoring_token = created["scoring_token"]
        # Team A players get IDs 1-11, team B players get IDs 12-22
        for i in range(1, 12):
            client.post(f"/matches/{match_id}/players", json={"name": f"T {i}", "team_id": "a"})
        for i in range(1, 12):
            client.post(f"/matches/{match_id}/players", json={"name": f"L {i}", "team_id": "b"})
        client.post(
            f"/matches/{match_id}/playing-xi",
            json={"team_id": "a", "player_ids": list(range(1, 12)), "captain_id": 1},
        )
        client.post(
            f"/matches/{match_id}/playing-xi",
            json={"team_id": "b", "player_ids": list(range(12, 23)), "captain_id": 12},
        )
        client.post(f"/matches/{match_id}/toss/call", json={"team_id": "a", "call": "heads"})
        client.post(f"/matches/{match_id}/toss/call", json={"team_id": "b", "call": "tails"})
        winner = client.post(f"/matches/{match_id}/toss/flip").json()["winner_team_id"]
        decision = "bat" if winner == "a" else "field"
        client.post(f"/matches/{match_id}/toss/decision", json={"team_id": winner, "decision": decision})
        bowling = "b" if winner == "a" else "a"
        return match_id, bowling, scoring_token

    def _bowler_id_for(self, bowling: str) -> int:
        return 12 if bowling == "b" else 1

    def _ball(self, innings=1, over=1, ball_no=1, striker=1, non_striker=2, bowler=12,
              runs=0, extras=0, is_wicket=False, dismissal=None, valid=True,
              extra_type=None, boundary=None, free_hit=False, penalty=0, short=0):
        return {
            "innings_id": innings,
            "over_number": over,
            "ball_number": ball_no,
            "striker_id": striker,
            "non_striker_id": non_striker,
            "bowler_id": bowler,
            "runs_batter": runs,
            "runs_extras": extras,
            "extra_type": extra_type,
            "penalty_runs": penalty,
            "is_wicket": is_wicket,
            "dismissal_mode": dismissal,
            "short_runs": short,
            "boundary_type": boundary,
            "is_free_hit": free_hit,
            "is_valid_ball": valid,
        }

    def test_record_ball_success(self, client: TestClient):
        match_id, bowling, token = self._setup_match_in_progress(client)
        bowler = self._bowler_id_for(bowling)
        response = client.post(
            f"/matches/{match_id}/balls",
            json=self._ball(bowler=bowler, runs=4),
            headers={"X-Scoring-Token": token},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["ball_id"] == 1
        assert data["innings_total_runs"] == 4
        assert data["innings_total_wickets"] == 0
        assert data["over_completed"] is False
        assert data["checksum"]

    def test_record_ball_requires_scoring_token(self, client: TestClient):
        match_id, bowling, _ = self._setup_match_in_progress(client)
        bowler = self._bowler_id_for(bowling)
        response = client.post(
            f"/matches/{match_id}/balls",
            json=self._ball(bowler=bowler, runs=4),
        )
        assert response.status_code == 403

    def test_record_ball_wicket(self, client: TestClient):
        match_id, bowling, token = self._setup_match_in_progress(client)
        bowler = self._bowler_id_for(bowling)
        response = client.post(
            f"/matches/{match_id}/balls",
            json=self._ball(bowler=bowler, is_wicket=True, dismissal="bowled"),
            headers={"X-Scoring-Token": token},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["innings_total_runs"] == 0
        assert data["innings_total_wickets"] == 1

    def test_record_ball_max_overs_per_bowler(self, client: TestClient):
        match_id, bowling, token = self._setup_match_in_progress(client)
        bowler_a = self._bowler_id_for(bowling)
        bowler_b = self._bowler_id_for(bowling) + 1  # another bowler on the bowling team
        # A T20 bowler is capped at 4 overs (24 valid balls). Alternate bowlers so
        # neither bowls consecutive overs. bowler_a bowls overs 1,3,5,7 (4 overs),
        # bowler_b bowls overs 2,4,6. Then bowler_a over 8 is a 5th overs -> rejected.
        plan = {1: bowler_a, 2: bowler_b, 3: bowler_a, 4: bowler_b,
                5: bowler_a, 6: bowler_b, 7: bowler_a}
        for over, bwl in plan.items():
            for ball_no in range(1, 7):
                resp = client.post(
                    f"/matches/{match_id}/balls",
                    json=self._ball(over=over, ball_no=ball_no, bowler=bwl, runs=0),
                    headers={"X-Scoring-Token": token},
                )
                assert resp.status_code == 201, resp.text
        resp = client.post(
            f"/matches/{match_id}/balls",
            json=self._ball(over=8, ball_no=1, bowler=bowler_a, runs=0),
            headers={"X-Scoring-Token": token},
        )
        assert resp.status_code == 400

    def test_record_ball_consecutive_overs_rejected(self, client: TestClient):
        match_id, bowling, token = self._setup_match_in_progress(client)
        bowler = self._bowler_id_for(bowling)
        client.post(
            f"/matches/{match_id}/balls",
            json=self._ball(over=1, ball_no=1, bowler=bowler, runs=1),
            headers={"X-Scoring-Token": token},
        )
        resp = client.post(
            f"/matches/{match_id}/balls",
            json=self._ball(over=2, ball_no=1, bowler=bowler, runs=1),
            headers={"X-Scoring-Token": token},
        )
        assert resp.status_code == 400

    def test_record_ball_match_not_in_progress(self, client: TestClient):
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        created = response.json()
        response = client.post(
            f"/matches/{created['id']}/balls",
            json=self._ball(bowler=1, runs=0),
            headers={"X-Scoring-Token": created["scoring_token"]},
        )
        assert response.status_code == 400

    def test_record_ball_innings_not_found(self, client: TestClient):
        match_id, bowling, token = self._setup_match_in_progress(client)
        bowler = self._bowler_id_for(bowling)
        response = client.post(
            f"/matches/{match_id}/balls",
            json=self._ball(innings=2, bowler=bowler, runs=0),
            headers={"X-Scoring-Token": token},
        )
        assert response.status_code == 400

    def test_record_ball_match_not_found(self, client: TestClient):
        response = client.post(
            "/matches/nonexistent/balls",
            json=self._ball(bowler=1, runs=0),
        )
        assert response.status_code == 404

    def test_record_ball_runs_out_of_range(self, client: TestClient):
        match_id, bowling, token = self._setup_match_in_progress(client)
        bowler = self._bowler_id_for(bowling)
        response = client.post(
            f"/matches/{match_id}/balls",
            json=self._ball(bowler=bowler, runs=7),
            headers={"X-Scoring-Token": token},
        )
        assert response.status_code == 422

    def test_record_ball_extra_type_invalid(self, client: TestClient):
        match_id, bowling, token = self._setup_match_in_progress(client)
        bowler = self._bowler_id_for(bowling)
        response = client.post(
            f"/matches/{match_id}/balls",
            json=self._ball(bowler=bowler, extra_type="invalid"),
            headers={"X-Scoring-Token": token},
        )
        assert response.status_code == 422

    def test_record_ball_over_completed_signals_next_bowler(self, client: TestClient):
        match_id, bowling, token = self._setup_match_in_progress(client)
        bowler = self._bowler_id_for(bowling)
        last = None
        for ball_no in range(1, 7):
            last = client.post(
                f"/matches/{match_id}/balls",
                json=self._ball(over=1, ball_no=ball_no, bowler=bowler, runs=0),
                headers={"X-Scoring-Token": token},
            )
            assert last.status_code == 201, last.text
        assert last.json()["over_completed"] is True
        # Next over must use a different bowler.
        next_bowler = last.json()["next_bowler_id"]
        assert next_bowler is not None
        resp = client.post(
            f"/matches/{match_id}/balls",
            json=self._ball(over=2, ball_no=1, bowler=next_bowler, runs=1),
            headers={"X-Scoring-Token": token},
        )
        assert resp.status_code == 201

    def test_record_ball_strike_rotation_on_odd_runs(self, client: TestClient):
        match_id, bowling, token = self._setup_match_in_progress(client)
        bowler = self._bowler_id_for(bowling)
        resp = client.post(
            f"/matches/{match_id}/balls",
            json=self._ball(over=1, ball_no=1, bowler=bowler, runs=3),
            headers={"X-Scoring-Token": token},
        )
        assert resp.status_code == 201
        data = resp.json()
        # 3 runs is odd -> striker and non-striker swap.
        assert data["striker_id"] == 2
        assert data["non_striker_id"] == 1

class TestGetMatch:
    def test_get_match_detail(self, client: TestClient):
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        match_id = response.json()["id"]
        response = client.get(f"/matches/{match_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == match_id
        assert data["team_a_name"] == "Tigers"
        assert data["team_b_name"] == "Lions"
        assert data["status"] == "created"

    def test_get_match_not_found(self, client: TestClient):
        response = client.get("/matches/nonexistent")
        assert response.status_code == 404


class TestGetMatchPublic:
    def test_get_match_public(self, client: TestClient):
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        match_id = response.json()["id"]
        response = client.get(f"/matches/{match_id}/public")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == match_id
        assert data["team_a_name"] == "Tigers"
        assert data["team_b_name"] == "Lions"
        assert data["status"] == "created"

    def test_get_match_public_not_found(self, client: TestClient):
        response = client.get("/matches/nonexistent/public")
        assert response.status_code == 404


class TestUndoBall:
    def _setup_in_progress_match(self, client: TestClient) -> tuple[str, str, str]:
        """Create an in-progress match. Returns (match_id, batting_team_id, scoring_token)."""
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        created = response.json()
        match_id = created["id"]
        token = created["scoring_token"]
        # Team A players get IDs 1-11, team B players get IDs 12-22
        for i in range(1, 12):
            client.post(f"/matches/{match_id}/players", json={"name": f"T {i}", "team_id": "a"})
        for i in range(1, 12):
            client.post(f"/matches/{match_id}/players", json={"name": f"L {i}", "team_id": "b"})
        client.post(
            f"/matches/{match_id}/playing-xi",
            json={"team_id": "a", "player_ids": list(range(1, 12)), "captain_id": 1},
        )
        client.post(
            f"/matches/{match_id}/playing-xi",
            json={"team_id": "b", "player_ids": list(range(12, 23)), "captain_id": 12},
        )
        client.post(f"/matches/{match_id}/toss/call", json={"team_id": "a", "call": "heads"})
        client.post(f"/matches/{match_id}/toss/call", json={"team_id": "b", "call": "tails"})
        winner = client.post(f"/matches/{match_id}/toss/flip").json()["winner_team_id"]
        decision = "bat" if winner == "a" else "field"
        client.post(f"/matches/{match_id}/toss/decision", json={"team_id": winner, "decision": decision})
        batting = winner if decision == "bat" else ("b" if winner == "a" else "a")
        return match_id, batting, token

    def test_undo_ball_success(self, client: TestClient):
        match_id, batting, token = self._setup_in_progress_match(client)
        bowler_id = 12 if batting == "a" else 1
        ball_resp = client.post(
            f"/matches/{match_id}/balls",
            json={
                "innings_id": 1,
                "over_number": 1,
                "ball_number": 1,
                "striker_id": 1,
                "non_striker_id": 2,
                "bowler_id": bowler_id,
                "runs_batter": 4,
                "is_valid_ball": True,
            },
            headers={"X-Scoring-Token": token},
        )
        assert ball_resp.status_code == 201
        ball_id = ball_resp.json()["ball_id"]

        response = client.post(
            f"/matches/{match_id}/balls/{ball_id}/undo",
            headers={"X-Scoring-Token": token},
        )
        assert response.status_code == 200
        assert response.json()["message"] == "Ball undone"

    def test_undo_ball_requires_scoring_token(self, client: TestClient):
        match_id, batting, token = self._setup_in_progress_match(client)
        bowler_id = 12 if batting == "a" else 1
        ball_resp = client.post(
            f"/matches/{match_id}/balls",
            json={
                "innings_id": 1,
                "over_number": 1,
                "ball_number": 1,
                "striker_id": 1,
                "non_striker_id": 2,
                "bowler_id": bowler_id,
                "runs_batter": 4,
                "is_valid_ball": True,
            },
            headers={"X-Scoring-Token": token},
        )
        assert ball_resp.status_code == 201
        ball_id = ball_resp.json()["ball_id"]
        # Without a token, undo must be rejected even if a ball exists.
        resp = client.post(f"/matches/{match_id}/balls/{ball_id}/undo")
        assert resp.status_code == 403

    def test_undo_ball_not_found(self, client: TestClient):
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        created = response.json()
        response = client.post(
            f"/matches/{created['id']}/balls/999/undo",
            headers={"X-Scoring-Token": created["scoring_token"]},
        )
        assert response.status_code == 404

    def test_undo_ball_match_not_found(self, client: TestClient):
        response = client.post("/matches/nonexistent/balls/1/undo")
        assert response.status_code == 404


class TestTossCaptainEnforcement:
    """FR-1.9/FR-6: toss is called by captains; both teams need a captain."""

    def _setup_match(self, client: TestClient, captain_a: bool, captain_b: bool) -> str:
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        match_id = response.json()["id"]
        for i in range(1, 12):
            client.post(f"/matches/{match_id}/players", json={"name": f"T {i}", "team_id": "a"})
        for i in range(1, 12):
            client.post(f"/matches/{match_id}/players", json={"name": f"L {i}", "team_id": "b"})
        # Team A XI with captain 1 if captain_a else without captain_id
        client.post(
            f"/matches/{match_id}/playing-xi",
            json={"team_id": "a", "player_ids": list(range(1, 12)),
                  "captain_id": 1 if captain_a else None},
        )
        client.post(
            f"/matches/{match_id}/playing-xi",
            json={"team_id": "b", "player_ids": list(range(12, 23)),
                  "captain_id": 12 if captain_b else None},
        )
        return match_id

    def test_toss_call_requires_both_captains(self, client: TestClient):
        match_id = self._setup_match(client, captain_a=True, captain_b=False)
        # Team A has a captain, team B does not -> should be rejected
        response = client.post(
            f"/matches/{match_id}/toss/call",
            json={"team_id": "a", "call": "heads"},
        )
        assert response.status_code == 400
        assert "captain" in response.json()["detail"].lower()

    def test_toss_call_allowed_with_both_captains(self, client: TestClient):
        match_id = self._setup_match(client, captain_a=True, captain_b=True)
        response = client.post(
            f"/matches/{match_id}/toss/call",
            json={"team_id": "a", "call": "heads"},
        )
        assert response.status_code == 200
        assert response.json()["both_captains_called"] is False


class TestUndoWicket:
    def test_undo_wicket_decrements_wickets(self, client: TestClient):
        response = client.post(
            "/matches",
            json={"team_a_name": "Tigers", "team_b_name": "Lions"},
        )
        created = response.json()
        match_id = created["id"]
        token = created["scoring_token"]
        for i in range(1, 12):
            client.post(f"/matches/{match_id}/players", json={"name": f"T {i}", "team_id": "a"})
        for i in range(1, 12):
            client.post(f"/matches/{match_id}/players", json={"name": f"L {i}", "team_id": "b"})
        client.post(f"/matches/{match_id}/playing-xi", json={"team_id": "a", "player_ids": list(range(1, 12)), "captain_id": 1})
        client.post(f"/matches/{match_id}/playing-xi", json={"team_id": "b", "player_ids": list(range(12, 23)), "captain_id": 12})
        client.post(f"/matches/{match_id}/toss/call", json={"team_id": "a", "call": "heads"})
        client.post(f"/matches/{match_id}/toss/call", json={"team_id": "b", "call": "tails"})
        winner = client.post(f"/matches/{match_id}/toss/flip").json()["winner_team_id"]
        decision = "bat" if winner == "a" else "field"
        client.post(f"/matches/{match_id}/toss/decision", json={"team_id": winner, "decision": decision})

        bow = 12 if winner == "a" else 1
        ball = client.post(
            f"/matches/{match_id}/balls",
            json={"innings_id": 1, "over_number": 1, "ball_number": 1,
                  "striker_id": 1, "non_striker_id": 2, "bowler_id": bow,
                  "is_wicket": True, "dismissal_mode": "bowled", "is_valid_ball": True},
            headers={"X-Scoring-Token": token},
        )
        assert ball.status_code == 201
        assert ball.json()["innings_total_wickets"] == 1
        undone = client.post(
            f"/matches/{match_id}/balls/{ball.json()['ball_id']}/undo",
            headers={"X-Scoring-Token": token},
        )
        assert undone.status_code == 200
        # After undo, wickets roll back.
        detail = client.get(f"/matches/{match_id}").json()
        assert detail["innings"][0]["total_wickets"] == 0


class TestUndoBallMismatch:
    """FR-4.15: undo must only affect balls belonging to the given match."""

    def _setup_full_match(self, client: TestClient) -> tuple[str, str, int]:
        """Create an in-progress match. Returns (match_id, token, bowler_id)."""
        r = client.post("/matches", json={"team_a_name": "A", "team_b_name": "B"})
        c = r.json()
        mid = c["id"]
        token = c["scoring_token"]
        # Team A players get IDs 1-11, team B players get IDs 12-22 (fresh match)
        for i in range(1, 12):
            client.post(f"/matches/{mid}/players", json={"name": f"T {i}", "team_id": "a"})
        for i in range(1, 12):
            client.post(f"/matches/{mid}/players", json={"name": f"L {i}", "team_id": "b"})
        client.post(f"/matches/{mid}/playing-xi", json={"team_id": "a", "player_ids": list(range(1, 12)), "captain_id": 1})
        client.post(f"/matches/{mid}/playing-xi", json={"team_id": "b", "player_ids": list(range(12, 23)), "captain_id": 12})
        client.post(f"/matches/{mid}/toss/call", json={"team_id": "a", "call": "heads"})
        client.post(f"/matches/{mid}/toss/call", json={"team_id": "b", "call": "tails"})
        winner = client.post(f"/matches/{mid}/toss/flip").json()["winner_team_id"]
        decision = "bat" if winner == "a" else "field"
        client.post(f"/matches/{mid}/toss/decision", json={"team_id": winner, "decision": decision})
        # bowler is on the bowling team (opposite of batting)
        bowling = "b" if winner == "a" else "a"
        bowler = 12 if bowling == "b" else 1
        return mid, token, bowler

    def test_undo_ball_from_other_match_returns_404(self, client: TestClient):
        mid_a, token_a, bow_a = self._setup_full_match(client)
        ball = client.post(
            f"/matches/{mid_a}/balls",
            json={"innings_id": 1, "over_number": 1, "ball_number": 1,
                  "striker_id": 1, "non_striker_id": 2, "bowler_id": bow_a,
                  "runs_batter": 1, "is_valid_ball": True},
            headers={"X-Scoring-Token": token_a},
        )
        assert ball.status_code == 201
        # Create a second match (not in progress) and try to undo match A's ball via it.
        r = client.post("/matches", json={"team_a_name": "C", "team_b_name": "D"})
        mid_b = r.json()["id"]
        token_b = r.json()["scoring_token"]
        resp = client.post(
            f"/matches/{mid_b}/balls/{ball.json()['ball_id']}/undo",
            headers={"X-Scoring-Token": token_b},
        )
        assert resp.status_code == 404


class TestIntegrityAndAudit:
    """FR-4.16 checksum recompute + FR-10.1 audit log on scoring actions."""

    def _setup_full(self, client: TestClient, fmt: str = "T20", overs: int = 20) -> tuple[str, str, str]:
        r = client.post("/matches", json={
            "team_a_name": "Tigers", "team_b_name": "Lions",
            "format": fmt, "overs_per_innings": overs,
        })
        c = r.json()
        mid, token = c["id"], c["scoring_token"]
        for i in range(1, 12):
            client.post(f"/matches/{mid}/players", json={"name": f"T {i}", "team_id": "a"})
        for i in range(1, 12):
            client.post(f"/matches/{mid}/players", json={"name": f"L {i}", "team_id": "b"})
        client.post(f"/matches/{mid}/playing-xi", json={"team_id": "a", "player_ids": list(range(1, 12)), "captain_id": 1})
        client.post(f"/matches/{mid}/playing-xi", json={"team_id": "b", "player_ids": list(range(12, 23)), "captain_id": 12})
        client.post(f"/matches/{mid}/toss/call", json={"team_id": "a", "call": "heads"})
        client.post(f"/matches/{mid}/toss/call", json={"team_id": "b", "call": "tails"})
        winner = client.post(f"/matches/{mid}/toss/flip").json()["winner_team_id"]
        decision = "bat" if winner == "a" else "field"
        client.post(f"/matches/{mid}/toss/decision", json={"team_id": winner, "decision": decision})
        bowling = "b" if winner == "a" else "a"
        return mid, token, (12 if bowling == "b" else 1)

    def _ball(self, over=1, ball_no=1, striker=1, non_striker=2, bowler=12, runs=0, wicket=False, dismissal=None):
        return {"innings_id": 1, "over_number": over, "ball_number": ball_no,
                "striker_id": striker, "non_striker_id": non_striker, "bowler_id": bowler,
                "runs_batter": runs, "is_wicket": wicket, "dismissal_mode": dismissal,
                "is_valid_ball": True}

    def _checksum_via_detail(self, client: TestClient, mid: str) -> str:
        # The public match detail exposes the checksum via get_match's innings balls;
        # simplest is to recompute from the delivery log and compare.
        detail = client.get(f"/matches/{mid}").json()
        return detail.get("checksum", "")

    def test_checksum_recomputed_after_undo(self, client: TestClient):
        mid, token, bowler = self._setup_full(client)
        # Record two balls.
        r1 = client.post(f"/matches/{mid}/balls",
                         json=self._ball(over=1, ball_no=1, bowler=bowler, runs=2),
                         headers={"X-Scoring-Token": token})
        assert r1.status_code == 201
        r2 = client.post(f"/matches/{mid}/balls",
                         json=self._ball(over=1, ball_no=2, bowler=bowler, runs=4),
                         headers={"X-Scoring-Token": token})
        assert r2.status_code == 201
        c2 = r2.json()["checksum"]
        assert r1.json()["checksum"] != c2  # checksum changed after adding a ball

        # Undo the second ball -> log has only ball1.
        undone = client.post(f"/matches/{mid}/balls/{r2.json()['ball_id']}/undo",
                             headers={"X-Scoring-Token": token})
        assert undone.status_code == 200

        # Re-record the identical delivery -> checksum must match c2 (stable
        # across undo/redo), proving the checksum is content-based, not ID-based.
        r3 = client.post(f"/matches/{mid}/balls",
                         json=self._ball(over=1, ball_no=2, bowler=bowler, runs=4),
                         headers={"X-Scoring-Token": token})
        assert r3.status_code == 201
        assert r3.json()["checksum"] == c2

    def test_audit_log_written_for_ball_and_undo(self, client: TestClient, db_session):
        from app.models import AuditLog
        mid, token, bowler = self._setup_full(client)
        r = client.post(f"/matches/{mid}/balls",
                        json=self._ball(over=1, ball_no=1, bowler=bowler, runs=1),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        ball_id = r.json()["ball_id"]
        client.post(f"/matches/{mid}/balls/{ball_id}/undo",
                    headers={"X-Scoring-Token": token})

        actions = db_session.query(AuditLog.action).filter(AuditLog.match_id == mid).all()
        actions = [a[0] for a in actions]
        assert "ball_recorded" in actions
        assert "ball_undone" in actions

    def test_odis_max_overs_is_ten(self, client: TestClient):
        mid, token, bowler_a = self._setup_full(client, fmt="ODI", overs=50)
        bowler_b = bowler_a + 1
        # Give bowler_a exactly 10 overs via non-consecutive overs (1,3,5,...,19).
        overs_a = list(range(1, 21, 2))  # 1,3,...,19 = 10 overs
        for over in overs_a:
            for ball_no in range(1, 7):
                resp = client.post(f"/matches/{mid}/balls",
                                   json=self._ball(over=over, ball_no=ball_no, bowler=bowler_a, runs=0),
                                   headers={"X-Scoring-Token": token})
                assert resp.status_code == 201, resp.text
        # 11th overs for bowler_a (over 21) -> max overs exceeded -> 400.
        resp = client.post(f"/matches/{mid}/balls",
                           json=self._ball(over=21, ball_no=1, bowler=bowler_a, runs=0),
                           headers={"X-Scoring-Token": token})
        assert resp.status_code == 400

    def test_consecutive_overs_allowed_when_break_present(self, client: TestClient):
        mid, token, bowler_a = self._setup_full(client)
        bowler_b = bowler_a + 1
        # bowler_a over 1, bowler_b over 2, bowler_a over 3 -> allowed (not consecutive).
        client.post(f"/matches/{mid}/balls",
                    json=self._ball(over=1, ball_no=1, bowler=bowler_a, runs=0),
                    headers={"X-Scoring-Token": token})
        client.post(f"/matches/{mid}/balls",
                    json=self._ball(over=2, ball_no=1, bowler=bowler_b, runs=0),
                    headers={"X-Scoring-Token": token})
        resp = client.post(f"/matches/{mid}/balls",
                           json=self._ball(over=3, ball_no=1, bowler=bowler_a, runs=0),
                           headers={"X-Scoring-Token": token})
        assert resp.status_code == 201

    def test_consecutive_overs_rejected_back_to_back(self, client: TestClient):
        mid, token, bowler_a = self._setup_full(client)
        # bowler_a over 1 then over 2 same bowler -> rejected.
        client.post(f"/matches/{mid}/balls",
                    json=self._ball(over=1, ball_no=1, bowler=bowler_a, runs=0),
                    headers={"X-Scoring-Token": token})
        resp = client.post(f"/matches/{mid}/balls",
                           json=self._ball(over=2, ball_no=1, bowler=bowler_a, runs=0),
                           headers={"X-Scoring-Token": token})
        assert resp.status_code == 400


class TestFormatOversLimits:
    """FR-4.4: max overs per bowler is format-aware (T20=4, ODI=10, Test=unlimited)."""

    def _setup(self, client: TestClient, fmt: str, overs: int):
        r = client.post("/matches", json={
            "team_a_name": "A", "team_b_name": "B", "format": fmt, "overs_per_innings": overs,
        })
        c = r.json()
        mid, token = c["id"], c["scoring_token"]
        for i in range(1, 12):
            client.post(f"/matches/{mid}/players", json={"name": f"T {i}", "team_id": "a"})
        for i in range(1, 12):
            client.post(f"/matches/{mid}/players", json={"name": f"L {i}", "team_id": "b"})
        client.post(f"/matches/{mid}/playing-xi", json={"team_id": "a", "player_ids": list(range(1, 12)), "captain_id": 1})
        client.post(f"/matches/{mid}/playing-xi", json={"team_id": "b", "player_ids": list(range(12, 23)), "captain_id": 12})
        client.post(f"/matches/{mid}/toss/call", json={"team_id": "a", "call": "heads"})
        client.post(f"/matches/{mid}/toss/call", json={"team_id": "b", "call": "tails"})
        winner = client.post(f"/matches/{mid}/toss/flip").json()["winner_team_id"]
        decision = "bat" if winner == "a" else "field"
        client.post(f"/matches/{mid}/toss/decision", json={"team_id": winner, "decision": decision})
        bowling = "b" if winner == "a" else "a"
        return mid, token, (12 if bowling == "b" else 1)

    def test_test_format_unlimited_bowler_overs(self, client: TestClient):
        # Test format: no per-bowler cap. Bowl 12 overs with one bowler (alternating
        # with another so no consecutive-overs violation) and ensure none are rejected
        # for overs (they may still be rejected for other reasons, but not max-overs).
        mid, token, bowler_a = self._setup(client, "Test", 100)
        bowler_b = bowler_a + 1
        for i, over in enumerate(range(1, 13)):
            bwl = bowler_a if i % 2 == 0 else bowler_b
            for ball_no in range(1, 7):
                resp = client.post(f"/matches/{mid}/balls",
                                   json={"innings_id": 1, "over_number": over, "ball_number": ball_no,
                                         "striker_id": 1, "non_striker_id": 2, "bowler_id": bwl,
                                         "runs_batter": 0, "is_valid_ball": True},
                                   headers={"X-Scoring-Token": token})
                # Must NOT be rejected for max overs (only consecutive-overs would fire,
                # and we alternate, so all should succeed).
                assert resp.status_code == 201, resp.text

    def test_custom_format_unlimited(self, client: TestClient):
        mid, token, bowler_a = self._setup(client, "Custom", 50)
        bowler_b = bowler_a + 1
        for i, over in enumerate(range(1, 13)):
            bwl = bowler_a if i % 2 == 0 else bowler_b
            for ball_no in range(1, 7):
                resp = client.post(f"/matches/{mid}/balls",
                                   json={"innings_id": 1, "over_number": over, "ball_number": ball_no,
                                         "striker_id": 1, "non_striker_id": 2, "bowler_id": bwl,
                                         "runs_batter": 0, "is_valid_ball": True},
                                   headers={"X-Scoring-Token": token})
                assert resp.status_code == 201, resp.text
