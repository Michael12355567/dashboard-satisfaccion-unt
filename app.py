import io, os, time, uuid, json
import pandas as pd
import requests
import streamlit as st

BASE = 'https://api-tramites.unitru.edu.pe'
st.set_page_config(page_title='SIRIES | UNT', page_icon='📊', layout='wide')
st.title('Observatorio académico | UNT')
st.caption('Unidad de Estadística · Oficina de Planeamiento y Presupuesto · API URA')

def api(method, path, **kwargs):
    headers = {'Authorization':'Bearer '+st.session_state.token, 'Accept':'application/json', **kwargs.pop('extra_headers', {})}
    for attempt in range(3):
        r = requests.request(method, BASE+path, headers=headers, timeout=70, allow_redirects=False, **kwargs)
        if r.status_code == 429 and attempt < 2:
            try: delay = max(1, int(r.headers.get('Retry-After','10')))
            except ValueError: delay = 10
            if delay > 60: raise RuntimeError('Límite de solicitudes. Vuelva a intentar más tarde.')
            time.sleep(delay); continue
        if r.status_code not in (200,202):
            messages = {401:'Token incorrecto o vencido.',409:'Reporte no disponible o conflicto.',410:'Reporte caducado.',422:'Filtros inválidos.',429:'Límite de peticiones alcanzado.',500:'Error temporal del servidor.',503:'Servicio no disponible.'}
            raise RuntimeError(f'HTTP {r.status_code}: '+messages.get(r.status_code,'Consulta no disponible.'))
        return r.json()

def pages(path, params=None):
    rows=[]; page=1
    while True:
        j=api('GET',path,params={**(params or {}),'page':page,'size':500})
        rows.extend(j['data'])
        if page >= j['meta']['last_page']: return rows
        page+=1; time.sleep(1.1)

def options(items, key, label):
    return {x[key]:str(x[label]) for x in items}

def store(rows, name):
    if not isinstance(rows,list): raise RuntimeError('Formato inesperado: se esperaba una lista de filas.')
    st.session_state.rows=rows; st.session_state.report_name=name
    st.session_state.loaded_at=pd.Timestamp.now(tz='America/Lima').isoformat()

with st.sidebar:
    st.header('Acceso institucional')
    token=st.text_input('Token API',type='password', help='Entregado por URA. No se guarda en archivos.')
    if st.button('Conectar',type='primary'):
        for k in ['rows','job','catalog','second','warnings','pending_key','pending_payload','mentions']:
            st.session_state.pop(k,None)
        st.session_state.token=token.strip()
        try:
            st.session_state.catalog=api('GET','/api/reportes/siries/catalogos')
        except Exception as e: st.error(str(e))
    if st.button('Cerrar sesión / borrar datos'):
        st.session_state.clear(); st.rerun()
    st.caption('Uso interno. No publicar en servidores abiertos.')
    mode=st.radio('Módulo',['Pregrado','Segunda especialidad','Abrir JSON local'])

if mode=='Abrir JSON local':
    f=st.file_uploader('Reporte JSON descargado de URA',type=['json'])
    if f and st.button('Abrir archivo'):
        try: store(json.load(f),'Archivo local'); st.session_state.pop('warnings',None)
        except Exception as e: st.error(str(e))
elif 'catalog' not in st.session_state:
    st.info('Ingrese su token institucional y pulse Conectar. También puede abrir un JSON local sin token.')
