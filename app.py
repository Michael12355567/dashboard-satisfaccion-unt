"""Fútbol Predictor Pro — Streamlit, API-Football y modelo probabilístico abierto.
Ejecutar: python -m streamlit run app.py
"""
import os
import re
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from model import MARKETS, expected_goals, read_recent, score_probabilities, bet_assessment, parlay_assessment
from providers import ProviderError, football_api, sportsdb_day

TIMEZONE = ZoneInfo('America/Lima')
COUPON_DATE = '2026-11-05'
PHOTO_COUPON = [
    ('AC Milan', 'Ferencvaros', 'home_win_and_first_half_goal', 1.57),
    ('Atalanta', 'Kairat', 'over25', 1.33),
    ('Benfica', 'Lech Poznan', 'home_win_and_over25', 1.33),
    ('Bayer Leverkusen', 'Marseille', 'home_over15', 1.29),
    ('Monaco', 'Nordsjaelland', 'home_win', 1.52),
]

st.set_page_config(page_title='Fútbol Predictor Pro', page_icon='⚽', layout='wide', initial_sidebar_state='expanded')
st.markdown('''<style>
.block-container{max-width:1260px;padding-top:1.45rem}
[data-testid="stMetric"]{background:#17243b;border:1px solid #2c405c;padding:15px;border-radius:13px}
[data-testid="stMetricLabel"]{font-size:.90rem}
.hero{padding:18px 22px;border:1px solid #2b5162;border-radius:16px;background:linear-gradient(125deg,#102838,#111a31)}
.hero h1{margin:0;font-size:2.0rem;color:#f6faff}
.hero p{margin:8px 0 0;color:#b4c5da}
.note{font-size:.91rem;color:#9eabc1}
</style>''', unsafe_allow_html=True)
st.markdown('''<div class="hero"><h1>⚽ Fútbol Predictor Pro</h1>
<p>Datos reales cuando la API está disponible · Poisson · mercados combinados · comparación con cuotas</p></div>''', unsafe_allow_html=True)
st.caption('Herramienta analítica. Las probabilidades son estimaciones no calibradas, no promesas de acierto. No realiza apuestas.')

@st.cache_data(ttl=900, show_spinner=False)
def cached_api(endpoint, api_key, params_tuple):
    return football_api(endpoint, api_key, dict(params_tuple))

@st.cache_data(ttl=3600, show_spinner=False)
def cached_public_agenda(day):
    return sportsdb_day(day)


def query(endpoint, key, **params):
    return cached_api(endpoint, key, tuple(sorted(params.items())))


def clean(value):
    value = unicodedata.normalize('NFKD', value.lower())
    value = ''.join(c for c in value if not unicodedata.combining(c))
    return re.sub('[^a-z0-9]', '', value)


def short_team(value):
    s=clean(value)
    if 'ferenc' in s:return 'ferencvaros'
    if 'kairat' in s:return 'kairat'
    if 'lech' in s:return 'lechpoznan'
    if 'marseille' in s:return 'marseille'
    if 'leverkusen' in s:return 'leverkusen'
    if 'nords' in s:return 'nordsjaelland'
    if 'benfica' in s:return 'benfica'
    if 'monaco' in s:return 'monaco'
    if 'atalanta' in s:return 'atalanta'
    if 'milan' in s and 'inter' not in s:return 'milan'
    return s


def match_photo_fixture(fixtures, home, away):
    for f in fixtures:
        teams=f.get('teams') or {}
        h=short_team((teams.get('home') or {}).get('name') or '')
        a=short_team((teams.get('away') or {}).get('name') or '')
        if h==short_team(home) and a==short_team(away):return f
    return None


def kickoff(fixture):
    return (fixture.get('fixture') or {}).get('date') or ''


