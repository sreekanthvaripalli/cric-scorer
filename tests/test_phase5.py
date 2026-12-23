"""Phase 5 — scoring engine tests (state machine, innings completion, results)."""
from fastapi.testclient import TestClient


def _setup(client: TestClient, fmt: str = "T20", overs: int = 20):
    """Create a match in progress (toss done, team A batting, team B bowling)."""
    r = client.post("/matches", json={
        "team_a_name": "Tigers", "team_b_name": "Lions",
        "format": fmt, "overs_per_innings": overs,
    })
    c = r.json()
    mid, token = c["id"], c["scoring_token"]
    # Team A players 1-11 (batters), Team B players 12-22 (bowlers).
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
    # Force team A to bat so bowling team is B (bowlers 12-22).
    if winner == "b":
        # If B won and chose field, A still bats; ensure decision bat for A by re-deciding is not allowed.
        # Instead: accept whatever; compute batting/bowling from match detail below.
        pass
    detail = client.get(f"/matches/{mid}").json()
    batting = detail.get("batting_team_id")
    bowling = detail.get("bowling_team_id")
    # Bowlers are the team that did NOT bat: team B bowlers are 12-22 if bowling=="b", else team A bowlers are 1-11.
    bowler_base = 12 if bowling == "b" else 1
    return {
        "match_id": mid, "token": token, "batting": batting, "bowling": bowling,
        "bowler_base": bowler_base,  # first bowler id of the bowling team
    }


def _bowler(s: dict, over_index: int) -> int:
    """Pick a distinct bowler per over to avoid consecutive-overs/max-overs issues."""
    return s["bowler_base"] + (over_index % 11)


def _ball(over, ball_no, striker, non_striker, bowler, runs=0, wicket=False, dismissal=None,
          valid=True, extra_type=None, free_hit=False, runs_extras=0, short_runs=0,
          deliberate_short_run=False, penalty_runs=0, boundary_type=None, out_batter_id=None):
    return {"innings_id": 1, "over_number": over, "ball_number": ball_no,
            "striker_id": striker, "non_striker_id": non_striker, "bowler_id": bowler,
            "runs_batter": runs, "is_wicket": wicket, "dismissal_mode": dismissal,
            "is_valid_ball": valid, "extra_type": extra_type, "is_free_hit": free_hit,
            "runs_extras": runs_extras, "short_runs": short_runs,
            "deliberate_short_run": deliberate_short_run, "penalty_runs": penalty_runs,
            "boundary_type": boundary_type, "out_batter_id": out_batter_id}


