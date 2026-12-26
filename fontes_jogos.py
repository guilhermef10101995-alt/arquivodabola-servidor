"""Jogos com data e rodada, de várias páginas e da base aberta OpenFootball, num formato só.
Cada jogo: (comp, temporada, casa, link_casa, fora, link_fora, placar ou None, data, hora, rodada, fase). Nomes ainda crus: quem casa é gerar_campeonatos."""
import json,gzip,re,unicodedata
from pathlib import Path
D=Path(__file__).parent;X={};TXT_OF={}
def fold(s):return re.sub(r'[^a-z0-9]+',' ',''.join(c for c in unicodedata.normalize('NFD',s or '') if not unicodedata.combining(c)).lower()).strip()
MES={}
for l in ('jan feb mar apr may jun jul aug sep oct nov dec','ene feb mar abr may jun jul ago sep oct nov dic','jan fev mar abr mai jun jul ago set out nov dez','gen feb mar apr mag giu lug ago set ott nov dic'):
 for i,m in enumerate(l.split()):MES[m]=i+1
MES['sept']=9
def data(s,temp):
 """dia e mês em inglês, espanhol, português ou italiano; ano escrito ou deduzido da temporada"""
 m=re.search(r'(\d{4})-(\d\d)-(\d\d)',s)
 if m:return m[0]
 m=re.search(r'(\d{1,2})[ºo°]?\.? (?:de )?([^\W\d_]{3,})\.?(?:,? (?:de |del )?(\d{4}))?',s)
 if not m:return ''
 k=fold(m[2])[:3]
 if k not in MES:return ''
 mm=MES[k];a=int(temp[:4]);an=int(m[3]) if m[3] else a+1 if '/' in temp and mm<7 else a
 try:
  import datetime as dt;return dt.date(an,mm,int(m[1])).isoformat()
 except ValueError:return ''
PL=re.compile(r'(?:\((\d+)\)\s*)?(\d{1,2})\s*[-–—−:x×]\s*(\d{1,2})(?!\d)(?:\s*\((\d+)\))?')
def placar(s):
 s=s.strip();m=PL.match(s)
 if not m:return None
 ex=[]
 if re.search(r'a\.? ?e\.? ?t|pró|t\. ?s|\(pr\)',s,re.I):ex.append('prorrogação')
 p=re.search(r'\((\d+)\s*[–−-]\s*(\d+)\s*p',s)
 if p:ex.append(f'pênaltis {p[1]}–{p[2]}')
 elif m[1] and m[4]:ex.append(f'pênaltis {m[1]}–{m[4]}')
 return int(m[2]),int(m[3]),ex
def rodada(s):
 f=fold(s);m=re.search(r'(?:fecha|jornada|matchday|regular season|1st phase|2nd phase|rodada|giornata|round)\s*(\d+)$|^(\d+)\s*(?:a|o)?\s*(?:rodada|giornata|fecha|jornada)',f)
 if m:return int(m[1] or m[2])
 o='primeira segunda terceira quarta quinta sexta setima oitava nona decima'.split()
 m=re.search(r'\b('+'|'.join(o)+r')(?: (primeira))? rodada',f)
 return (11 if m[2] else o.index(m[1])+1) if m else 0