def fixture_label(f):
    home=(f.get('teams') or {}).get('home') or {}
    away=(f.get('teams') or {}).get('away') or {}
    fixture=f.get('fixture') or {}
    league=f.get('league') or {}
    try: clock=datetime.fromisoformat(fixture['date'].replace('Z','+00:00')).astimezone(TIMEZONE).strftime('%H:%M')
    except (KeyError,ValueError): clock='--:--'
    return f"{home.get('name','Local')} vs {away.get('name','Visitante')} · {clock} · {league.get('name','Liga')}"


def analyze_fixture(f, key):
    fid=(f.get('fixture') or {}).get('id')
    if not fid: raise ValueError('El partido no tiene un identificador válido.')
    status=((f.get('fixture') or {}).get('status') or {}).get('short')
    if status not in ('NS','TBD','PST'):
        raise ValueError('Este partido ya ha comenzado o finalizado. El modelo es solo prepartido.')
    h=((f.get('teams') or {}).get('home') or {}).get('id')
    a=((f.get('teams') or {}).get('away') or {}).get('id')
    if not h or not a:raise ValueError('No hay IDs de ambos equipos.')
    if not kickoff(f):raise ValueError('No consta la fecha de inicio del encuentro.')
    home_history=query('fixtures',key,team=h,last=20,timezone='America/Lima')
    away_history=query('fixtures',key,team=a,last=20,timezone='America/Lima')
    home_records=read_recent(home_history,h,kickoff(f))
    away_records=read_recent(away_history,a,kickoff(f))
    lh,la=expected_goals(home_records,away_records)
    return {'fixture_id':fid,'label':fixture_label(f),'home':home_records,
            'away':away_records,'lambda_home':lh,'lambda_away':la,
            'probabilities':score_probabilities(lh,la)}


def pct(p):return f'{p*100:.1f}%'


def market_table(probabilities):
    return pd.DataFrame([
        {'Mercado':MARKETS[k], 'Probabilidad estimada':pct(p),
         'Cuota justa teórica':round(1/p,2) if p else None}
        for k,p in probabilities.items()
    ])

if 'slip' not in st.session_state:st.session_state.slip=[]

with st.sidebar:
    st.subheader('Conexión y partidos')
    default_key=os.environ.get('APISPORTS_KEY','')
    api_key=st.text_input('API key de API-Football',value=default_key,type='password',
                          help='Clave de tu propia cuenta de API-Football. No se incluye ninguna clave privada.')
    day=st.date_input('Fecha de los partidos', value=datetime.now(TIMEZONE).date(),format='DD/MM/YYYY')
    day_str=day.isoformat()
    load=st.button('🔄 Consultar partidos por API',use_container_width=True)
    st.caption('Plan gratuito de API-Football: actualmente 100 solicitudes/día. La cobertura y temporadas son limitadas.')
    st.link_button('Conseguir API key gratuita', 'https://dashboard.api-football.com/', use_container_width=True)
    st.divider()
    st.caption('Hora de Perú · Se almacenan temporalmente resultados de consultas para ahorrar solicitudes. Ninguna clave va al boleto descargado.')

if 'fixtures' not in st.session_state:st.session_state.fixtures=[]
if 'loaded_date' not in st.session_state:st.session_state.loaded_date=None
if load:
    if not api_key:
        st.warning('Para analizar datos reales con API-Football, primero ingresa tu propia API key. Puedes usar el modo público limitado de la pestaña Agenda.')
    else:
        try:
            with st.spinner('Consultando los encuentros reales...'):
                records=query('fixtures',api_key,date=day_str,timezone='America/Lima')
            st.session_state.fixtures=records
            st.session_state.loaded_date=day_str
            st.success(f'Consulta completada: {len(records)} partidos devueltos para {day_str}.')
        except ProviderError as exc:
            st.error(f'API-Football: {exc}')
            st.session_state.fixtures=[]
            st.session_state.loaded_date=None

fixtures=st.session_state.fixtures if st.session_state.loaded_date==day_str else []
# Filtra partidos sin IDs; evita analizar partidos completados o en vivo.
pre_fixtures=[f for f in fixtures if (f.get('fixture') or {}).get('id') and
              ((f.get('fixture') or {}).get('status') or {}).get('short') in ('NS','TBD','PST')]
