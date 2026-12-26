"""Lances, escalações e estatísticas de uma partida, pela Highlightly, só do que alguém acompanha.

O plano grátis dá 100 consultas por dia. Por isso o servidor só busca o detalhe de um jogo quando um aparelho
abre a partida ou pede aviso dela, e reparte o saldo pelos minutos que faltam. Nada é deduzido: o que a fonte não manda fica vazio."""
import datetime as dt,re,urllib.parse
BASE='https://soccer.highlightly.net'
COUNTRY={'Premier League':'England','Championship':'England','La Liga':'Spain','Serie A (Itália)':'Italy','Bundesliga':'Germany','Ligue 1':'France','Liga Portugal':'Portugal','Eredivisie':'Netherlands'}
LEAGUE={'Champions League':'UEFA Champions League'}
EVENT={'goal':'gol','own goal':'gol_contra','penalty':'gol_penalti','yellow card':'amarelo','red card':'vermelho','substitution':'substituicao','var goal confirmed':'var','var goal cancelled':'gol_anulado','var goal cancelled - offside':'gol_anulado','var penalty':'var','var penalty cancelled':'var'}
DETAIL={'var goal confirmed':'Gol confirmado','var goal cancelled - offside':'Impedimento','var penalty':'Pênalti marcado','var penalty cancelled':'Pênalti anulado'}
GOALS=('gol','gol_penalti','gol_contra')
POSITION={'goalkeeper':'Goleiro','defender':'Defensor','midfielder':'Meio-campista','forward':'Atacante'}
STAT={'possession':'possession','ball possession':'possession','total shots':'shots','shots':'shots','shots total':'shots','shots on target':'shots_on_target','shots on goal':'shots_on_target','corners':'corners','corner kicks':'corners','fouls':'fouls','fouls committed':'fouls','offsides':'offsides','yellow cards':'yellow_cards','red cards':'red_cards','total passes':'passes','passes':'passes','passes total':'passes','pass accuracy':'pass_accuracy','passes accuracy':'pass_accuracy','goalkeeper saves':'saves','saves':'saves','expected goals':'xg','expected goals xg':'xg','xg':'xg'}
def kickoff(g):
 from server import BRT
 return dt.datetime.fromisoformat(f"{g['date']}T{g['time']}").replace(tzinfo=BRT).timestamp() if g.get('time') else None
def side_of(team,x):
 t=(team or {}).get('id')
 return 'home' if t is not None and t==(x.get('homeTeam') or {}).get('id') else 'away' if t is not None and t==(x.get('awayTeam') or {}).get('id') else ''
def events(x,now,score=None):
 """O id não leva o minuto, que a fonte às vezes corrige."""
 out=[];seen={}
 for e in x.get('events') or []:
  if not isinstance(e,dict):continue
  raw=str(e.get('type') or '').strip().lower();typ=EVENT.get(raw);side=side_of(e.get('team'),x)
  if not typ or not side:continue
  # na substituição, "player" é quem sai e "substituted" é quem entra (conferido em jogo real, 26/12/2026)
  who=str((e.get('substituted') if typ=='substituicao' else None) or e.get('player') or '').strip();base=f"hl:{typ}:{side}:{e.get('playerId') or who}";seen[base]=seen.get(base,0)+1
  detail=DETAIL.get(raw) or ('Saiu: '+str(e['player']) if typ=='substituicao' and e.get('substituted') and e.get('player') else 'Assistência: '+str(e['assist']) if typ=='gol' and e.get('assist') else '')
  out.append({'id':f'{base}:{seen[base]}','type':typ,'side':side,'player':who,'minute':str(e.get('time') or '').strip().rstrip("'"),'detail':detail,'observed_at':now,'source':'Highlightly'})
 if score:
  def tally(es):return tuple(sum(e['type'] in GOALS and e['side']==s for e in es) for s in ('home','away'))
  if tally(out)!=score:
   flip=[dict(e,side={'home':'away','away':'home'}[e['side']]) if e['type']=='gol_contra' else e for e in out]
   if tally(flip)==score:out=flip
 n={'home':0,'away':0}
 for e in out:
  if e['type'] in GOALS:n[e['side']]+=1;e.update(hs=n['home'],**{'as':n['away']})
 return out
def statistics(x,now,unknown=None):
 from server import fold
 values={}
 for t in x.get('statistics') or []:
  side=side_of(t.get('team'),x)
  if not side:continue
  got={}
  for s in t.get('statistics') or []:
   name=fold(s.get('displayName') or '');v=s.get('value')
   if type(v) not in (int,float):continue
   got[name]=v;k=STAT.get(name)
   if not k:
    if unknown is not None:unknown.add(name[:60])
    continue
   if k in ('possession','pass_accuracy') and 0<v<=1:v=round(v*100)
   elif k!='xg' and float(v).is_integer():v=int(v)
   values.setdefault(k,{})[side]=v
  if side not in values.get('shots',{}) and all(type(got.get(k)) in (int,float) for k in ('shots on target','shots off target','blocked shots')):values.setdefault('shots',{})[side]=int(got['shots on target']+got['shots off target']+got['blocked shots'])
  if side not in values.get('pass_accuracy',{}) and got.get('total passes') and 'successful passes' in got:values.setdefault('pass_accuracy',{})[side]=round(100*got['successful passes']/got['total passes'])
 return {'values':values,'source':'Highlightly','observed_at':now} if values else None
