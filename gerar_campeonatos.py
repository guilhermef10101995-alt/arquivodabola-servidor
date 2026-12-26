"""Lote 10.29: classificação e jogos dos campeonatos, para o app (campeonatos.json).
Entrada: dados/campeonatos_2026-12-25.json (tabelas, grades de placares e jogos das páginas de temporada) e dados/openfootball_br1_2026.json (datas do Brasileirão).
Conferência: onde há grade completa, a tabela é recalculada pelos placares e comparada; diferenças vão para review_1029.json."""
import json,re,gzip,collections,datetime as dt,threading
from pathlib import Path
from clubs import key
from fontes_jogos import fold
import fontes_jogos,juntar_jogos
D=Path(__file__).parent;HOJE='2026-12-25';R=collections.defaultdict(list);TRAVA=threading.Lock()
BASE=json.loads((D/'campeonatos_base.json').read_text());C={'lista':BASE['lista']};PAG={};AMB=set(BASE['amb'])
PAIS_COMP={}
for p,cs in {'Brasil':'Brasileirão Série A|Brasileirão Série B|Brasileirão Série C|Brasileirão Série D|Copa do Brasil|Paulistão|Carioca|Mineiro|Gauchão|Paranaense|Catarinense|Goiano|Baiano|Pernambucano|Cearense|Alagoano|Paraense|Copa do Nordeste|Copa Verde|Supercopa do Brasil','ARG':'Campeonato Argentino|Copa Argentina','USA':'MLS','MEX':'Liga MX','URU':'Campeonato Uruguaio','CHI':'Campeonato Chileno|Copa do Chile','COL':'Campeonato Colombiano|Copa da Colômbia','PAR':'Campeonato Paraguaio|Copa do Paraguai','EQU':'Campeonato Equatoriano|Copa do Equador','PER':'Campeonato Peruano','BOL':'Campeonato Boliviano','VEN':'Campeonato Venezuelano','TUR':'Campeonato Turco|Copa da Turquia','BEL':'Campeonato Belga|Copa da Bélgica','ESC':'Campeonato Escocês|Copa da Escócia|Copa da Liga Escocesa','SAU':'Campeonato Saudita|Copa do Rei Saudita','ING':'Premier League|Championship|Copa da Liga Inglesa|Copa da Inglaterra','ESP':'La Liga|Copa do Rei','ITA':'Serie A (Itália)|Copa da Itália','ALE':'Bundesliga|Copa da Alemanha','FRA':'Ligue 1|Copa da França','POR':'Liga Portugal|Taça de Portugal|Taça da Liga','HOL':'Eredivisie|Copa da Holanda'}.items():
 for c in cs.split('|'):PAIS_COMP[c]=p
FUSO={'ING':3,'ESC':3,'POR':3,'ESP':4,'ITA':4,'ALE':4,'FRA':4,'HOL':4,'BEL':4,'TUR':6,'SAU':6,'Brasil':0,'ARG':0,'URU':0,'CHI':0,'PAR':0,'BOL':-1,'VEN':-1,'COL':-2,'PER':-2,'EQU':-2,'MEX':-3} # horas à frente de Brasília no inverno europeu (jogos por vir: dez a mar)
SIGLAS=dict(UTC=0,GMT=0,WET=0,CET=1,CEST=2,BST=1,BRT=-3,EST=-5,EDT=-4,CST=-6,CDT=-5,PST=-8,PDT=-7,AST=-4)
# ---------- nomes dos clubes
M=json.loads((D/'elencos_mundo.json').read_text())['clubs'];S=json.loads((D/'squads_seed_1026.json').read_text())
LP={'Championship':'ING'};LP.update(PAIS_COMP);CONH={x['c']:LP.get(x['l'],'?') for x in M};CONH.update({x['club']:'Brasil' for x in S})
VIS=BASE['vis'];VIS={fold(k):v for k,v in VIS.items()}
SUF=r'\b(?:f ?c|a ?f ?c|c ?f|s ?c|a ?c|c ?d|e ?c|c ?a|s ?k|a ?s|club|futebol clube|esporte clube|football club|de futebol|clube)\b'
curto=lambda s:re.sub(r'\s+',' ',re.sub(SUF,' ',fold(s))).strip()
POR_PAIS=collections.defaultdict(lambda:collections.defaultdict(set))
for t,n in list(VIS.items())+[(fold(n),n) for n in CONH]:
 if n in CONH:
  for k in {t,curto(t),fold(n),curto(n)}:
   if k:POR_PAIS[CONH[n]][k].add(n)
