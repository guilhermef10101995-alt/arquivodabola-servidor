"""Arquivo da Bola Data Engine 0.10.11 — single process, Python 3.10+, stdlib."""
import gzip
import os,json,time,threading,math,datetime as dt,unicodedata,re,urllib.request,urllib.parse,urllib.error,hmac
from pathlib import Path
from html.parser import HTMLParser
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from zoneinfo import ZoneInfo
from competitions import summarize
from match_details import details, merge_details
from collectors import BASE as OPEN_BASE, SOURCES as OPEN_SOURCES, season_for, import_openfootball
BRT=ZoneInfo('America/Sao_Paulo'); UTC=dt.timezone.utc
WP='https://public-api.wordpress.com/wp/v2/sites/futebolbrasileiro10101995-eulik.wordpress.com/pages/666?_fields=content,modified_gmt'
NEWS='https://public-api.wordpress.com/wp/v2/sites/futebolbrasileiro10101995-eulik.wordpress.com/posts?per_page=10&_fields=id,date_gmt,title'
API='https://v3.football.api-sports.io/fixtures'
STATUS={'NS':'previsto','TBD':'previsto','1H':'ao_vivo','HT':'ao_vivo','2H':'ao_vivo','ET':'ao_vivo','BT':'ao_vivo','P':'ao_vivo','LIVE':'ao_vivo','FT':'finalizado','AET':'finalizado','PEN':'finalizado','PST':'adiado','CANC':'cancelado','SUSP':'interrompido','INT':'interrompido','ABD':'interrompido','AWD':'finalizado','WO':'finalizado'}
TERMINAL={'finalizado','cancelado'}
ALIASES={'paris saint germain':'psg','paris saint-germain':'psg','manchester city':'manchester city','athletico paranaense':'athletico pr','rb bragantino':'red bull bragantino','red bull bragantino':'red bull bragantino','sao paulo fc':'sao paulo','flamengo rj':'flamengo','serie a':'serie a'}
def fold(x):
 s=''.join(c for c in unicodedata.normalize('NFKD',str(x).lower()) if not unicodedata.combining(c));s=' '.join(re.findall(r'[a-z0-9]+',s));return ALIASES.get(s,s)
def stamp():return time.time()
def date_brt(offset=0):return (dt.datetime.now(BRT).date()+dt.timedelta(days=offset)).isoformat()
def integer(x):return x if type(x) is int and 0<=x<=99 else None
EVENT_TYPES={'gol','gol_penalti','gol_contra','amarelo','vermelho','substituicao','inicio','intervalo','fim','var','gol_anulado'}
def event_list(items,source):
 if not isinstance(items,list):return []
 out={}
 for e in items[:250]:
  if not isinstance(e,dict) or e.get('type') not in EVENT_TYPES or e.get('side','') not in ('home','away','') or not isinstance(e.get('id'),str) or not e['id'].strip():continue
  try:seen=float(e['observed_at'])
  except (KeyError,ValueError,TypeError):continue
  if not math.isfinite(seen) or seen<=0 or seen>stamp()+60:continue
  minute=str(e.get('minute') or '')
  if not re.fullmatch(r'\d{1,3}(?:\+\d{1,2})?',minute):minute=''
  out[e['id'][:100]]={'id':e['id'][:100],'type':e['type'],'side':e.get('side',''),'player':str(e.get('player') or '')[:150],'minute':minute,'detail':str(e.get('detail') or '')[:250],'source':str(e.get('source') or source)[:300],'observed_at':seen,'cancelled':e.get('cancelled') is True,'hs':integer(e.get('hs')),'as':integer(e.get('as'))}
 return list(out.values())
def merge_events(old,new):
 result={e['id']:e for e in old}
 for e in new:
  if e['id'] not in result or e['observed_at']>=result[e['id']]['observed_at']:result[e['id']]=e
 return list(result.values())[-250:]

