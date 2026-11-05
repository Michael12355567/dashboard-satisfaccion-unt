"""Fútbol Predictor Pro 2.2 — fuentes abiertas, predicción y backtest.

Ejecuta desde esta carpeta: python -m streamlit run app.py
"""
import os
import hashlib
import re
import unicodedata
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

# Importaciones de la misma versión: una mezcla de archivos produce ImportError.
try:
    from model import MARKETS, expected_goals, read_recent, score_probabilities, bet_assessment, parlay_assessment
    from backtest import walk_forward
    from providers import (
        LEAGUES, ProviderError, api_football, football_data_schedule, football_data_history,
        openliga_season, season_year, sportsdb_day, sportsdb_fixture, within_dates, local_day,
        GITHUB_LEAGUES, github_football_season,
    )
except ImportError as exc:
    st.set_page_config(page_title="Error de instalación — Fútbol Predictor Pro", page_icon="⚽")
    st.error("La instalación contiene archivos incompletos o de distintas versiones.")
    st.info("Actualiza juntos app.py, providers.py, model.py, backtest.py y requirements.txt "
            "en la RAÍZ del mismo repositorio de GitHub. Después, reinicia Streamlit Cloud.")
    st.code(f"Detalle de importación: {exc}", language="text")
    st.stop()

TZ = ZoneInfo("America/Lima")
COUPON_DATE = "2026-11-05"
PHOTO_COUPON = [
    ("AC Milan", "Ferencvaros", "home_win_and_first_half_goal", 1.57),
    ("Atalanta", "Kairat", "over25", 1.33),
    ("Benfica", "Lech Poznan", "home_win_and_over25", 1.33),
    ("Bayer Leverkusen", "Marseille", "home_over15", 1.29),
    ("Monaco", "Nordsjaelland", "home_win", 1.52),
]
PROVIDERS = {
    "github_openfootball": "🟢 GitHub OpenFootball — sin clave (CC0)",
    "openliga": "🟢 OpenLigaDB — sin clave",
    "football_data": "🔵 Football-Data.org — clave gratuita",
    "api_football": "🔵 API-Football — clave gratuita",
    "sportsdb": "📅 TheSportsDB — agenda pública limitada",
}

st.set_page_config(page_title="Fútbol Predictor Pro 2.2", page_icon="⚽", layout="wide", initial_sidebar_state="expanded")
st.markdown("""<style>
.block-container {max-width:1250px;padding-top:1.5rem}
.hero {padding:21px 24px;background:linear-gradient(110deg,#152d3c,#152238);border:1px solid #39576a;border-radius:16px;margin-bottom:14px}
.hero h1 {color:#f6faff;margin:0;font-size:2rem}
.hero p {color:#cad8e8;margin:8px 0 0}
[data-testid="stMetric"] {border:1px solid #334d64;background:#172839;padding:14px;border-radius:12px}
</style>""", unsafe_allow_html=True)
st.markdown('<div class="hero"><h1>⚽ Fútbol Predictor Pro 2.2</h1><p>GitHub CC0 · APIs gratuitas · Análisis Poisson · Cuotas y combinadas</p></div>', unsafe_allow_html=True)
st.caption("Pronósticos experimentales prepartido. Antes de confiar en un porcentaje, valida su tasa de acierto histórica; ninguna API garantiza resultados.")


@st.cache_data(ttl=3600, show_spinner=False)
def cached_openliga_season(league, season):
    return openliga_season(league, season)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_github_season(code, season):
    return github_football_season(code, season)


@st.cache_data(ttl=900, show_spinner=False)
def cached_api(endpoint, key, params_tuple):
    return api_football(endpoint, key, dict(params_tuple))


@st.cache_data(ttl=1800, show_spinner=False)
def cached_fd_schedule(start, end, key):
    return football_data_schedule(start, end, key)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_fd_history(team_id, key, cutoff):
    return football_data_history(team_id, key, cutoff)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_sportsdb(day):
    return sportsdb_day(day)


def api_query(endpoint, key, **params):
    return cached_api(endpoint, key, tuple(sorted(params.items())))


