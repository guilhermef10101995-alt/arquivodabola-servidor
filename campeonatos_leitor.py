"""Lê o HTML das páginas de temporada (API pública da Wikipédia) sem carregar a página inteira na memória.
Produz as duas estruturas usadas por gerar_campeonatos: ler() para as páginas em inglês e bruto() para as demais."""
import re,urllib.parse
from html.parser import HTMLParser
VAZIAS={'br','img','hr','input','meta','link','wbr','col','source','area','embed','param','track','base'}
FORA=('reference','mw-editsection','noprint','navbar')
class No:
 __slots__=('t','c','a','f')
 def __init__(s,t,a):s.t=t;s.a=a;s.c=(a.get('class') or '').split();s.f=[]
 def filhos(s,*t):return [x for x in s.f if isinstance(x,No) and (not t or x.t in t)]
 def todos(s,fn):
  for x in s.f:
   if isinstance(x,No):
    if fn(x):yield x
    yield from x.todos(fn)
 def acha(s,fn):return next(s.todos(fn),None)
def bruto_txt(n,out):
 for x in n.f:
  if isinstance(x,str):out.append(x)
  elif x.t in('style','script') or any(k in x.c for k in FORA) and not(x.t=='span' and 'noprint' in x.c and False):continue
  else:bruto_txt(x,out)
def tx(n):
 if n is None:return ''
 o=[];bruto_txt(n,o);return re.sub(r'\s+',' ',''.join(o)).strip()
def lk(n,novo=True):
 if n is None:return ''
 for a in n.todos(lambda x:x.t=='a'):
  h=a.a.get('href') or ''
  if h.startswith('/wiki/') and tx(a) and not re.match(r'/wiki/[^/]*:' if not novo else r'/wiki/(File|Special|Template|Category|Help):',h):
   return urllib.parse.unquote(h[6:]).replace('_',' ').split('#')[0]
 return ''
class Pagina(HTMLParser):
 """guarda só títulos, tabelas e caixas de jogo; cada bloco é entregue a fn(no, caminho) e descartado"""
 def __init__(s,fn,dt=False):super().__init__(convert_charrefs=True);s.fn=fn;s.p=[];s.path=[];s.dt=dt
 def handle_starttag(s,t,a):
  a=dict(a);c=(a.get('class') or '').split()
  if s.p:
   n=No(t,a);s.p[-1].f.append(n)
   if t not in VAZIAS:s.p.append(n)
  elif t=='table' or t in('h2','h3','h4','h5') or s.dt and t=='dt' or t=='div' and ({'footballbox','vevent'}&set(c)):
   if t not in VAZIAS:s.p.append(No(t,a))
 def handle_startendtag(s,t,a):
  if s.p:s.p[-1].f.append(No(t,dict(a)))
 def handle_endtag(s,t):
  if not s.p:return
  i=next((i for i in range(len(s.p)-1,-1,-1) if s.p[i].t==t),None)
  if i is None:return
  n=s.p[i];del s.p[i:]
  if s.p:return
  if n.t[0]=='h' or n.t=='dt':
   l=6 if n.t=='dt' else int(n.t[1])
   while s.path and s.path[-1][0]>=l:s.path.pop()
   s.path.append((l,tx(n)))
  else:s.fn(n,' > '.join(x[1] for x in s.path))
 def handle_data(s,d):
  if s.p:s.p[-1].f.append(d)
def linhas(t):
 """tr da própria tabela, sem entrar nas tabelas de dentro"""
 for x in t.f:
  if isinstance(x,No):
   if x.t=='tr':yield x
   elif x.t in('tbody','thead','tfoot'):yield from linhas(x)
def tem(c):return lambda x:c in x.c
def blocos(n):
 """tabelas e caixas em ordem, descendo em tabelas de layout e em caixas recolhíveis"""
 caixa='footballbox' in n.c or 'vevent' in n.c
 if caixa:yield n;return
 if n.t=='table':yield n
 for x in n.f:
  if isinstance(x,No):yield from blocos(x)