CAS={'local','mandante','equipo 1','equipo local','home team tier','home','equipe 1'};FOR={'visitante','visita','equipo 2','away team tier','away','equipe 2'}
def tabelas(o,comp,temp,fase,out,filtro=None):
 for h,rows in o['tab']:
  if filtro and not re.search(filtro,h,re.I):continue
  if re.search('preparaci|amistos|estat[ií]stic|p[uú]blico|entrenador|transmiss|televis|anexos',h,re.I):continue
  rd=0;ix=None;gd='';grp=''
  t=[[c[0] for c in r] for r in rows]
  # grade casa x fora
  if re.match(r'(local|mandante|thuis|home)\s*\\',t[0][0],re.I):
   if len(t[0])-1==len(rows)-1:
    for a,r in zip(rows[1:],t[1:]):
     for b,x in zip(rows[1:],r[1:]):
      pl=placar(x)
      if a is not b and pl:out.append((comp,temp,*a[0],*b[0],pl,'','',0,fase(h)))
   continue
  # cartão de um jogo: data | casa | placar | fora | estádio
  if 5<=len(t[0])<=7 and data(t[0][0],temp) and not placar(t[0][1]) and (placar(t[0][2]) or re.fullmatch(r'[–—-]|v|x|vs\.?|',t[0][2].strip())) and len(rows)<=5:
   if t[0][1] and t[0][3]:
    hh=re.search(r'\d{1,2}:\d\d',t[1][0]) if len(t)>1 else None;out.append((comp,temp,*rows[0][1],*rows[0][3],placar(t[0][2]),data(t[0][0],temp),hh[0] if hh else '',rodada(h.split(' > ')[-1]),fase(h)))
   continue
  for r0,r in zip(rows,t):
   u=[x for x in dict.fromkeys(r) if x]
   if len(u)==1:
    if rodada(u[0]):rd=rodada(u[0])
    elif data(u[0],temp):gd=data(u[0],temp)
    continue
   lo=[fold(x) for x in r]
   if set(lo)&CAS and set(lo)&FOR:
    if any(x in('total','agregado','global','agg') for x in lo):ix=None;break
    c=next(i for i,x in enumerate(lo) if x in CAS);f=next(i for i,x in enumerate(lo) if x in FOR)
    ix=(c,f,next((i for i,x in enumerate(lo) if x in('fecha','dia','data','date')),None),next((i for i,x in enumerate(lo) if x in('hora','horario')),None));continue
   if ix and len(r)>max(ix[0],ix[1]):
    a,b=r0[ix[0]],r0[ix[1]];x=next((r[i] for i in range(ix[0]+1,ix[1])),'');pl=placar(x)
    if not a[0] or not b[0] or not pl and not re.fullmatch(r'\s*(vs?\.?|[–—-]|x|:|)\s*',x):continue
    d=data(r[ix[2]],temp) if ix[2] is not None and ix[2]<len(r) else gd;hh=re.search(r'\d{1,2}:\d\d',r[ix[3]]) if ix[3] is not None and ix[3]<len(r) else None
    out.append((comp,temp,*a,*b,pl,d,hh[0] if hh else '',rd,fase(h)))
   elif len(r)==3 and ' - ' in r[1] and (pl:=placar(r[2])): # italiano: data | A - B | placar
    if data(r[0],temp):gd=data(r[0],temp)
    p=r[1].split(' - ')
    if len(p)==2:out.append((comp,temp,p[0].strip(),'',p[1].strip(),'',pl,gd,'',rd,fase(h)))
ING=[('Belgian Pro League|Pro League(?! Saudi)','Campeonato Belga'),('Saudi Pro League','Campeonato Saudita'),(r'Série A(?!\d)|Campeonato Brasileiro(?: Série A)?$','Brasileirão Série A'),('Série B','Brasileirão Série B'),('Série C','Brasileirão Série C'),('Catarinense','Catarinense'),('Gaúcho','Gauchão'),('Mineiro','Mineiro'),('Paulista','Paulistão'),('Carioca','Carioca'),('Goiano','Goiano'),('Pernambucano','Pernambucano'),('Paraense','Paraense'),('Paranaense','Paranaense'),('Baiano','Baiano'),('Cearense','Cearense'),('Alagoano','Alagoano'),('Nordeste','Copa do Nordeste'),('Mato','Mato-Grossense')]
def caixas(k,o,out):
 """páginas de temporada de um clube: a competição vem do título da seção"""
 bel=any(x in k for x in('Gent','Genk','Kortrijk','Westerlo','Leuven','Anderlecht','Antwerp','Charleroi','Gilloise','Beveren','Truiden','Li','Waregem','Louvi','Mechelen','Lommel','Brugge')) and '2026–27' in k
 for h,bd,rows in o['box']:
  if re.search('friendl|Women|Copa do Brasil|Libertadores|Sudamericana|Champions|Europa|Conference|Cup|Recopa|Supercopa|Intercontinental|play-?off|A2|A3|Segund|Second Div|Copa Paulista|Copa Santa|Copa FGF|Divisão de Acesso',h,re.I):continue
  comp=next((c for rx,c in ING if re.search(rx,h)),None)
  if not comp or comp=='Campeonato Belga' and not bel or comp in('Campeonato Belga','Campeonato Saudita') and '2026–27' not in k:continue
  temp='2026/2027' if '2026–27' in k else '2026';r=next((r for r in rows if len(r)>=4 and r[1][0] and r[3][0]),None)
  if not r:continue
  d=bd or data(r[0][0],temp);pl=placar(r[2][0])
  if d:out.append((comp,temp,*r[1],*r[3],pl,d,'',0,''))
