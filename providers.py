"""Fuentes oficiales/abiertas de datos deportivos y normalización al formato común.

No incluye credenciales privadas. El modelo solo usa resultados FINALIZADOS.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

LIMA = ZoneInfo("America/Lima")
BERLIN = ZoneInfo("Europe/Berlin")
API_FOOTBALL = "https://v3.football.api-sports.io"
FOOTBALL_DATA = "https://api.football-data.org/v4"
OPENLIGA = "https://api.openligadb.de"
SPORTSDB = "https://www.thesportsdb.com/api/v1/json/123"

LEAGUES = {"bl1": "Bundesliga (Alemania)", "bl2": "2. Bundesliga (Alemania)",
           "bl3": "3. Liga (Alemania)"}


class ProviderError(Exception):
    """Error recuperable mostrado a la persona usuaria."""


def _get_json(url: str, *, params=None, headers=None, source="Proveedor"):
    try:
        response = requests.get(url, params=params, headers=headers, timeout=(6, 25))
        if response.status_code == 404:
            raise ProviderError(f"{source}: archivo o endpoint no encontrado (HTTP 404).")
        if response.status_code == 429:
            raise ProviderError(f"{source}: límite de consultas alcanzado. Vuelve a consultar más tarde.")
        if response.status_code in (401, 403):
            raise ProviderError(f"{source}: acceso rechazado. Verifica la clave y la cobertura del plan.")
        response.raise_for_status()
        return response.json()
    except ProviderError:
        raise
    except (requests.RequestException, ValueError) as exc:
        # No incorporar URLs con parámetros sensibles ni claves a la excepción.
        raise ProviderError(f"{source}: no se pudo obtener una respuesta válida. Revisa Internet o el servicio.") from exc


def api_football(endpoint: str, key: str, params: dict):
    if not key or not key.strip():
        raise ProviderError("API-Football: necesitas una clave propia gratuita.")
    payload = _get_json(f"{API_FOOTBALL}/{endpoint}", params=params,
                        headers={"x-apisports-key": key.strip(), "Accept": "application/json"},
                        source="API-Football")
    if not isinstance(payload, dict):
        raise ProviderError("API-Football: formato de respuesta inesperado.")
    errors = payload.get("errors")
    if errors:
        if isinstance(errors, dict):
            msg = "; ".join(str(v) for v in errors.values())
        else:
            msg = str(errors)
        raise ProviderError(f"API-Football: {msg[:300]}")
    data = payload.get("response")
    if data is None:
        return []
    if not isinstance(data, list):
        raise ProviderError("API-Football: no devolvió una lista de resultados.")
    return data


def _parse_utc(value: str | None, *, naive_zone=timezone.utc):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=naive_zone)
        return dt.astimezone(timezone.utc)
    except (ValueError, AttributeError, TypeError):
        return None


def local_day(fixture: dict):
    info = fixture.get('fixture') or {}
    if info.get('time_unknown') and info.get('date_only'):
        # Sin hora real no existe una conversión legítima del día de partido a Lima.
        return date.fromisoformat(info['date_only'])
    stamp = info.get('date')
    dt = _parse_utc(stamp)
    return dt.astimezone(LIMA).date() if dt else None


def within_dates(items: list, start: str, end: str):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    return sorted((f for f in items if (d := local_day(f)) and first <= d <= last),
                  key=lambda f: ((f.get("fixture") or {}).get("date") or "", str((f.get("fixture") or {}).get("id") or "")))


def season_year(day: str):
    d = date.fromisoformat(day)
    return d.year if d.month >= 7 else d.year - 1


def openliga_match(raw: dict):
    """OpenLigaDB devuelve los goles en matchResults (resultado FINAL)."""
    if not isinstance(raw, dict):
        return None
    home, away = raw.get("team1") or {}, raw.get("team2") or {}
    if not home.get("teamId") or not away.get("teamId"):
        return None
    dt = _parse_utc(raw.get("matchDateTimeUTC"))
    if dt is None:
        dt = _parse_utc(raw.get("matchDateTime"), naive_zone=BERLIN)
    if dt is None:
        return None
    done = raw.get("matchIsFinished") is True
    scores = (raw.get("matchResults") or []) if done else []
    full = next((x for x in scores if x.get("resultTypeID") == 2), None)
    if full is None:
        full = next((x for x in scores if "endergebnis" in str(x.get("resultName") or "").lower()), None)
    gh, ga = (full.get("pointsTeam1"), full.get("pointsTeam2")) if full else (None, None)
    shortcut = str(raw.get("leagueShortcut") or "bl1")
    return {
        "fixture": {"id": raw.get("matchID"), "date": dt.isoformat(),
                    "status": {"short": "FT" if done else "NS"}, "source": "openliga"},
        "teams": {"home": {"id": home["teamId"], "name": home.get("teamName") or "Local"},
                  "away": {"id": away["teamId"], "name": away.get("teamName") or "Visitante"}},
        "league": {"id": shortcut, "code": shortcut, "name": raw.get("leagueName") or LEAGUES.get(shortcut, shortcut),
                   "season": raw.get("leagueSeason")},
        "goals": {"home": gh, "away": ga},
    }


def openliga_season(league: str, season: int):
    if league not in LEAGUES:
        raise ProviderError("Liga de OpenLigaDB no permitida.")
    raw = _get_json(f"{OPENLIGA}/getmatchdata/{league}/{int(season)}", source="OpenLigaDB")
    if not isinstance(raw, list):
        raise ProviderError("OpenLigaDB: respuesta de temporada inesperada.")
    return [v for item in raw if (v := openliga_match(item)) is not None]


def football_data_match(raw: dict):
    if not isinstance(raw, dict):
        return None
    home, away = raw.get("homeTeam") or {}, raw.get("awayTeam") or {}
    if not home.get("id") or not away.get("id"):
        return None
    dt = _parse_utc(raw.get("utcDate"))
    if dt is None:
        return None
    state = str(raw.get("status") or "")
    status = "FT" if state == "FINISHED" else "NS" if state in ("SCHEDULED", "TIMED") else "LIVE"
    full = ((raw.get("score") or {}).get("fullTime") or {}) if status == "FT" else {}
    competition = raw.get("competition") or {}
    return {
        "fixture": {"id": raw.get("id"), "date": dt.isoformat(), "status": {"short": status},
                    "source": "football_data"},
        "teams": {"home": {"id": home["id"], "name": home.get("name") or home.get("shortName") or "Local"},
                  "away": {"id": away["id"], "name": away.get("name") or away.get("shortName") or "Visitante"}},
        "league": {"id": competition.get("id"), "code": competition.get("code"),
                   "name": competition.get("name") or "Competición"},
        "goals": {"home": full.get("home"), "away": full.get("away")},
    }


def football_data_api(endpoint: str, key: str, params=None):
    if not key or not key.strip():
        raise ProviderError("Football-Data.org: necesitas crear una clave gratuita.")
    raw = _get_json(f"{FOOTBALL_DATA}/{endpoint.lstrip('/')}",
                    headers={"X-Auth-Token": key.strip()}, params=params, source="Football-Data.org")
    if not isinstance(raw, dict) or not isinstance(raw.get("matches"), list):
        raise ProviderError("Football-Data.org: falta el campo de partidos en la respuesta.")
    return [v for item in raw["matches"] if (v := football_data_match(item)) is not None]


def football_data_schedule(start: str, end: str, key: str):
    # UTC puede empezar o acabar en otro día calendario respecto de Perú.
    first = date.fromisoformat(start) - timedelta(days=1)
    last = date.fromisoformat(end) + timedelta(days=2)
    matches = football_data_api("matches", key, {"dateFrom": first.isoformat(), "dateTo": last.isoformat()})
    return within_dates(matches, start, end)


def football_data_history(team_id: int, key: str, cutoff: str):
    cutoff_dt = _parse_utc(cutoff)
    if cutoff_dt is None:
        raise ProviderError("El encuentro no tiene fecha válida.")
    from_day = cutoff_dt.date() - timedelta(days=420)
    # Un rango cerrado evita que un resultado futuro contamine predicciones antiguas.
    to_day = cutoff_dt.date() + timedelta(days=1)
    return football_data_api(f"teams/{int(team_id)}/matches", key, {
        "status": "FINISHED", "dateFrom": from_day.isoformat(),
        "dateTo": to_day.isoformat(), "limit": 80})


def sportsdb_day(day: str):
    raw = _get_json(f"{SPORTSDB}/eventsday.php", params={"d": day, "s": "Soccer"}, source="TheSportsDB")
    if not isinstance(raw, dict):
        raise ProviderError("TheSportsDB: respuesta inesperada.")
    return raw.get("events") if isinstance(raw.get("events"), list) else []


def sportsdb_fixture(raw: dict):
    if not isinstance(raw, dict):
        return None
    h, a = raw.get("strHomeTeam"), raw.get("strAwayTeam")
    if not h or not a:
        return None
    stamp = raw.get("strTimestamp")
    if not stamp:
        stamp = f"{raw.get('dateEvent') or ''}T{raw.get('strTime') or '00:00:00'}+00:00"
    dt = _parse_utc(stamp)
    if dt is None:
        return None
    done = raw.get("intHomeScore") is not None and raw.get("intAwayScore") is not None
    return {"fixture": {"id": raw.get("idEvent"), "date": dt.isoformat(),
                        "status": {"short": "FT" if done else "NS"}, "source": "sportsdb"},
            "teams": {"home": {"id": raw.get("idHomeTeam"), "name": h},
                      "away": {"id": raw.get("idAwayTeam"), "name": a}},
            "league": {"id": raw.get("idLeague"), "name": raw.get("strLeague") or "Competición"},
            "goals": {"home": raw.get("intHomeScore"), "away": raw.get("intAwayScore")}}

# Datos CC0: https://github.com/openfootball/football.json
# GitHub Raw no es una API de estadísticas en tiempo real: son archivos públicos
# que pueden estar incompletos o desactualizados respecto a sus fuentes originales.
GITHUB_FOOTBALL = 'https://raw.githubusercontent.com/openfootball/football.json/master'
GITHUB_LEAGUES = {
    'en.1': 'Inglaterra — Premier League',
    'en.2': 'Inglaterra — Championship',
    'en.3': 'Inglaterra — League One',
    'de.1': 'Alemania — Bundesliga',
    'de.2': 'Alemania — 2. Bundesliga',
    'es.1': 'España — Primera División',
    'es.2': 'España — Segunda División',
    'it.1': 'Italia — Serie A',
    'it.2': 'Italia — Serie B',
    'fr.1': 'Francia — Ligue 1',
    'fr.2': 'Francia — Ligue 2',
}
GITHUB_ZONES = {
    'en': 'Europe/London', 'de': 'Europe/Berlin',
    'es': 'Europe/Madrid', 'it': 'Europe/Rome', 'fr': 'Europe/Paris',
}


def _github_team_id(league_code, team):
    """ID determinista de equipo en una liga, conservado entre temporadas."""
    import hashlib
    raw = f'{league_code}:{team.strip().casefold()}'.encode('utf-8')
    return int.from_bytes(hashlib.blake2b(raw, digest_size=8).digest(), 'big')


def _github_score(score):
    """La fuente usa tanto score=[x,y] como score={'ft':[x,y]}."""
    if isinstance(score, dict):
        score = score.get('ft')
    if (isinstance(score, list) and len(score) == 2 and
            all(type(x) is int and x >= 0 for x in score)):
        return score[0], score[1]
    return None, None


def github_football_match(raw, code, season, *, now=None, league_name=None):
    """Normaliza un encuentro; nunca interpreta un partido futuro como finalizado.

    Si falta la hora, trata todos los partidos de ese día como simultáneos para
    el backtest, impidiendo contaminación entre encuentros de la misma fecha.
    """
    import hashlib
    if not isinstance(raw, dict):
        return None
    h, a, day = raw.get('team1'), raw.get('team2'), raw.get('date')
    if not (isinstance(h, str) and h.strip() and isinstance(a, str)
            and a.strip() and isinstance(day, str)):
        return None
    try:
        d = date.fromisoformat(day)
    except ValueError:
        return None
    if h == a:
        return None
    zone = ZoneInfo(GITHUB_ZONES[code.split('.')[0]])
    time_value = str(raw.get('time') or '').strip()
    try:
        # Hora local del país. Nunca inferimos UTC de una hora sin zona.
        hr = datetime.strptime(time_value, '%H:%M').time() if time_value else None
    except ValueError:
        hr = None
    local = datetime.combine(d, hr or datetime.min.time(), tzinfo=zone)
    stamp = local.astimezone(timezone.utc)
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    gh, ga = _github_score(raw.get('score'))
    # Sin hora se exige fecha ya pasada; con hora, al menos 2 h transcurridas.
    can_be_final = (d < current.astimezone(zone).date()) if hr is None else (
        stamp + timedelta(hours=2) <= current)
    finished = gh is not None and ga is not None and can_be_final
    is_upcoming = (d > current.astimezone(zone).date()) if hr is None else (stamp > current)
    status = 'FT' if finished else 'NS' if is_upcoming else 'UNK'
    fid = hashlib.sha256(f'{code}|{season}|{day}|{h}|{a}'.encode()).hexdigest()[:20]
    return {
        'fixture': {'id': f'github:{fid}', 'date': stamp.isoformat(),
                    'time_unknown': hr is None, 'date_only': day,
                    'status': {'short': status}, 'source': 'github_openfootball'},
        'teams': {'home': {'id': _github_team_id(code, h), 'name': h},
                  'away': {'id': _github_team_id(code, a), 'name': a}},
        'league': {'id': f'github:{code}', 'code': code,
                   'name': league_name or GITHUB_LEAGUES.get(code, code), 'season': season},
        'goals': {'home': gh if finished else None, 'away': ga if finished else None},
    }


def github_football_season(code: str, season: int):
    """Lee únicamente ligas allowlist de JSON públicos CC0, sin credenciales."""
    if code not in GITHUB_LEAGUES:
        raise ProviderError('Liga GitHub no admitida.')
    season = int(season)
    if not 2010 <= season <= datetime.now(timezone.utc).year + 1:
        raise ProviderError('Temporada fuera del rango de esta fuente.')
    folder = f'{season}-{(season + 1) % 100:02d}'
    url = f'{GITHUB_FOOTBALL}/{folder}/{code}.json'
    try:
        payload = _get_json(url, source='GitHub OpenFootball')
    except ProviderError as exc:
        raise ProviderError(f'GitHub OpenFootball: no hay datos disponibles para {GITHUB_LEAGUES[code]} {folder}, o el repositorio no respondió.') from exc
    if not isinstance(payload, dict) or not isinstance(payload.get('matches'), list):
        raise ProviderError('GitHub OpenFootball: archivo sin una lista de partidos válida.')
    result = []
    for raw in payload['matches']:
        fixture = github_football_match(raw, code, season, league_name=payload.get('name'))
        if fixture:
            result.append(fixture)
    return result
