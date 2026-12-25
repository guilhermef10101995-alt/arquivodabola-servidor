"""Classificações prontas da Highlightly (Brasil e América do Sul). IDs conferidos com a chave em 25/12/2026 por /v1/diag.

Uma consulta serve todos os aparelhos. Temporada em andamento: no máximo 1 a cada 30 min por campeonato, só quando alguém abre.
Para nas últimas 30 consultas do dia, que ficam para os placares. Tabela que não confere é descartada."""
import urllib.parse
from providers import club
LEAGUES={'Brasileirão Série B':(62056,'serie b'),'Brasileirão Série C':(64609,'serie c'),'Copa do Nordeste':(521596,'copa do nordeste'),'Libertadores':(11847,'conmebol libertadores'),
 'Paulistão':(405009,'paulista a1'),'Carioca':(531808,'carioca 1'),'Mineiro':(536063,'mineiro 1'),'Gauchão':(406711,'gaucho 1'),'Paranaense':(516490,'paranaense 1'),'Catarinense':(514788,'catarinense 1'),'Goiano':(535212,'goiano 1'),'Baiano':(513086,'baiano 1'),'Pernambucano':(530106,'pernambucano 1'),'Cearense':(519043,'cearense 1'),'Alagoano':(66311,'alagoano'),'Paraense':(534361,'paraense'),'Mato-Grossense':(536914,'matogrossense')}
RESERVE=30
# Nome da fonte (sem acento) -> nome do app. Só vale dentro da competição, para não trocar clubes homônimos.
NAMES_BR={'guarani campinas':'Guarani','paysandu sc':'Paysandu','athletico paranaense':'Athletico-PR','athletico pr':'Athletico-PR','athletico':'Athletico-PR','botafogo pb':'Botafogo-PB','portuguesa rj':'Portuguesa-RJ','ao itabaiana':'Itabaiana','maranhao ac':'Maranhão','ferroviario':'Ferroviário','ypiranga rs':'Ypiranga-RS','retro fc brasil':'Retrô','fluminense pi':'Fluminense-PI','primavera sp':'Primavera-SP','madureira ec':'Madureira','uniao trabalhadores':'URT','democrata gv':'Democrata-GV','north esporte':'North','guarani de bage':'Guarany de Bagé','inter santa maria':'Inter de Santa Maria','foz do iguacu':'Foz do Iguaçu','independiente fsj':'Independente São-Joseense','andraus brasil':'Andraus','aruko sports':'Galo Maringá','porto ba':'Porto-BA','barcelona ba':'Barcelona-BA','atletico alagoinhas':'Atlético de Alagoinhas','maguary pe':'Maguary','quixada':'Quixadá','maracanau':'Maracanã','pague menos':'Tirol','cruzeiro arapiraca':'Cruzeiro de Arapiraca','capitao poco':'Capitão Poço','sao raimundo pa':'São Raimundo-PA','amazonia pa':'Amazônia','bragantino pa':'Bragantino-PA','sao francisco':'São Francisco-PA','ceov operario':'Operário VG','sport sinop':'Sinop','nova mutum ec':'Nova Mutum','primavera mg':'Primavera-MT','operario mt':'Operário-MT','jacuipense':'Jacuipense'}
NAMES_SA={'club nacional':'Nacional','penarol montevideo':'Peñarol','independ rivadavia':'Independiente Rivadavia','libertad asuncion':'Libertad','independiente medellin':'Independiente Medellín','universidad catolica':'Universidad Católica','estudiantes de la plata':'Estudiantes'}
PHASES=(('championship','Fase final'),('relegation','Quadrangular do rebaixamento'),('second stage','Segunda fase'),('first stage','Primeira fase'),('regular season','Primeira fase'),('taca guanabara','Taça Guanabara'))
ORDER={'Fase final':0,'Segunda fase':1,'Quadrangular do rebaixamento':9}
def team(raw,br):
 from server import fold
 k=' '.join(w for w in __import__('re').findall(r'[a-z0-9]+',_plain(raw)))
 if br and k.startswith('maracana'):return 'Maracanã' # a fonte usa o nome da cidade, com grafia variável
 return (NAMES_BR if br else NAMES_SA).get(k) or club(raw,br)
def _plain(s):
 import unicodedata
 return ''.join(c for c in unicodedata.normalize('NFKD',s.lower()) if not unicodedata.combining(c))
def split(rows):
 """A fonte às vezes manda dois grupos numa lista só, emendados ou intercalados: a posição se repete.
 A enésima vez que a posição aparece é do enésimo grupo. Se não fechar 1, 2, 3... em cada um, não mexe."""
 parts=[];seen={}
 for r in rows:
  k=seen[r['pos']]=seen.get(r['pos'],-1)+1
  while len(parts)<=k:parts.append([])
  parts[k].append(r)
 if len(parts)>1 and all(len(p)>=3 and sorted(r['pos'] for r in p)==list(range(1,len(p)+1)) for p in parts):return [sorted(p,key=lambda r:r['pos']) for p in parts]
 return [sorted(rows,key=lambda r:r['pos'])]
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
  rows=[];bonus='relegation' in str(g.get('name') or '').lower() # há regulamento que dá ponto extra no quadrangular
  for x in g.get('standings') or []:
   f=pick(x,x.get('total') or {});raw=str(x['team']['name']).strip()
   r=dict(pos=f('position'),name=team(raw,br),j=f('played','games'),v=f('won','wins'),e=f('drawn','draws'),d=f('lost','loses','losses'),gp=f('scoredGoals','goalsFor'),gc=f('receivedGoals','goalsAgainst'),p=f('points'))
   if not r['name'] or r['j']!=r['v']+r['e']+r['d'] or r['p']>3*r['v']+r['e']+(3 if bonus else 0):raise ValueError('bad arithmetic '+'/'.join(str(r[k]) for k in ('name','j','v','e','d','p')))
   rows.append(r)
  if len({r['name'] for r in rows})!=len(rows):raise ValueError('repeated club')
  if not rows:continue
  label=group(str(g.get('name') or ''),len(d['groups']));parts=split(rows)
  for i,part in enumerate(parts):out.append({'group':' · '.join(x for x in (label,'Grupo '+'ABCDEFGH'[i] if len(parts)>1 else '') if x),'rows':part})
 return sorted(out,key=lambda g:(ORDER.get(g['group'].split(' · ')[0],5),g['group']))
def group(n,total):
 if total<2:return ''
 import re
 low=_plain(n);phase=next((v for k,v in PHASES if k in low),'');m=re.search(r'\b(?:group|grupo)\s+([a-h]|\d)\b',low)
 return ' · '.join(x for x in (phase,'Grupo '+m[1].upper() if m else '') if x) or n.strip()[:60]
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