PAG=[('es:Liga de Primera 2026','Campeonato Chileno','2026',''),('es:Torneo Apertura 2026 (Colombia)','Campeonato Colombiano','2026','Apertura*'),('es:Torneo Finalización 2026 (Colombia)','Campeonato Colombiano','2026','Finalización*'),('es:Torneo Apertura 2026 (Paraguay)','Campeonato Paraguaio','2026','Apertura'),('es:Torneo Clausura 2026 (Paraguay)','Campeonato Paraguaio','2026','Clausura'),('es:Serie A de Ecuador 2026','Campeonato Equatoriano','2026','*'),('es:Primera División de Bolivia 2026','Campeonato Boliviano','2026',''),('es:Torneo Apertura 2026 (Venezuela)','Campeonato Venezuelano','2026','Apertura*'),('es:Torneo Clausura 2026 (Venezuela)','Campeonato Venezuelano','2026','Clausura*'),('es:Torneo Apertura 2026 (México)','Liga MX','2026/2027','Apertura'),('es:Torneo Clausura 2027 (México)','Liga MX','2026/2027','Clausura'),('es:Torneo Apertura 2026 (Uruguay)','Campeonato Uruguaio','2026','Apertura'),('es:Torneo Clausura 2026 (Uruguay)','Campeonato Uruguaio','2026','Clausura'),('es:Torneo Intermedio 2026','Campeonato Uruguaio','2026','Intermediário'),('es:Torneo Apertura 2026 (Perú)','Campeonato Peruano','2026','Apertura'),('es:Torneo Clausura 2026 (Perú)','Campeonato Peruano','2026','Clausura'),('es:Anexo:Torneo Apertura 2026 (Argentina)','Campeonato Argentino','2026','Apertura'),('es:Anexo:Torneo Clausura 2026 (Argentina)','Campeonato Argentino','2026','Clausura'),('es:Major League Soccer 2026','MLS','2026',''),('it:Campeonato Brasileiro Série B 2026','Brasileirão Série B','2026',''),('pt:Campeonato Brasileiro de Futebol de 2026 - Série C','Brasileirão Série C','2026','='),('pt:Campeonato Carioca de Futebol de 2026','Carioca','2026','='),('pt:Campeonato Mineiro de Futebol de 2026 - Módulo I','Mineiro','2026','='),('pt:Campeonato Gaúcho de Futebol de 2026 - Série A','Gauchão','2026','='),('pt:Campeonato Paranaense de Futebol de 2026','Paranaense','2026','='),('pt:Campeonato Goiano de Futebol de 2026','Goiano','2026','='),('pt:Campeonato Baiano de Futebol de 2026','Baiano','2026','='),('pt:Campeonato Paraense de Futebol de 2026 - Série A','Paraense','2026','='),('pt:Campeonato Catarinense de Futebol de 2026 - Série A','Catarinense','2026','='),('pt:Campeonato Pernambucano de Futebol de 2026','Pernambucano','2026','='),('pt:Campeonato Paulista de Futebol de 2026','Paulistão','2026','='),('pt:Copa do Nordeste de Futebol de 2026','Copa do Nordeste','2026','='),('pt:Copa Verde de Futebol de 2026','Copa Verde','2026','='),('pt:Campeonato Carioca de Futebol de 2027','Carioca','2027','='),('pt:Campeonato Pernambucano de Futebol de 2027','Pernambucano','2027','='),('nl:Eerste klasse A 2026-27 (voetbal België)','Campeonato Belga','2026/2027','')]
PAG+=[(k.replace('2026','2027'),c,'2027',f) for k,c,t,f in PAG if t=='2026' and k.replace('2026','2027') not in {p[0] for p in PAG}]
def fase_pt(h):
 f=fold(h)
 for a,b in (('descenso|rebaixamento','Quadrangular do rebaixamento'),('^grupo x','Quadrangular do rebaixamento'),('taca rio|trofeu inconfid|acesc|independencia|copa sul','Torneio de consolação'),('quartas|quarta fase','Quartas de final'),('semifina','Semifinal'),('segunda fase','2ª fase'),('terceiro','Disputa do 3º lugar'),(r'\bfinal\b|\bfinais\b','Final'),('primeira fase|confrontos|taca guanabara|resultados','1ª fase')):
  if re.search(a,f):
   if b=='Final' and 'fase final' in f and not re.search(r'final (?:final|ida|volta)|finais|final$',f.replace('fase final','',1).strip() or 'x'):continue
   return b
 return ''