def clean(g):
 if not isinstance(g,dict):return None
 try: dt.date.fromisoformat(g['date'])
 except (ValueError,KeyError,TypeError):return None
 if not all(isinstance(g.get(k),str) and g[k].strip() for k in ('home','away','competition','source')) or g.get('status') not in set(STATUS.values()):return None
 out={k:str(g.get(k) or '')[:300] for k in ('date','time','home','away','competition','source','venue','note','provider_id')}
 out.update(status=g['status'],hs=integer(g.get('hs')),as_=integer(g.get('as')),post=g.get('post') if type(g.get('post')) is int else 0)
 out['as']=out.pop('as_');out['observed_at']=float(g.get('observed_at') or stamp());out['priority']=int(g.get('priority',1));out['key']='|'.join(fold(out[k]) for k in ('date','competition','home','away'))
 if out['status'] in ('ao_vivo','finalizado') and (out['hs'] is None or out['as'] is None):return None
 if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',out['time']):out['time']=''
 out['events']=event_list(g.get('events'),out['source']);out.update(details(g,out['source'],stamp()))
 return out
class Table(HTMLParser):
 def __init__(self):super().__init__();self.rows=[];self.row=None;self.cell=None
 def handle_starttag(self,tag,attrs):
  if tag=='tr':self.row=[]
  if tag=='td' and self.row is not None:self.cell=[]
 def handle_data(self,d):
  if self.cell is not None:self.cell.append(d)
 def handle_endtag(self,tag):
  if tag=='td' and self.cell is not None:self.row.append(''.join(self.cell).strip());self.cell=None
  if tag=='tr' and self.row is not None:
   if self.row:self.rows.append(self.row)
   self.row=None

def editorial_rows(html):
 p=Table();p.feed(html);out=[]
 for row in p.rows:
  if len(row)!=12:continue
  post,date,tm,comp,h,a,status,hs,as_,venue,note,source=row
  g=clean(dict(post=int(post) if post.isdigit() else 0,date=date,time=tm,competition=comp,home=h,away=a,status=status,hs=int(hs) if hs.isdigit() else None,**{'as':int(as_) if as_.isdigit() else None},venue=venue,note=note,source='Editorial: '+source,priority=1))
  if g and status!='ao_vivo':out.append(g)
 return out

def normalize_api(x):
 f=x['fixture'];l=x['league'];t=x['teams'];g=x['goals'];s=f['status'];status=STATUS.get(s['short']);when=dt.datetime.fromisoformat(f['date'].replace('Z','+00:00')).astimezone(BRT)
 comp=l['name'];country=l.get('country',''); lid=l.get('id'); comp={71:'Brasileirão Série A',72:'Brasileirão Série B',73:'Copa do Brasil',39:'Premier League',140:'La Liga',135:'Serie A (Itália)',78:'Bundesliga',61:'Ligue 1',2:'Champions League',13:'Libertadores',11:'Sul-Americana',94:'Liga Portugal'}.get(lid,comp if country in ('World','England','Brazil','') else comp+' · '+country)
 return clean(dict(date=when.date().isoformat(),time=when.strftime('%H:%M') if s['short']!='TBD' else '',home=t['home']['name'],away=t['away']['name'],competition=comp,status=status,hs=g.get('home'),**{'as':g.get('away')},venue=(f.get('venue') or {}).get('name'),note=' · '.join(str(v) for v in (l.get('round'),f"{s.get('elapsed')}'" if status=='ao_vivo' and s.get('elapsed') is not None else '') if v),source='API-Football',provider_id='af:'+str(f['id']),priority=2))

def merge(old,new):
 records=list(old)
 for g in new:
  if not g:continue
  i=next((i for i,r in enumerate(records) if r['key']==g['key'] or (g['provider_id'] and g['provider_id']==r.get('provider_id'))),None)
  if i is None:records.append(g);continue
  r=records[i]
  if r['status'] in TERMINAL and g['status'] not in TERMINAL and not (r['priority']==0 and g['priority']>0):continue
  if g['priority']<r['priority'] and (g['status']=='previsto' or (g['status']!= 'finalizado' and r['status']=='ao_vivo')):continue
  if g['observed_at']<r.get('observed_at',0) and r['priority']>0:continue
  if g['priority']<r['priority'] and r['status'] in TERMINAL:continue
  if g['priority']<r['priority'] and r['priority']==3 and stamp()-r['observed_at']<600 and g['status'] not in TERMINAL:continue
  g=dict(g);g['events']=merge_events(r.get('events',[]),g.get('events',[]));g['post']=g['post'] or r.get('post',0);g['provider_id']=g['provider_id'] or r.get('provider_id','');g.update(merge_details(r,g));records[i]=g
 return records

