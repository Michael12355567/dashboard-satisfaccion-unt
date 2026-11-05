"""Modelo Poisson transparente: estimaciones orientativas, no garantizadas."""
from dataclasses import dataclass
from datetime import datetime
from math import exp, factorial, prod

HOME_BASELINE, AWAY_BASELINE = 1.45, 1.15
HALF_ONE_SHARE = 0.46
MARKETS = {
 'home_win':'Gana local (1)', 'draw':'Empate (X)', 'away_win':'Gana visitante (2)',
 'home_or_draw':'Doble oportunidad 1X', 'away_or_draw':'Doble oportunidad X2',
 'over15':'Más de 1.5 goles', 'over25':'Más de 2.5 goles',
 'over35':'Más de 3.5 goles', 'under25':'Menos de 2.5 goles',
 'btts':'Ambos marcan: sí', 'home_over05':'Local marca 1+ goles',
 'home_over15':'Local marca 2+ goles', 'away_over05':'Visitante marca 1+ goles',
 'away_over15':'Visitante marca 2+ goles',
 'home_win_and_over25':'Local gana Y más de 2.5 goles',
 'away_win_and_over25':'Visitante gana Y más de 2.5 goles',
 'home_win_and_first_half_goal':'Local gana Y gol en 1.er tiempo',
 'away_win_and_first_half_goal':'Visitante gana Y gol en 1.er tiempo',
 'first_half_over05':'Gol en el primer tiempo (más de 0.5)'
}

@dataclass(frozen=True)
class MatchRecord:
 timestamp: str
 venue: str
 scored: int
 conceded: int
 opponent: str

def read_recent(fixtures, team_id, cutoff_iso):
 result=[]
 try: cutoff=datetime.fromisoformat(cutoff_iso.replace('Z','+00:00'))
 except ValueError: return result
 for item in fixtures:
  fixture=item.get('fixture') or {}
  if (fixture.get('status') or {}).get('short') != 'FT': continue
  timestamp=fixture.get('date')
  if not timestamp: continue
  try: dt=datetime.fromisoformat(timestamp.replace('Z','+00:00'))
  except ValueError: continue
  if dt>=cutoff: continue
  home=(item.get('teams') or {}).get('home') or {}
  away=(item.get('teams') or {}).get('away') or {}
  goals=item.get('goals') or {}
  gh,ga=goals.get('home'),goals.get('away')
  if gh is None or ga is None: continue
  if home.get('id')==team_id: venue,gf,gc,opp='home',gh,ga,away.get('name') or 'Rival'
  elif away.get('id')==team_id: venue,gf,gc,opp='away',ga,gh,home.get('name') or 'Rival'
  else: continue
  result.append(MatchRecord(timestamp,venue,int(gf),int(gc),opp))
 return sorted(result,key=lambda r:r.timestamp,reverse=True)

def _shrunk_rate(records,key,venue,prior):
 sw,sg=0.,0.
 for i,r in enumerate(records[:12]):
  weight=0.9**i*(1.25 if r.venue==venue else 0.75)
  sw+=weight;sg+=weight*getattr(r,key)
 return (sg+5.*prior)/(sw+5.)

def expected_goals(home,away):
 if len(home)<5 or len(away)<5:
  raise ValueError('Se necesitan al menos 5 partidos finalizados de cada equipo antes del inicio.')
 hf=_shrunk_rate(home,'scored','home',HOME_BASELINE)
 hc=_shrunk_rate(home,'conceded','home',AWAY_BASELINE)
 af=_shrunk_rate(away,'scored','away',AWAY_BASELINE)
 ac=_shrunk_rate(away,'conceded','away',HOME_BASELINE)
 return (round(max(.25,min(3.75,(hf+ac)/2)),3),round(max(.25,min(3.75,(af+hc)/2)),3))

def poisson(k,mean): return exp(-mean)*mean**k/factorial(k)

def score_probabilities(lam_h,lam_a):
 probs={k:0. for k in MARKETS};total=0.
 for h in range(16):
  for a in range(16):
   p=poisson(h,lam_h)*poisson(a,lam_a); total+=p;n=h+a
   hw=h>a;aw=a>h
   flags={
    'home_win':hw,'draw':h==a,'away_win':aw,
    'home_or_draw':h>=a,'away_or_draw':a>=h,
    'over15':n>=2,'over25':n>=3,'over35':n>=4,'under25':n<=2,
    'btts':h>0 and a>0,'home_over05':h>=1,'home_over15':h>=2,
    'away_over05':a>=1,'away_over15':a>=2,
    'home_win_and_over25':hw and n>=3,
    'away_win_and_over25':aw and n>=3
   }
   for key,hit in flags.items():
    if hit:probs[key]+=p
   # Evita multiplicar eventos dependientes del mismo partido.
   first_half_goal=1-(1-HALF_ONE_SHARE)**n
   probs['first_half_over05']+=p*first_half_goal
   if hw:probs['home_win_and_first_half_goal']+=p*first_half_goal
   if aw:probs['away_win_and_first_half_goal']+=p*first_half_goal
 return {k:min(1.,max(0.,v/total)) for k,v in probs.items()}

def bet_assessment(prob,odds):
 if not 1<odds: raise ValueError('La cuota decimal debe ser mayor que 1.')
 return {'prob':prob,'odds':odds,'implied':1/odds,
         'fair_odds':1/prob if prob>0 else float('inf'),
         'expected_roi':prob*odds-1}

def parlay_assessment(probs,odds):
 if not probs or len(probs)!=len(odds): raise ValueError('Faltan selecciones o cuotas.')
 return bet_assessment(prod(probs),prod(odds))