def load_schedule(provider, start, end, key, selected_leagues):
    if provider == "github_openfootball":
        results, errors = [], []
        for league in selected_leagues:
            for year in range(season_year(start), season_year(end) + 1):
                try:
                    results.extend(cached_github_season(league, year))
                except ProviderError as exc:
                    errors.append(str(exc))
        if errors:
            st.warning("Algunas ligas/temporadas públicas no pudieron descargarse:\n\n" +
                       "\n\n".join(errors[:5]))
        if not results and errors:
            raise ProviderError("No se encontraron archivos GitHub de las ligas/temporadas seleccionadas.")
        return within_dates(results, start, end)
    if provider == "openliga":
        result = []
        years = range(season_year(start), season_year(end) + 1)
        for league in selected_leagues:
            for year in years:
                result.extend(cached_openliga_season(league, year))
        return within_dates(result, start, end)
    if provider == "football_data":
        return cached_fd_schedule(start, end, key)
    if provider == "api_football":
        # Consulta por días con zona peruana, evitando asumir que fecha UTC = fecha local.
        first, last = datetime.fromisoformat(start).date(), datetime.fromisoformat(end).date()
        all_matches = []
        for i in range((last - first).days + 1):
            day = (first + timedelta(days=i)).isoformat()
            all_matches.extend(api_query("fixtures", key, date=day, timezone="America/Lima"))
        return within_dates(all_matches, start, end)
    if provider == "sportsdb":
        first, last = datetime.fromisoformat(start).date(), datetime.fromisoformat(end).date()
        all_matches = []
        # TheSportsDB gratuito devuelve hasta 3 eventos por día: NO es una agenda completa.
        for i in range((last - first).days + 1):
            day = (first + timedelta(days=i)).isoformat()
            all_matches.extend(x for event in cached_sportsdb(day)
                               if (x := sportsdb_fixture(event)) is not None)
        unique = {str((m.get("fixture") or {}).get("id")): m for m in all_matches}
        return within_dates(list(unique.values()), start, end)
    raise ProviderError("Proveedor desconocido.")


def fixture_label(f):
    fixture, teams, league = f.get("fixture") or {}, f.get("teams") or {}, f.get("league") or {}
    home, away = teams.get("home") or {}, teams.get("away") or {}
    try:
        stamp = datetime.fromisoformat(fixture["date"].replace("Z", "+00:00"))
        clock = stamp.astimezone(TZ).strftime("%d/%m %H:%M")
        if fixture.get("time_unknown"):
            clock = datetime.fromisoformat(fixture["date_only"]).strftime("%d/%m") + " (hora no publicada)"
    except (KeyError, ValueError):
        clock = "Hora por confirmar"
    return f"{home.get('name', 'Local')} vs {away.get('name', 'Visitante')} · {clock} · {league.get('name', 'Liga')}"


def fixture_status(f):
    return ((f.get("fixture") or {}).get("status") or {}).get("short")


def recent_for(f, provider, key):
    h = ((f.get("teams") or {}).get("home") or {}).get("id")
    a = ((f.get("teams") or {}).get("away") or {}).get("id")
    cutoff = (f.get("fixture") or {}).get("date")
    if not h or not a or not cutoff:
        raise ValueError("Faltan identificadores de equipos o fecha del encuentro.")
    if provider == "github_openfootball":
        code = (f.get("league") or {}).get("code")
        season = int((f.get("league") or {}).get("season"))
        history = cached_github_season(code, season) + cached_github_season(code, season - 1)
        # Datos sin hora exacta: nunca permitir resultados del mismo día.
        if (f.get('fixture') or {}).get('time_unknown'):
            day = local_day(f)
            history = [row for row in history if local_day(row) and local_day(row) < day]
        return read_recent(history, h, cutoff), read_recent(history, a, cutoff)
    if provider == "openliga":
        league = (f.get("league") or {}).get("code")
        season = (f.get("league") or {}).get("season")
        if not season:
            season = season_year(local_day(f).isoformat())
        history = cached_openliga_season(league, int(season)) + cached_openliga_season(league, int(season) - 1)
        return read_recent(history, h, cutoff), read_recent(history, a, cutoff)
    if provider == "football_data":
        home = cached_fd_history(h, key, cutoff)
        away = cached_fd_history(a, key, cutoff)
        return read_recent(home, h, cutoff), read_recent(away, a, cutoff)
    if provider == "api_football":
        home = api_query("fixtures", key, team=h, last=40, timezone="America/Lima")
        away = api_query("fixtures", key, team=a, last=40, timezone="America/Lima")
        return read_recent(home, h, cutoff), read_recent(away, a, cutoff)
    raise ValueError("La versión pública de TheSportsDB no proporciona historial suficiente para este modelo.")


