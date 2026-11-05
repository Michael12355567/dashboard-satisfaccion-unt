# Corregir ImportError en Streamlit Cloud — Fútbol Predictor Pro

**Síntoma:** `ImportError` en `app.py`, línea `from providers import (...)`.

**Causa probable:** `app.py` de versión 2.1 está junto a un `providers.py` antiguo o no está en la misma carpeta. La versión 2.1 importa `LEAGUES`, `GITHUB_LEAGUES` y `github_football_season`, que no existen en `providers.py` de la versión 1.

## Subir esta versión completa a GitHub

1. **Crea preferentemente un repositorio aparte** llamado `futbol-predictor-pro` para no sustituir por accidente el proyecto de estadísticas UNT `dashboard-satisfaccion-unt`.
2. Descomprime este ZIP. Sus archivos **ya están en la raíz**, sin carpeta adicional.
3. En GitHub, entra al repositorio de fútbol, pulsa **Add file → Upload files** y sube **juntos**: `app.py`, `providers.py`, `model.py`, `backtest.py`, `requirements.txt`, `FUENTES_API.md`, `README.md`, `VERIFICAR_INSTALACION.py`, y la carpeta `.streamlit`. Si el repositorio tenía archivos anteriores con esos nombres, reemplázalos.
4. Confirma los cambios (**Commit changes**). No subas el ZIP como único archivo: Streamlit necesita los `.py` descomprimidos.
5. En Streamlit Community Cloud, abre la configuración del proyecto y selecciona **Repository:** tu repositorio de fútbol; **Branch:** `main` (o la real); **Main file path:** `app.py`.
6. Desde **Manage app**, selecciona reiniciar o volver a desplegar la aplicación. Si persisten dependencias antiguas, usa **Reboot app** o **Clear cache** en las opciones disponibles.
7. Abre la aplicación. En el panel lateral, elige **GitHub OpenFootball (sin clave)** y prueba **Cargar partidos reales**. Algunas ligas no tienen archivo actualizado o encuentros futuros; eso no es un fallo de importación.

### Verificación opcional en Windows

Abre una terminal dentro de la carpeta descomprimida y ejecuta:

```powershell
python -m pip install -r requirements.txt
python VERIFICAR_INSTALACION.py
python -m streamlit run app.py
```

## Importante

* Este ZIP **corrige la organización y detecta mejor errores de importación**, pero no edita tu repositorio ni tu despliegue de GitHub por sí solo.
* Las fuentes GitHub OpenFootball y OpenLigaDB no piden clave. Football-Data.org y API-Football sí exigen una **clave gratuita personal**.
* No se garantiza exactitud, ganancias, ni que todos los servidores externos estén accesibles.
