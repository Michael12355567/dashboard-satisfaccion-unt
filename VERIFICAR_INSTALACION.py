"""Comprueba módulos y funciones esperadas sin requerir Internet ni Streamlit."""
from pathlib import Path
import importlib
import sys

BASE = Path(__file__).resolve().parent
REQUIRED = ['app.py', 'providers.py', 'model.py', 'backtest.py', 'requirements.txt']
missing_files = [fn for fn in REQUIRED if not (BASE/fn).is_file()]
if missing_files:
    sys.exit('FALTAN ARCHIVOS: ' + ', '.join(missing_files))
MODULES = {
    'providers': ('LEAGUES', 'ProviderError', 'api_football', 'football_data_schedule',
                  'football_data_history', 'openliga_season', 'season_year',
                  'sportsdb_day', 'sportsdb_fixture', 'within_dates', 'local_day',
                  'GITHUB_LEAGUES', 'github_football_season'),
    'model': ('MARKETS', 'expected_goals', 'read_recent', 'score_probabilities',
              'bet_assessment', 'parlay_assessment'),
    'backtest': ('walk_forward', 'metrics_from_rows'),
}
for name, expected in MODULES.items():
    module = importlib.import_module(name)
    if Path(module.__file__).resolve().parent != BASE:
        sys.exit(f'MÓDULO INCORRECTO: {name} está cargado desde {module.__file__}')
    missing = [symbol for symbol in expected if not hasattr(module, symbol)]
    if missing:
        sys.exit(f'VERSIONES MEZCLADAS: {name}.py no contiene {", ".join(missing)}')
    print(f'OK {name}.py ({len(expected)} funciones/símbolos comprobados)')
print('OK: estructura e importaciones completas. Las APIs requieren Internet para probarse en vivo.')