def ler(html):
 o={'tab':[],'grade':[],'box':[],'lista':[]}
 def um(n,h):
  if 'footballbox' in n.c:
   q=lambda c:n.acha(tem(c));o['box'].append([h,tx(q('fdate')),tx(q('ftime')),tx(q('fhome')),lk(q('fhome')),tx(q('fscore')),tx(q('faway')),lk(q('faway')),'','','','','']);return
  if 'vevent' in n.c:
   R=[r.filhos('td','th') for r in n.todos(lambda x:x.t=='tr')];a=R[0] if R else [];b=R[1] if len(R)>1 else [];i=next((i for i,x in enumerate(a) if 'vcard' in x.c),None)
   if i is None or len(a)<i+3:return
   d=n.acha(tem('bday'));o['box'].append([h,tx(d) if d else tx(a[0]),tx(b[0]) if b else '',tx(a[i]),lk(a[i]),tx(a[i+1]),tx(a[i+2]),lk(a[i+2]),'','','','',tx(a[0])[:60]]);return
  if n.acha(lambda x:x.t=='table' and 'wikitable' in x.c):return
  R=[r.filhos('td','th') for r in linhas(n)]
  if len(R)<2 or not R[0]:return
  hd=[tx(x) for x in R[0]]
  if re.search(r'home\s*\\\s*away',hd[0],re.I):o['grade'].append([h,[[tx(r[0]),lk(r[0]),*[tx(x) for x in r[1:]]] for r in R[1:] if r]]);return
  cel=lambda r:[[tx(c)[:80],lk(c) if c.acha(lambda x:x.t=='a') else ''] for c in r]
  if any(x.startswith('Pts') for x in hd) and any(x in('Pld','MP','P','GP') for x in hd):o['tab'].append([h,hd,[cel(r) for r in R[1:]]]);return
  if 'wikitable' in n.c and len(R)<400 and (any(re.search('home|team 1|1st leg|local',x,re.I) for x in hd) or any(re.search('score|result',x,re.I) for x in hd)):o['lista'].append([h,hd,[cel(r) for r in R[1:]]])
 p=Pagina(lambda n,h:[um(x,h) for x in blocos(n)]);p.feed(html);p.close();return o
def num(x,d=1):
 m=re.match(r'\d+',x or '');return int(m[0]) if m else d
def bruto(html):
 o={'tab':[],'box':[]}
 def um(n,h):
  if 'footballbox' in n.c or 'vevent' in n.c:
   R=[[[tx(c)[:120],lk(c,False)] for c in r.filhos('td','th')] for r in n.todos(lambda x:x.t=='tr')];d=n.acha(tem('bday'));o['box'].append([h,tx(d) if d else '',R or [[[tx(n)[:300],'']]]]);return
  if {'navbox','infobox'}&set(n.c) or n.acha(lambda x:x.t=='table'):return
  R=[r.filhos('td','th') for r in linhas(n)]
  if not 2<=len(R)<=700:return
  s=tx(n)
  if not re.search(r'\d\s*[-–:x×]\s*\d',s,re.I) and not re.search('visitante|mandante',s,re.I):return
  G=[];pend={}
  for r in R:
   row=[];c=0;q=list(r)
   while q or c in pend:
    if c in pend:
     row.append(pend[c][1]);pend[c][0]-=1
     if pend[c][0]<1:del pend[c]
     c+=1;continue
    x=q.pop(0);v=[tx(x)[:90],lk(x,False)];rs=num(x.a.get('rowspan'))
    for _ in range(min(num(x.a.get('colspan')),40)):
     row.append(v)
     if rs>1:pend[c]=[rs-1,v]
     c+=1
   G.append(row)
  o['tab'].append([h,G])
 p=Pagina(lambda n,h:[um(x,h) for x in blocos(n)],True);p.feed(html);p.close();return o
