"""Vídeos do canal no YouTube, sem chave: base com os vídeos públicos já existentes + feeds públicos (15 mais novos de cada tipo).

O YouTube separa os feeds: UULF = vídeos longos, UUSH = shorts. Uma leitura a cada 10 minutos serve todos os aparelhos.
Com YOUTUBE_API_KEY (opcional) lê o canal inteiro pela API oficial e descobre também o que saiu do ar."""
import json,os,re,threading,urllib.parse,urllib.request,xml.etree.ElementTree as ET
from pathlib import Path
FEED='https://www.youtube.com/feeds/videos.xml?playlist_id=';API='https://www.googleapis.com/youtube/v3/playlistItems?'
NS={'a':'http://www.w3.org/2005/Atom','y':'http://www.youtube.com/xml/schemas/2015'};VID=re.compile(r'[A-Za-z0-9_-]{11}');EVERY=600
def tidy(t):
 """Tira as hashtags do fim ou grudadas; se o título for só hashtag, mantém."""
 t=re.sub(r'\s+',' ',str(t or '')).strip();s=re.sub(r'\s*#[^\s#]+','',t).strip();return (s or t)[:200]
def fetch(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'ArquivoDaBola-DataEngine'}),timeout=8) as r:return r.read(3_000_000)
def parse_feed(raw,kind,channel):
 out=[];root=ET.fromstring(raw)
 for e in root.findall('a:entry',NS):
  i=e.findtext('y:videoId','',NS);c=e.findtext('y:channelId','',NS);d=e.findtext('a:published','',NS)
  if VID.fullmatch(i) and c==channel and re.match(r'\d{4}-\d\d-\d\dT',d):out.append(dict(id=i,title=tidy(e.findtext('a:title','',NS)),kind=kind,date=d))
 return out
class Videos:
 def __init__(self,seed=None,get=None):
  s=seed or json.loads(Path(__file__).with_name('videos_seed.json').read_text(encoding='utf-8'));self.channel=s['channel'];self.lock=threading.Lock();self.get_url=get or fetch;self.tried=0;self.ok=0;self.error=''
  n=len(s['videos']);self.items={v['id']:dict(id=v['id'],title=tidy(v['title']),kind=v['kind'],date=v['date'],order=n-i) for i,v in enumerate(s['videos'])};self.seq=n
 def put(self,rows):
  for v in reversed(rows): # do mais antigo para o mais novo
   old=self.items.get(v['id'])
   if old:old.update(title=v['title'],kind=v['kind'] or old['kind'],date=v['date'])
   else:self.seq+=1;self.items[v['id']]={**v,'kind':v['kind'] or 'video','order':self.seq}
 def full(self,key):
  """Canal inteiro pela API oficial: 1 consulta a cada 50 vídeos."""
  base=self.channel['id'][2:];got={}
  for pre,kind in (('UULF','video'),('UUSH','short')):
   token='';rows=[]
   for _ in range(60):
    d=json.loads(self.get_url(API+urllib.parse.urlencode({'part':'snippet,contentDetails','maxResults':50,'playlistId':pre+base,'key':key,**({'pageToken':token} if token else {})})))
    for x in d.get('items') or []:
     i=x['contentDetails']['videoId'];p=x['contentDetails'].get('videoPublishedAt')
     if VID.fullmatch(i) and p:rows.append(dict(id=i,title=tidy(x['snippet']['title']),kind=kind,date=p))
    token=d.get('nextPageToken') or ''
    if not token:break
   else:raise ValueError('too many pages')
   got.update({v['id']:v for v in rows})
  if got:
   self.put(sorted(got.values(),key=lambda v:v['date'],reverse=True))
   for i in [i for i in self.items if i not in got]:del self.items[i]
 def refresh(self,now):
  if now-self.tried<EVERY or not self.lock.acquire(blocking=False):return
  try:
   self.tried=now;bad='';base=self.channel['id'][2:];key=os.getenv('YOUTUBE_API_KEY','').strip()
   if key:
    try:self.full(key);self.ok=now;self.error='';return
    except Exception as e:bad='api:'+type(e).__name__
   new=[]
   for pre,kind in (('UULF','video'),('UUSH','short')):
    try:new+=parse_feed(self.get_url(FEED+pre+base),kind,self.channel['id'])
    except Exception as e:bad=type(e).__name__+str(getattr(e,'code',''))
   if new:self.put(sorted(new,key=lambda v:v['date'],reverse=True));self.ok=now
   self.error=bad
  finally:self.lock.release()
 def get(self,now):
  self.refresh(now);v=sorted(self.items.values(),key=lambda v:(v['date'][:10],v['order']),reverse=True)
  return {'channel':self.channel,'total':len(v),'updated_at':int(self.ok),'error':self.error,'videos':[{k:x[k] for k in ('id','title','kind','date')} for x in v]}