def analyze_fixture(f, provider, key):
    from datetime import timezone
    kickoff = datetime.fromisoformat(f['fixture']['date'].replace('Z', '+00:00'))
    if f['fixture'].get('time_unknown'):
        if local_day(f) <= datetime.now(TZ).date():
            raise ValueError('Este partido no tiene hora confirmada y ya es su fecha. Consulta otra fuente oficial.')
    elif kickoff <= datetime.now(timezone.utc):
        raise ValueError('El partido ya empezó según la fecha registrada. Actualiza la agenda.')
    if fixture_status(f) != "NS":
        raise ValueError("El partido no está pendiente. El modelo analiza solo partidos previos al inicio.")
    if not (f.get("fixture") or {}).get("id"):
        raise ValueError("No hay identificador de partido.")
    home, away = recent_for(f, provider, key)
    lh, la = expected_goals(home, away)
    return {"fixture_id": (f["fixture"]["id"]), "label": fixture_label(f),
            "home": home, "away": away, "lambda_home": lh, "lambda_away": la,
            "probabilities": score_probabilities(lh, la), "source": provider}


def pct(p):
    return f"{100*p:.1f}%"


def market_table(probs):
    return pd.DataFrame([{"Mercado": MARKETS[key], "Probabilidad estimada": pct(p),
                          "Cuota justa teórica": round(1/p, 2) if p else None}
                         for key, p in probs.items()])


def clean(value):
    value = unicodedata.normalize("NFKD", (value or "").lower())
    return re.sub("[^a-z0-9]", "", "".join(c for c in value if not unicodedata.combining(c)))


def short_team(value):
    name = clean(value)
    for sample in ("ferencvaros", "kairat", "lechpoznan", "marseille", "leverkusen", "nordsjaelland", "benfica", "monaco", "atalanta"):
        if sample[:5] in name:
            return sample
    if "milan" in name and "inter" not in name:
        return "milan"
    return name


def match_photo_fixture(fixtures, home, away):
    for f in fixtures:
        teams = f.get("teams") or {}
        h = short_team((teams.get("home") or {}).get("name"))
        a = short_team((teams.get("away") or {}).get("name"))
        if h == short_team(home) and a == short_team(away):
            return f
    return None


if "slip" not in st.session_state:
    st.session_state.slip = []