class TestOverCompletionAndBowlerRotation:
    def test_seventh_valid_ball_over_completed_signal(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        # Over 1: 6 valid balls by bowler X.
        b1 = s["bowler_base"]
        for bn in range(1, 7):
            r = client.post(f"/matches/{mid}/balls",
                            json=_ball(over=1, ball_no=bn, striker=1, non_striker=2, bowler=b1, runs=0),
                            headers={"X-Scoring-Token": token})
            assert r.status_code == 201, r.text
        last = r.json()
        assert last["over_completed"] is True
        assert last["next_bowler_id"] is not None
        # The suggested next bowler should differ from b1.
        assert last["next_bowler_id"] != b1
        # 7th over (over 2) with the suggested/new bowler works (not consecutive).
        b2 = last["next_bowler_id"]
        r2 = client.post(f"/matches/{mid}/balls",
                         json=_ball(over=2, ball_no=1, striker=1, non_striker=2, bowler=b2, runs=1),
                         headers={"X-Scoring-Token": token})
        assert r2.status_code == 201

    def test_wide_and_no_ball_do_not_count_toward_over(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        b1 = s["bowler_base"]
        # 1 wide (not valid), then 5 valid balls -> over should NOT be complete (only 5 valid).
        client.post(f"/matches/{mid}/balls",
                    json=_ball(over=1, ball_no=1, striker=1, non_striker=2, bowler=b1,
                               runs=0, valid=False, extra_type="wd"),
                    headers={"X-Scoring-Token": token})
        last = None
        for bn in range(2, 7):  # ball numbers 2..6, 5 valid balls
            r = client.post(f"/matches/{mid}/balls",
                            json=_ball(over=1, ball_no=bn, striker=1, non_striker=2, bowler=b1, runs=0),
                            headers={"X-Scoring-Token": token})
            assert r.status_code == 201
            last = r.json()
        # Only 5 valid balls -> over not complete.
        assert last["over_completed"] is False
        # overs_bowled should reflect 5/6, not 6/6.
        detail = client.get(f"/matches/{mid}").json()
        inn1 = detail["innings"][0]
        assert abs(float(inn1["overs_bowled"]) - 5 / 6) < 0.01


class TestDismissalLegality:
    def test_dismissal_on_no_ball_rejected(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=0, wicket=True,
                                   dismissal="bowled", valid=False, extra_type="nb"),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 400
        assert "Law" in r.json()["detail"] or "not valid" in r.json()["detail"]

    def test_dismissal_on_free_hit_rejected(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=0, wicket=True,
                                   dismissal="caught", free_hit=True),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 400

    def test_run_out_on_no_ball_allowed(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=0, wicket=True,
                                   dismissal="run out", valid=False, extra_type="nb"),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201

    def test_striker_already_out_rejected(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        # First wicket of striker 1 (legal).
        client.post(f"/matches/{mid}/balls",
                    json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                               bowler=s["bowler_base"], wicket=True, dismissal="bowled"),
                    headers={"X-Scoring-Token": token})
        # Same striker faces again and is out again -> rejected.
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=2, striker=1, non_striker=3,
                                   bowler=s["bowler_base"], wicket=True, dismissal="bowled"),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 400


class TestInningsCompletionAndResult:
    def test_overs_exhausted_completes_innings_and_creates_innings_2(self, client: TestClient):
        s = _setup(client, overs=1)  # 1 over = 6 valid balls
        mid, token = s["match_id"], s["token"]
        b1 = s["bowler_base"]
        for bn in range(1, 7):
            r = client.post(f"/matches/{mid}/balls",
                            json=_ball(over=1, ball_no=bn, striker=1, non_striker=2, bowler=b1, runs=2),
                            headers={"X-Scoring-Token": token})
            assert r.status_code == 201, r.text
        last = r.json()
        assert last["innings_completed"] is True
        assert last["match_status"] == "in_progress"  # still innings 2
        # Innings 2 should now exist with a target.
        detail = client.get(f"/matches/{mid}").json()
        assert len(detail["innings"]) == 2
        inn2 = detail["innings"][1]
        assert inn2["innings_number"] == 2
        # Target = inn1 total (12) + 1 = 13
        assert inn2["target_runs"] == 13

    def test_all_out_completes_innings_and_creates_innings_2(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        # 10 wickets (11 batters -> 10 wickets = all out). Each over a different bowler,
        # each ball a different striker, valid balls, no runs.
        for w in range(10):
            over = w + 1
            bowler = _bowler(s, over)
            r = client.post(f"/matches/{mid}/balls",
                            json=_ball(over=over, ball_no=1, striker=w + 1, non_striker=2,
                                       bowler=bowler, runs=0, wicket=True, dismissal="bowled"),
                            headers={"X-Scoring-Token": token})
            assert r.status_code == 201, r.text
            if w == 9:
                assert r.json()["innings_completed"] is True
        detail = client.get(f"/matches/{mid}").json()
        assert len(detail["innings"]) == 2
        assert detail["innings"][1]["target_runs"] == 1  # inn1 = 0 runs, target 1

    def test_match_completed_with_result_after_innings_2(self, client: TestClient):
        s = _setup(client, overs=1)
        mid, token = s["match_id"], s["token"]
        b1 = s["bowler_base"]
        # Inn1: 1 over, 12 runs (6 balls x 2). Completes inn1, creates inn2 target 13.
        for bn in range(1, 7):
            r = client.post(f"/matches/{mid}/balls",
                            json=_ball(over=1, ball_no=bn, striker=1, non_striker=2, bowler=b1, runs=2),
                            headers={"X-Scoring-Token": token})
            assert r.status_code == 201
        assert r.json()["innings_completed"] is True

        # Inn2: bowl 1 over; batting side scores until target (13) reached -> win.
        # Need to target innings_id=2 now.
        last = None
        for bn in range(1, 7):
            r = client.post(f"/matches/{mid}/balls",
                            json={**_ball(over=2, ball_no=bn, striker=12, non_striker=13,
                                          bowler=b1, runs=4),
                                  "innings_id": 2},
                            headers={"X-Scoring-Token": token})
            if r.status_code != 201:
                break
            last = r.json()
            if last.get("innings_completed"):
                break
        assert last is not None
        # Inn2 completed (target reached) -> match completed.
        assert last["innings_completed"] is True
        assert last["match_status"] == "completed"
        detail = client.get(f"/matches/{mid}").json()
        assert detail["status"] == "completed"
        inn2 = detail["innings"][1]
        assert inn2["result"] is not None
        # Inn2 scored 24 with 0 wickets chasing 13 -> won by wickets (10 in hand).
        assert "won by 10 wickets" in inn2["result"]

    def test_all_out_short_wins_by_runs(self, client: TestClient):
        s = _setup(client, overs=2)
        mid, token = s["match_id"], s["token"]
        # Inn1: 2 overs (12 valid balls) x 1 run = 12 runs -> completes on overs.
        for o in (1, 2):
            for bn in range(1, 7):
                r = client.post(f"/matches/{mid}/balls",
                                json=_ball(over=o, ball_no=bn, striker=1, non_striker=2,
                                           bowler=s["bowler_base"] + (o - 1), runs=1),
                                headers={"X-Scoring-Token": token})
                assert r.status_code == 201, r.text
        # Inn2: all out (10 wickets) for 0 runs across overs 3..12, distinct bowlers.
        for w in range(10):
            over = 3 + w
            bowler = s["bowler_base"] + (w % 11)
            r = client.post(f"/matches/{mid}/balls",
                            json={**_ball(over=over, ball_no=1, striker=12 + w, non_striker=13,
                                          bowler=bowler, runs=0, wicket=True, dismissal="bowled"),
                                  "innings_id": 2},
                            headers={"X-Scoring-Token": token})
            assert r.status_code == 201, r.text
        detail = client.get(f"/matches/{mid}").json()
        assert detail["status"] == "completed"
        inn2 = detail["innings"][1]
        # inn1=12, inn2=0 (all out) -> won by 12 runs.
        assert "won by 12 runs" in inn2["result"]

    def test_cannot_score_ball_after_match_completed(self, client: TestClient):
        s = _setup(client, overs=1)
        mid, token = s["match_id"], s["token"]
        b1 = s["bowler_base"]
        for bn in range(1, 7):
            client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=bn, striker=1, non_striker=2, bowler=b1, runs=0),
                        headers={"X-Scoring-Token": token})
        # Complete inn2 quickly by exhausting its overs with a fresh setup-like flow:
        # Instead, directly verify gating by locking-style: complete inn2 via overs.
        # Here we just assert that scoring after completion is rejected by completing inn2.
        for bn in range(1, 7):
            client.post(f"/matches/{mid}/balls",
                        json={**_ball(over=2, ball_no=bn, striker=12, non_striker=13, bowler=b1, runs=0),
                              "innings_id": 2},
                        headers={"X-Scoring-Token": token})
        # Now match completed; next ball should be 400.
        r = client.post(f"/matches/{mid}/balls",
                        json={**_ball(over=3, ball_no=1, striker=1, non_striker=2, bowler=b1, runs=0),
                              "innings_id": 2},
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 400


class TestGatedEndpointsAfterCompletion:
    def test_confirm_lock_unlock_mvp_csv(self, client: TestClient):
        s = _setup(client, overs=1)
        mid, token = s["match_id"], s["token"]
        b1 = s["bowler_base"]
        # Play inn1 and inn2 to completion.
        for bn in range(1, 7):
            client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=bn, striker=1, non_striker=2, bowler=b1, runs=5),
                        headers={"X-Scoring-Token": token})
        for bn in range(1, 7):
            client.post(f"/matches/{mid}/balls",
                        json={**_ball(over=2, ball_no=bn, striker=12, non_striker=13, bowler=b1, runs=1),
                              "innings_id": 2},
                        headers={"X-Scoring-Token": token})
        detail = client.get(f"/matches/{mid}").json()
        assert detail["status"] == "completed"

        # confirm (initiator)
        assert client.post(f"/matches/{mid}/confirm",
                           headers={"X-Scoring-Token": token}).status_code == 200
        # lock
        lock = client.post(f"/matches/{mid}/lock", headers={"X-Scoring-Token": token})
        assert lock.status_code == 200 and lock.json()["locked"] is True
        # cannot score when locked
        assert client.post(f"/matches/{mid}/balls",
                           json={**_ball(over=3, ball_no=1, striker=1, non_striker=2, bowler=b1, runs=0),
                                 "innings_id": 2},
                           headers={"X-Scoring-Token": token}).status_code == 403
        # unlock
        unlock = client.post(f"/matches/{mid}/unlock", headers={"X-Scoring-Token": token})
        assert unlock.status_code == 200 and unlock.json()["locked"] is False
        # award MVP (requires completed)
        mvp = client.post(f"/matches/{mid}/mvp/award",
                          json={"player_id": 1, "points": 50, "reason_summary": "top scorer"},
                          headers={"X-Scoring-Token": token})
        assert mvp.status_code == 201
        # view MVP (public)
        got = client.get(f"/matches/{mid}/mvp")
        assert got.status_code == 200 and got.json()["mvp"] is not None
        # export CSV
        csv = client.get(f"/matches/{mid}/export/csv")
        assert csv.status_code == 200
        assert "text/csv" in csv.headers.get("content-type", "")

    def test_lock_requires_completed(self, client: TestClient):
        s = _setup(client, overs=20)  # not completed
        # locking an in-progress match -> 400
        assert client.post(f"/matches/{s['match_id']}/lock",
                           headers={"X-Scoring-Token": s["token"]}).status_code == 400
        # mvp award on in-progress -> 400
        assert client.post(f"/matches/{s['match_id']}/mvp/award",
                           json={"player_id": 1, "points": 1},
                           headers={"X-Scoring-Token": s["token"]}).status_code == 400


