# Fútbol Predictor Pro (v1.0)

Aplicación local de análisis de fútbol en **Streamlit/Python**. Consulta datos de partidos reales desde **API-Football** con una clave propia y calcula mercados mediante un modelo matemático Poisson; añade un análisis de combinadas. No solicita información de tu cuenta de apuestas, no hace apuestas ni garantiza resultados.

## Instalación en Windows

1. Instala **Python 3.10 o superior** desde https://www.python.org/downloads/ (marca *Add Python to PATH* al instalarlo).
2. Descomprime la carpeta completa y haz doble clic en **`iniciar_windows.bat`**. La primera ejecución requiere Internet para instalar los paquetes.
3. Se abrirá `http://localhost:8501` en tu navegador. Si no se abre automáticamente, copia esa dirección en Chrome.
4. Regístrate en https://dashboard.api-football.com/ y crea tu propia API key; cópiala en el panel izquierdo de la aplicación. No compartas esa clave con otras personas.
5. Selecciona la fecha y pulsa **«Consultar partidos por API»**. Puedes seleccionar un encuentro y consultar su pronóstico, o usar la pestaña **Mi combinada** para analizar las selecciones de la captura del **05/11/2026**.

## Instalación alternativa desde Terminal

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Las APIs

- **API-Football v3 (API-Sports):** `https://v3.football.api-sports.io/`. Endpoints utilizados: `fixtures?date=...`, `fixtures?team=...&last=20` y `predictions?fixture=...`. Acceso con tu `x-apisports-key`. El plan gratuito anuncia 100 solicitudes por día, pero limita temporadas y disponibilidad de datos; si la API responde sin suficientes partidos, no se inventan pronósticos.
- **TheSportsDB v1:** `https://www.thesportsdb.com/api/v1/json/123/`. Tiene una clave pública gratuita `123` y acceso a agenda limitado; **no** se utiliza para simular o afirmar resultados históricos incompletos. En modo gratuito público únicamente se ve la pequeña agenda proporcionada.

Consulta condiciones y límites actualizados directamente en los proveedores:
- https://www.api-football.com/documentation_v3
- https://www.api-football.com/pricing/
- https://www.thesportsdb.com/documentation

## Cómo se calculan los mercados

- 1 / X / 2, doble oportunidad, más/menos de goles, ambos marcan, goles por equipo, victoria + goles, y victoria + gol al descanso.
- Goles esperados *propios del modelo* estimados a partir de medias de goles de los últimos partidos, ajustadas por recencia y localía con suavización estadística. **No son datos xG observados** de StatsBomb ni de otros proveedores.
- Matriz conjunta de marcadores con dos distribuciones Poisson independientes. En un mismo partido, las probabilidades de combinaciones se suman desde los marcadores compatibles (no se multiplican mercados correlacionados).
- Para el mercado de gol al descanso se usa el supuesto ilustrativo de un **46 %** de goles en la primera mitad, sin validación empírica.
- Una combinada de distintos partidos usa una aproximación de independencia que puede fallar.

## Limitaciones importantes

No se han evaluado precisión, calibración, retorno económico ni sesgo del modelo sobre una base histórica. La estimación **NO está validada** para hacer apuestas reales. No incluye fuerza relativa de rivales por competición, lesiones, alineaciones, clima, viajes, motivación, margen de la casa ni correlación entre partidos. Un modelo que da 60 % **puede fallar cuatro de cada diez veces incluso si estuviese calibrado**. La evaluación de cuotas es teórica y debe interpretarse con cautela. Se requieren al menos cinco partidos finalizados de cada equipo y pueden faltar datos.

La aplicación no tiene clave privada incluida. Si no tienes una clave propia, puedes usar el **Simulador matemático** con valores hipotéticos y ver una **agenda pública muy limitada** de TheSportsDB. Sin API key de API-Football **no puede calcular predicciones reales de los cinco partidos**.

## Privacidad y seguridad

La clave introducida en el panel se utiliza localmente para efectuar peticiones HTTPS al proveedor; no se agrega a los ficheros CSV del boleto. Si compartes la aplicación en un servidor público, usa `APISPORTS_KEY` como secreto en el entorno del servidor, en lugar de pegar claves de terceros en una aplicación compartida. Datos de los proveedores sujetos a sus propias condiciones de uso.

**Detalle de la captura:** los símbolos `+2` junto a Milan y Benfica podrían referirse a la promoción «2 Goles de Ventaja (Pago Anticipado)» de Betano. El modelo Poisson de marcadores **no** simula en qué minuto un equipo alcanza una diferencia de dos goles; por eso no reproduce la posible regla de liquidación anticipada. El distintivo `SC` de Mónaco también corresponde a condiciones comerciales que no se modelan. Consulta el reglamento exacto del mercado antes de equiparar estas probabilidades con las del cupón. https://support.betano.pe/hc/es-pe/articles/38347366234653--C%C3%B3mo-funciona-la-oferta-2-Goles-de-Ventaja-Pago-Anticipado