with st.sidebar:
    st.subheader("Datos deportivos")
    provider = st.selectbox("Fuente de partidos", options=list(PROVIDERS),
                            format_func=lambda source: PROVIDERS[source])
    if provider == "github_openfootball":
        selected_leagues = st.multiselect("Ligas europeas en GitHub", options=list(GITHUB_LEAGUES),
                                         default=['en.1', 'es.1', 'it.1', 'de.1', 'fr.1'],
                                         format_func=lambda x: GITHUB_LEAGUES[x])
        key = ""
        st.caption("Datos CC0 sin registro ni tarjeta. Puede haber ligas sin temporada, horarios no publicados o resultados desactualizados. No son datos en vivo.")
        st.link_button('Ver repositorio de origen', 'https://github.com/openfootball/football.json', use_container_width=True)
    elif provider == "openliga":
        selected_leagues = st.multiselect("Ligas disponibles", options=list(LEAGUES),
                                         default=["bl1", "bl2"], format_func=lambda x: LEAGUES[x])
        st.caption("No requiere cuenta ni clave. Incluye Bundesliga y otras divisiones alemanas seleccionadas.")
        key = ""
    elif provider == "football_data":
        selected_leagues = []
        key = st.text_input("Clave de Football-Data.org", type="password",
                            value=os.environ.get("FOOTBALL_DATA_TOKEN", ""),
                            help="Crea una clave gratuita en football-data.org/client/register")
        st.link_button("Obtener clave gratuita", "https://www.football-data.org/client/register", use_container_width=True)
        st.caption("Plan gratuito: 12 competiciones y 10 consultas/minuto; resultados en vivo con demora.")
    elif provider == "api_football":
        selected_leagues = []
        key = st.text_input("Clave de API-Football", type="password",
                            value=os.environ.get("APISPORTS_KEY", ""))
        st.link_button("Obtener clave gratuita", "https://dashboard.api-football.com/", use_container_width=True)
        st.caption("100 consultas/día en el plan gratuito, con restricciones de temporadas y cobertura.")
    else:
        selected_leagues, key = [], ""
        st.caption("Solo agenda orientativa: la API pública devuelve muestras limitadas de resultados. No permite pronósticos fiables con este modelo.")
    chosen_day = st.date_input("Desde la fecha (hora de Perú)", value=datetime.now(TZ).date(), format="DD/MM/YYYY")
    range_mode = st.selectbox("Consultar", options=["Próximos 7 días", "Solo el día seleccionado"])
    start = chosen_day.isoformat()
    end = (chosen_day + timedelta(days=6)).isoformat() if range_mode == "Próximos 7 días" else start
    st.caption(f"Intervalo consultado: {start} a {end} (hora de Perú)")
    load = st.button("🔄 Cargar partidos reales", type="primary", use_container_width=True)
    st.divider()
    st.caption("Usamos caché para ahorrar peticiones. Las claves no se exportan en los archivos CSV.")

if "fixtures" not in st.session_state:
    st.session_state.fixtures = []
if "loaded_context" not in st.session_state:
    st.session_state.loaded_context = None
context = (provider, start, end, tuple(selected_leagues), hashlib.sha256(key.encode()).hexdigest()[:14])
if load:
    if provider in ("football_data", "api_football") and not key.strip():
        st.warning("Esta fuente necesita una clave gratuita. También puedes elegir OpenLigaDB para empezar sin ninguna clave.")
    elif provider in ("openliga", "github_openfootball") and not selected_leagues:
        st.warning("Selecciona al menos una liga del proveedor elegido.")
    else:
        try:
            with st.spinner("Descargando y verificando los encuentros..."):
                matches = load_schedule(provider, start, end, key, selected_leagues)
            st.session_state.fixtures = matches
            st.session_state.loaded_context = context
            st.session_state.active_analysis = None
            if matches:
                st.success(f"Se encontraron {len(matches)} encuentros entre {start} y {end}.")
            else:
                st.info("La fuente no devolvió encuentros para estas fechas y ligas. Prueba otra fecha o proveedor.")
        except (ProviderError, ValueError) as exc:
            st.error(str(exc))
            st.session_state.fixtures = []
            st.session_state.loaded_context = None

fixtures = st.session_state.fixtures if st.session_state.loaded_context == context else []
pre_fixtures = [f for f in fixtures if (f.get("fixture") or {}).get("id") and fixture_status(f) in ("NS", "TBD")]
label_map = {f"{fixture_label(f)} [#{(f.get('fixture') or {}).get('id')}]": f for f in pre_fixtures}

agenda_tab, analysis_tab, coupon_tab, backtest_tab, manual_tab = st.tabs([
    "📅 Partidos", "📊 Predicción", "🧾 Mi combinada", "🔎 Validación histórica", "🧮 Simulador y metodología"
])