EXTRA=BASE['extra']
CH={key(n):n for n in CONH};LINK={};NOVOS={};TXT={}
COD={'Brasil':'BRA','ESC':'ESC'}
def limpa(t):
 t=re.sub(r'\s*\[[^\]]*\]','',t);t=re.sub(r'\s*\((?:[A-Z](?:, ?[A-Z])*|\d|\d[A-Z]?|[IVX]+|[a-z]\w*|Championship|League One|League Two)\)$','',t);return re.sub(r'[†‡*]+$','',t).strip()
def clube(t,l,comp):
 t=limpa(t);p=PAIS_COMP.get(comp);e=EXTRA.get(l) or EXTRA.get(t+'|'+(p or '')) or EXTRA.get(t)
 if e:TXT[(comp,t)]=e;return e
 if not l and (comp,t) in TXT:return TXT[(comp,t)]
 if fold(l) in VIS and VIS[fold(l)] in CONH and (not p or CONH[VIS[fold(l)]]==p or p in('ING','ESC','FRA')):n=VIS[fold(l)];LINK[l]=n;TXT[(comp,t)]=n;return n
 if p:
  h=set()
  for k in (fold(l),fold(t),curto(l),curto(t)):
   if k and (h:=POR_PAIS[p].get(k,set())):break
  if len(h)==1:n=next(iter(h));LINK.setdefault(l,n) if l else None;return n
 else:
  if l in LINK:return LINK[l]
  if l:
   for k in (fold(l),curto(l)):
    h={n for q in POR_PAIS.values() for n in q.get(k,())}
    if len(h)==1:n=next(iter(h));LINK[l]=n;TXT[(comp,t)]=n;return n
  if (comp,t) in TXT:return TXT[(comp,t)]
  if fold(t) not in AMB:
   h={n for q in POR_PAIS.values() for n in q.get(fold(t),())}
   if len(h)==1:n=next(iter(h));TXT[(comp,t)]=n;return n
 k=(l or t,p)
 if k in NOVOS:return NOVOS[k]
 n=t
 if key(n) in CH: # nome igual ao de outro clube conhecido
  if not p:R['ambiguo'].append([comp,t,l]);
  n=f"{t} ({COD.get(p,p) if p else '?'})"
 NOVOS[k]=n;return n
# ---------- fases
TR=[('torneo intermedio final','Final do Intermediário'),('mls cup','Final'),('grand final','Final do campeonato'),('championship playoff','Final do campeonato'),('wild card','Repescagem'),('torneo apertura','Apertura'),('torneo clausura','Clausura'),('torneo finalizacion','Finalización'),('torneo intermedio','Intermediário'),('round of 128','128 avos de final'),('round of 64','32 avos de final'),('round of 32','16 avos de final'),('round of 16','Oitavas de final'),('quarter ?finals?','Quartas de final'),('conference semifinals','Semifinal de conferência'),('conference finals','Final de conferência'),('semi ?finals?','Semifinal'),('fifth place','Disputa do 5º lugar'),('third place','Disputa do 3º lugar'),('knockout round play offs','Playoffs'),('copa libertadores play off','Playoff da Libertadores'),('promotion relegation','Playoff de acesso e rebaixamento'),('promotion play offs','Playoffs de acesso'),('relegation','Rebaixamento'),('preliminary round one','1ª fase preliminar'),('preliminary round two','2ª fase preliminar'),('preliminary round three','3ª fase preliminar'),('first preliminary round','1ª fase preliminar'),('second preliminary round','2ª fase preliminar'),('preliminary round','Fase preliminar'),('finals?','Final'),('play off','Playoff'),('all star','Jogo das estrelas')]
ORD={w:i+1 for i,w in enumerate('first second third fourth fifth sixth seventh eighth'.split())}
def fase(h):
 """(rótulo, é mata-mata)"""
 ps=[fold(x) for x in h.split(' > ')];out='';ko=False;grupo=''
 for x in ps:
  if (m:=re.fullmatch(r'matchday (\d+)',x)):return f'Rodada {m[1]}',False
  if re.search(r'final stages?$|knockout (?:stage|phase)|^playoffs$|^final rounds$|two legged|single legged|preliminary rounds$|final phase|^second stage$|^finals$',x) and x!=ps[-1] and not (x=='finals' ):continue
  if (m:=re.fullmatch(r'(?:group|zone|serie) ([a-z]?\d*)',x)):grupo=('Zona ' if x.startswith('zone') else 'Série ' if x.startswith('serie') else 'Grupo ')+m[1].upper();continue
  if (m:=re.search(r'\b('+'|'.join(ORD)+r') (round|stage)\b',x)) and 'preliminary' not in x:
   if out in('Apertura','Clausura','Finalização','Finalización') and m[2]=='stage':continue
   out=f'{ORD[m[1]]}ª fase';ko=m[2]=='round' or x not in('first stage',) or not out;continue
  if (m:=re.fullmatch(r'round (\w+)',x)):out={'one':'1ª','two':'2ª','7':'7ª','8':'8ª'}.get(m[1],m[1])+' fase';ko=True;continue
  if x in('first leg','second leg','leg 1','leg 2','matches','match','details','standings','results','groups','group stage','regular stage','eastern conference','western conference','northern section','southern section'):continue
  for a,b in TR:
   if re.search(r'(?:^|\b)'+a+r'\b',x):
    if b in('Apertura','Clausura','Finalización','Intermediário'):out=b
    else:out=(out+' · ' if out in('Apertura','Clausura','Finalización') else '')+b;ko=True
    break
 if grupo and not ko:out=(out+' · ' if out else '')+grupo
 return out,ko
