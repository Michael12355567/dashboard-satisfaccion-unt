# Catálogo de fuentes y APIs gratuitas de fútbol (revisado 05/11/2026)

Las fuentes enumeradas son **gratuitas o tienen un plan de costo cero**; ninguna garantiza ganancias ni exactitud predictiva. El listado no pretende abarcar todas las API del mundo: hay muchas fuentes privadas, de pago o con condiciones incompatibles con un producto público.

## Cinco fuentes conectadas a la aplicación

1. **OpenFootball — football.json (GitHub)**: https://github.com/openfootball/football.json · **CC0, sin clave**. Archivos JSON históricos y de temporadas actuales para varias divisiones europeas. La aplicación consulta `https://raw.githubusercontent.com/openfootball/football.json/master/2026-27/en.1.json` y demás ligas configuradas. El repositorio indica que la generación de los archivos puede ser diaria, **pero la fuente original no siempre se actualiza diariamente**. Los archivos son datos estáticos, no una API live.
2. **OpenLigaDB**: https://www.openligadb.de/ · **sin clave**. Endpoint: `https://api.openligadb.de/getmatchdata/bl1/2026` (Bundesliga; otros códigos `bl2` y `bl3`). Partidos y resultados. No confundir «finalizado» con marcador confirmado si faltan los goles en la respuesta.
3. **TheSportsDB v1**: https://www.thesportsdb.com/free_sports_api y https://www.thesportsdb.com/docs/api · clave pública **`123`**. Endpoint: `https://www.thesportsdb.com/api/v1/json/123/eventsday.php?d=2026-11-05&s=Soccer`. **30 solicitudes por minuto** para usuarios gratuitos según sus documentos; también limita resultados por endpoint. En esta versión se usa solo como calendario de muestra, no como base de entrenamiento.
4. **Football-Data.org**: https://www.football-data.org/pricing y https://www.football-data.org/documentation/api · plan **€0**, clave personal gratuita. Documenta **12 competiciones** y **10 solicitudes/minuto** para usuarios registrados. Los partidos en vivo pueden tener retraso. Endpoints v4 `matches`, `teams/{id}/matches`.
5. **API-Football (API-Sports)**: https://www.api-football.com/pricing/ y https://www.api-football.com/documentation_v3 · plan **US$0**, **100 solicitudes/día**, clave personal gratuita. Endpoints `fixtures`, `predictions`. El plan gratuito restringe temporadas disponibles y puede dejar pocos resultados históricos.

## Fuentes adicionales encontradas, pero NO automatizadas

6. **StatsBomb Open Data**: https://github.com/hudl/open-data · JSON públicos de competiciones y temporadas **seleccionadas**, con eventos y tiros; requiere atribución según el repositorio. **No contiene automáticamente datos de todos los partidos actuales** ni proporciona xG de cualquier liga. Útil para investigación, modelos de eventos y controles metodológicos; no está integrado al motor por incompatibilidad de cobertura.
7. **OpenFootball World**: https://github.com/openfootball/world · licencia **CC0** con ligas de América, Asia, África y Oceanía en formato **Football.TXT**, no el JSON normalizado que consume la aplicación. Requiere un parser y comprobación de cobertura por temporada.
8. **OpenFootball South America**: https://github.com/openfootball/south-america · datos abiertos de ligas sudamericanas en **Football.TXT**. Se incluye como proyecto de investigación de expansión, no como una conexión existente.
9. **OpenFootball Euro JSON**: https://github.com/openfootball/euro.json · JSON público CC0 de campeonatos de selecciones, no una fuente de partidos diarios de clubes.
10. **Sportmonks — plan gratuito**: https://www.sportmonks.com/football-api/free-plan/ · plan gratuito permanente de alcance reducido, con acceso anunciado a Superliga danesa y Premiership escocesa. Exige clave personal y verificación de cobertura; no está integrado.

## Fuentes que requieren precaución de licencia

- **football-data.co.uk**: https://www.football-data.co.uk/data · ofrece datos históricos CSV gratis para **uso particular**, pero su página advierte contra productos comerciales y entrenamiento por automatización/scraping. **No se descargan automáticamente** en esta edición para evitar un uso que pudiera ser incompatible con sus condiciones. No confundir este sitio con *football-data.org*, que es otro proveedor.
- **open-matchday GitHub**: https://github.com/oladeeayo/open-matchday · repositorio que anuncia múltiples ligas en CSV, pero los datos se presentan como **uso informativo no comercial**, con distintas fuentes originales. No se integra automáticamente: antes de usarlo en una aplicación o entrenar modelos, hay que verificar condiciones de origen, integridad y permiso aplicable.

## Por qué no se integran todas las fuentes a la vez

Los proveedores tienen nombres de equipo, zonas horarias, formatos y licencias diferentes. Sumar resultados de fuentes sin conciliación de equipos y validación puede **duplicar partidos, incorporar el futuro o empeorar** la precisión. Por eso esta edición mantiene fuentes elegibles por separado y una validación temporal verificable. Las pruebas unitarias comprueban transformaciones y cálculos, no la capacidad de predecir resultados deportivos con certeza.