with agenda_tab:
    st.subheader("Calendario de encuentros")
    if fixtures:
        rows = []
        for f in fixtures:
            t = f.get("teams") or {}
            g = f.get("goals") or {}
            rows.append({"Fecha Perú": fixture_label(f).split(" · ")[1],
                         "Local": (t.get("home") or {}).get("name", ""),
                         "Visitante": (t.get("away") or {}).get("name", ""),
                         "Liga": (f.get("league") or {}).get("name", ""),
                         "Estado": "Finalizado" if fixture_status(f) == "FT" else
                                   "Pendiente" if fixture_status(f) in ("NS", "TBD") else "En curso/otro",
                         "Marcador": f"{g['home']}-{g['away']}" if g.get("home") is not None and g.get("away") is not None else "—"})
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        st.download_button("⬇️ Descargar calendario CSV", pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig"),
                           "calendario_futbol.csv", "text/csv")
        st.caption("Fuente: " + PROVIDERS[provider] + ". Algunos horarios son provisionales o no están publicados.")
        if provider == "sportsdb":
            st.warning("TheSportsDB gratuito solo incluye una muestra de partidos y puede omitir encuentros.")
        elif provider == 'github_openfootball':
            st.warning("GitHub OpenFootball no es una fuente en vivo: comprueba los horarios/resultados en fuentes oficiales. Los registros sin hora se muestran sin una hora inventada.")
    else:
        st.info("Selecciona una fuente y pulsa «Cargar partidos reales». GitHub OpenFootball y OpenLigaDB funcionan sin clave.")

with analysis_tab:
    st.subheader("Pronóstico probabilístico antes del partido")
    if provider == "sportsdb":
        st.info("Esta agenda pública carece de suficiente historial de equipos. Elige GitHub OpenFootball, OpenLigaDB u otra fuente con historial suficiente.")
    elif label_map:
        selection = st.selectbox("Selecciona un partido pendiente", options=list(label_map))
        f = label_map[selection]
        fid = (f.get("fixture") or {}).get("id")
        analysis_key = (provider, str(fid), start, end)
        if st.button("📈 Estimar probabilidades con datos reales", type="primary"):
            try:
                with st.spinner("Revisando resultados históricos previos al encuentro..."):
                    r = analyze_fixture(f, provider, key)
                st.session_state.active_analysis = {"key": analysis_key, "result": r}
            except (ProviderError, ValueError) as exc:
                st.session_state.active_analysis = None
                st.warning(f"Pronóstico no disponible: {exc}")
        cached = st.session_state.get("active_analysis")
        if cached and cached.get("key") == analysis_key:
            r = cached["result"]
            st.markdown("#### " + r["label"])
            c1, c2, c3, c4, c5 = st.columns(5)
            c1.metric("Victoria local", pct(r["probabilities"]["home_win"]))
            c2.metric("Empate", pct(r["probabilities"]["draw"]))
            c3.metric("Victoria visitante", pct(r["probabilities"]["away_win"]))
            c4.metric("Goles esperados local", f"{r['lambda_home']:.2f}")
            c5.metric("Goles esperados visita", f"{r['lambda_away']:.2f}")
            highest = max((r['probabilities'][x], x) for x in ('home_win', 'draw', 'away_win'))
            if highest[0] < 0.60:
                st.info("La probabilidad 1/X/2 más alta es inferior al 60 %. El modelo no identifica un favorito claro: es razonable no elegir ningún resultado.")
            st.warning("Probabilidades preliminares, NO calibradas. Un porcentaje alto no es un acierto seguro; revisa la pestaña Validación histórica.")
            st.dataframe(market_table(r["probabilities"]), hide_index=True, use_container_width=True)
            st.caption(f"Historial válido: {len(r['home'])} partidos local y {len(r['away'])} visitante. "
                       "Los goles esperados son cálculos del modelo, NO xG observados.")
            if provider == "api_football":
                with st.expander("Comparar con pronóstico del proveedor (opcional)"):
                    if st.button("Consultar predicción API-Football"):
                        try:
                            external = api_query("predictions", key, fixture=fid)
                            if external:
                                pred = (external[0].get("predictions") or {})
                                perc = pred.get("percent") or {}
                                st.write({"Local": perc.get("home"), "Empate": perc.get("draw"),
                                          "Visita": perc.get("away"), "Comentario": pred.get("advice")})
                            else:
                                st.info("No hay pronóstico adicional disponible en el proveedor.")
                        except ProviderError as exc:
                            st.warning(str(exc))
            st.divider()
            st.markdown("#### Analizar una cuota introducida por ti")
            market = st.selectbox("Mercado", options=list(MARKETS), format_func=lambda k: MARKETS[k])
            offered = st.number_input("Cuota decimal", min_value=1.01, max_value=500.0,
                                      value=1.80, step=0.01, format="%.2f")
            assessment = bet_assessment(r["probabilities"][market], offered)
            ca, cb, cc = st.columns(3)
            ca.metric("Probabilidad del modelo", pct(assessment["prob"]))
            cb.metric("Implícita en la cuota", pct(assessment["implied"]))
            cc.metric("Diferencia (puntos)", f"{(assessment['prob'] - assessment['implied'])*100:+.1f}")
            st.caption("Una diferencia positiva NO demuestra rentabilidad: no se ha comprobado la calibración del modelo.")
            if st.button("➕ Agregar partido a mi combinada"):
                row = {"fixture_id": f"{provider}:{fid}", "label": r["label"],
                       "market": market, "odds": offered, "prob": r["probabilities"][market]}
                st.session_state.slip = [x for x in st.session_state.slip if x["fixture_id"] != row["fixture_id"]] + [row]
                st.success("Selección agregada. Se mantiene una selección por partido.")
    elif fixtures:
        st.info("No hay partidos pendientes entre los encuentros obtenidos; solo se analizan encuentros antes de comenzar.")
    else:
        st.info("Carga encuentros reales desde la barra lateral para elegir uno.")

