"""Leitura e conferência da classificação da Série B vinda da Highlightly."""
import json
from pathlib import Path
from providers import club
SEASON='2027';START='2027-03-20'
CLUBS={r['name'] for r in json.loads(Path(__file__).with_name('serie_b.json').read_text(encoding='utf-8'))['data']['Brasileirão Série B']['seasons'][SEASON]['standings'][0]['rows']}
def pick(*dicts):
 def f(*names):
  for d in dicts:
   for n in names:
    if type(d.get(n)) is int:return d[n]
  raise ValueError('missing field')
 return f
def parse(d):
 """Aceita os dois formatos documentados. Exige os 20 clubes, contas certas e gols batendo; punição só pode tirar pontos."""
 out=[]
 for x in d['groups'][0]['standings']:
  f=pick(x,x.get('total') or {});r=dict(pos=f('position'),name=club(x['team']['name'],True),j=f('played','games'),v=f('won','wins'),e=f('drawn','draws'),d=f('lost','loses','losses'),gp=f('scoredGoals','goalsFor'),gc=f('receivedGoals','goalsAgainst'),p=f('points'))
  if r['j']!=r['v']+r['e']+r['d'] or r['p']>3*r['v']+r['e']:raise ValueError('bad arithmetic')
  out.append(r)
 if {r['name'] for r in out}!=CLUBS or len(out)!=20 or sorted(r['pos'] for r in out)!=list(range(1,21)):raise ValueError('unexpected clubs')
 if sum(r['gp'] for r in out)!=sum(r['gc'] for r in out):raise ValueError('goals mismatch')
 return sorted(out,key=lambda r:r['pos'])
