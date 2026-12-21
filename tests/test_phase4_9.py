"""Tests for the Phase 4.9 supplementary endpoints + scoring-rights workflow."""
from fastapi.testclient import TestClient


def _setup_in_progress(client: TestClient, fmt: str = "T20", overs: int = 20):
    """Create an in-progress match (toss decided) and return a context dict."""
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
    return {
        "match_id": mid, "token": token, "winner": winner, "decision": decision,
        "bowling": bowling, "bowler": (12 if bowling == "b" else 1),
        "striker": 1, "non_striker": 2,
    }


def _ball(over=1, ball_no=1, striker=1, non_striker=2, bowler=12, runs=0, wicket=False, dismissal=None):
    return {"innings_id": 1, "over_number": over, "ball_number": ball_no,
            "striker_id": striker, "non_striker_id": non_striker, "bowler_id": bowler,
            "runs_batter": runs, "is_wicket": wicket, "dismissal_mode": dismissal,
            "is_valid_ball": True}


class TestTossGet:
    def test_get_toss_after_flip(self, client: TestClient):
        s = _setup_in_progress(client)
        r = client.get(f"/matches/{s['match_id']}/toss")
        assert r.status_code == 200
        data = r.json()
        assert data["team_a_call"] == "heads"
        assert data["team_b_call"] == "tails"
        assert data["coin_result"] in ("heads", "tails")
        assert data["winner_team_id"] == s["winner"]
        assert data["toss_decision"] == s["decision"]

    def test_get_toss_before_any_call(self, client: TestClient):
        r = client.post("/matches", json={"team_a_name": "A", "team_b_name": "B"})
        mid = r.json()["id"]
        resp = client.get(f"/matches/{mid}/toss")
        # No toss record -> returns toss None, or a Toss with empty calls.
        assert resp.status_code == 200
        assert resp.json()["toss"] is None or resp.json()["team_a_call"] is None

    def test_get_toss_match_not_found(self, client: TestClient):
        assert client.get("/matches/nonexistent/toss").status_code == 404


class TestScoringRightsWorkflow:
    def test_request_and_approve_grants_scoring(self, client: TestClient):
        s = _setup_in_progress(client)
        mid, token = s["match_id"], s["token"]

        # A different device requests scoring rights.
        requester_session = "session-requester-1"
        r = client.post(f"/matches/{mid}/request-scoring",
                        json={"session_id": requester_session, "device_name": "Rahul's phone"})
        assert r.status_code == 201
        req_id = r.json()["request_id"]
        assert r.json()["status"] == "pending"

        # Initiator lists pending requests.
        lst = client.get(f"/matches/{mid}/scoring-requests", headers={"X-Scoring-Token": token})
        assert lst.status_code == 200
        assert any(x["request_id"] == req_id for x in lst.json()["requests"])

        # Initiator approves.
        appr = client.post(f"/matches/{mid}/scoring-requests/{req_id}/approve",
                           headers={"X-Scoring-Token": token})
        assert appr.status_code == 200
        assert appr.json()["status"] == "approved"

        # The approved session can now score WITHOUT the initiator token,
        # authenticating via its own session id.
        ball = client.post(f"/matches/{mid}/balls",
                           json=_ball(bowler=s["bowler"], runs=6),
                           headers={"X-Session-Id": requester_session})
        assert ball.status_code == 201  # valid approved session

        # Non-approved session cannot score.
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(bowler=s["bowler"], runs=0))
        assert r.status_code == 403

    def test_reject_request(self, client: TestClient):
        s = _setup_in_progress(client)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/request-scoring",
                        json={"session_id": "session-rejecter"})
        req_id = r.json()["request_id"]
        resp = client.post(f"/matches/{mid}/scoring-requests/{req_id}/reject",
                           headers={"X-Scoring-Token": token})
        assert resp.status_code == 200
        assert resp.json()["status"] == "rejected"

        # Rejected session cannot score.
        ball = client.post(f"/matches/{mid}/balls",
                           json=_ball(bowler=s["bowler"]),
                           headers={"X-Session-Id": "session-rejecter"})
        assert ball.status_code == 403

    def test_only_initiator_can_approve(self, client: TestClient):
        s = _setup_in_progress(client)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/request-scoring", json={"session_id": "session-x"})
        req_id = r.json()["request_id"]
        # Approve with a non-initiator token (some other value) -> 403.
        resp = client.post(f"/matches/{mid}/scoring-requests/{req_id}/approve",
                           headers={"X-Scoring-Token": "not-the-initiator"})
        assert resp.status_code == 403

    def test_revoke_scoring_rights(self, client: TestClient):
        s = _setup_in_progress(client)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/request-scoring", json={"session_id": "session-revoke"})
        req_id = r.json()["request_id"]
        client.post(f"/matches/{mid}/scoring-requests/{req_id}/approve", headers={"X-Scoring-Token": token})

        # Approved session can score.
        assert client.post(f"/matches/{mid}/balls",
                           json=_ball(bowler=s["bowler"]),
                           headers={"X-Session-Id": "session-revoke"}).status_code == 201

        # Initiator revokes.
        rev = client.post(f"/matches/{mid}/scoring-rights/revoke",
                          json={"session_id": "session-revoke"},
                          headers={"X-Scoring-Token": token})
        assert rev.status_code == 200
        assert rev.json()["scoring_rights"] is False

        # Now the session cannot score.
        ball = client.post(f"/matches/{mid}/balls",
                           json=_ball(bowler=s["bowler"]),
                           headers={"X-Session-Id": "session-revoke"})
        assert ball.status_code == 403

    def test_transfer_ownership(self, client: TestClient):
        s = _setup_in_progress(client)
        mid, old_token = s["match_id"], s["token"]

        # Initiator transfers ownership to a new session.
        new_session = "session-new-owner"
        tr = client.post(f"/matches/{mid}/transfer-ownership",
                         json={"session_id": new_session, "device_name": "New Owner"},
                         headers={"X-Scoring-Token": old_token})
        assert tr.status_code == 200
        assert tr.json()["new_initiator_session_id"] == new_session

        # Old initiator token no longer grants scoring rights (ownership moved).
        assert client.post(f"/matches/{mid}/balls",
                           json=_ball(bowler=s["bowler"]),
                           headers={"X-Scoring-Token": old_token}).status_code == 403

        # New initiator session (with role initiator) can score via its session id.
        assert client.post(f"/matches/{mid}/balls",
                           json=_ball(bowler=s["bowler"], runs=4),
                           headers={"X-Session-Id": new_session}).status_code == 201


