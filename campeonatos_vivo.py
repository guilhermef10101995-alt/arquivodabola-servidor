"""Mantém classificações e jogos em dia enquanto o servidor está no ar.
Pergunta à API pública quais páginas mudaram desde a última leitura, relê só essas (uma por vez, com intervalo) e refaz o arquivo.
Se algo falhar ou vier menor do que o normal, fica valendo a versão anterior. Nada depende de chave."""
import gzip,json,os,re,threading,time,urllib.error,urllib.parse,urllib.request
import datetime as dt
from pathlib import Path
from zoneinfo import ZoneInfo
AGENTE='ArquivoDaBola-DataEngine/0.10.30 (https://futebolbrasileiro10101995-eulik.wordpress.com/)'
OF_URL={'ing1':'england/master/2026-27/1-premierleague.txt','ing2':'england/master/2026-27/2-championship.txt','ale1':'deutschland/master/2026-27/1-bundesliga.txt','esp1':'espana/master/2026-27/1-liga.txt','ita1':'italy/master/2026-27/1-seriea.txt','fra1':'europe/master/france/2026-27_fr1.txt','hol1':'europe/master/netherlands/2026-27_nl1.txt','por1':'europe/master/portugal/2026-27_pt1.txt','esc1':'europe/master/scotland/2026-27_sco1.txt','tur1':'europe/master/turkey/2026-27_tr1.txt'}
def baixar(url,limite=12_000_000):
 q=urllib.request.Request(url,headers={'User-Agent':AGENTE,'Accept-Encoding':'gzip'})
 with urllib.request.urlopen(q,timeout=40) as r:
  b=r.read(limite);return gzip.decompress(b) if r.headers.get('Content-Encoding')=='gzip' else b