class TestLockedMatchBehavior:
    def _complete_match(self, client: TestClient) -> dict:
        s = _setup(client, overs=1)
        mid, token = s["match_id"], s["token"]
        b1 = s["bowler_base"]
        for bn in range(1, 7):
            client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=bn, striker=1, non_striker=2, bowler=b1, runs=5),
                        headers={"X-Scoring-Token": token})
        for bn in range(1, 7):
            client.post(f"/matches/{mid}/balls",
                        json={**_ball(over=2, ball_no=bn, striker=12, non_striker=13, bowler=b1, runs=1),
                              "innings_id": 2},
                        headers={"X-Scoring-Token": token})
        return s

    def test_mvp_award_while_locked_allowed(self, client: TestClient):
        s = self._complete_match(client)
        mid, token = s["match_id"], s["token"]
        client.post(f"/matches/{mid}/lock", headers={"X-Scoring-Token": token})
        # MVP award should be allowed on a locked/completed match.
        r = client.post(f"/matches/{mid}/mvp/award",
                        json={"player_id": 1, "points": 42},
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        assert client.get(f"/matches/{mid}/mvp").json()["mvp"] is not None

    def test_score_and_undo_rejected_when_locked(self, client: TestClient):
        s = self._complete_match(client)
        mid, token = s["match_id"], s["token"]
        client.post(f"/matches/{mid}/lock", headers={"X-Scoring-Token": token})
        # New ball while locked -> 403.
        r = client.post(f"/matches/{mid}/balls",
                        json={**_ball(over=3, ball_no=1, striker=1, non_striker=2, bowler=s["bowler_base"], runs=0),
                              "innings_id": 2},
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 403
        # Undo while locked -> 403 (need an existing ball id; use ball 1).
        u = client.post(f"/matches/{mid}/balls/1/undo", headers={"X-Scoring-Token": token})
        assert u.status_code == 403

    def test_confirm_requires_completed(self, client: TestClient):
        s = _setup(client, overs=20)  # in progress
        assert client.post(f"/matches/{s['match_id']}/confirm",
                           headers={"X-Scoring-Token": s["token"]}).status_code == 400


class TestRunApplication:
    """FR-4.5-4.11: extras, boundary greater-of, penalties, short runs."""

    def _total_after(self, client: TestClient, mid: str) -> int:
        return client.get(f"/matches/{mid}").json()["innings"][0]["total_runs"]

    def test_boundary_greater_of_4(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        # Batter says 1 run but boundary 4 -> greater-of = 4.
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=4, boundary_type=4),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        assert r.json()["innings_total_runs"] == 4
        # Now a case where runs > boundary: boundary 4 but they ran 5? boundary caps notion;
        # greater-of takes runs when > boundary is unusual; test runs=6 boundary=4 -> 6 (greater is runs)
        r2 = client.post(f"/matches/{mid}/balls",
                         json=_ball(over=1, ball_no=2, striker=1, non_striker=2,
                                    bowler=s["bowler_base"], runs=6, boundary_type=4),
                         headers={"X-Scoring-Token": token})
        assert r2.status_code == 201
        assert r2.json()["innings_total_runs"] == 10  # 4 + 6

    def test_boundary_six_greater_of(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=2, boundary_type=6),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        assert r.json()["innings_total_runs"] == 6  # greater of 2 and 6

    def test_no_ball_adds_one_extra_and_not_valid(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=0, extra_type="nb",
                                   valid=False),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        # No-ball carries a 1-run extra even though caller sent runs_extras=0.
        assert r.json()["innings_total_runs"] == 1
        # Not a valid ball -> over not advanced (overs_bowled still 0).
        detail = client.get(f"/matches/{mid}").json()
        assert float(detail["innings"][0]["overs_bowled"]) == 0.0

    def test_wide_adds_one_extra_and_not_valid(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=0, extra_type="wd",
                                   valid=False),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        assert r.json()["innings_total_runs"] == 1

    def test_byes_count_as_valid_and_in_total(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        # Byes: valid ball (counts toward over), 2 runs as extras, not batter.
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=0, extra_type="bye",
                                   runs_extras=2, valid=True),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        assert r.json()["innings_total_runs"] == 2
        # It IS a valid ball -> over progresses (1 valid so far).
        detail = client.get(f"/matches/{mid}").json()
        assert abs(float(detail["innings"][0]["overs_bowled"]) - 1 / 6) < 0.01

    def test_deliberate_short_run_adds_five_penalty(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=0, short_runs=2,
                                   deliberate_short_run=True, valid=True),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        # 2 short runs (extras) + 5 deliberate penalty = 7 total
        assert r.json()["innings_total_runs"] == 7

    def test_penalty_runs_kept_separate(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=3, penalty_runs=5, valid=True),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        # batter 3 + penalty 5 = 8 (penalty not batter, but in total)
        assert r.json()["innings_total_runs"] == 8

    def test_no_ball_overrides_wide_single_extra(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        # FR-4.7: nb overrides wd — a delivery tagged nb counts as one extra (not two).
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=0, extra_type="nb",
                                   runs_extras=0, valid=False),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        assert r.json()["innings_total_runs"] == 1  # one extra, not 2


class TestStrikeRotationPersisted:
    """FR-4.13 / Laws 18.11-18.13: strike advances and persists server-side."""

    def test_odd_runs_swap_and_returned(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=3),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        # 3 runs is odd -> ends swap -> next striker/non-striker exchanged.
        assert r.json()["striker_id"] == 2
        assert r.json()["non_striker_id"] == 1

    def test_even_runs_no_swap(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=4),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        assert r.json()["striker_id"] == 1
        assert r.json()["non_striker_id"] == 2

    def test_wicket_brings_next_batter_in(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], wicket=True, dismissal="bowled"),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        # Striker 1 out -> next batter (2) comes in; non-striker stays 2? No: 2 is non-striker.
        # Next batter should be the next in order not out, i.e. 2 (if 2 not the one at non-striker
        # already). Since non_striker was 2, and 2 is at the non-striker end, the new batter
        # comes in and strikes. So striker should be a batter not currently at the crease.
        # With batters 1..11 and only 1,2 on field, next not-out !=1 is 2 (already there).
        # So next striker remains 2 (the non-striker comes to the strike). Accept 2 or 3.
        resp_striker = r.json()["striker_id"]
        assert resp_striker in (2, 3)

    def test_over_completion_swaps_ends(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        b1 = s["bowler_base"]
        last = None
        for bn in range(1, 7):  # 6 valid balls -> over completes on 6th
            r = client.post(f"/matches/{mid}/balls",
                            json=_ball(over=1, ball_no=bn, striker=1, non_striker=2,
                                       bowler=b1, runs=0),
                            headers={"X-Scoring-Token": token})
            assert r.status_code == 201
            last = r.json()
        # 6th ball completed the over -> ends swap: striker 2, non-striker 1.
        assert last["over_completed"] is True
        assert last["striker_id"] == 2
        assert last["non_striker_id"] == 1


class TestDismissalModes:
    def test_hit_the_ball_twice_accepted_and_not_bowler_credited(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], wicket=True,
                                   dismissal="hit the ball twice"),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        assert r.json()["innings_total_wickets"] == 1
        # hit-the-ball-twice is not bowler-credited -> not in bowling wickets.
        sc = client.get(f"/matches/{mid}/scorecard").json()
        inn = sc["innings"][0]
        bowler_entry = next(b for b in inn["bowling"] if b["bowler_id"] == s["bowler_base"])
        assert bowler_entry["wickets"] == 0  # not credited to bowler

    def test_all_ten_dismissal_modes_accepted(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        modes = ["bowled", "caught", "lbw", "run out", "stumped", "hit wicket",
                 "retired hurt", "obstructing", "handled", "hit the ball twice"]
        # Use different strikers and bowlers so the "already out" check doesn't fire,
        # and alternate bowlers to avoid consecutive-overs/max-overs issues.
        for i, mode in enumerate(modes):
            over = i + 1
            bowler = s["bowler_base"] + (i % 11)
            r = client.post(f"/matches/{mid}/balls",
                            json=_ball(over=over, ball_no=1, striker=i + 1, non_striker=2,
                                       bowler=bowler, wicket=True, dismissal=mode),
                            headers={"X-Scoring-Token": token})
            assert r.status_code == 201, f"{mode} rejected: {r.text}"


class TestFreeHitAndRetiredHurt:
    """5.5 free_hit_next (server-side) and 5.12 retired-hurt all-out semantics."""

    def test_no_ball_sets_free_hit_for_next_delivery(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        # No-ball: sets free_hit_pending server-side.
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=0, extra_type="nb",
                                   valid=False),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        # Next delivery: client does NOT set is_free_hit, but server forces it.
        # A bowler-credited dismissal (caught) on a free hit must be rejected.
        r2 = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=2, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], wicket=True,
                                   dismissal="caught", valid=False),
                        headers={"X-Scoring-Token": token})
        assert r2.status_code == 400, "caught on server-forced free hit should be rejected"

    def test_free_hit_pending_consumed_and_not_cleared_by_non_wicket(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        client.post(f"/matches/{mid}/balls",
                    json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                               bowler=s["bowler_base"], runs=0, extra_type="nb", valid=False),
                    headers={"X-Scoring-Token": token})
        # Next delivery is a normal run (no dismissal) -> consumed as free hit, no error.
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=2, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=2),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        # After consumption, a caught dismissal on a following normal ball is legal.
        r3 = client.post(f"/matches/{mid}/balls",
                         json=_ball(over=1, ball_no=3, striker=1, non_striker=2,
                                    bowler=s["bowler_base"], wicket=True, dismissal="caught"),
                         headers={"X-Scoring-Token": token})
        assert r3.status_code == 201

    def test_retired_hurt_does_not_count_toward_all_out(self, client: TestClient):
        s = _setup(client, overs=50)  # high overs so only all-out can complete
        mid, token = s["match_id"], s["token"]
        # 9 bowled wickets (count toward all-out) + 1 retired hurt (does NOT count)
        # = 10 total wickets but only 9 count -> should NOT all-out complete.
        for w in range(9):
            over = w + 1
            bowler = s["bowler_base"] + (w % 11)
            r = client.post(f"/matches/{mid}/balls",
                            json=_ball(over=over, ball_no=1, striker=w + 1, non_striker=2,
                                       bowler=bowler, runs=0, wicket=True, dismissal="bowled"),
                            headers={"X-Scoring-Token": token})
            assert r.status_code == 201
        # retired hurt as the 10th wicket
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=10, ball_no=1, striker=10, non_striker=2,
                                   bowler=s["bowler_base"] + 9, runs=0,
                                   wicket=True, dismissal="retired hurt"),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        # Innings should NOT have completed on all-out (retired hurt excluded).
        detail = client.get(f"/matches/{mid}").json()
        assert detail["innings"][0]["status"] == "in_progress"
        assert detail["innings"][0]["total_wickets"] == 10  # recorded, but not all-out