with coupon_tab:
    st.subheader("Combinadas y comparación de cuotas")
    st.caption("Puedes analizar selecciones añadidas desde la pestaña Predicción.")
    with st.expander("Cinco partidos de la captura del 05/11/2026"):
        for h, a, m, o in PHOTO_COUPON:
            st.write(f"**{h} vs {a}** · {MARKETS[m]} · cuota {o:.2f}")
        st.caption("Los símbolos promocionales de casas de apuestas (+2, SC) NO equivalen a los mercados normales de este modelo.")
        if st.button("Importar y analizar estas cinco selecciones"):
            if not fixtures or not (start <= COUPON_DATE <= end):
                st.warning("Primero consulta la fecha 05/11/2026 en la agenda del proveedor adecuado.")
            elif provider == "sportsdb":
                st.warning("La agenda gratuita de TheSportsDB no proporciona historial suficiente para esta combinada.")
            else:
                found, missing = [], []
                for h, a, m, o in PHOTO_COUPON:
                    f = match_photo_fixture(fixtures, h, a)
                    if f is None:
                        missing.append(f"{h} vs {a}: no aparece en la fuente seleccionada")
                        continue
                    try:
                        r = analyze_fixture(f, provider, key)
                        found.append({"fixture_id": f"{provider}:{r['fixture_id']}", "label": r["label"],
                                      "market": m, "odds": o, "prob": r["probabilities"][m]})
                    except (ProviderError, ValueError) as exc:
                        missing.append(f"{h} vs {a}: {exc}")
                st.session_state.slip = found
                if missing:
                    st.warning("Partidos no calculables:\n\n" + "\n\n".join(missing))
                if found:
                    st.success(f"Calculados {len(found)} de 5. Nunca se completan partidos sin datos.")
    slip = st.session_state.slip
    if slip:
        table = pd.DataFrame([{"Partido": x["label"].split(" · ")[0],
                               "Mercado": MARKETS[x["market"]], "Cuota": f"{x['odds']:.2f}",
                               "Prob. estimada": pct(x["prob"])} for x in slip])
        st.dataframe(table, hide_index=True, use_container_width=True)
        result = parlay_assessment([x["prob"] for x in slip], [x["odds"] for x in slip])
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Cuota total", f"{result['odds']:.2f}")
        c2.metric("Acierto estimado", pct(result["prob"]))
        c3.metric("Riesgo de fallo", pct(1 - result["prob"]))
        c4.metric("Implícita en cuota", pct(result["implied"]))
        st.write(f"Cuota justa **teórica**: {result['fair_odds']:.2f}. Valor esperado estimado por unidad: {result['expected_roi']:+.2f}.")
        st.warning("La probabilidad combinada supone independencia entre partidos, lo cual puede no cumplirse. No constituye una recomendación de apuesta.")
        c1, c2 = st.columns(2)
        c1.download_button("⬇️ Descargar análisis CSV", table.to_csv(index=False).encode("utf-8-sig"),
                           "analisis_combinada.csv", "text/csv")
        if c2.button("🗑️ Vaciar combinada"):
            st.session_state.slip = []
            st.rerun()
    else:
        st.info("Todavía no tienes selecciones calculadas.")

