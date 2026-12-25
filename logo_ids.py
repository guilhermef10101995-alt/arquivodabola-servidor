"""Coleta única dos números de escudos e logos na Highlightly, para conferência visual antes de fixar no app.

Lista fechada: cada pedido a /v1/logos faz no máximo uma consulta, nenhuma se repete depois de dar certo, e para nas últimas 12 do dia.
Guarda só número e nome. Remover quando os números estiverem fixados no app."""
import threading,urllib.parse
BASE='https://soccer.highlightly.net/';KEEP=12
# busca na fonte, país aceito, se também lê a tabela (que traz os clubes)
FIND=(('Premier League','england',True),('Championship','england',True),('La Liga','spain',True),('Bundesliga','germany',True),('Ligue 1','france',True),('Serie A','italy|brazil',True),('Primeira Liga','portugal',True),('Eredivisie','netherlands',True),('Serie D','brazil',True),('UEFA Champions League','',True),('League Cup','england',False))
KNOWN=((62056,'Serie B'),(64609,'Serie C'))
TEAMS=('Amazonas','Floresta','Goiatuba','Nacional AM','Londrina','Club Brugge','Fenerbahce','Viking','Bodo/Glimt','AEK Athens','Sabah','Le Mans','Deportivo La Coruna','Malaga','Racing Santander')
class LogoIds:
 def __init__(self,e):self.e=e;self.lock=threading.Lock();self.queue=[('standings',i,n) for i,n in KNOWN]+[('leagues',*f) for f in FIND]+[('teams',n) for n in TEAMS];self.total=len(self.queue);self.tries={};self.leagues=[];self.teams={};self.errors={}
 def ask(self,path,**q):
  d=self.e.source('hl',BASE+path+'?'+urllib.parse.urlencode(q),{'x-rapidapi-key':self.e.hl_key},100-KEEP)
  if d is None:raise LookupError('quota')
  return d
 def add(self,where,t):
  if type(t.get('id')) is int and t.get('name'):self.teams.setdefault(t['id'],[str(t['name'])[:80],where])
 def step(self):
  from server import date_brt
  if not self.e.hl_key or not self.queue or not self.lock.acquire(blocking=False):return
  try:
   with self.e.lock:
    if self.e.hl_left()<=KEEP:return
    job=self.queue[0]
    try:
     if job[0]=='leagues':
      _,name,land,table=job;more=[]
      for x in self.ask('leagues',leagueName=name,limit=100).get('data') or []:
       c=str((x.get('country') or {}).get('name') or '')
       if type(x.get('id')) is not int or str(x.get('name')).casefold()!=name.casefold() or (land and c.casefold() not in land.split('|')):continue
       self.leagues.append([x['id'],x['name'],c])
       if table:more.append(('standings',x['id'],f"{x['name']} {c}".strip()))
      if not more and table:self.errors[name]='not found'
      self.queue+=more[:2];self.total+=len(more[:2])
     elif job[0]=='standings':
      year=int(date_brt()[:4])
      for g in self.ask('standings',leagueId=job[1],season=year).get('groups') or []:
       for r in g.get('standings') or []:self.add(job[2],r.get('team') or {})
     else:
      d=self.ask('teams',name=job[1],limit=20)
      for t in (d.get('data') if isinstance(d,dict) else d) or []:self.add('busca '+job[1],t)
     self.queue.pop(0)
    except LookupError:pass
    except Exception as ex:
     self.tries[job]=self.tries.get(job,0)+1;self.queue.pop(0)
     if self.tries[job]<2 and getattr(ex,'code',0) not in (400,404):self.queue.append(job)
     else:self.errors[str(job[1])]=type(ex).__name__+str(getattr(ex,'code',''))
  finally:self.lock.release()
 def get(self):
  self.step();return {'pending':len(self.queue),'total':self.total,'leagues':self.leagues,'teams':[[i,*v] for i,v in self.teams.items()],'errors':self.errors}