label_map={f"{fixture_label(f)} [#{(f.get('fixture') or {}).get('id')}]":f for f in pre_fixtures}

agenda_tab, analysis_tab, coupon_tab, manual_tab = st.tabs(
    ['📅 Agenda del día','📊 Predicción por partido','🧾 Mi combinada','🧮 Simulador / metodología'])

with agenda_tab:
    st.subheader('Partidos consultados')
    if fixtures:
        lines=[]
        for f in fixtures:
            home=((f.get('teams') or {}).get('home') or {}).get('name','')
            away=((f.get('teams') or {}).get('away') or {}).get('name','')
            lines.append({'Partido':f'{home} vs {away}',
                          'Competición':(f.get('league') or {}).get('name',''),
                          'Estado':((f.get('fixture') or {}).get('status') or {}).get('short',''),
                          'Hora Perú':fixture_label(f).split(' · ')[1]})
        st.dataframe(pd.DataFrame(lines),hide_index=True,use_container_width=True)
        st.caption(f'Fuente: API-Football · {day_str}. Los encuentros finalizados se muestran para seguimiento, pero no se pronostican.')
    else:
        st.info('Ingresa tu API key y pulsa «Consultar partidos por API» para ver los encuentros disponibles.')
    with st.expander('Agenda pública gratuita (TheSportsDB, sin clave personal)'):
        st.caption('Su plan gratuito devuelve muy pocos encuentros y no proporciona historial suficiente para estimaciones rigurosas. No es una agenda exhaustiva.')
        if st.button('Consultar agenda pública',key='free_day'):
            try:
                with st.spinner('Consultando agenda limitada...'):
                    events=cached_public_agenda(day_str)
                if events:
                    st.dataframe(pd.DataFrame([{'Partido':f"{e.get('strHomeTeam','')} vs {e.get('strAwayTeam','')}",
                            'Competición':e.get('strLeague',''), 'Fecha UTC':e.get('strTimestamp','')}
                            for e in events]),hide_index=True,use_container_width=True)
                else:st.info('La API pública no devolvió encuentros para esta fecha.')
            except ProviderError as exc:st.error(str(exc))