def lineups(d,now):
 out={}
 for side,k in (('home','homeTeam'),('away','awayTeam')):
  t=d.get(k) or {};flat=[p for row in t.get('initialLineup') or [] for p in (row if isinstance(row,list) else [row]) if isinstance(p,dict)]
  if len(flat)!=11:continue
  man=lambda p:{'name':str(p.get('name') or ''),'number':p.get('number'),'position':POSITION.get(str(p.get('position') or '').lower(),'')}
  f=str(t.get('formation') or '');out[side]={'starters':[man(p) for p in flat],'bench':[man(p) for p in t.get('substitutes') or [] if isinstance(p,dict)],'formation':f if re.fullmatch(r'\d(-\d){1,5}',f) else '','confirmed':True,'source':'Highlightly','observed_at':now}
 return out
class LiveDetails:
 def __init__(self,e):self.e=e;self.watch={};self.ids={};self.look={};self.at={};self.lineup_at={};self.final=set();self.unknown=set();self.error='';self.got={};self.seen_lineup=''
 def game(self,key):return next((g for g in self.e.state['games'] if g['key']==key),None)
 def want(self,keys,follow=False,now=None):
  from server import stamp
  now=stamp() if now is None else now;new=False
  with self.e.lock:
   for key in keys[:5]:
    g=self.game(key);k=g and kickoff(g)
    if not k or not -3600<=now-k<=4*3600 or g['status'] in ('adiado','cancelado') or (key not in self.watch and len(self.watch)>=8):continue
    until=k+3*3600 if follow else now+600
    new=new or key not in self.watch;self.watch[key]=max(self.watch.get(key,0),until)
  if new:self.e.wake.set()
  return new
 def call(self,path,**q):return self.e.source('hl',BASE+path+('?'+urllib.parse.urlencode(q) if q else ''),{'x-rapidapi-key':self.e.hl_key},90)
 def find(self,g,now):
  """Acha o id do jogo na Highlightly. Uma consulta resolve todos os jogos do país naquele dia."""
  if g['key'] in self.ids:return self.ids[g['key']]
  if g.get('provider_id','').startswith('hl:'):self.ids[g['key']]=g['provider_id'][3:];return self.ids[g['key']]
  q={'leagueName':LEAGUE[g['competition']]} if g['competition'] in LEAGUE else {'countryName':COUNTRY[g['competition']]} if g['competition'] in COUNTRY else None
  if not q:return None
  slot=(next(iter(q.values())),g['date'])
  if now-self.look.get(slot,0)<1800:return None
  self.look[slot]=now
  from providers import same_club,when_brt
  rows=[]
  for page in range(2):
   d=self.call('/matches',date=g['date'],timezone='America/Sao_Paulo',limit=100,offset=page*100,**q)
   if not d or not isinstance(d.get('data'),list):break
   rows+=d['data']
   if (page+1)*100>=int((d.get('pagination') or {}).get('totalCount') or 0):break
  for r in self.e.state['games']:
   if r['date']!=g['date'] or r['competition'] not in (COUNTRY if 'countryName' in q else LEAGUE) or r['key'] in self.ids:continue
   both=[];one=[]
   for x in rows:
    try:a=same_club(r['home'],x['homeTeam']['name']);b=same_club(r['away'],x['awayTeam']['name']);w=when_brt(x['date']).strftime('%H:%M')
    except (KeyError,TypeError,ValueError):continue
    if a and b:both.append(x['id'])
    elif (a or b) and w==r['time']:one.append(x['id'])
   hit=both if both else one
   if len(hit)==1:self.ids[r['key']]=str(hit[0])
  return self.ids.get(g['key'])
 def interval(self,live,now):
  """Reparte o saldo do dia pelo tempo de jogo que falta, guardando uma reserva para os placares do Brasil."""
  from providers import HL_COMP,live_window
  br=any(g['competition'] in HL_COMP.values() and g['status'] in ('previsto','ao_vivo') and g['date']==dt.date.fromtimestamp(now).isoformat() for g in self.e.state['games'])
  usable=self.e.hl_left()-(35 if br else 8);need=sum(max(600,kickoff(g)+7200-now) for g in live)
  return None if usable<=0 else min(1800,max(120,need/usable))
 def tick(self,now=None):
  from server import stamp,TERMINAL
  if not self.e.hl_key:return 0
  now=stamp() if now is None else now;calls=0
  with self.e.lock:
   self.watch={k:v for k,v in self.watch.items() if v>now and self.game(k)};self.final={k for k in self.final if self.game(k)}
   todo=[g for k in self.watch if (g:=self.game(k)) and k not in self.final and now-kickoff(g)>=-2700]
   gap=self.interval(todo,now) if todo else None
   if not gap:return 0
   for g in todo:
    key=g['key'];began=now-kickoff(g)
    try:
     mid=self.find(g,now)
     if not mid:continue
     if 'lineups' not in g and now-self.lineup_at.get(key,0)>=900 and began<4*3600:
      self.lineup_at[key]=now;d=self.call('/lineups/'+mid);calls+=1
      if isinstance(d,list) and d:d=d[0]
      l=lineups(d,now) if isinstance(d,dict) else {}
      self.seen_lineup=f"{type(d).__name__} "+'/'.join(str(sum(len(x) if isinstance(x,list) else 1 for x in ((d.get(k) or {}).get('initialLineup') or []))) for k in ('homeTeam','awayTeam')) if isinstance(d,dict) else type(d).__name__
      if l:self.apply(key,{'lineups':l},now)
     if began>=0 and now-self.at.get(key,0)>=gap:
      self.at[key]=now;d=self.call('/matches/'+mid);calls+=1;x=d[0] if isinstance(d,list) and d else d
      if isinstance(x,dict):
       self.update(key,x,now)
       if self.game(key)['status'] in TERMINAL:self.final.add(key)
     self.error=''
    except Exception as ex:self.error=type(ex).__name__+(f' {ex.code}' if hasattr(ex,'code') else '')
   self.e.save()
  return calls
 def apply(self,key,part,now):
  from match_details import details
  self.game(key).update(details({**{k:v for k,v in self.game(key).items() if k in ('lineups','statistics')},**part},'Highlightly',now))
 def update(self,key,x,now):
  from server import merge,clean,event_list
  from providers import HL_STATUS
  from score_events import track
  g=self.game(key);before={key:dict(g)};st=x.get('state') or {};desc=str(st.get('description') or '').strip().lower();status=HL_STATUS.get(desc)
  m=re.fullmatch(r'\s*(\d{1,2})\s*-\s*(\d{1,2})\s*',str((st.get('score') or {}).get('current') or ''));score=(int(m[1]),int(m[2])) if m else None
  if status in ('ao_vivo','finalizado') and score:
   base=g['note'].split(' · ')[0] if g['note'].startswith('Rodada') else '';clock=st.get('clock')
   note=' · '.join(v for v in (base,'Intervalo' if desc=='half time' else f"{clock}'" if status=='ao_vivo' and type(clock) is int else '') if v)
   new=clean({**{k:g[k] for k in ('date','time','home','away','competition','venue','provider_id','post')},'status':status,'hs':score[0],'as':score[1],'note':note,'source':'Highlightly','priority':max(2,g['priority']) if g['priority']<3 else 2,'observed_at':now})
   self.e.state['games']=merge(self.e.state['games'],[new]);g=self.game(key)
  old={e['id']:e for e in g['events']};first=not any(i.startswith('hl:') for i in old) and key not in self.got
  fresh=event_list(events(x,now,score),'Highlightly');n={'home':0,'away':0}
  for e in fresh:
   if e['type'] in GOALS:n[e['side']]+=1
   if e['id'] in old:e.update(observed_at=old[e['id']]['observed_at'],quiet=old[e['id']].get('quiet',False))
   else:e['quiet']=first or e['type'] in GOALS and any(i.startswith(f"placar:{e['side']}{n[e['side']]}") for i in old)
  self.got[key]=len(fresh)
  if fresh:
   keep=[e for e in g['events'] if not e['id'].startswith('hl:') and not (e['id'].startswith('placar:') and e['type'] in GOALS and int(re.sub(r'\D','',e['id']) or 0)<=n[e['side']])]
   g['events']=sorted(keep+fresh,key=lambda e:(e['type']=='fim',order(e)))[-250:]
  s=statistics(x,now,self.unknown)
  if s:self.apply(key,{'statistics':s},now)
  track(self.e.state['games'],before,now)
 def status(self):return {'watching':len(self.watch),'matched':len(self.ids),'events':sum(self.got.values()),'unknown_stats':sorted(self.unknown)[:40],'lineup_shape':self.seen_lineup,'last':int(max(self.at.values(),default=0)),'error':self.error}
def order(e):
 m=re.match(r'(\d+)(?:\+(\d+))?',e.get('minute') or '')
 return (-1,0) if e['type']=='inicio' else (45,99) if e['type']=='intervalo' else (int(m[1]),int(m[2] or 0)) if m else (200,0)