def grupo(comp,h,i,tot):
 ps=[fold(x) for x in h.split(' > ')];s=' '.join(ps)
 if comp=='MLS':return 'Conferência Leste' if i==0 else 'Conferência Oeste' if i==1 else 'Geral'
 if comp=='Leagues Cup':return 'Clubes da MLS' if i==0 else 'Clubes da Liga MX'
 if 'west region' in s:return 'Região Oeste'
 if 'east region' in s:return 'Região Leste'
 pre='Apertura' if 'torneo apertura' in s else 'Clausura' if 'torneo clausura' in s else 'Finalización' if 'finalizacion' in s else 'Intermediário' if 'torneo intermedio' in s else ''
 if 'relegation play off' in s:return 'Disputa do rebaixamento'
 if re.search('aggregate table|overall table|overall standings',s):return 'Geral'
 if 'championship hexagonal' in s:return 'Hexagonal do título'
 if 'copa sudamericana group' in s:return 'Grupo da Sul-Americana'
 if 'relegation hexagonal' in s:return 'Hexagonal do rebaixamento'
 if 'relegation' in s:return 'Quadrangular do rebaixamento'
 if (m:=re.search(r'(group|zone|serie) ([a-z]?\d*)$',s)):
  g=('Zona ' if m[1]=='zone' else 'Série ' if m[1]=='serie' else 'Grupo ')+m[2].upper()
  if comp=='Brasileirão Série C':return '1ª fase' if m[2]=='a' else '2ª fase · '+g
  if 'semi finals' in s or 'final stages' in s:g='Fase final · '+g
  if tot==1:g=''
  return (pre+' · ' if pre else '')+g if g else pre
 return pre
QT=[('relegat|modulo ii|transfer to relegation','down','Rebaixamento'),('serie a2|divisao de acesso$','down','Rebaixamento')]
def zona(q):
 f=fold(q)
 if not f:return None
 if 'relegation' in f and not re.search('promotion relegation',f):
  if re.search('play ?offs?|stage|hexagonal',f):return ('mid','Disputa do rebaixamento')
  return ('down','Rebaixamento')
 if f in('relegation stage','2027 modulo ii'):return ('down','Rebaixamento')
 pr=[('promot','up','Acesso'),('champions league elite league|champions league league phase','up','Liga dos Campeões'),('libertadores group','up','Libertadores'),('libertadores','mid','Prévia da Libertadores'),('champions league','mid','Prévia da Liga dos Campeões'),('europa league','mid','Liga Europa'),('conference league','mid','Liga Conferência'),('sudamericana','mid','Sul-Americana'),('concacaf champions cup','up','Copa dos Campeões da Concacaf'),('play ?offs? \\(?unseeded|play ?offs? unseeded|play ?offs? seeded|knockout phase play|wild card','mid','Playoffs'),('advance|round one|quarter|semi|final|knockout|qualif','up','Classificados'),('copa do brasil','up','Copa do Brasil 2027'),('serie d','mid','Série D 2027')]
 for a,z,n in pr:
  if re.search(a,f):return (z,n)
 return None
