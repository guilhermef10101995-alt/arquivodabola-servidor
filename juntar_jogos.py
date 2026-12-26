"""Junta datas, rodadas e jogos novos (fontes_jogos) ao que veio das páginas de temporada.
Regras: nunca troca placar; data só entra quando casa o confronto e o placar; jogo futuro com data de calendário vai como previsto."""
import collections,difflib,datetime as dt,re
import fontes_jogos as F
HOJE='2026-12-25';KO=re.compile(r'\bFinal\b|Semifinal|Quartas|Oitavas|Playoff|Disputa|2ª fase|consolação|Rebaixamento|rebaixamento|Hexagonal|Grupo da|Fase final')
def nomes(comp,temp,rows,T,clube,fold,R):
 """nome da fonte -> nome do app, só dentro dos clubes daquele campeonato"""
 known={r[1] for g,rs in T['g'] for r in rs}|{x for m in T['m'] for x in m[2:4]};mp={};alvo=collections.defaultdict(list)
 for m in T['m']:
  if m[4] is not None:alvo[(m[2],m[3],m[4],m[5])].append(m)
 crus=collections.OrderedDict()
 for x in rows:
  for t,l in((x[2],x[3]),(x[4],x[5])):
   t=re.sub(r'\s*\(\d+\)$','',t).strip();crus.setdefault(t,l)
 for t,l in crus.items():
  n=clube(t,l,comp)
  if n in known or not known:mp[t]=n
 def limpo(t):return re.sub(r'\s*\(\d+\)$','',t).strip()
 for _ in range(3):
  voto=collections.defaultdict(collections.Counter);tot=collections.Counter()
  for x in rows:
   a,b=limpo(x[2]),limpo(x[4]);p=x[6]
   if not p:continue
   if a not in mp and b in mp:
    tot[a]+=1
    for k in known:
     if (k,mp[b],p[0],p[1]) in alvo:voto[a][k]+=1
   if b not in mp and a in mp:
    tot[b]+=1
    for k in known:
     if (mp[a],k,p[0],p[1]) in alvo:voto[b][k]+=1
  for t in crus:
   if t in mp or not voto[t]:continue
   c=[(n,k) for k,n in voto[t].most_common(4)]
   if c and c[0][0]>=3 and c[0][0]>=(.9 if c[0][1] in mp.values() else .6)*tot[t] and (len(c)<2 or c[0][0]>=1.5*c[1][0]):mp[t]=c[0][1];R['nome_por_placar'].append([comp,temp,t,c[0][1],c[0][0],tot[t]])
 for t in crus: # sobra: semelhança do nome, só entre os que ninguém pegou
  if t in mp:continue
  usados=set(mp.values());c=sorted(((max(difflib.SequenceMatcher(None,fold(t),fold(k)).ratio(),.9 if set(fold(k).split())&{w for w in fold(t).split() if len(w)>4} else 0),k) for k in known),reverse=True);c=[x for x in c if x[1] not in usados or x[0]>=.85]
  if c and c[0][0]>=.75 and (len(c)<2 or c[0][0]-c[1][0]>.1):mp[t]=c[0][1];R['nome_parecido'].append([comp,temp,t,c[0][1]])
  else:R['nome_sem_par'].append([comp,temp,t,c[:2]])
 return mp,limpo