def bundled_squad(name):
 from clubs import key
 try:
  rows=json.loads(Path(__file__).with_name('squads_seed_108.json').read_text(encoding='utf-8'))
  return next((g for g in rows if key(g['club'])==key(name)),None)
 except (OSError,ValueError,KeyError,TypeError):return None

def fetch(url,headers=None):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'ArquivoDaBola-DataEngine/0.10.11',**(headers or {})}),timeout=15) as r:
  return json.loads(r.read(16_000_000)),r.headers
class Engine:
 def __init__(self,path=None):
  self.news_sent=0;self.push_error='';self.hook_at=0;self.hook_checks=[];self.wake=threading.Event()
  self.path=Path(path or os.getenv('STATE_FILE','state.json'));self.lock=threading.RLock();self.key=os.getenv('API_FOOTBALL_KEY','');self.feed=os.getenv('AUTHORIZED_FEED_URL','');self.token=os.getenv('AUTHORIZED_FEED_TOKEN','');self.ingest_token=os.getenv('EDITORIAL_INGEST_TOKEN','');self.cap=min(90,max(1,int(os.getenv('DAILY_CAP','80'))));self.interval=max(1800,int(os.getenv('API_INTERVAL_SECONDS','1800')));self.open_leagues=[x for x in os.getenv('OPENFOOTBALL_LEAGUES','').split(',') if x in OPEN_SOURCES];self.state={'games':[],'squads':{},'conflicts':{},'quota_day':'','used':0,'remaining':None,'jobs':{},'errors':{}}
  if self.path.exists():self.state.update(json.loads(self.path.read_text()))
 def save(self):
  self.path.parent.mkdir(parents=True,exist_ok=True);p=self.path.with_suffix('.tmp');p.write_text(json.dumps(self.state,ensure_ascii=False));p.replace(self.path)
 def reserve(self):
  d=dt.datetime.now(UTC).date().isoformat()
  if self.state['quota_day']!=d:self.state.update(quota_day=d,used=0,remaining=None)
  if self.state['used']>=self.cap or (self.state['remaining'] is not None and self.state['remaining']<=10):return False
  self.state['used']+=1;self.save();return True
 def due(self,name,interval):return stamp()-self.state['jobs'].get(name,{}).get('attempt',0)>=interval
 def job(self,name,interval,fn):
  if not self.due(name,interval):return
  self.state['jobs'].setdefault(name,{})['attempt']=stamp();self.save()
  try:
   result=fn();
   if result is not None:
    if name.startswith('open_'):self.merge_open(result)
    else:self.state['games']=merge(self.state['games'],result)
    self.state['jobs'][name]['success']=stamp();self.state['errors'].pop(name,None)
  except Exception as e:self.state['errors'][name]=type(e).__name__ # no URL, keys, or response body in public status
  self.save()
 def api(self,offset):
  if not self.reserve():return None
  try: data,headers=fetch(API+'?'+urllib.parse.urlencode({'date':date_brt(offset),'timezone':'America/Sao_Paulo'}),{'x-apisports-key':self.key})
  except urllib.error.HTTPError as e:
   if e.code==429:self.state['remaining']=0
   raise
  rem=headers.get('x-ratelimit-requests-remaining')
  if rem is not None and str(rem).isdigit():self.state['remaining']=int(rem)
  if data.get('errors'):raise ValueError('provider error')
  if not isinstance(data.get('response'),list):raise ValueError('provider format')
  out=[]
  for x in data['response']:
   try:
    g=normalize_api(x)
    if g:out.append(g)
   except (ValueError,KeyError,TypeError):continue
  return out
 def wp(self):
  data,_=fetch(WP);c=data['content'];return editorial_rows(c['rendered'] if isinstance(c,dict) else c)
 def hook(self,now=None):
  """Aviso do WordPress de que algo foi publicado. Não traz assinatura: nada do conteúdo é usado, só antecipa a consulta ao blog."""
  now=time.time() if now is None else now
  with self.lock:
   if now-self.hook_at<15:return False
   self.hook_at=now;self.hook_checks=[now,now+60,now+180] # repete: a API pública pode demorar a mostrar a matéria
  self.wake.set();return True
 def news_due(self,now=None):
  now=time.time() if now is None else now
  with self.lock:
   hit=any(x<=now for x in self.hook_checks);self.hook_checks=[x for x in self.hook_checks if x>now];return hit
 def news(self):
  from push import dispatch_news
  posts,_=fetch(NEWS)
  if not isinstance(posts,list):raise ValueError('news format')
  self.news_sent+=dispatch_news(self,posts);self.push_error=''
 def authorized(self):
  data,_=fetch(self.feed,{'Authorization':'Bearer '+self.token} if self.token else {});out=[]
  for x in data['games']:
   try:
    seen=float(x['observed_at']);
    if seen>stamp()+60 or stamp()-seen>600:continue
    g=clean({**x,'priority':3,'source':'Fonte autorizada: '+str(x.get('source','')),'observed_at':seen});
    if g:out.append(g)
   except (ValueError,KeyError,TypeError):continue
  return out
 def openfootball(self,league):
  today=dt.datetime.now(BRT).date();data,_=fetch(OPEN_BASE+season_for(today)+'/'+league+'.json')
  return [g for row in import_openfootball(data,league,today,stamp()) if (g:=clean(row))]
 def merge_open(self,items):
  records={g['key']:g for g in self.state['games']}
  conflicts=self.state.setdefault('conflicts',{})
  for g in items:
   old=records.get(g['key'])
   if old and old['priority']>0:
    if old['status']==g['status']=='finalizado' and (old['hs'],old['as'])!=(g['hs'],g['as']):
     conflicts[g['key']]={'competition':g['competition'],'date':g['date'],'home':g['home'],'away':g['away'],'editorial_score':[old['hs'],old['as']],'open_score':[g['hs'],g['as']],'observed_at':stamp()}
    continue
   if old and old['status']=='finalizado' and g['status']!='finalizado':continue
   records[g['key']]=g
  self.state['games']=list(records.values());self.state['conflicts']=dict(list(conflicts.items())[-500:])
 def tick(self):
  with self.lock:
   self.job('editorial',300,self.wp)
   for league in self.open_leagues:self.job('open_'+league,21600,lambda league=league:self.openfootball(league))
   if self.feed:self.job('complementar',120,self.authorized)
   if self.key and os.getenv('ENABLE_COMMERCIAL_API','0')=='1':
    self.job('api_hoje',self.interval,lambda:self.api(0));self.job('api_ontem',21600,lambda:self.api(-1));self.job('api_amanha',21600,lambda:self.api(1))
   self.state['games']=[g for g in self.state['games'] if date_brt(-60)<=g['date']<=date_brt(90)];self.save()
 def ingest(self,payload):
  if not isinstance(payload,dict) or not isinstance(payload.get('games'),list) or len(payload['games'])>100:raise ValueError('games must be a list of up to 100 matches')
  items=[]
  for raw in payload['games']:
   if not isinstance(raw,dict):raise ValueError('invalid match')
   seen=float(raw['observed_at'])
   if not math.isfinite(seen) or seen>stamp()+60 or stamp()-seen>86400:raise ValueError('invalid observation timestamp')
   g=clean({**raw,'priority':3,'observed_at':seen})
   if not g:raise ValueError('invalid match')
   if len(g['events'])!=len(raw.get('events',[])):raise ValueError('invalid or duplicate events')
   items.append(g)
  with self.lock:
   self.state['games']=merge(self.state['games'],items);self.save()
  return {'accepted':len(items)}
 def snapshot(self):
  with self.lock:
   games=[]
   for g in self.state['games']:
    x=dict(g);x['stale']=g['status']=='ao_vivo' and stamp()-g['observed_at']>(600 if g['priority']==3 else self.interval+300);games.append(x)
   return {'version':'0.10.11','games':games,'generated_at':stamp(),'sources':{'api_configured':bool(self.key) and os.getenv('ENABLE_COMMERCIAL_API','0')=='1','complementary_configured':bool(self.feed),'openfootball_leagues':self.open_leagues,'conflicts_pending':len(self.state.get('conflicts',{})),'jobs':self.state['jobs'],'errors':self.state['errors']},'coverage':'partial','api_interval_seconds':self.interval}