with backtest_tab:
    st.subheader("Validación histórica sin usar información futura")
    st.markdown("""Este módulo descarga **resultados terminados** de GitHub OpenFootball u OpenLigaDB, evalúa cada partido con
    la información disponible *antes* del inicio y compara el pronóstico 1/X/2 con el resultado.
    No prueba rentabilidad y no mide directamente mercados de goles ni combinadas.""")
    st.caption("Los dos proveedores son gratuitos y no requieren clave. GitHub puede tener resultados desactualizados; valida su calidad antes de confiar en métricas.")
    bcol0, bcol1, bcol2, bcol3 = st.columns(4)
    with bcol0:
        b_source = st.selectbox('Proveedor de historial', ['github_openfootball', 'openliga'],
                                format_func=lambda x: PROVIDERS[x], key='bt_source')
    b_leagues = GITHUB_LEAGUES if b_source == 'github_openfootball' else LEAGUES
    b_history_fetch = cached_github_season if b_source == 'github_openfootball' else cached_openliga_season
    with bcol1:
        b_league = st.selectbox("Liga a evaluar", list(b_leagues), format_func=lambda x: b_leagues[x], key="bt_league_" + b_source)
    with bcol2:
        b_season = st.number_input("Temporada a evaluar", min_value=2018, max_value=datetime.now(TZ).year,
                                   value=min(2025, datetime.now(TZ).year), step=1, key="bt_season")
    with bcol3:
        b_threshold = st.slider("Filtro de confianza del modelo", .50, .95, .80, .05,
                                help="Se usa para medir aciertos históricos en las predicciones con esa confianza, NO garantiza futuros aciertos.")
    if st.button("🧪 Evaluar resultados históricos", type="primary"):
        try:
            with st.spinner("Calculando predicciones retrospectivas por orden cronológico..."):
                # Una temporada previa se usa como entrenamiento de arranque.
                past = b_history_fetch(b_league, int(b_season) - 1)
                season = b_history_fetch(b_league, int(b_season))
                if not season:
                    raise ProviderError("No hay resultados disponibles de la temporada solicitada.")
                all_rows = past + season
                first_dt = min((f['fixture']['date'] for f in season if fixture_status(f) == 'FT'), default=None)
                if first_dt is None:
                    raise ProviderError("La temporada elegida no tiene partidos finalizados.")
                evaluated = walk_forward(all_rows, threshold=b_threshold)
                # El periodo comprobado es solo la temporada elegida; la anterior da historial inicial.
                # Una fecha de inicio precisa permite excluir calentamiento anterior, incluso si se repiten IDs.
                target_date = datetime.fromisoformat(first_dt.replace('Z', '+00:00')).date().isoformat()
                eval_rows = [r for r in evaluated['rows'] if r['fecha'] >= target_date]
                # Recalcular las métricas usando solo los partidos del periodo evaluado.
                from backtest import metrics_from_rows
                report = metrics_from_rows(eval_rows, b_threshold)
                st.session_state.backtest_result = {'source': b_source, 'league': b_league, 'season': int(b_season), 'report': report}
        except (ProviderError, ValueError, KeyError) as err:
            st.session_state.backtest_result = None
            st.error(f"No se pudo completar la evaluación: {err}")
    bt_state = st.session_state.get('backtest_result')
    if bt_state:
        report = bt_state['report']
        score = report['summary']
        if score and score['n']:
            st.caption(f"Liga {(GITHUB_LEAGUES if bt_state['source'] == 'github_openfootball' else LEAGUES)[bt_state['league']]} · temporada {bt_state['season']} · pronósticos efectuados: {score['n']}")
            x1, x2, x3, x4 = st.columns(4)
            x1.metric("Pronósticos evaluados", str(score['n']))
            x2.metric("Acierto general 1/X/2", pct(score['accuracy']))
            x3.metric("Brier (menor es mejor)", f"{score['brier']:.3f}")
            x4.metric("Referencia: siempre local", pct(score['always_home_accuracy']))
            n_high = score['high_confidence_n']
            if n_high:
                st.write(f"De **{n_high}** predicciones con confianza estimada de al menos "
                         f"**{pct(score['threshold'])}**, se acertaron **{pct(score['high_confidence_accuracy'])}**.")
                if n_high < 50:
                    st.warning("Menos de 50 casos en este grupo: el porcentaje de aciertos es demasiado inestable para confiar en él.")
                else:
                    st.info("Son aciertos históricos, no una promesa de que se repitan.")
            else:
                st.warning("El modelo no produjo predicciones que superaran ese umbral. No se debe forzar una selección.")
            if report['bins']:
                st.markdown("#### ¿Los porcentajes del modelo coincidieron con lo que realmente ocurrió?")
                tab = pd.DataFrame(report['bins'])
                tab['Confianza media'] = tab['Confianza media'].map(pct)
                tab['Aciertos observados'] = tab['Aciertos observados'].map(pct)
                st.dataframe(tab, hide_index=True, use_container_width=True)
            results = pd.DataFrame(report['rows'])
            st.download_button("⬇️ Descargar validación por partido (CSV)",
                               results.to_csv(index=False).encode('utf-8-sig'),
                               f"backtest_{bt_state['league']}_{bt_state['season']}.csv", "text/csv")
            st.caption("Sin cuotas históricas no se puede calcular retorno económico. La precisión 1/X/2 tampoco valida mercados de goles.")
        else:
            st.info("Todavía no hay suficientes encuentros con historial anterior para evaluar esta temporada.")
    else:
        st.info("Pulsa «Evaluar resultados históricos» para obtener métricas verdaderas, no porcentajes fabricados.")

