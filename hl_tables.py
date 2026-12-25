"""Classificações prontas da Highlightly (Brasil e América do Sul). IDs conferidos com a chave em 25/12/2026 por /v1/diag.

Uma consulta serve todos os aparelhos. Temporada em andamento: no máximo 1 a cada 30 min por campeonato, só quando alguém abre.
Para nas últimas 30 consultas do dia, que ficam para os placares. Tabela que não confere é descartada."""
import urllib.parse
from providers import club
LEAGUES={'Brasileirão Série B':(62056,'serie b'),'Brasileirão Série C':(64609,'serie c'),'Copa do Nordeste':(521596,'copa do nordeste'),'Libertadores':(11847,'conmebol libertadores'),
 'Paulistão':(405009,'paulista a1'),'Carioca':(531808,'carioca 1'),'Mineiro':(536063,'mineiro 1'),'Gauchão':(406711,'gaucho 1'),'Paranaense':(516490,'paranaense 1'),'Catarinense':(514788,'catarinense 1'),'Goiano':(535212,'goiano 1'),'Baiano':(513086,'baiano 1'),'Pernambucano':(530106,'pernambucano 1'),'Cearense':(519043,'cearense 1'),'Alagoano':(66311,'alagoano'),'Paraense':(534361,'paraense'),'Mato-Grossense':(536914,'matogrossense')}
RESERVE=30
def pick(*dicts):
 def f(*names):
  for d in dicts:
   for n in names:
    if type(d.get(n)) is int:return d[n]
  raise ValueError('missing field')
 return f
def parse(d,name):
 from server import fold
 got=fold((d.get('league') or {}).get('name') or '')
 if got!=LEAGUES[name][1]:raise ValueError('unexpected league')
 br=name!='Libertadores';out=[]
 for g in d.get('groups') or []:
  rows=[]
  for x in g.get('standings') or []:
   f=pick(x,x.get('total') or {});raw=str(x['team']['name']).strip()
   r=dict(pos=f('position'),name=club(raw,br),j=f('played','games'),v=f('won','wins'),e=f('drawn','draws'),d=f('lost','loses','losses'),gp=f('scoredGoals','goalsFor'),gc=f('receivedGoals','goalsAgainst'),p=f('points'))
   if not r['name'] or r['j']!=r['v']+r['e']+r['d'] or r['p']>3*r['v']+r['e']:raise ValueError('bad arithmetic')
   rows.append(r)
  if len({r['name'] for r in rows})!=len(rows):raise ValueError('repeated club')
  if rows:out.append({'group':group(str(g.get('name') or ''),len(d['groups'])),'rows':sorted(rows,key=lambda r:r['pos'])})
 return out
def group(n,total):
 if total<2:return ''
 return n.replace('Group','Grupo').strip()[:60]
class HLTables:
 def __init__(self,e):self.e=e;self.data={}
 def fetch(self,name,season):
  import server
  url='https://soccer.highlightly.net/standings?'+urllib.parse.urlencode({'leagueId':LEAGUES[name][0],'season':season})
  try:d=self.e.source('hl',url,{'x-rapidapi-key':self.e.hl_key},90)
  except Exception as ex:
   if getattr(ex,'code',None) in (400,404):return [] # temporada ainda sem tabela
   raise
  return None if d is None else parse(d,name) if d.get('groups') else []
 def get(self,name):
  import server
  none={'competition':name,'supported':False}
  if name not in LEAGUES or not self.e.hl_key:return none
  with self.e.lock:
   c=self.data.setdefault(name,{});now=server.stamp();year=int(server.date_brt()[:4])
   old=c.get('rows') and c['season']!=str(year);wait=43200 if old else 1800
   if now-c.get('tried',0)>=wait and self.e.hl_left()>RESERVE:
    c['tried']=now
    try:
     for season in ((year,) if old else (year,year-1)):
      rows=self.fetch(name,season)
      if rows and any(r['j'] for g in rows for r in g['rows']):c.update(rows=rows,season=str(season),at=now);c.pop('error',None);break
      if rows is None:break
    except Exception as ex:c['error']=type(ex).__name__+(':'+str(ex) if type(ex) is ValueError else '')
   if not c.get('rows'):return none
   return {'competition':name,'supported':True,'pending':False,'season':c['season'],'standings':c['rows'],'standings_at':c['at']}
 def status(self):return {k:{'season':v.get('season'),'error':v.get('error','')} for k,v in self.data.items()}
