"""Pruebas internas del motor; no demuestran precisión predictiva."""
from math import isclose
from model import score_probabilities, bet_assessment, parlay_assessment, MatchRecord, expected_goals, read_recent

p=score_probabilities(1.6,1.2)
assert isclose(p['home_win']+p['draw']+p['away_win'],1,abs_tol=1e-9)
assert isclose(p['over25']+p['under25'],1,abs_tol=1e-9)
assert p['home_win_and_over25']<=min(p['home_win'],p['over25'])
assert p['home_win_and_first_half_goal']<=min(p['home_win'],p['first_half_over05'])
assert isclose(p['home_win']+p['away_win']+p['draw'],1,abs_tol=1e-9)
assert bet_assessment(.5,2.)['expected_roi']==0
assert isclose(parlay_assessment([.5,.5],[2,2])['prob'],.25)
sample=[MatchRecord(f'2026-10-{i:02d}T12:00:00+00:00','home' if i%2 else 'away',2,1,'Equipo') for i in range(1,11)]
lh,la=expected_goals(sample,sample)
assert .25<=lh<=3.75 and .25<=la<=3.75
fake=[{'fixture':{'status':{'short':'FT'},'date':'2026-10-30T12:00:00+00:00'},
       'teams':{'home':{'id':1,'name':'Local'},'away':{'id':2,'name':'Visita'}},
       'goals':{'home':2,'away':1}}]
assert len(read_recent(fake,1,'2026-11-05T12:00:00+00:00'))==1
assert len(read_recent(fake,1,'2026-10-20T12:00:00+00:00'))==0
print('OK: 11 validaciones de consistencia matemática y filtrado temporal.')