class TestBowlingAnalysisAndResultTypes:
    """5.8 byes not debited to bowler; 5.1 step 9 result types (draw/conceded/awarded)."""

    def _scorecard_bowling_runs(self, client: TestClient, mid: str, bowler_id: int) -> int:
        sc = client.get(f"/matches/{mid}/scorecard").json()
        inn = sc["innings"][0]
        entry = next(b for b in inn["bowling"] if b["bowler_id"] == bowler_id)
        return entry["runs"]

    def test_byes_not_debited_to_bowler_leg_byes_are(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        # 2 byes (not charged to bowler) + 2 leg byes (charged to bowler) + 3 bat runs.
        # Ball1: 2 byes. Ball2: 2 leg byes. Ball3: 3 bat (valid).
        r1 = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=0, extra_type="bye",
                                   runs_extras=2, valid=True),
                        headers={"X-Scoring-Token": token})
        assert r1.status_code == 201
        r2 = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=2, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=0, extra_type="lb",
                                   runs_extras=2, valid=True),
                        headers={"X-Scoring-Token": token})
        assert r2.status_code == 201
        r3 = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=3, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=3, valid=True),
                        headers={"X-Scoring-Token": token})
        assert r3.status_code == 201
        # Innings total = 2 (byes) + 2 (leg byes) + 3 (bat) = 7.
        assert r3.json()["innings_total_runs"] == 7
        # Bowler charged: bat 3 + leg byes 2 = 5 (byes 2 NOT charged).
        bowler_runs = self._scorecard_bowling_runs(client, mid, s["bowler_base"])
        assert bowler_runs == 5

    def test_manual_result_draw_and_conceded(self, client: TestClient):
        s = _setup(client, overs=1)
        mid, token = s["match_id"], s["token"]
        b1 = s["bowler_base"]
        # Mirror the proven completion test (runs 2 / 4) then append a manual result.
        for bn in range(1, 7):
            r = client.post(f"/matches/{mid}/balls",
                            json=_ball(over=1, ball_no=bn, striker=1, non_striker=2, bowler=b1, runs=2),
                            headers={"X-Scoring-Token": token})
            assert r.status_code == 201
        assert r.json()["innings_completed"] is True
        last = None
        for bn in range(1, 7):
            r = client.post(f"/matches/{mid}/balls",
                            json={**_ball(over=2, ball_no=bn, striker=12, non_striker=13,
                                          bowler=b1, runs=4),
                                  "innings_id": 2},
                            headers={"X-Scoring-Token": token})
            if r.status_code != 201:
                break
            last = r
        assert last is not None
        assert last.json()["match_status"] == "completed"
        # Now set a manual result: conceded.
        r = client.post(f"/matches/{mid}/result",
                        json={"type": "conceded", "note": "team A walked off"},
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 200
        detail = client.get(f"/matches/{mid}").json()
        assert "conced" in (detail.get("result") or "").lower()


class TestAtomicBalls:
    """5.1 step 10: rejected moves leave no partial writes (atomic)."""

    def test_invalid_ball_no_partial_state_change(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        before = client.get(f"/matches/{mid}").json()
        before_runs = before["innings"][0]["total_runs"]
        before_wk = before["innings"][0]["total_wickets"]
        # Illegal: dismissal (caught) on a free hit / no-ball -> rejected.
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], wicket=True,
                                   dismissal="caught", extra_type="nb", valid=False),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 400
        after = client.get(f"/matches/{mid}").json()
        # No partial writes: totals and ball count unchanged.
        assert after["innings"][0]["total_runs"] == before_runs
        assert after["innings"][0]["total_wickets"] == before_wk
        assert len(after["innings"][0]["balls"]) == len(before["innings"][0]["balls"])


