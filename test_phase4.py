from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

# Test 1: Health check
r = client.get('/health')
assert r.status_code == 200, f'Health failed: {r.status_code}'
assert r.json() == {'status': 'ok'}
print('✓ GET /health works')

# Test 2: Create match
r = client.post('/matches', json={
    'team_a_name': 'Tigers',
    'team_b_name': 'Lions',
    'format': 'T20',
    'overs_per_innings': 20
})
assert r.status_code == 201, f'Create match failed: {r.status_code} {r.text}'
match_id = r.json()['id']
print(f'✓ POST /matches works - match_id: {match_id}')

# Test 3: Add players
for i in range(1, 12):
    r = client.post(f'/matches/{match_id}/players', json={
        'name': f'Player {i}',
        'role': 'batter',
        'jersey_number': i
    })
    assert r.status_code == 200, f'Add player {i} failed: {r.status_code} {r.text}'
print('✓ POST /matches/{id}/players works')

# Test 4: Select playing XI
r = client.post(f'/matches/{match_id}/playing-xi', json={
    'team_id': 'a',
    'player_ids': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
    'captain_id': 1
})
assert r.status_code == 200, f'Playing XI failed: {r.status_code} {r.text}'
print(f'✓ POST /matches/{id}/playing-xi works')

r = client.post(f'/matches/{match_id}/playing-xi', json={
    'team_id': 'b',
    'player_ids': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
    'captain_id': 1
})
assert r.status_code == 200
assert r.json()['both_teams_ready'] == True
print(f'✓ Both teams XI selected')

# Test 5: Toss calls
r = client.post(f'/matches/{match_id}/toss/call', json={
    'team_id': 'a',
    'call': 'heads'
})
assert r.status_code == 200
print('✓ POST /toss/call works (team A)')

r = client.post(f'/matches/{match_id}/toss/call', json={
    'team_id': 'b',
    'call': 'tails'
})
assert r.status_code == 200
assert r.json()['both_captains_called'] == True
print('✓ POST /toss/call works (team B - both called)')

# Test 6: Toss flip
r = client.post(f'/matches/{match_id}/toss/flip')
assert r.status_code == 200
data = r.json()
assert 'coin_result' in data
assert 'winner_team_id' in data
print(f'✓ POST /toss/flip works - coin: {data["coin_result"]}, winner: {data["winner_team_id"]}')

# Test 7: Toss decision
winner = data['winner_team_id']
decision = 'bat' if winner == 'a' else 'field'
r = client.post(f'/matches/{match_id}/toss/decision', json={
    'team_id': winner,
    'decision': decision
})
assert r.status_code == 200
assert r.json()['match_status'] == 'in_progress'
print(f'✓ POST /toss/decision works - match now in_progress')

# Test 8: Record a ball
r = client.post(f'/matches/{match_id}/balls', json={
    'innings_id': 1,
    'over_number': 1,
    'ball_number': 1,
    'striker_id': 1,
    'non_striker_id': 2,
    'bowler_id': 3,
    'runs_batter': 4,
    'runs_extras': 0,
    'is_wicket': False,
    'is_valid_ball': True
})
assert r.status_code == 201, f'Ball failed: {r.status_code} {r.text}'
data = r.json()
assert data['innings_total_runs'] == 4
print('✓ POST /balls works - recorded 4 runs')

# Test 9: Get match detail
r = client.get(f'/matches/{match_id}')
assert r.status_code == 200
assert r.json()['team_a_name'] == 'Tigers'
print('✓ GET /matches/{id} works')

# Test 10: Public summary
r = client.get(f'/matches/{match_id}/public')
assert r.status_code == 200
print('✓ GET /matches/{id}/public works')

# Test 11: Undo ball
r = client.post(f'/matches/{match_id}/balls/1/undo')
assert r.status_code == 200
assert r.json()['message'] == 'Ball undone'
print('✓ POST /balls/{id}/undo works')

print()
print('=' * 50)
print('ALL PHASE 4 TESTS PASSED!')
print('=' * 50)
