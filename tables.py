"""Classificação, artilharia e calendário completo por competição (football-data.org).

Um único trabalhador consulta a fonte; todo aparelho lê a cópia guardada aqui. Nada é calculado nem estimado:
posição e pontos são os recebidos. Limite da fonte: 10 consultas/min; aqui usamos no máximo 8 e deixamos 2 para os placares."""
import threading,urllib.error
from providers import FD_COMP,club,football_data,rows,tokens,_fold
BASE='https://api.football-data.org/v4/competitions/'
CODE={v:k for k,v in FD_COMP.items()}
PARTS={'standings':'/standings','scorers':'/scorers?limit=30','matches':'/matches'}
ASKED={'standings':900,'scorers':1800,'matches':10800}   # alguém abriu a competição
IDLE={'standings':21600,'scorers':21600,'matches':43200} # adiantar serviço
KEEP=('key','date','time','home','away','hs','as','status','competition','note','source','priority','provider_id','observed_at')
GROUP={'GROUP_'+c:'Grupo '+c for c in 'ABCDEFGHIJKLMNOP'}
def num(v):return v if type(v) is int else None
def season_label(s):
 a,b=str((s or {}).get('startDate') or '')[:4],str((s or {}).get('endDate') or '')[:4]
 if not (a.isdigit() and b.isdigit()):return ''
 return a if a==b else a+'/'+b
def resolver(names):
 """Usa o nome que o app já conhece naquela competição, só quando há um único candidato."""
 names=sorted(set(names));cache={}
 def f(raw):
  n=club(raw)
  if n in cache:return cache[n]
  exact=[x for x in names if _fold(x)==_fold(n)]
  if exact:out=exact[0]
  else:
   t=tokens(n);near=[x for x in names if tokens(x)<=t or t<=tokens(x)];out=near[0] if len(near)==1 else n
  cache[n]=out;return out
 return f
def standings(data,name_of):
 out=[]
 for s in data['standings']:
  if s.get('type')!='TOTAL':continue
  table=[]
  for r in s.get('table') or []:
   v=dict(pos=num(r.get('position')),name=name_of(r['team']['name']),j=num(r.get('playedGames')),v=num(r.get('won')),e=num(r.get('draw')),d=num(r.get('lost')),gp=num(r.get('goalsFor')),gc=num(r.get('goalsAgainst')),p=num(r.get('points')))
   if any(x is None for x in v.values()):raise ValueError('incomplete table') # tabela pela metade não é publicada
   table.append(v)
  g=str(s.get('group') or '')
  if table:out.append({'group':GROUP.get(g.upper().replace(' ','_'),g),'rows':table})
 return out
def scorers(data,name_of):
 out=[]
 for r in data['scorers']:
  n=str((r.get('player') or {}).get('name') or '').strip();g=num(r.get('goals'))
  if n and g:out.append(dict(name=n,team=name_of(r['team']['name']),goals=g,assists=num(r.get('assists')),penalties=num(r.get('penalties'))))
 return sorted(out,key=lambda r:-r['goals'])
class Tables:
 def __init__(self,engine,clock,fetch):
  self.e=engine;self.clock=clock;self.fetch=fetch;self.data={};self.tried={};self.errors={};self.calls=[];self.total=0
  self.wanted=[];self.cond=threading.Condition()
 def room(self,limit):
  now=self.clock();self.calls=[t for t in self.calls if now-t<60];return len(self.calls)<limit
 def stale(self,name,ages):
  now=self.clock();return [p for p in PARTS if now-self.tried.get((name,p),0)>=ages[p]]
 def refresh(self,name,part):
  code=CODE[name];now=self.clock();self.tried[(name,part)]=now;self.calls.append(now);self.total+=1
  try:
   d,_=self.fetch(BASE+code+PARTS[part],{'X-Auth-Token':self.e.fd_key})
   with self.e.lock:known=[n for g in self.e.state['games'] if g['competition']==name and not g['source'].startswith('football-data') for n in (g['home'],g['away'])]
   name_of=resolver(known)
   if part=='standings':value=standings(d,name_of)
   elif part=='scorers':value=scorers(d,name_of)
   else:
    if not isinstance(d.get('matches'),list):raise ValueError('provider format')
    value=[]
    from server import clean
    for g in rows([{'competition':{'code':code},**m} for m in d['matches']],football_data,now):
     g=clean({**g,'home':name_of(g['home']),'away':name_of(g['away'])})
     if g:value.append({k:g[k] for k in KEEP if k in g})
   s=season_label(d.get('season') or next((m.get('season') for m in d.get('matches') or [] if m.get('season')),None))
   with self.cond:
    c=self.data.setdefault(name,{'season':s})
    if s and c['season'] and s!=c['season']:c.clear() # virou a temporada: não mistura partes antigas
    if s or 'season' not in c:c['season']=s
    c[part]=value;c[part+'_at']=now;self.errors.pop(name+':'+part,None);self.cond.notify_all()
  except Exception as ex:
   code=getattr(ex,'code',None);self.errors[name+':'+part]=f'HTTP {code}' if code else type(ex).__name__
   if code==429:self.calls+= [now]*8;self.tried.pop((name,part),None)
   with self.cond:
    if code in (403,404):self.data.setdefault(name,{'season':''}).setdefault(part,None) # a fonte não oferece esta parte
    self.cond.notify_all()
 def step(self):
  """Faz no máximo uma consulta. Devolve True se fez."""
  if not self.e.fd_key:return False
  with self.cond:wanted=list(self.wanted)
  for name in wanted:
   parts=self.stale(name,ASKED)
   if parts:
    if not self.room(8):return False
    self.refresh(name,parts[0]);return True
   with self.cond:
    if name in self.wanted:self.wanted.remove(name)
  if self.room(5):
   for name in FD_COMP.values():
    parts=self.stale(name,IDLE)
    if parts:self.refresh(name,parts[0]);return True
  return False
 def run(self):
  while True:
   try:worked=self.step()
   except Exception as ex:print(type(ex).__name__,flush=True);worked=False
   if not worked:
    with self.cond:self.cond.wait(5)
 def get(self,name,wait=12):
  """Resposta para o app. Com cópia guardada responde na hora; sem cópia, espera a primeira consulta."""
  if name not in CODE or not self.e.fd_key:return {'competition':name,'supported':False}
  ready=lambda:all(p in self.data.get(name,{}) for p in PARTS)
  with self.cond:
   if name in self.wanted:self.wanted.remove(name)
   self.wanted.insert(0,name);del self.wanted[12:];self.cond.notify_all()
   if not ready():self.cond.wait_for(ready,wait)
   c=dict(self.data.get(name,{}))
  return {'competition':name,'supported':True,'pending':not all(p in c for p in PARTS),**c}
 def status(self):return {'calls':self.total,'ready':sorted(self.data),'errors':dict(self.errors)}