class TestScorecardChecksumExport:
    def test_scorecard_returns_batting_and_bowling(self, client: TestClient):
        s = _setup_in_progress(client)
        mid, token = s["match_id"], s["token"]
        client.post(f"/matches/{mid}/balls",
                    json=_ball(over=1, ball_no=1, bowler=s["bowler"], runs=4),
                    headers={"X-Scoring-Token": token})
        client.post(f"/matches/{mid}/balls",
                    json=_ball(over=1, ball_no=2, bowler=s["bowler"], runs=0, wicket=True, dismissal="bowled"),
                    headers={"X-Scoring-Token": token})

        r = client.get(f"/matches/{mid}/scorecard")
        assert r.status_code == 200
        data = r.json()
        assert data["match_id"] == mid
        assert len(data["innings"]) == 1
        inn = data["innings"][0]
        assert inn["total_runs"] == 4
        assert inn["total_wickets"] == 1
        # Striker 1 scored 4 then was out; bowling has the bowler with 1 wicket.
        striker_ids = {b["striker_id"] for b in inn["batting"]}
        assert s["striker"] in striker_ids
        bowl_ids = {b["bowler_id"] for b in inn["bowling"]}
        assert s["bowler"] in bowl_ids
        # The bowler's wicket count should include the wicket.
        bowler_entry = next(b for b in inn["bowling"] if b["bowler_id"] == s["bowler"])
        assert bowler_entry["wickets"] == 1

    def test_checksum_endpoint_matches_stored(self, client: TestClient):
        s = _setup_in_progress(client)
        mid, token = s["match_id"], s["token"]
        client.post(f"/matches/{mid}/balls",
                    json=_ball(over=1, ball_no=1, bowler=s["bowler"], runs=3),
                    headers={"X-Scoring-Token": token})
        r = client.get(f"/matches/{mid}/checksum")
        assert r.status_code == 200
        data = r.json()
        assert data["checksum"]
        # Stored checksum on the match should equal the recomputed one.
        detail = client.get(f"/matches/{mid}").json()
        # The detail's checksum is the innings checksum; recompute comparison via
        # the checksum endpoint's stored_checksum should equal it.
        assert data["stored_checksum"] == detail["checksum"]

    def test_export_json_roundtrip(self, client: TestClient):
        s = _setup_in_progress(client)
        mid, token = s["match_id"], s["token"]
        client.post(f"/matches/{mid}/balls",
                    json=_ball(over=1, ball_no=1, bowler=s["bowler"], runs=2),
                    headers={"X-Scoring-Token": token})

        exported = client.get(f"/matches/{mid}/export/json")
        assert exported.status_code == 200
        payload = exported.json()
        assert payload["id"] == mid
        assert payload["team_a_name"] == "Tigers"

        # Import into a fresh DB? The client shares the same DB, so importing the
        # same id should 409. Instead import with a new id to test creation.
        import_payload = dict(payload)
        import_payload["id"] = "imported-match-123"
        # Teams need codes for re-creation; export includes teams.
        imp = client.post("/import/json", json=import_payload)
        assert imp.status_code == 201
        assert imp.json()["id"] == "imported-match-123"

    def test_import_json_duplicate_id_409(self, client: TestClient):
        s = _setup_in_progress(client)
        exported = client.get(f"/matches/{s['match_id']}/export/json").json()
        resp = client.post("/import/json", json=exported)  # same id
        assert resp.status_code == 409

    def test_import_json_invalid(self, client: TestClient):
        resp = client.post("/import/json", json={"foo": "bar"})
        assert resp.status_code == 422


