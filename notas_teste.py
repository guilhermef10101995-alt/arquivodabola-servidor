"""Teste temporário: a fonte manda nota por jogador? Consulta no máximo 5 vezes por execução e só até 29/12/2026.
Só resume o que veio (quantos jogadores, quantos com nota, campos preenchidos). Não alimenta o app."""
import datetime as dt,re,threading,urllib.parse
BASE='https://soccer.highlightly.net';LIMITE=dt.date(2026,12,29)
ALVOS=[('Brazil','2026-11-14',('serie a','serie b')),('England','2026-12-26',('premier league',))]
def fold(x):
 import unicodedata
 return unicodedata.normalize('NFD',str(x or '')).encode('ascii','ignore').decode().lower().strip()
def equipes(d):
 """Aceita lista de times, dicionário com homeTeam/awayTeam ou lista embrulhada, porque o formato real ainda não foi visto."""
 out=[]
 def anda(o,nome=''):
  if isinstance(o,list):
   if o and all(isinstance(x,dict) and ('minutesPlayed' in x or 'matchRating' in x) for x in o):out.append((nome,o));return
   for x in o:anda(x,nome)
  elif isinstance(o,dict):
   t=o.get('team');n=(t.get('name') if isinstance(t,dict) else None) or (o.get('name') if 'players' in o else None) or nome
   for v in o.values():
    if isinstance(v,(list,dict)):anda(v,n)
 anda(d);return out
def nota(p):
 m=re.fullmatch(r'\s*(\d{1,2}(?:[.,]\d+)?)\s*',str(p.get('matchRating') if p.get('matchRating') is not None else ''));v=float(m[1].replace(',','.')) if m else None
 return v if v is not None and 0<v<=10 else None
def resumo(d):
 ts=[];campos={}
 for nome,ps in equipes(d):
  com=[(nota(p),p) for p in ps if nota(p) is not None]
  for p in ps:
   s=p.get('statistics')
   for b in (s if isinstance(s,list) else [s]):
    if isinstance(b,dict):
     for k,v in b.items():
      if v is not None:campos[k]=campos.get(k,0)+1
  melhores=sorted(com,key=lambda x:-x[0])[:3]
  ts.append({'time':nome,'jogadores':len(ps),'jogaram':sum((p.get('minutesPlayed') or 0)>0 for p in ps),'com_nota':len(com),'melhores':[[p.get('name'),v,p.get('minutesPlayed')] for v,p in melhores]})
 return {'times':ts,'campos':campos,'formato':type(d).__name__,'chaves':sorted(d)[:12] if isinstance(d,dict) else sorted(d[0])[:12] if isinstance(d,list) and d and isinstance(d[0],dict) else []}
class Teste:
 def __init__(self,e):self.e=e;self.lock=threading.Lock();self.jogos={};self.res={};self.err={};self.calls=0
 def call(self,path,**q):
  if self.calls>=5:return None
  d=self.e.source('hl',BASE+path+('?'+urllib.parse.urlencode(q) if q else ''),{'x-rapidapi-key':self.e.hl_key},90)
  if d is not None:self.calls+=1
  return d
 def run(self,today=None):
  if (today or dt.date.today())>LIMITE:return {'encerrado':True}
  with self.lock:
   if self.e.hl_key:
    for pais,dia,ligas in ALVOS:
     try:
      if pais not in self.jogos:
       d=self.call('/matches',countryName=pais,date=dia,timezone='America/Sao_Paulo',limit=100)
       if d is None:break
       self.jogos[pais]=[x for x in d.get('data') or [] if isinstance(x,dict)]
      for lg in ligas:
       k=f'{pais} · {lg}'
       if k in self.res:continue
       ok=[x for x in self.jogos[pais] if fold((x.get('league') or {}).get('name'))==lg and 'finished' in fold((x.get('state') or {}).get('description'))]
       if not ok:self.res[k]={'jogo':None,'ligas_no_dia':sorted({str((x.get('league') or {}).get('name')) for x in self.jogos[pais]})[:30]};continue
       x=ok[0];d=self.call(f"/box-score/{x['id']}")
       if d is None:break
       self.res[k]={'jogo':f"{x['homeTeam']['name']} x {x['awayTeam']['name']}",'dia':dia,**resumo(d)}
     except Exception as ex:self.err[pais]=type(ex).__name__+(f' {ex.code}' if hasattr(ex,'code') else '');break
   q=self.e.state.get('quota',{}).get('hl',{});alvo=sum(len(a[2]) for a in ALVOS)
   return {'pronto':len(self.res)==alvo,'resultados':self.res,'erros':self.err,'consultas':self.calls,'saldo':q.get('remaining')}