def tabela(comp,h,hd,rows,n):
 ix={}
 for i,x in enumerate(hd):
  y=re.sub(r'vte$','',x).strip();ix.setdefault({'Pos':'pos','Seed':'pos','Team':'t','Club':'t','Pld':'j','MP':'j','W':'v','D':'e','T':'e','L':'d','GF':'gp','GA':'gc','Pts':'p','PW':'pw','PL':'pl'}.get(y,'q' if re.match('Qualif|Promotion|Releg',y) else y),i)
 if any(k not in ix for k in('pos','t','j','v','d','gp','gc','p')) or 'Host' in hd or 'Final' in hd or 'Seed' in hd:return None
 out=[];pos=0;q='';sobra=0
 for r in rows:
  c=[x[0] for x in r];off=0
  if not re.match(r'\d+',c[0]) or (len(c)>1 and re.fullmatch(r'\d+',c[1]) and not r[0][1]==''):off=-1
  g=lambda k:c[ix[k]+off]
  if off==0:pos=int(re.match(r'\d+',c[0])[0])
  try:v={k:int(re.match(r'[−-]?\d+',g(k))[0].replace('−','-')) for k in('j','v','d','gp','gc','p')}
  except Exception:R['linha'].append([comp,h,c]);return None
  e=int(re.match(r'\d+',g('e'))[0]) if 'e' in ix else int(g('pw'))+int(g('pl'))
  if 'q' in ix and len(c)+(-off)>=len(hd):q=c[ix['q']+off]
  z=zona(q) if 'q' in ix else None
  if v['j']!=v['v']+e+v['d']:R['soma'].append([comp,h,c])
  out.append([pos,clube(*r[ix['t']+off],comp),v['j'],v['v'],e,v['d'],v['gp'],v['gc'],v['p'],*([z[0][0],z[1]] if z else [])])
 if len({x[1] for x in out})!=len(out):R['repetido'].append([comp,h,[x[1] for x in out]])
 return out
# ---------- jogos
MES={m:i+1 for i,m in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split())}
def data(s):
 m=re.search(r'(\d{4})-(\d\d)-(\d\d)',s)
 if m:return m[0]
 m=re.search(r'(\d{1,2}) ([A-Z][a-z]{2})[a-z]* (\d{4})',s)
 if m and m[2].lower() in MES:return f'{m[3]}-{MES[m[2].lower()]:02}-{int(m[1]):02}'
 m=re.search(r'([A-Z][a-z]{2})[a-z]* (\d{1,2})(?:,? (\d{4}))?$',s)
 if m and not m[3] and m[1].lower() in MES:return f'2026-{MES[m[1].lower()]:02}-{int(m[2]):02}'
 return f'{m[3]}-{MES[m[1].lower()]:02}-{int(m[2]):02}' if m and m[1].lower() in MES else ''
def hora(d,s,comp):
 m=re.search(r'(\d{1,2}):(\d\d)\s*(p\.?m\.?)?',s)
 if not m or not d:return d,''
 h=int(m[1])+(12 if m[3] and int(m[1])<12 else 0);mi=int(m[2]);resto=s[m.end():]
 u=re.match(r'\s*UTC ?([−–+-])\s?(\d+)(?::(\d\d))?',resto) or re.search(r'\d\d:\d\d UTC([−–+-])(\d+)',s) if not re.match(r'\s*UTC',resto) else re.match(r'\s*UTC ?([−–+-])\s?(\d+)(?::(\d\d))?',resto)
 if u and re.search(r'\(\d',s): # "20:00 (21:00 UTC+1)": a hora do parêntese é a do fuso
  p=re.search(r'\((\d+):(\d\d) UTC([−–+-])(\d+)',s)
  if p:h,mi=int(p[1]),int(p[2]);dif=int(p[4])*(1 if p[3]=='+' else -1)
  else:dif=int(u[2])*(1 if u[1]=='+' else -1)
 elif u:dif=int(u[2])*(1 if u[1]=='+' else -1)
 elif (z:=re.search(r'\b('+'|'.join(SIGLAS)+r')\b',resto)):dif=SIGLAS[z[1]]
 elif comp in('Champions League','Europa League','Liga Conferência'):dif=2 if '2026-03-29'<=d<'2026-10-25' or d>='2027-03-28' else 1
 elif d>=HOJE and PAIS_COMP.get(comp) in FUSO and d<'2027-03-28':dif=FUSO[PAIS_COMP[comp]]-3
 elif d>=HOJE and PAIS_COMP.get(comp) in FUSO:dif=FUSO[PAIS_COMP[comp]]-3+(0 if PAIS_COMP[comp] in('Brasil','ARG','URU','CHI','PAR','BOL','VEN','COL','PER','EQU','MEX','TUR','SAU') else 1) # horário de verão europeu
 else:return d,''
 x=dt.datetime.fromisoformat(d)+dt.timedelta(hours=h-dif-3,minutes=mi);return x.date().isoformat(),x.strftime('%H:%M')