else:
    st.success('Conexión al catálogo verificada')
    try:
        if mode=='Pregrado':
            c=st.session_state.catalog
            schools=options(c['escuelas'],'idEscuela','nombre'); sites=options(c['sedes'],'idSede','nombre')
            periods=sorted(c['periodos'],reverse=True)
            a,b=st.columns(2)
            kind=a.selectbox('Reporte',['Matriculados','Egresados'])
            selected=b.multiselect('Períodos académicos (máximo 20)',periods,default=periods[:1],max_selections=20)
            a,b=st.columns(2)
            es=a.multiselect('Escuelas (vacío = todas)',list(schools),format_func=schools.get)
            se=b.multiselect('Sedes (vacío = todas)',list(sites),format_func=sites.get)
            payload={'tipo':f'siries_{kind.lower()}_pregrado','filtros':{'periodos':selected,'escuelas':es,'sedes':se},'esperar':0}
            if st.button('Generar reporte',type='primary',disabled=not selected):
                if st.session_state.get('pending_payload')!=payload:
                    st.session_state.pending_key=str(uuid.uuid4()); st.session_state.pending_payload=payload
                j=api('POST','/api/reportes',json=payload,extra_headers={'Idempotency-Key':st.session_state.pending_key})
                st.session_state.job=j; st.session_state.pop('pending_payload',None); st.session_state.pop('pending_key',None)
                st.session_state.pop('rows',None); st.session_state.pop('warnings',None)
            if 'job' in st.session_state:
                j=st.session_state.job; path='/api/reportes/'+j['id']
                if st.button('Actualizar estado'):
                    j=api('GET',path); st.session_state.job=j
                st.write('Estado:',j['estado'],' · ID:',j['id'])
                av=j.get('avance',{}); st.progress(min(1,av.get('periodos_completados',0)/max(1,av.get('periodos_total',1))))
                st.caption(f"Filas procesadas: {av.get('filas_procesadas',0)}. Consulte el estado cada 5–10 segundos.")
                if j['estado']=='fallido' and st.button('Reintentar reporte'):
                    st.session_state.job=api('POST',path+'/reintentar'); st.rerun()
                if j['estado']=='completado':
                    if st.button('Cargar datos completos'):
                        store(api('GET',path+'/descarga'),j.get('tipo','Pregrado')); st.session_state.pop('warnings',None)
                    if st.button('Consultar advertencias de calidad'):
                        st.session_state.warnings=pages(path+'/advertencias')
        else:
            if 'second' not in st.session_state: st.session_state.second=api('GET','/api/segunda-especialidad/filtros')
            c=st.session_state.second
            sem=options(c['semestres'],'idAnio_Semestre','descripcion'); esp=options(c['especialidades'],'idSegunda_Especialidad','nombre'); sed=options(c['sedes'],'idSede','nombre')
            a,b=st.columns(2); kind=a.selectbox('Reporte',['Matriculados','Egresados']); semester=b.selectbox('Semestre',list(sem),format_func=sem.get)
            a,b=st.columns(2); e=a.selectbox('Especialidad',[None]+list(esp),format_func=lambda x:esp.get(x,'Todas')); s=b.selectbox('Sede',[None]+list(sed),format_func=lambda x:sed.get(x,'Todas'))
            m=None
            if e is not None:
                if st.button('Cargar menciones'): st.session_state.mentions=(e,api('GET','/api/segunda-especialidad/filtros/menciones',params={'especialidad':e}))
                saved=st.session_state.get('mentions')
                if saved and saved[0]==e:
                    raw=saved[1]; raw=raw.get('menciones',raw.get('data',[])) if isinstance(raw,dict) else raw
                    menc=options(raw,'idMencion','nombre'); m=st.selectbox('Mención',[None]+list(menc),format_func=lambda x:menc.get(x,'Todas'))
            fmt=st.radio('Formato',['SIRIES','Sistema Segunda Especialidad'],horizontal=True)
            if st.button('Consultar datos',type='primary',disabled=semester is None):
                p={k:v for k,v in {'semestre':semester,'especialidad':e,'sede':s,'mencion':m}.items() if v is not None}; path='/api/segunda-especialidad/reportes/'+kind.lower()
                rows=api('GET',path,params={**p,'formato':'siries'}) if fmt=='SIRIES' else pages(path,p)
                store(rows,'Segunda especialidad · '+kind); st.session_state.pop('warnings',None)
    except Exception as e: st.error(str(e))

if 'rows' in st.session_state:
    df=pd.DataFrame(st.session_state.rows)
    st.divider(); st.header(st.session_state.report_name)
    st.caption('Fecha de carga: '+st.session_state.loaded_at+' · Una fila no equivale necesariamente a una persona única.')
    if df.empty: st.info('La consulta no devolvió registros.')
    else:
        cols=['periodo_matricula','periodo_egreso','Periodo_academico','Periodo_egreso','carrera','Nom_facultad','Nom_escuela','local','Des_sede','genero','sexo']
        filtered=df.copy()
        with st.expander('Filtros adicionales',expanded=True):
            for c in cols:
                if c in df:
                    vals=sorted(df[c].dropna().astype(str).unique()); chosen=st.multiselect(c,vals,key='filter_'+c)
                    if chosen: filtered=filtered[filtered[c].astype(str).isin(chosen)]
        cards=st.columns(3); cards[0].metric('Registros filtrados',len(filtered))
        for i,c in enumerate(['es_bachiller','es_titulado'],1):
            if c in filtered: cards[i].metric('Con grado de bachiller' if i==1 else 'Con título registrado',int(filtered[c].eq(True).sum()))
        st.caption('Bachiller y título son condiciones vigentes de los egresados, no grados otorgados durante el período.')
        t1,t2,t3=st.tabs(['Indicadores','Tabla y exportación','Calidad de datos'])
        with t1:
            available=[c for c in cols if c in filtered]
            if available:
                group=st.selectbox('Agrupar por',available); counts=filtered[group].fillna('Sin dato').astype(str).value_counts().rename('Registros'); st.bar_chart(counts.head(25)); st.dataframe(counts,use_container_width=True)
                st.download_button('Descargar resumen CSV',counts.to_csv().encode('utf-8-sig'),'resumen.csv','text/csv')
        with t2:
            safe=[c for c in cols+['periodo_ingreso','es_egresado','es_bachiller','es_titulado','modalidad_estudios','creditos_acumulados','nota_promedio'] if c in filtered]
            full=st.checkbox('Mostrar datos personales (solo usuarios autorizados)')
            view=filtered if full else filtered[safe]
            st.dataframe(view,use_container_width=True,hide_index=True)
            if full: st.warning('Contiene información personal. Almacene las descargas en una ubicación restringida.')
            if len(view.columns):
                buf=io.BytesIO()
                with pd.ExcelWriter(buf,engine='xlsxwriter',engine_kwargs={'options':{'strings_to_formulas':False,'strings_to_urls':False}}) as writer:
                    view.to_excel(writer,index=False,sheet_name='Datos')
                st.download_button('Descargar Excel',buf.getvalue(),'reporte_UNT.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
                st.download_button('Descargar JSON',view.to_json(orient='records',force_ascii=False).encode(),'reporte_UNT.json','application/json')
        with t3:
            missing=pd.DataFrame({'campo':df.columns,'nulos':df.isna().sum().values}); st.dataframe(missing,hide_index=True)
            if 'warnings' in st.session_state:
                w=pd.DataFrame(st.session_state.warnings)
                if not w.empty: st.dataframe(w.groupby(['campo','codigo']).size().reset_index(name='avisos'))
                else: st.success('Sin advertencias devueltas.')
