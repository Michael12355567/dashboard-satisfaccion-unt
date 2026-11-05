"""Pruebas del backtest: sin datos del futuro ni del mismo instante."""
from datetime import datetime, timedelta, timezone
from backtest import walk_forward


def match(idx, home, away, gh, ga, minutes=0):
    dt = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=idx, minutes=minutes)
    return {'fixture': {'id': idx * 10000 + home * 100 + away, 'date': dt.isoformat(),
                        'status': {'short': 'FT'}, 'source': 'test'},
            'teams': {'home': {'id': home, 'name': str(home)},
                      'away': {'id': away, 'name': str(away)}},
            'goals': {'home': gh, 'away': ga}}


# Al menos cinco anteriores por equipo (enfrentamientos repetidos permitidos solo como test).
fixtures = [match(i, 1, 2, 1 + i % 2, i % 3) for i in range(20)]
result = walk_forward(fixtures, threshold=.4)
assert result['summary']['n'] == 15, result
assert len(result['rows']) == 15
assert all(0 <= r['confianza_estimada'] <= 1 for r in result['rows'])
assert all(0 <= r['brier'] <= 2 for r in result['rows'])
# Alterar el marcador del partido final no debe alterar SU predicción.
changed = fixtures[:-1] + [match(19, 1, 2, 8, 0)]
assert walk_forward(changed, threshold=.4)['rows'][-1]['p_local'] == result['rows'][-1]['p_local']
# Alterar partido posterior tampoco debe cambiar los anteriores.
assert walk_forward(list(reversed(fixtures)), threshold=.4)['rows'] == result['rows']
# Los mismos timestamps jamás contribuyen a entrenamiento para esa tanda.
same = [match(i, 1, 2, 1, 0) for i in range(5)] + [match(5, 1, 2, 1, 0), match(5, 1, 3, 0, 0)]
assert len(walk_forward(same)['rows']) == 1
print('OK: pruebas de backtest temporal, invariancia y simultaneidad.')