def fase_es(h):
 f=fold(h)
 for a,b in (('fase final ii','Grupo da Sul-Americana'),('fase final i','Hexagonal do título'),('grupo descenso','Hexagonal do rebaixamento'),('cuadrangular|grupo a|grupo b|semifinales','Fase final'),('hexagonal.*(?:titulo|campe)|primer hexagonal','Hexagonal do título'),('hexagonal|descenso','Hexagonal do rebaixamento'),('sudamericana|cuadrangular','Grupo da Sul-Americana')):
  if re.search(a,f):return b
 return ''
OF=[('ing1','Premier League'),('ing2','Championship'),('ale1','Bundesliga'),('esp1','La Liga'),('ita1','Serie A (Itália)'),('fra1','Ligue 1'),('hol1','Eredivisie'),('por1','Liga Portugal'),('esc1','Campeonato Escocês'),('tur1','Campeonato Turco'),('bra1','Brasileirão Série A')]
def openfootball(arq,comp,out):
 temp='2026' if comp.startswith('Brasil') else '2026/2027';d='';rd=0;hh='';prev=''
 for ln in TXT_OF.get(arq,'').split('\n'):
  if ln.startswith('▪'):rd=rodada(ln[1:]) if not re.search('play|final',ln,re.I) else 0;continue
  if ln.startswith(('=','#')) or not ln.strip():continue
  m=re.match(r'\s*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]* ([A-Z][a-z]{2}) (\d{1,2})(?: (\d{4}))?\s*$',ln)
  if m:d=data(f'{m[2]} {m[1]} {m[3] or ""}'.strip(),temp);hh='';continue
  if re.match(r'\s*\(',ln):continue
  m=re.match(r'\s*(\d{1,2}:\d\d)?\s+(.+?)\s*$',ln)
  if not m:continue
  if m[1]:hh=m[1]
  x=re.sub(r'\s*\[.*?\]\s*$','',m[2])
  if (z:=re.match(r'(.+?)\s+v\s+(.+?)(?:\s{2,}(\d+-\d+.*))?$',x)):a,b,s=z[1],z[2],z[3] or ''
  elif (z:=re.match(r'(.+?)\s{2,}(\d+-\d+)(?:\s*\(.*?\))?\s{2,}(.+)$',x)):a,s,b=z[1],z[2],z[3]
  else:continue
  out.append((comp,temp,a.strip(),'',b.strip(),'',placar(s) if s else None,d,hh,rd,''))
def todos():
 out=[]
 for a,c in OF:openfootball(a,c,out)
 for k,c,t,f in PAG:
  o=X.get(k)
  if not o:continue
  fx=fase_pt if f=='=' else (lambda h,b=f.rstrip('*'):(b+(' · ' if b and fase_es(h) else '')+fase_es(h))) if f.endswith('*') else (lambda h,f=f:f);n=len(out);tabelas(o,c,t,fx,out)
 for k,o in X.items():
  if k.startswith('en:') and k.endswith('season') and o:caixas(k[3:],o,out)
 return out
if __name__=='__main__':
 import collections
 _F=json.loads(gzip.decompress((D/'campeonatos_fonte.json.gz').read_bytes()));X.update(_F['x']);TXT_OF.update(_F['of']);T=todos();N=collections.Counter((x[0],x[1],x[10]) for x in T);DT=collections.Counter((x[0],x[1],x[10]) for x in T if x[7])
 for k in sorted(N):print(k,N[k],DT[k],sum(1 for x in T if (x[0],x[1],x[10])==k and not x[6]))