with analysis_tab:
    st.subheader('Pronóstico para un partido')
    if not label_map:
        st.info('Primero consulta una fecha y selecciona un partido que todavía no haya comenzado.')
    else:
        selected_label=st.selectbox('Partido prepartido',options=list(label_map.keys()))
        f=label_map[selected_label]
        if st.button('Calcular probabilidades',type='primary',key='analyze'):
            try:
                with st.spinner('Cargando hasta 20 resultados previos por equipo y calculando la matriz de marcadores...'):
                    st.session_state.single_analysis=analyze_fixture(f,api_key)
            except (ProviderError,ValueError) as exc:st.error(str(exc));st.session_state.single_analysis=None
        r=st.session_state.get('single_analysis')
        if r and r['fixture_id']==(f.get('fixture') or {}).get('id'):
            c1,c2,c3,c4=st.columns(4)
            c1.metric('Goles esperados local',f"{r['lambda_home']:.2f}")
            c2.metric('Goles esperados visitante',f"{r['lambda_away']:.2f}")
            c3.metric('Prob. victoria local',pct(r['probabilities']['home_win']))
            c4.metric('Prob. más de 2.5',pct(r['probabilities']['over25']))
            st.dataframe(market_table(r['probabilities']),hide_index=True,use_container_width=True)
            st.caption(f"Historial usado: {len(r['home'])} partidos local / {len(r['away'])} visitante. Goles esperados derivados de resultados previos ponderados; no son xG de proveedor.")
            with st.expander('Consultar pronóstico adicional del proveedor'):
                if st.button('Traer predicción de API-Football',key='provider_pred'):
                    try:
                        external=query('predictions',api_key,fixture=r['fixture_id'])
                        if external:
                            prediction=external[0].get('predictions') or {}
                            percentages=prediction.get('percent') or {}
                            st.write('**Predicción del proveedor (independiente del modelo local):**')
                            st.write({'Local':percentages.get('home'),'Empate':percentages.get('draw'),
                                      'Visitante':percentages.get('away'),'Comentario':prediction.get('advice')})
                            st.caption('No se promedian automáticamente ambos modelos. Las cuotas no se usan para generar el pronóstico del proveedor.')
                        else:st.warning('El proveedor no publica predicción para este partido o tu plan no tiene cobertura.')
                    except ProviderError as exc:st.error(str(exc))
            st.divider()
            st.markdown('#### Comparar con la cuota ofrecida')
            market=st.selectbox('Mercado',options=list(MARKETS),format_func=lambda k:MARKETS[k])
            offered=st.number_input('Cuota decimal del operador (introdúcela tú)',min_value=1.01,
                                    max_value=500.0,value=1.80,step=0.01,format='%.2f')
            result=bet_assessment(r['probabilities'][market],offered)
            a,b,c=st.columns(3)
            a.metric('Probabilidad modelo',pct(result['prob']))
            b.metric('Punto de equilibrio de cuota',pct(result['implied']))
            c.metric('Diferencia modelo - cuota',f"{(result['prob']-result['implied'])*100:+.1f} p.p.")
            st.caption('La diferencia positiva no prueba una ventaja real: el modelo no está validado ni incorpora alineaciones, lesiones o sesgos sistemáticos.')
            if st.button('➕ Agregar al boleto',key='add_bet'):
                row={'fixture_id':r['fixture_id'],'label':r['label'],'market':market,
                     'odds':offered,'prob':r['probabilities'][market]}
                st.session_state.slip=[x for x in st.session_state.slip if x['fixture_id']!=r['fixture_id']]+[row]
                st.success('Selección añadida al boleto. Solo se permite una selección por partido.')

with coupon_tab:
    st.subheader('Analizador de combinadas')
    st.write('Recupera las **cinco selecciones de tu imagen** (5 de noviembre de 2026), o añade partidos desde la pestaña anterior.')
    st.caption('Importante: el ícono +2 junto a Milan y Benfica puede representar la promoción de 2 goles de ventaja. Esta app calcula el resultado deportivo normal y NO su posible pago anticipado. La marca SC de Mónaco también depende de condiciones del operador.')
    if day_str==COUPON_DATE:
        with st.expander('Seleccionar los cinco mercados de la imagen',expanded=not st.session_state.slip):
            for h,a,m,o in PHOTO_COUPON:
                st.write(f'**{h} vs {a}** · {MARKETS[m]} · cuota {o:.2f}')
            if st.button('Analizar mi combinada original',type='primary',key='load_photo'):
                if not api_key or not fixtures:
                    st.error('Primero ingresa la clave y carga los partidos del 05/11/2026 en la barra lateral.')
                else:
                    rows=[];missing=[]
                    for h,a,m,o in PHOTO_COUPON:
                        fixture=match_photo_fixture(fixtures,h,a)
                        if not fixture:
                            missing.append(f'{h} vs {a}: partido no encontrado en la API para la fecha')
                            continue
                        try:
                            result=analyze_fixture(fixture,api_key)
                            rows.append({'fixture_id':result['fixture_id'],'label':result['label'],
                                         'market':m,'odds':o,'prob':result['probabilities'][m]})
                        except (ProviderError,ValueError) as exc:
                            missing.append(f'{h} vs {a}: {exc}')
                    st.session_state.slip=rows
                    if missing:st.warning('Selecciones no calculables:\n\n'+'\n\n'.join(missing))
                    if rows:st.success(f'Se calcularon {len(rows)} de 5 selecciones. Las faltantes NO se estiman ni se sustituyen por datos inventados.')
    else:
        st.caption('Para recuperar los cinco partidos de tu captura, elige 05/11/2026 en la barra lateral.')
    slip=st.session_state.slip
    if slip:
        data=[{'Partido':r['label'].split(' · ')[0], 'Mercado':MARKETS[r['market']],
               'Cuota':f"{r['odds']:.2f}",'Prob. estimada':pct(r['prob'])}
              for r in slip]
        st.dataframe(pd.DataFrame(data),hide_index=True,use_container_width=True)
        odds=[r['odds'] for r in slip];probs=[r['prob'] for r in slip]
        summary=parlay_assessment(probs,odds)
        c1,c2,c3,c4=st.columns(4)
        c1.metric('Cuota combinada',f"{summary['odds']:.2f}")
        c2.metric('Acierto estimado',pct(summary['prob']))
        c3.metric('Fallo de algún partido',pct(1-summary['prob']))
        c4.metric('Implícita por cuota',pct(summary['implied']))
        st.write(f"**Cuota justa teórica:** {summary['fair_odds']:.2f}. "
                 f"**Valor esperado estimado por unidad:** {summary['expected_roi']:+.2f} (muy sensible al error del modelo).")
        if len(slip)>1:
            st.warning('La probabilidad combinada multiplica partidos distintos como aproximación de independencia. Errores del modelo y factores comunes pueden hacerla poco fiable.')
        st.caption('No se calcula un pronóstico de combinada si falta un partido: la tabla anterior contiene exclusivamente las selecciones con datos disponibles.')
        csv=pd.DataFrame(data).to_csv(index=False).encode('utf-8-sig')
        c1,c2=st.columns([1,2])
        with c1:st.download_button('⬇️ Descargar boleto CSV',csv,'evaluacion_boleto.csv','text/csv')
        with c2:
            if st.button('🗑️ Vaciar boleto'):
                st.session_state.slip=[]
                st.rerun()
    else:st.info('Aún no hay selecciones calculadas. Añade un partido o analiza el boleto de la captura.')