def api(h,p,get):return json.loads(get(f'https://{h}.wikipedia.org/w/api.php?'+urllib.parse.urlencode({'format':'json','formatversion':2,'maxlag':5,**p})))
class Campeonatos:
 def __init__(s,get=baixar,agora=time.time,pausa=2.0,fonte=None):
  s.get=get;s.agora=agora;s.pausa=pausa;s.trava=threading.Lock();s.fonte=fonte or Path(__file__).with_name('campeonatos_fonte.json.gz')
  s.d=None;s.lido={};s.of_em=0;s.at=0;s.jogos=0;s.camp=0;s.raw=None;s.erro='';s.leituras=0;s.rodando=False;s.checado=0
 def abrir(s):
  if s.d is None:
   s.d=json.loads(gzip.decompress(s.fonte.read_bytes()));s.at=int(s.d['at'])
   p=Path(__file__).with_name('campeonatos.json')
   if p.exists():
    from gerar_campeonatos import conta
    o=json.loads(p.read_text());s.jogos=conta(o);s.camp=len(o['comps']);s.at=int(o.get('at') or s.at)
  return s.d
 def paginas(s):
  """(idioma, título, tipo) do que ainda pode mudar: temporada 2026/27 e tudo de 2027"""
  from gerar_campeonatos import C
  import fontes_jogos as F
  out=[]
  for v in C['lista'].values():out+=[('en',t,'pag') for t in v.split('|')]
  out+=[(k.split(':',1)[0],k.split(':',1)[1],'x') for k,*_ in F.PAG];out+=[('en',k[3:],'x') for k in s.abrir()['x'] if k.startswith('en:')]
  return [x for x in dict.fromkeys(out) if re.search(r'2026[–-](?:27|2027)|2027',x[1])]
 def mudaram(s):
  out=[];g={}
  for l,t,tp in s.paginas():g.setdefault(l,[]).append((t,tp))
  for l,ts in g.items():
   for i in range(0,len(ts),50):
    j=api(l,{'action':'query','prop':'info','titles':'|'.join(t for t,_ in ts[i:i+50])},s.get);q=j.get('query') or {};norm={x['to']:x['from'] for x in q.get('normalized',[])};tipo=dict(ts)
    for p in q.get('pages',[]):
     if p.get('missing') or p.get('redirect') or not p.get('touched'):continue
     t=norm.get(p['title'],p['title']);em=dt.datetime.fromisoformat(p['touched'].replace('Z','+00:00')).timestamp()
     if t in tipo and em>s.lido.get((l,t),s.abrir()['at']):out.append((em,l,t,tipo[t]))
    time.sleep(s.pausa/2)
  return [x[1:] for x in sorted(out,reverse=True)]
 def reler(s,l,t,tp):
  import campeonatos_leitor as L
  j=api(l,{'action':'parse','page':t,'prop':'text','disableeditsection':1,'disablelimitreport':1},s.get);h=(j.get('parse') or {}).get('text')
  if not h:return False
  novo=(L.ler if tp=='pag' else L.bruto)(h);k=t if tp=='pag' else f'{l}:{t}';dest=s.abrir()['pag' if tp=='pag' else 'x'];velho=dest.get(k)
  if velho and any(len(novo.get(c,[]))<.6*len(velho.get(c,[])) for c in('tab','grade','box')):raise ValueError('página encolheu: '+t) # edição ruim ou vandalismo: espera a próxima
  s.lido[(l,t)]=s.agora()
  if novo==velho:return False
  dest[k]=novo;return True
 def base_aberta(s):
  if s.agora()-s.of_em<43200:return False
  s.of_em=s.agora();mudou=False
  for k,u in OF_URL.items():
   try:x=s.get('https://raw.githubusercontent.com/openfootball/'+u).decode('utf-8')
   except (OSError,ValueError):continue
   if len(x)>.6*len(s.abrir()['of'].get(k,'')) and x!=s.abrir()['of'].get(k):s.abrir()['of'][k]=x;mudou=True
  return mudou
 def refazer(s):
  from gerar_campeonatos import montar,conta
  d=s.abrir();at=int(s.agora());o,_=montar(d['pag'],d['x'],d['of'],dt.datetime.fromtimestamp(at,ZoneInfo('America/Sao_Paulo')).date().isoformat(),at);n=conta(o)
  if n<.9*s.jogos or len(o['comps'])<s.camp:raise ValueError('resultado menor que o anterior')
  raw=json.dumps({'updated_at':at,'data':o},ensure_ascii=False,separators=(',',':')).encode()
  with s.trava:s.raw=raw;s.at=at;s.jogos=n;s.camp=len(o['comps'])
 def passo(s):
  """uma volta completa; devolve quantas páginas mudaram"""
  s.abrir();n=0
  for l,t,tp in s.mudaram():
   try:n+=s.reler(l,t,tp);s.leituras+=1
   except (OSError,ValueError,KeyError,TypeError,IndexError) as ex:s.erro=f'{type(ex).__name__}: {t}'[:120]
   time.sleep(s.pausa)
  if s.base_aberta():n+=1
  virou=s.at and dt.datetime.fromtimestamp(s.at,ZoneInfo('America/Sao_Paulo')).date()!=dt.datetime.fromtimestamp(s.agora(),ZoneInfo('America/Sao_Paulo')).date()
  if n or virou:s.refazer()
  s.checado=int(s.agora());return n
 def ligar(s):
  if s.rodando or os.getenv('CAMPEONATOS','1')=='0':return
  s.rodando=True
  def laco():
   time.sleep(20)
   while True:
    espera=1800
    try:s.passo()
    except Exception as ex:s.erro=type(ex).__name__+': '+str(ex)[:80];espera=900
    time.sleep(espera)
  threading.Thread(target=laco,daemon=True).start()
 def resposta(s,desde):
  with s.trava:
   if s.raw is None or desde>=s.at:return json.dumps({'updated_at':s.at,'unchanged':True}).encode()
   return s.raw
 def status(s):return {'on':s.rodando,'updated_at':s.at,'checked_at':s.checado,'pages_read':s.leituras,'matches':s.jogos,'last_error':s.erro}