def juntar(out,clube,fold,R,hora):
 G=collections.defaultdict(list)
 for x in F.todos():G[(x[0],x[1])].append(x)
 st=collections.Counter()
 for (comp,temp),rows in G.items():
  T=out.setdefault(comp,{}).setdefault(temp,{'g':[],'m':[]});mp,limpo=nomes(comp,temp,rows,T,clube,fold,R);novo=not T['m'] and not T['g']
  par=collections.defaultdict(list)
  for m in T['m']:par[(m[2],m[3])].append(m)
  usado=set()
  # primeiro as fontes com data e placar; depois as grades; por fim os jogos por vir
  for x in sorted(rows,key=lambda x:(x[6] is None,bool(KO.search(x[10])),not x[7])):
   a,b=mp.get(limpo(x[2])),mp.get(limpo(x[4]));p,d,h,rd,fs=x[6:]
   if not a or not b or a==b:st['sem_nome']+=1;continue
   tor=fs.split(' · ')[0] if fs.split(' · ')[0] in('Apertura','Clausura','Finalização','Finalización','Intermediário') else '';ko=bool(KO.search(fs))
   lab=(fs if ko or not rd else (tor+f', rodada {rd}' if tor else f'Rodada {rd}')) or ''
   mesmos=[m for m in par[(a,b)] if (not tor or m[7].startswith(tor) or m[7] in('','Todos os placares')) and not(tor and KO.search(m[7])!=None and not ko and m[7]!=tor)]
   def rotula(m):
    if ko and lab and not KO.search(m[7]):m[7]=' · '.join([lab]+[z for z in m[7].split(' · ')[1:] if re.match('prorrog|pênalt|decidido',z)])
    ant=m[7].split(' · ')
    if lab and (rd and not KO.search(m[7])):m[7]=' · '.join([lab]+[z for z in ant if re.match('Zona|Interzonal|Grupo',z)]+[z for z in ant if re.match('prorrog|pênalt|decidido',z)])
   if p:
    if d and d>HOJE:R['data_futura_com_placar'].append([comp,a,b,d]);continue
    m=next((m for m in sorted(mesmos,key=lambda m:bool(KO.search(m[7]))!=ko) if (not ko or KO.search(m[7]) or id(m) not in usado) and m[4]==p[0] and m[5]==p[1] and (id(m) not in usado or m[0]==d or not d) and (not m[0] or not d or abs((dt.date.fromisoformat(m[0])-dt.date.fromisoformat(d)).days)<=2)),None)
    if m:
     if d and not m[0]:m[0]=d;st['data']+=1
     if d:usado.add(id(m))
     rotula(m);continue
    fut=next((m for m in mesmos if m[4] is None),None)
    if not d and not ko and any(m[4] is not None and id(m) in usado and not KO.search(m[7]) for m in mesmos):R['placar_diferente'].append([comp,temp,a,b,'já datado',p[:2],'']);continue
    outro=[m for m in mesmos if m[4] is not None and id(m) not in usado and bool(KO.search(m[7]))==ko and (not m[0] or not d or abs((dt.date.fromisoformat(m[0])-dt.date.fromisoformat(d)).days)<=2)]
    if outro and comp not in('Campeonato Escocês',):
     m=outro[0];R['placar_diferente'].append([comp,temp,a,b,m[4:6],p[:2],d]) # vale o placar que já estava
     if d and not m[0]:m[0]=d;st['data']+=1;usado.add(id(m))
     rotula(m);continue
    if len(par[(a,b)])>=2 and not d:continue
    if fut and (not fut[0] or d):T['m'].remove(fut);par[(a,b)].remove(fut)
    if not d and any(m[4]==p[0] and m[5]==p[1] for m in par[(a,b)]):continue
    if d and any(m[4]==p[0] and m[5]==p[1] and m[0] and abs((dt.date.fromisoformat(m[0])-dt.date.fromisoformat(d)).days)<=2 for m in par[(a,b)]):continue
    m=[d,'',a,b,p[0],p[1],'f',' · '.join([z for z in [lab or 'Jogos',*p[2]] if z])];T['m'].append(m);par[(a,b)].append(m);usado.add(id(m));st['novo']+=1
   else:
    feitos=[m for m in mesmos if m[4] is not None];fut=[m for m in mesmos if m[4] is None]
    if fut:
     m=min(fut,key=lambda m:abs((dt.date.fromisoformat(m[0])-dt.date.fromisoformat(d or m[0])).days))
     if not d or abs((dt.date.fromisoformat(m[0])-dt.date.fromisoformat(d)).days)<=12:rotula(m);continue
    if feitos and (comp!='Campeonato Escocês' or d<HOJE):
     if len(feitos)==1:rotula(feitos[0])
     continue
    if not d or d<HOJE:st['passado_sem_placar']+=1;continue
    dd,hh=hora(d,h,comp) if h else (d,'')
    prev=x[0] in {c for _,c in F.OF};m=[dd,hh,a,b,None,None,'p',(lab or 'Jogos')+(' · data prevista' if prev else '')];T['m'].append(m);par[(a,b)].append(m);st['por_vir']+=1
 # o mesmo jogo duas vezes, ou sem data e com data: fica um só, o datado
 for ts in out.values():
  for T in ts.values():
   v=set();T['m']=[m for m in T['m'] if not m[0] or (k:=(m[0],m[2],m[3])) not in v and not v.add(k)]
 for comp,ts in out.items():
  for temp,T in ts.items():
   pref=lambda m:next((t for t in('Apertura','Clausura','Finaliz','Intermedi') if m[7].startswith(t)),'')
   dat=collections.Counter((m[2],m[3],m[4],m[5],pref(m)) for m in T['m'] if m[0] and m[4] is not None);n=len(T['m'])
   T['m']=[m for m in T['m'] if m[0] or not dat[(m[2],m[3],m[4],m[5],pref(m))]]
   if n!=len(T['m']):R['repetido_sem_data'].append([comp,temp,n-len(T['m'])])
 return st
