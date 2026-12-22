"""End-to-end flow test: create match → players → XI → toss → score → complete → lock → exports → import → MVP."""
import pytest
from fastapi.testclient import TestClient


def _setup_match(client: TestClient, overs: int = 1):
    """Create an in-progress match (toss decided) with full XIs. Returns context."""
    r = client.post("/matches", json={
        "team_a_name": "Tigers", "team_b_name": "Lions",
        "format": "T20", "overs_per_innings": overs,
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

    # Team a bats first when toss winner a chose bat, or winner b chose field.
    a_bats = (winner == "a" and decision == "bat") or (winner == "b" and decision == "field")
    return {
        "match_id": mid, "token": token, "a_bats": a_bats, "overs": overs,
        # batters/bowlers for innings 1
        "s1": (1, 2) if a_bats else (12, 13),
        "b1": 12 if a_bats else 1,
        # batters/bowlers for innings 2 (teams swap)
        "s2": (12, 13) if a_bats else (1, 2),
        "b2": 1 if a_bats else 12,
    }


def _ball(innings, over, ball_no, striker, non_striker, bowler, runs=0, wicket=False, dismissal=None):
    return {
        "innings_id": innings, "over_number": over, "ball_number": ball_no,
        "striker_id": striker, "non_striker_id": non_striker, "bowler_id": bowler,
        "runs_batter": runs, "runs_extras": 0, "extra_type": None,
        "is_wicket": wicket, "dismissal_mode": dismissal,
        "is_valid_ball": True, "boundary_type": 4 if runs == 4 else (6 if runs == 6 else None),
    }


class TestE2EFullFlow:
    def test_complete_match_flow(self, client: TestClient):
        """create → players → XI → toss → score both innings → confirm → lock → JSON/CSV/PDF → import → MVP."""
        s = _setup_match(client, overs=1)
        mid, token = s["match_id"], s["token"]

        # Innings 1: 6 singles (completes the 1-over innings)
        for bn in range(1, 7):
            r = client.post(f"/matches/{mid}/balls",
                            json=_ball(1, 1, bn, s["s1"][0], s["s1"][1], s["b1"], runs=1),
                            headers={"X-Scoring-Token": token})
            assert r.status_code == 201, f"Inn1 ball {bn} failed: {r.text}"

        # Innings 2: 6 singles (completes the match: 6 < target 7 -> team 1 wins by runs)
        for bn in range(1, 7):
            r = client.post(f"/matches/{mid}/balls",
                            json=_ball(2, 1, bn, s["s2"][0], s["s2"][1], s["b2"], runs=1),
                            headers={"X-Scoring-Token": token})
            assert r.status_code == 201, f"Inn2 ball {bn} failed: {r.text}"

        detail = client.get(f"/matches/{mid}").json()
        assert detail["status"] == "completed", f"expected completed, got {detail['status']}"
        assert detail["result"], "match result should be set"

        # confirm → lock
        r = client.post(f"/matches/{mid}/confirm", headers={"X-Scoring-Token": token})
        assert r.status_code == 200 and r.json()["confirmed"] is True
        r = client.post(f"/matches/{mid}/lock", headers={"X-Scoring-Token": token})
        assert r.status_code == 200 and r.json()["locked"] is True

        # Export JSON
        r = client.get(f"/matches/{mid}/export/json")
        assert r.status_code == 200
        exported = r.json()
        assert exported["id"] == mid
        assert exported["team_a_name"] == "Tigers"

        # Export CSV
        r = client.get(f"/matches/{mid}/export/csv")
        assert r.status_code == 200
        assert "Tigers" in r.text and "Lions" in r.text

        # Export PDF (validated with pypdf when available)
        r = client.get(f"/matches/{mid}/export/pdf")
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("application/pdf")
        pdf_bytes = r.content
        assert pdf_bytes.startswith(b"%PDF-") and b"%%EOF" in pdf_bytes
        try:
            from io import BytesIO
            from pypdf import PdfReader
            reader = PdfReader(BytesIO(pdf_bytes))
            assert len(reader.pages) >= 1
            text = "".join((p.extract_text() or "") for p in reader.pages)
            assert "Tigers" in text and "Lions" in text
        except ImportError:
            pass

        # Import JSON round-trip with a fresh id
        import_payload = dict(exported)
        import_payload["id"] = "e2e-imported-match"
        r = client.post("/import/json", json=import_payload)
        assert r.status_code == 201
        assert r.json()["id"] == "e2e-imported-match"

        # Award + view MVP
        r = client.post(f"/matches/{mid}/mvp/award", json={
            "player_id": 1, "points": 50, "reason_summary": "Test MVP",
        }, headers={"X-Scoring-Token": token})
        assert r.status_code == 201 and r.json()["player_id"] == 1
        r = client.get(f"/matches/{mid}/mvp")
        assert r.status_code == 200 and r.json()["mvp"]["player_id"] == 1

    def test_scorecard_endpoint(self, client: TestClient):
        """Scorecard is buildable mid-match from the delivery log."""
        s = _setup_match(client, overs=2)
        mid, token = s["match_id"], s["token"]
        r = client.post(f"/matches/{mid}/balls",
                        json=_ball(1, 1, 1, s["s1"][0], s["s1"][1], s["b1"], runs=4),
                        headers={"X-Scoring-Token": token})
        assert r.status_code == 201
        sc = client.get(f"/matches/{mid}/scorecard").json()
        assert sc["match_id"] == mid
        assert len(sc["innings"]) == 1
        assert any(b["runs"] == 4 for b in sc["innings"][0]["batting"])

    def test_ws_route_and_import_edges(self, client: TestClient):
        """WS route registered; import validation edges."""
        assert client.post("/import/json", json={"foo": "bar"}).status_code == 422

        from app.main import app
        ws_routes = [r for r in app.routes if hasattr(r, "path") and r.path.startswith("/ws")]
        assert len(ws_routes) == 1
        assert ws_routes[0].path == "/ws/match/{match_id}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])