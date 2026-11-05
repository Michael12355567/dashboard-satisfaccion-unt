"""Consultas API con credenciales exclusivas del usuario."""
import requests

API_FOOTBALL='https://v3.football.api-sports.io/'
SPORTSDB='https://www.thesportsdb.com/api/v1/json/123/'

class ProviderError(Exception):pass

def football_api(endpoint,key,params):
 if not key or not key.strip():raise ProviderError('Falta la API key de API-Football.')
 try:
  response=requests.get(API_FOOTBALL+endpoint,params=params,
      headers={'x-apisports-key':key.strip(),'Accept':'application/json'},timeout=18)
  response.raise_for_status();payload=response.json()
 except (requests.RequestException,ValueError) as exc:
  raise ProviderError(f'Fallo de consulta a API-Football: {exc}') from exc
 if not isinstance(payload,dict):raise ProviderError('Respuesta inesperada de la API.')
 errors=payload.get('errors')
 if errors:
  message='; '.join(str(v) for v in errors.values()) if isinstance(errors,dict) else str(errors)
  raise ProviderError(message)
 return payload.get('response') or []

def sportsdb_day(date_str):
 try:
  response=requests.get(SPORTSDB+'eventsday.php',params={'d':date_str,'s':'Soccer'},timeout=18)
  response.raise_for_status();payload=response.json()
 except (requests.RequestException,ValueError) as exc:
  raise ProviderError(f'Fallo de consulta a TheSportsDB: {exc}') from exc
 events=payload.get('events') if isinstance(payload,dict) else None
 return events if isinstance(events,list) else []