with manual_tab:
    st.subheader('Simulador matemático — sin datos reales')
    st.warning('Este simulador usa goles esperados introducidos manualmente: no son estadísticas verificadas ni predicciones reales.')
    c1,c2=st.columns(2)
    with c1: home_goal=st.number_input('Hipótesis: goles esperados local',.2,4.0,1.5,.1)
    with c2: away_goal=st.number_input('Hipótesis: goles esperados visitante',.2,4.0,1.1,.1)
    scenario=score_probabilities(home_goal,away_goal)
    c1,c2,c3=st.columns(3)
    c1.metric('1',pct(scenario['home_win']))
    c2.metric('X',pct(scenario['draw']))
    c3.metric('2',pct(scenario['away_win']))
    st.dataframe(market_table(scenario),hide_index=True,use_container_width=True)
    with st.expander('Cómo funcionan los cálculos y qué no incluyen'):
        st.markdown('''
1. Se consultan hasta 20 partidos recientes de cada equipo y se excluyen resultados posteriores al encuentro elegido.
2. Se seleccionan partidos finalizados, y las medias de goles marcados/recibidos se ponderan por recencia y condición de local/visitante.
3. Se suavizan las medias con supuestos de referencia: 1.45 goles local y 1.15 visitante; no son medias certificadas de cada liga.
4. La distribución de Poisson independiente estima los marcadores; los mercados simultáneos dentro de un partido se calculan desde la misma matriz, sin multiplicar probabilidades dependientes.
5. Para la primera mitad se supone que el 46 % de los goles del partido ocurren antes del descanso. No se ha ajustado ese parámetro a una muestra real.
6. **Limitaciones:** no se modelan lesionados, rotaciones, cuotas históricas, fuerzas de liga, goles esperados (xG) reales, márgenes de bookmaker ni incertidumbre paramétrica. El algoritmo no ha sido calibrado ni evaluado retrospectivamente.
7. **Datos insuficientes:** si un equipo tiene menos de cinco partidos válidos, no se emite pronóstico. Incluso con cinco, la estimación puede ser inestable.
        ''')
    st.caption('Fuentes: API-Football (con tu clave), TheSportsDB (agenda pública limitada). Aplicación local; no guarda ni procesa pagos.')
