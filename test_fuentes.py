"""Pruebas sin Internet: JSON GitHub y seguridad temporal."""
from datetime import datetime, timezone
from unittest.mock import patch
from providers import (
    _github_score, github_football_match, github_football_season,
    local_day, within_dates, ProviderError, _github_team_id,
)
from model import read_recent, expected_goals, score_probabilities
from backtest import walk_forward

assert _github_score([1, 0]) == (1, 0)
assert _github_score({'ft': [3, 2], 'ht': [1, 1]}) == (3, 2)
assert _github_score({'ht': [1, 0]}) == (None, None)
assert _github_score(['2', '1']) == (None, None)
now = datetime(2026, 11, 5, 10, 0, tzinfo=timezone.utc)
finished = {'date': '2026-10-01', 'time': '16:00', 'team1': 'Local FC',
            'team2': 'Visita FC', 'score': {'ft': [2, 1]}}
fixture = github_football_match(finished, 'en.1', 2026, now=now)
assert fixture['fixture']['status']['short'] == 'FT', fixture
assert fixture['goals'] == {'home': 2, 'away': 1}
assert local_day(fixture) == datetime(2026, 10, 1).date()
future = {**finished, 'date': '2026-11-09'}
f = github_football_match(future, 'en.1', 2026, now=now)
assert f['fixture']['status']['short'] == 'NS'
assert f['goals']['home'] is None  # Repositorio con resultado incorrectamente adelantado.
assert _github_team_id('en.1', 'Local FC') == fixture['teams']['home']['id']
unknown = {**future, 'time': ''}
f = github_football_match(unknown, 'en.1', 2026, now=now)
assert f['fixture']['time_unknown'] is True
assert local_day(f).isoformat() == '2026-11-09'
assert len(within_dates([f], '2026-11-09', '2026-11-09')) == 1
# API mock: no red y mezcla de esquemas.
data = {'name': 'Test Premier', 'matches': [finished, future, unknown]}
with patch('providers._get_json', return_value=data) as mock:
    # Función pública se ejecuta con fecha del reloj real, por lo que no afirmamos estados.
    rows = github_football_season('en.1', 2026)
    assert len(rows) == 3
    assert '2026-27/en.1.json' in mock.call_args.args[0]
try:
    github_football_season('../private', 2026)
    assert False, 'Ruta no autorizada'
except ProviderError:
    pass
# Temporal: solo partidos previos, nunca la fecha futura.
joined = [github_football_match({**finished, 'date': f'2026-10-{day:02d}'}, 'en.1', 2026, now=now)
          for day in range(1, 15)]
future = github_football_match({'date': '2026-11-09', 'time': '18:00',
    'team1': 'Local FC', 'team2': 'Visita FC'}, 'en.1', 2026, now=now)
home = read_recent(joined + [future], future['teams']['home']['id'], future['fixture']['date'])
away = read_recent(joined + [future], future['teams']['away']['id'], future['fixture']['date'])
assert len(home) == len(away) == 14
probs = score_probabilities(*expected_goals(home, away))
assert abs(sum(probs[x] for x in ('home_win', 'draw', 'away_win')) - 1) < 1e-8
bt = walk_forward(joined, threshold=0.5)
assert bt['summary']['n'] == 9
print('OK: 15 pruebas de proveedor GitHub, fechas, claves, lectura e historial.')
