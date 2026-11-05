# ⚽ Fútbol Predictor Pro 2.2 — edición de fuentes gratuitas

Proyecto local hecho con **Python y Streamlit**. Esta versión mantiene la aplicación original y añade conexiones gratuitas de calendario y resultados, un modelo estadístico transparente y un **backtest cronológico** de victoria/empate/derrota. No vende pronósticos, no abre cuentas de apuestas y no garantiza ganancias ni un 100 % de aciertos.

## Inicio en Windows (sin pagar)

1. Descarga e instala [Python](https://www.python.org/downloads/), versión 3.10 o superior. Al instalar, marca **Add Python to PATH**.
2. Descomprime `Futbol_Predictor_Pro_2_2_GITHUB_RAIZ.zip` completo (no ejecutes los archivos dentro del ZIP).
3. Entra en la carpeta `futbol_predictor_pro` y haz doble clic en **`iniciar_windows.bat`**. Necesitarás Internet para instalar dependencias y descargar partidos.
4. Abre `http://localhost:8501` en tu navegador si no se abre automáticamente.
5. En el panel lateral elige **«GitHub OpenFootball — sin clave (CC0)»**, selecciona ligas y pulsa **«Cargar partidos reales»**. También puedes elegir **«OpenLigaDB — sin clave»** para ligas alemanas.
6. En **Predicción** selecciona un partido *pendiente* y pulsa **«Estimar probabilidades con datos reales»**. En **Validación histórica** compara el modelo contra partidos anteriores de la liga elegida.

Opcional desde CMD/PowerShell, dentro de la carpeta:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

> Python 3.10+ es compatible con las funciones utilizadas. En Windows `tzdata` se instala automáticamente desde `requirements.txt` para manejar correctamente las zonas horarias.

## Fuentes integradas, sin obligación de pagar

| Fuente | Autenticación | Función disponible | Límite / advertencia |
| --- | --- | --- | --- |
| [OpenFootball GitHub](https://github.com/openfootball/football.json) | Ninguna, datos CC0 | Calendario, resultados, predicciones y backtest de 11 divisiones europeas configuradas | **No es en tiempo real**. Puede haber archivos faltantes, resultados antiguos y horarios ausentes. Se lee desde GitHub Raw. |
| [OpenLigaDB](https://www.openligadb.de/) | Ninguna | Calendario, resultados, predicciones y backtest de Bundesliga, 2. Bundesliga, 3. Liga | Disponibilidad depende de liga/temporada. |
| [TheSportsDB v1](https://www.thesportsdb.com/free_sports_api) | Clave pública `123`, ya configurada | Agenda orientativa | Respuestas **recortadas** en el plan gratuito. No se usan como historial suficiente para pronosticar. |
| [Football-Data.org](https://www.football-data.org/pricing) | **Clave personal gratuita** | Calendario, resultados, predicciones para las competiciones permitidas | 12 competiciones y 10 peticiones/minuto en su plan gratuito, con demora. No necesitas pagar. |
| [API-Football](https://www.api-football.com/pricing/) | **Clave personal gratuita** | Calendario, resultados, mercados, comparación opcional del pronóstico externo | 100 solicitudes por día gratis y límites históricos. No necesitas pagar. |

Las **últimas dos** no incluyen claves privadas porque no son públicas. La app ofrece un enlace para registrarte gratuitamente si deseas utilizarlas; las **primeras tres** funcionan sin tu propia clave.

## Qué hace el motor predictivo

- Calcula, a partir de **resultados históricos anteriores** al encuentro, tasas de goles esperados del **modelo** con suavización; no afirma tener xG observados.
- Aplica una matriz Poisson para pronosticar 1/X/2, doble oportunidad, más/menos goles, ambos marcan, goles por equipo y algunos mercados conjuntos.
- Necesita al menos **cinco partidos finalizados previos por equipo**. Si faltan, comunica que no puede estimar; no rellena partidos con resultados inventados.
- Permite introducir una cuota decimal y ver probabilidad implícita, cuota teórica y valor esperado **según el modelo**, que no implica ventaja real.
- Permite analizar una combinada y exportar el análisis. La probabilidad combinada presupone independencia entre partidos y puede ser inexacta.
- La pestaña **«Validación histórica»** evalúa pronósticos *fuera de muestra*, en orden temporal, y muestra aciertos 1/X/2, puntuación Brier, una referencia simple e intervalos de confianza. No presenta un porcentaje fijo de éxito ni confunde la prueba con una predicción garantizada.

## Limitaciones que importan antes de usar dinero

- **Nunca se garantiza un acierto de 90 %, 95 % o 100 %**. Las cuotas incluyen márgenes y acertar muchos eventos con cuota baja no implica ser rentable.
- El modelo es una **línea base Poisson**, no un modelo avanzado calibrado individualmente para cada liga. Sin validación independiente en suficientes partidos, sus porcentajes pueden estar mal calibrados. El backtest evalúa solo 1/X/2, no demuestra la precisión de combinadas ni de mercados de goles.
- GitHub OpenFootball publica archivos y no ofrece actualizaciones en vivo garantizadas. Se muestran los horarios en blanco cuando faltan, sin inventarlos. Si una fecha no tiene hora y ya llegó ese día, la app bloquea el pronóstico hasta verificar el horario en otro proveedor.
- Lesiones, convocatorias, información táctica, árbitros, clima y fuerza de rivales no están plenamente incorporados. Ninguna fuente gratuita permite inferir por sí sola los resultados futuros.
- El simulador es **hipotético** y está marcado como tal. No sustituye a datos reales.

## Datos y privacidad

- Las claves personales introducidas en el panel se transmiten por HTTPS exclusivamente al proveedor correspondiente y no se incorporan a las exportaciones. No publiques claves personales ni capturas que las muestren.
- GitHub OpenFootball usa archivos de licencia **CC0**. Consulta la licencia y las fuentes de origen antes de cualquier redistribución; algunos recursos gratuitos de Internet **no** permiten uso comercial, automatización o entrenamiento de modelos.
- Los datos de OpenLigaDB y las APIs siguen las respectivas condiciones de servicio y pueden cambiar de cuota o cobertura.

## Pruebas y archivos

```powershell
python test_model.py
python test_backtest.py
python test_fuentes.py
```

- `app.py`: pantalla Streamlit y conexiones.
- `providers.py`: acceso y normalización de fuentes públicas.
- `model.py`: Poisson y mercados.
- `backtest.py`: validación temporal y métricas.
- `FUENTES_API.md`: catálogo de alternativas y sus condiciones de uso.

Las **pruebas unitarias** simulan respuestas de las APIs para verificar la lógica; **no son prueba** de que la red, los servidores externos o el navegador estén disponibles. La descarga de archivos depende de tu conexión a Internet.