def placar(s):
 m=re.match(r'(\d+)\s*[–−-]\s*(\d+)',s)
 if not m:return None
 ex=[]
 if 'a.e.t' in s or 'aet' in s.lower():ex.append('prorrogação')
 p=re.search(r'\((\d+)\s*[–−-]\s*(\d+)\s*p',s)
 if p:ex.append(f'pênaltis {p[1]}–{p[2]}')
 if re.search('w/o|Awarded',s):ex.append('decidido fora de campo')
 return int(m[1]),int(m[2]),ex
def main():
 out={}
 # 1ª passada nas ligas nacionais aprende as ligações página->nome; as internacionais vêm depois
 ordem=sorted(C['lista'].items(),key=lambda x:x[0] not in PAIS_COMP)
 for comp,pgs in ordem:
  for pg in pgs.split('|'):
   o=PAG.get(pg)
   if not o or pg=='2026 MLS Cup playoffs' and 0:continue
   m=re.match(r'(\d{4})(?:–(\d\d))?',pg);temp=m[1]+('/20'+m[2] if m[2] else '')
   T=out.setdefault(comp,{}).setdefault(temp,{'g':[],'m':[]})
   tabs=[]
   for i,(h,hd,rows) in enumerate(o['tab']):
    if re.search('seeding|qualified',h,re.I) or pg=='2026 MLS Cup playoffs' or comp=='Copa dos Campeões da Concacaf':continue
    t=tabela(comp,h,hd,rows,i)
    if t:tabs.append([h,t])
   for i,(h,t) in enumerate(tabs):T['g'].append([grupo(comp,h,i,len(tabs)),t])
   # geral igual ao único grupo não acrescenta
   if len(T['g'])==2 and T['g'][1][0]=='Geral' and [x[1:9] for x in T['g'][0][1]]==[x[1:9] for x in T['g'][1][1]]:T['g'].pop()
   seen=set()
   def poe(d,hh,a,b,pl,nota,ko=False,rot=None):
    if d and not f'{m[1]}-01-01'<=d<=f'{int(m[1])+(1 if m[2] else 0)}-12-31':R['ano_errado'].append([comp,d,a,b]);d=hh='' # data de outro ano na página: fica o placar, sem data
    st='f' if pl else 'p'
    if not pl and (not d or d<HOJE):return
    k=(d,a,b,pl and pl[:2],'' if d else nota);
    if k in seen or a==b:return
    seen.add(k);KO.append((comp,temp,a,b,d,pl and pl[:2],ko,rot if rot is not None else nota));T['m'].append([d,hh,a,b,*(pl[:2] if pl else (None,None)),st,' · '.join([x for x in [nota,*(pl[2] if pl else [])] if x])])
   for b in o['box']:
    if re.search('all-star',b[0],re.I) or not b[3] or not b[6] or re.match(r'(winner|loser|tbd)',b[3]+' '+b[6],re.I) or re.search(r'\b(winner|loser|TBD)\b',b[6],re.I):continue
    d=data(b[1]);pl=placar(b[5]);d,hh=hora(d,b[2],comp);f,ko=fase(b[0])
    if not d:R['sem_data'].append([comp,*b[:7]])
    if comp=='MLS' and re.search('Round one|Wild card',b[0]):f='Playoffs · '+('1ª rodada' if 'one' in b[0] else 'repescagem')
    poe(d,hh,clube(b[3],b[4],comp),clube(b[6],b[7],comp),pl,f or 'Jogos',ko or 'play' in b[0].lower() and 'phase' not in b[0].lower())
   datas={}
   for h,rows in o['grade']:
    f,_=fase(h)
    if comp=='Brasileirão Série C':f='1ª fase' if h.startswith('First') else '2ª fase · Grupo '+('B' if 'Group B' in h else 'C')
    if comp=='Copa do Nordeste':f='Fase de grupos'
    ns=[clube(r[0],r[1],comp) for r in rows];cols=ns
    irmas=[g for g in o['grade'] if g[0]==h and g[1] is not rows]
    if len(irmas)==1 and len(irmas[0][1])==len(rows[0])-2:cols=[clube(r[0],r[1],comp) for r in irmas[0][1]] # grupo contra grupo: colunas na ordem da outra grade
    if (len(rows[0])-2)%len(cols):R['grade_cruzada'].append([comp,h]);continue
    cols=cols*((len(rows[0])-2)//len(cols))
    for a,r in zip(ns,rows):
     for b,x in zip(cols,r[2:]):
      if a==b:continue
      pl=placar(x)
      if pl:
       d,rd=datas.get((key(a),key(b)),('',''));poe(d,'',a,b,pl,rd or f or 'Todos os placares',False,f)
      elif (y:=re.fullmatch(r'(\d{1,2}) ([A-Z][a-z]{2})[a-z]*',x)) and y[2].lower() in MES:
       mm=MES[y[2].lower()];an=int(m[1])+(1 if m[2] and mm<7 else 0);poe(f'{an}-{mm:02}-{int(y[1]):02}','',a,b,None,'Próximos jogos')
   for h,hd,rows in o['lista']:
    if hd==['Home','Score','Away'] and 'Interzonal' in h:
     for r in rows:
      if len(r)==3 and placar(r[1][0]):poe('','',clube(*r[0],comp),clube(*r[2],comp),placar(r[1][0]),fase(h)[0]+' · Interzonal')
     continue
    if hd[:1]!=['Team 1'] or comp=='MLS':continue
    f,ko=fase(h);d='';p1=hd.index('1st leg') if '1st leg' in hd else None
    if comp=='Leagues Cup' and 'League phase' in h:f='1ª fase'
    tem=any(z[7].startswith(f) for z in T['m']) and f
    if tem and comp not in('Leagues Cup',):continue
    for r in rows:
     if len(r)==1:d=data(r[0][0]);continue
     if len(r)<3 or not r[0][1] and re.match('Winner|[A-Z]\\d$',r[0][0]) or re.match(r'Winner|[A-Z]\d$|Loser',r[2][0]):continue
     a,b=clube(*r[0],comp),clube(*r[2],comp)
     if p1 and len(r)>=5:
      l1,l2=placar(r[3][0]),placar(r[4][0]);pen=placar(r[1][0]);ano=int(m[1])
      for x,(p,q),leg in ((r[3][0],(a,b),'ida'),(r[4][0],(b,a),'volta')):
       pl=placar(x)
       if pl:
        # na volta o placar é escrito na ordem do confronto (time 1–time 2)
        if leg=='volta':pl=(pl[1],pl[0],pl[2]+(pen[2] if pen and any('pênaltis' in z for z in pen[2]) else []))
        poe('','',p,q,pl,f+' · '+leg,True)
       elif (y:=re.fullmatch(r'(\d{1,2}) ([A-Z][a-z]{2})[a-z]*',x)):poe(f'{ano}-{MES[y[2].lower()]:02}-{int(y[1]):02}','',p,q,None,f+' · '+leg,True)
     else:
      pl=placar(r[1][0])
      if pl:poe(d,'',a,b,pl,f or 'Jogos',comp!='Leagues Cup' or 'League phase' not in h)
 juntar_jogos.juntar(out,clube,fold,R,hora)
 # Conferência: grade completa x tabela
 for comp,ts in out.items():
  for temp,T in ts.items():
   for gn,rows in T['g']:
    com=[r for r in rows if r[2]]
    if gn=='Geral' or not com:continue
    l=gn.split(' · ')[0];gr=gn.split(' · ')[-1];ts_={r[1] for r in rows};fs=collections.defaultdict(lambda:[0]*6);dentro=gr.startswith('Grupo ') and comp not in('Carioca','Gauchão','Paranaense','Catarinense','Copa do Nordeste','Mineiro','Cearense','Pernambucano') or 'Quadrangular' in gn or 'exagonal' in gn or 'Sul-Americana' in gn
    for d,hh,a,b,x,y,st,n in T['m']:
     if x is None:continue
     ko=bool(juntar_jogos.KO.search(n)) and '2ª fase · Grupo' not in n and 'Fase final' not in n
     if 'Quadrangular' in gn or 'exagonal' in gn or gn=='Grupo da Sul-Americana':
      if not n.startswith(gn):continue
     elif ko:continue
     elif l in('Apertura','Clausura','Finalização','Finalización','Intermediário'):
      if not n.startswith(l) or ('Fase final' in n)!=('Fase final' in gn):continue
     elif comp=='Brasileirão Série C' and (('2ª fase' in gn)!=n.startswith('2ª fase')):continue
     elif comp in('Libertadores','Sul-Americana') and not n.startswith('Grupo'):continue
     if dentro and not(a in ts_ and b in ts_):continue
     for t,p,q in((a,x,y),(b,y,x)):c=fs[t];c[0]+=1;c[1 if p>q else 3 if p<q else 2]+=1;c[4]+=p;c[5]+=q
    ok=sum(fs.get(r[1],[0]*6)==r[2:8] for r in com)
    if 'exagonal' not in gn and 'Sul-Americana' not in gn and sum(fs.get(r[1],[0]*6)[0] for r in com)<.85*sum(r[2] for r in com):T['x']=1 # faltam jogos desta fase
    R['conferencia'].append([comp,temp,gn,ok,len(com),sum(r[2] for r in com)//2,sum(fs.get(r[1],[0]*6)[0] for r in com)//2,[(r[1],r[2:8],fs.get(r[1])) for r in com if fs.get(r[1],[0]*6)!=r[2:8]][:4]])
 return out
KO=[]
def montar(pag,x,of,hoje,at):
 """tudo de novo a partir das páginas; devolve (arquivo do app, avisos)"""
 global HOJE
 with TRAVA:
  HOJE=juntar_jogos.HOJE=hoje;PAG.clear();PAG.update(pag);fontes_jogos.X=x;fontes_jogos.TXT_OF=of
  for z in (LINK,NOVOS,TXT,R):z.clear()
  KO.clear();O=main();T={};N={};J={};ti=lambda n:T.setdefault(n,len(T));ni=lambda n:N.setdefault(n,len(N))
  for c,ts in O.items():
   for s,x_ in ts.items():
    if not x_['g'] and not x_['m']:continue
    x_['m'].sort(key=lambda z:(z[0]=='',z[0],z[1]))
    J.setdefault(c,{})[s]={'g':[[g,[[r[0],ti(r[1]),*r[2:9],*([r[9],ni(r[10])] if len(r)>9 else [])] for r in rows]] for g,rows in x_['g']],'m':[[d,h,ti(a),ti(b),*([p,q] if p is not None else ['','']),ni(n)] for d,h,a,b,p,q,st,n in x_['m']],**({'x':1} if x_.get('x') else {})}
  return {'version':2,'at':at,'observed':hoje,'source':'Wikipédia (CC BY-SA) e OpenFootball (domínio público)','teams':list(T),'notes':list(N),'comps':J},{k:list(v) for k,v in R.items()}
def conta(o):return sum(len(x['m']) for t in o['comps'].values() for x in t.values())
if __name__=='__main__':
 F=json.loads(gzip.decompress((D/'campeonatos_fonte.json.gz').read_bytes()));o,av=montar(F['pag'],F['x'],F['of'],HOJE,F['at'])
 (D/'campeonatos.json').write_text(json.dumps(o,ensure_ascii=False,separators=(',',':')));(D/'review_1029.json').write_text(json.dumps(av,ensure_ascii=False,indent=0))
 M=[m for t in o['comps'].values() for x in t.values() for m in x['m']];print('campeonatos',len(o['comps']),'jogos',len(M),'com data',sum(bool(m[0]) for m in M),'por vir',sum(m[4]=='' for m in M),'tabelas',sum(len(x['g']) for t in o['comps'].values() for x in t.values()),'clubes',len(o['teams']),'KB',(D/'campeonatos.json').stat().st_size//1024);print({k:len(v) for k,v in av.items() if k!='conferencia'})