with manual_tab:
    st.subheader("Simulación — solo valores hipotéticos")
    st.warning("No uses los valores del simulador como datos observados ni predicciones de un partido real.")
    c1, c2 = st.columns(2)
    with c1:
        lh = st.number_input("Hipótesis de goles local", 0.2, 4.0, 1.5, 0.1)
    with c2:
        la = st.number_input("Hipótesis de goles visitante", 0.2, 4.0, 1.1, 0.1)
    scenario = score_probabilities(lh, la)
    c1, c2, c3 = st.columns(3)
    c1.metric("1", pct(scenario["home_win"]))
    c2.metric("X", pct(scenario["draw"]))
    c3.metric("2", pct(scenario["away_win"]))
    st.dataframe(market_table(scenario), hide_index=True, use_container_width=True)
    with st.expander("Explicación del modelo y limitaciones"):
        st.markdown("""
- Se requieren al menos 5 encuentros finalizados **de cada equipo**, anteriores al partido analizado.
- Se ponderan los resultados recientes y la localía; se utilizan parámetros suavizados de goles a favor y en contra.
- Una matriz Poisson independiente estima los mercados 1/X/2, doble oportunidad, goles y combinaciones dependientes **dentro del partido**.
- Para gol en primer tiempo se usa un supuesto ilustrativo de 46 % de los goles; no es una tasa comprobada para cada liga.
- La pestaña «Validación histórica» permite medir aciertos **1/X/2** con datos reales, pero las estimaciones individuales NO están calibradas automáticamente. No se consideran alineaciones, lesiones, clima, fuerza de rival ni promociones del operador.
- Una combinada entre partidos distintos se aproxima multiplicando probabilidades, lo cual puede fallar si los encuentros están correlacionados.
        """)
    st.caption("Documentación: github.com/openfootball/football.json · api.openligadb.de · football-data.org/documentation · api-football.com/documentation_v3 · thesportsdb.com/docs/api · Consulta FUENTES_API.md")