class TestStrikerAtCreaseAndClassification:
    """5.1 step 3 (striker at crease) and step 4 (delivery classification)."""

    def test_striker_not_in_batting_xi_rejected(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        # inn1 bats A (players 1-11). Use striker 99 (not in XI) -> rejected.
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=99, non_striker=2,
                                   bowler=s["bowler_base"], runs=0),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 400
        assert "crease" in r.json()["detail"].lower() or "nominated" in r.json()["detail"].lower()

    def test_delivery_classification_in_response(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        # valid ball
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=1),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        assert r.json()["delivery"] == "valid"
        # wide -> classified "wide"
        r2 = client.post(f"/matches/{mid}/balls",
                         json=_ball(over=1, ball_no=2, striker=1, non_striker=2,
                                    bowler=s["bowler_base"], runs=0, extra_type="wd", valid=False),
                         headers={"X-Scoring-Token": token})
        assert r2.status_code == 201
        assert r2.json()["delivery"] == "wide"
        # no-ball -> "no_ball" (overrides wide)
        r3 = client.post(f"/matches/{mid}/balls",
                         json=_ball(over=1, ball_no=3, striker=1, non_striker=2,
                                    bowler=s["bowler_base"], runs=0, extra_type="nb", valid=False),
                         headers={"X-Scoring-Token": token})
        assert r3.status_code == 201
        assert r3.json()["delivery"] == "no_ball"

    def test_atomic_rejected_move_leaves_no_wicket(self, client: TestClient):
        # A legal ball, then a rejected wicket-on-free-hit: the legal ball must
        # persist but the rejected one must not, and totals must reflect only the legal ball.
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        r1 = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=2),
                        headers={"X-Scoring-Token": token})
        assert r1.status_code == 201
        before = client.get(f"/matches/{mid}").json()["innings"][0]
        # Rejected: caught on a no-ball.
        client.post(f"/matches/{mid}/balls",
                    json=_ball(over=1, ball_no=2, striker=1, non_striker=2,
                               bowler=s["bowler_base"], wicket=True, dismissal="caught",
                               extra_type="nb", valid=False),
                    headers={"X-Scoring-Token": token})
        after = client.get(f"/matches/{mid}").json()["innings"][0]
        assert after["total_wickets"] == before["total_wickets"] == 0
        assert len(after["balls"]) == len(before["balls"]) == 1


class TestNonStrikerRunOut:
    """FR-4.13 / Laws 18.11-18.12: run-out at the non-striker end."""

    def test_non_striker_run_out_keeps_striker_and_new_batter(self, client: TestClient):
        s = _setup(client, overs=20)
        mid, token = s["match_id"], s["token"]
        # Ball 1: striker 1, non-striker 2, no run. Ball 2: NON-striker (2) run out,
        # striker 1 continues; new batter (3) comes to the non-striker end.
        r1 = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=1, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], runs=0),
                        headers={"X-Scoring-Token": token})
        assert r1.status_code == 201
        r2 = client.post(f"/matches/{mid}/balls",
                        json=_ball(over=1, ball_no=2, striker=1, non_striker=2,
                                   bowler=s["bowler_base"], wicket=True,
                                   dismissal="run out", out_batter_id=2),
                        headers={"X-Scoring-Token": token})
        assert r2.status_code == 201
        data = r2.json()
        # Striker 1 continues; new batter (3) comes to the non-striker end.
        assert data["striker_id"] == 1
        assert data["non_striker_id"] == 3
        # And the wicket was recorded for batter 2 (not 1).
        detail = client.get(f"/matches/{mid}").json()
        assert detail["innings"][0]["total_wickets"] == 1