class TestScoringRightsEdges:
    def test_duplicate_request_returns_existing(self, client: TestClient):
        s = _setup_in_progress(client)
        mid, token = s["match_id"], s["token"]
        r1 = client.post(f"/matches/{mid}/request-scoring", json={"session_id": "sess-dup"})
        r2 = client.post(f"/matches/{mid}/request-scoring", json={"session_id": "sess-dup"})
        assert r1.status_code == 201 and r1.json()["duplicate"] is False
        assert r2.status_code == 201 and r2.json()["duplicate"] is True
        assert r1.json()["request_id"] == r2.json()["request_id"]

    def test_approve_twice_returns_400(self, client: TestClient):
        s = _setup_in_progress(client)
        mid, token = s["match_id"], s["token"]
        req_id = client.post(f"/matches/{mid}/request-scoring", json={"session_id": "sess-a"}).json()["request_id"]
        assert client.post(f"/matches/{mid}/scoring-requests/{req_id}/approve",
                           headers={"X-Scoring-Token": token}).status_code == 200
        # Second approve -> not pending -> 400
        assert client.post(f"/matches/{mid}/scoring-requests/{req_id}/approve",
                           headers={"X-Scoring-Token": token}).status_code == 400

    def test_reject_non_pending_returns_400(self, client: TestClient):
        s = _setup_in_progress(client)
        mid, token = s["match_id"], s["token"]
        req_id = client.post(f"/matches/{mid}/request-scoring", json={"session_id": "sess-b"}).json()["request_id"]
        client.post(f"/matches/{mid}/scoring-requests/{req_id}/reject", headers={"X-Scoring-Token": token})
        # Re-reject -> 400
        assert client.post(f"/matches/{mid}/scoring-requests/{req_id}/reject",
                           headers={"X-Scoring-Token": token}).status_code == 400

    def test_approve_nonexistent_request_404(self, client: TestClient):
        s = _setup_in_progress(client)
        resp = client.post(f"/matches/{s['match_id']}/scoring-requests/99999/approve",
                           headers={"X-Scoring-Token": s["token"]})
        assert resp.status_code == 404

    def test_revoke_no_rights_404(self, client: TestClient):
        s = _setup_in_progress(client)
        resp = client.post(f"/matches/{s['match_id']}/scoring-rights/revoke",
                           json={"session_id": "sess-no-rights"},
                           headers={"X-Scoring-Token": s["token"]})
        assert resp.status_code == 404

    def test_list_scoring_requests_requires_initiator(self, client: TestClient):
        s = _setup_in_progress(client)
        resp = client.get(f"/matches/{s['match_id']}/scoring-requests",
                          headers={"X-Scoring-Token": "wrong"})
        assert resp.status_code == 403

    def test_transfer_ownership_new_initiator_can_manage_requests(self, client: TestClient):
        s = _setup_in_progress(client)
        mid, old_token = s["match_id"], s["token"]
        # New owner takes over; response includes the rotated scoring token.
        tr = client.post(f"/matches/{mid}/transfer-ownership",
                         json={"session_id": "new-owner"}, headers={"X-Scoring-Token": old_token})
        assert tr.status_code == 200
        new_token = tr.json()["new_scoring_token"]
        assert new_token != old_token

        # Old token no longer grants initiator access.
        assert client.get(f"/matches/{mid}/scoring-requests",
                          headers={"X-Scoring-Token": old_token}).status_code == 403
        # New token grants initiator access.
        assert client.get(f"/matches/{mid}/scoring-requests",
                          headers={"X-Scoring-Token": new_token}).status_code == 200


class TestScorecardEdges:
    def test_scorecard_empty_innings(self, client: TestClient):
        s = _setup_in_progress(client)
        r = client.get(f"/matches/{s['match_id']}/scorecard")
        assert r.status_code == 200
        data = r.json()
        assert len(data["innings"]) == 1
        inn = data["innings"][0]
        assert inn["total_runs"] == 0
        assert inn["batting"] == []
        assert inn["bowling"] == []

    def test_scorecard_match_not_found(self, client: TestClient):
        assert client.get("/matches/nonexistent/scorecard").status_code == 404

    def test_checksum_match_not_found(self, client: TestClient):
        assert client.get("/matches/nonexistent/checksum").status_code == 404

    def test_export_json_match_not_found(self, client: TestClient):
        assert client.get("/matches/nonexistent/export/json").status_code == 404