def serve():
 e=Engine()
 news_at=[0]
 def loop():
  while True:
   try:
    e.tick()
    if os.getenv("ENABLE_FCM_PUSH")=="1":
     from push import dispatch
     dispatch(e)
     if time.time()-news_at[0]>=120 or e.news_due():
      news_at[0]=time.time()
      try:e.news()
      except Exception as ex:e.push_error=type(ex).__name__
   except Exception as ex:print(type(ex).__name__,flush=True)
   e.wake.wait(20);e.wake.clear()
 threading.Thread(target=loop,daemon=True).start()
 class Handler(BaseHTTPRequestHandler):
  def send_body(self,raw):
   self.send_header('Vary','Accept-Encoding')
   if len(raw)>1000 and 'gzip' in self.headers.get('Accept-Encoding',''):raw=gzip.compress(raw,6);self.send_header('Content-Encoding','gzip')
   self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
  def send_json(self,data,status):
   raw=json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Access-Control-Allow-Origin','*');self.send_header('Cache-Control','no-store' if status!=200 else 'public, max-age=20');self.send_body(raw)
  def do_POST(self):
   path=urllib.parse.urlsplit(self.path).path
   if path=='/v1/hook/wordpress':
    try:self.rfile.read(max(0,min(int(self.headers.get('Content-Length','0')),1000000)))
    except ValueError:pass
    e.hook();return self.send_json({'ok':True},200)
   if path not in ('/v1/editorial/games','/v1/editorial/squads'):return self.send_json({'error':'not found'},404)
   expected='Bearer '+e.ingest_token
   if not e.ingest_token or not hmac.compare_digest(self.headers.get('Authorization',''),expected):return self.send_json({'error':'unauthorized'},401)
   try:
    n=int(self.headers.get('Content-Length','0'))
    if not 0<n<=1000000:raise ValueError('invalid size')
    payload=json.loads(self.rfile.read(n))
    if path=='/v1/editorial/games':result=e.ingest(payload)
    else:
     from players import snapshot
     from clubs import key
     squad=snapshot(payload,stamp())
     with e.lock:
      squads=e.state.setdefault('squads',{});k=key(squad['club']);old=squads.get(k)
      if old and old['observed_at']>squad['observed_at']:raise ValueError('older snapshot')
      squads[k]=squad;e.save()
     result={'accepted':len(squad['players'])}
   except (ValueError,TypeError,KeyError,OverflowError):return self.send_json({'error':'invalid payload'},400)
   self.send_json(result,200)
  def do_GET(self):
   path=urllib.parse.urlsplit(self.path).path
   if path=='/v1/games':data=e.snapshot();status=200
   elif path=='/v1/squads':
    from players import roster
    from clubs import key
    name=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('club',[''])[0].strip()
    if not name or len(name)>120:data={'error':'invalid club name'};status=400
    else:
     with e.lock:data={'version':'0.10.11','squad':roster(e.state['games'],name,e.state.get('squads',{}).get(key(name)) or bundled_squad(name))}
     status=200
   elif path=='/v1/clubs':
    name=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('name',[''])[0].strip()
    if not name or len(name)>120:data={'error':'invalid club name'};status=400
    else:
     from clubs import profile,key
     club=profile(e.snapshot()['games'],name)
     try:
      facts=json.loads(Path(__file__).with_name('club_info_108.json').read_text(encoding='utf-8'));club['institutional']=next((x for x in facts if key(x['club'])==key(name)),None)
     except (OSError,ValueError,KeyError,TypeError):pass
     data={'version':'0.10.11','club':club};status=200
   elif path=='/v1/competitions':data={'version':'0.10.11','coverage':'partial','competitions':summarize(e.snapshot()['games'])};status=200
   elif path=='/health':data={'status':'ok','version':'0.10.11','push':{'enabled':os.getenv('ENABLE_FCM_PUSH')=='1','credential_file':os.path.isfile(os.getenv('GOOGLE_APPLICATION_CREDENTIALS','')),'news_sent':e.news_sent,'last_hook':int(e.hook_at),'last_error':e.push_error}};status=200
   else:data={'error':'not found'};status=404
   raw=json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Access-Control-Allow-Origin','*');self.send_header('Cache-Control','public, max-age=20');self.send_body(raw)
 ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8080'))),Handler).serve_forever()
if __name__=='__main__':serve()
