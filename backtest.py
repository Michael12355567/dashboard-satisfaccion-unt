"""Validación temporal de probabilidades 1/X/2 con resultados reales.

No utiliza resultados de un partido, ni partidos simultáneos, para predecirse a sí mismo.
Las puntuaciones solo evalúan 1/X/2; no implican rentabilidad ni calibración
para mercados de goles o apuestas combinadas.
"""
from collections import defaultdict
from datetime import datetime, timezone
from math import log

from model import read_recent, expected_goals, score_probabilities

OUTCOMES = ('home_win', 'draw', 'away_win')


def _kickoff(fixture):
    try:
        raw = (fixture.get('fixture') or {}).get('date', '')
        stamp = datetime.fromisoformat(raw.replace('Z', '+00:00'))
        return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError, AttributeError):
        return None


def _valid_final(f):
    state = ((f.get('fixture') or {}).get('status') or {}).get('short')
    score = f.get('goals') or {}
    home = ((f.get('teams') or {}).get('home') or {}).get('id')
    away = ((f.get('teams') or {}).get('away') or {}).get('id')
    return (state == 'FT' and home is not None and away is not None and home != away
            and isinstance(score.get('home'), int) and isinstance(score.get('away'), int)
            and score['home'] >= 0 and score['away'] >= 0 and _kickoff(f) is not None)


def walk_forward(fixtures, min_matches=5, threshold=0.80):
    """Devuelve solo predicciones verdaderamente fuera de muestra en orden cronológico.

    Asume que cada fixture es un partido terminado y que la fuente aporta la fecha
    original de inicio. Los partidos simultáneos se incorporan *después* de predecir
    todos los del grupo. No se reajustan hiperparámetros con el periodo evaluado.
    """
    unique = {}
    for f in fixtures:
        if not _valid_final(f):
            continue
        ident = (f.get('fixture') or {}).get('id')
        source = (f.get('fixture') or {}).get('source')
        key = (str(source), str(ident)) if ident is not None else (
            str(source), _kickoff(f).isoformat(),
            str(f['teams']['home']['id']), str(f['teams']['away']['id']))
        unique[key] = f
    ordered = sorted(unique.values(), key=lambda f: _kickoff(f))
    historic = defaultdict(list)
    rows = []
    i = 0
    while i < len(ordered):
        current_time = _kickoff(ordered[i])
        j = i + 1
        while j < len(ordered) and _kickoff(ordered[j]) == current_time:
            j += 1
        # Primero se evalúan todos los partidos de la misma hora, sin filtraciones.
        for f in ordered[i:j]:
            h = f['teams']['home']['id']
            a = f['teams']['away']['id']
            cutoff = current_time.isoformat()
            recent_home = read_recent(historic[h], h, cutoff)
            recent_away = read_recent(historic[a], a, cutoff)
            if len(recent_home) < min_matches or len(recent_away) < min_matches:
                continue
            lh, la = expected_goals(recent_home, recent_away)
            p = score_probabilities(lh, la)
            probs = [p[x] for x in OUTCOMES]
            gh, ga = f['goals']['home'], f['goals']['away']
            actual = 'home_win' if gh > ga else 'away_win' if ga > gh else 'draw'
            best = max(OUTCOMES, key=lambda k: p[k])
            brier = sum((p[k] - (1 if k == actual else 0))**2 for k in OUTCOMES)
            rows.append({
                'fecha': current_time.date().isoformat(),
                'partido': f"{f['teams']['home'].get('name', h)} vs {f['teams']['away'].get('name', a)}",
                'real': actual,
                'pronostico': best,
                'acierto': int(best == actual),
                'confianza_estimada': round(p[best], 6),
                'p_local': round(p['home_win'], 6),
                'p_empate': round(p['draw'], 6),
                'p_visitante': round(p['away_win'], 6),
                'brier': round(brier, 8),
                'log_loss': -log(max(p[actual], 1e-12)),
                'cumple_umbral': p[best] >= threshold,
            })
        for f in ordered[i:j]:
            historic[f['teams']['home']['id']].append(f)
            historic[f['teams']['away']['id']].append(f)
        i = j
    return metrics_from_rows(rows, threshold)


def metrics_from_rows(rows, threshold):
    """Métricas de una ventana cerrada, evaluada cronológicamente sin ajustar parámetros."""
    if not rows:
        return {'rows': [], 'summary': None, 'bins': []}
    n = len(rows)
    selected = [r for r in rows if r['cumple_umbral']]
    summary = {
        'n': n,
        'accuracy': sum(x['acierto'] for x in rows)/n,
        'brier': sum(x['brier'] for x in rows)/n,
        'log_loss': sum(x['log_loss'] for x in rows)/n,
        'high_confidence_n': len(selected),
        'high_confidence_accuracy': sum(x['acierto'] for x in selected)/len(selected) if selected else None,
        'threshold': threshold,
        # Referencia solo descriptiva: escoger SIEMPRE 'local', no una estrategia rentable.
        'always_home_accuracy': sum(x['real'] == 'home_win' for x in rows)/n,
    }
    bins = []
    for low, high in [(0.3, 0.4), (0.4, 0.5), (0.5, 0.6),
                      (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.01)]:
        sample = [r for r in rows if low <= r['confianza_estimada'] < high]
        if sample:
            bins.append({'Intervalo': f'{low:.0%}–{min(high, 1):.0%}',
                         'Encuentros': len(sample),
                         'Confianza media': sum(x['confianza_estimada'] for x in sample)/len(sample),
                         'Aciertos observados': sum(x['acierto'] for x in sample)/len(sample)})
    return {'rows': rows, 'summary': summary, 'bins': bins}
