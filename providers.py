"""Fontes automáticas opcionais, combinadas. Cada uma só liga se a chave existir no ambiente do servidor.

football-data.org: 12 competições (Série A do Brasil, Champions e grandes ligas), placar com atraso.
Highlightly: jogos do Brasil (Série A a D, copas e estaduais), 100 consultas por dia.
Uma conta por serviço: aqui não há rodízio de contas para furar cota."""
import datetime as dt,re
FD_URL='https://api.football-data.org/v4/matches'
HL_URL='https://soccer.highlightly.net/matches'
FD_COMP={'BSA':'Brasileirão Série A','PL':'Premier League','PD':'La Liga','SA':'Serie A (Itália)','BL1':'Bundesliga','FL1':'Ligue 1','CL':'Champions League','PPL':'Liga Portugal','DED':'Eredivisie','ELC':'Championship','WC':'Copa do Mundo','EC':'Eurocopa'}
FD_STAGE={'PLAYOFFS':'Playoffs','PLAYOFF_ROUND_1':'Playoffs','LAST_64':'32 avos de final','LAST_32':'16 avos de final','LAST_16':'Oitavas de final','ROUND_OF_16':'Oitavas de final','QUARTER_FINALS':'Quartas de final','SEMI_FINALS':'Semifinal','THIRD_PLACE':'Disputa do 3º lugar','FINAL':'Final'}
FD_STATUS={'SCHEDULED':'previsto','TIMED':'previsto','IN_PLAY':'ao_vivo','PAUSED':'ao_vivo','FINISHED':'finalizado','AWARDED':'finalizado','SUSPENDED':'interrompido','POSTPONED':'adiado','CANCELLED':'cancelado'}
HL_STATUS={'not started':'previsto','to be announced':'previsto','first half':'ao_vivo','second half':'ao_vivo','half time':'ao_vivo','extra time':'ao_vivo','break time':'ao_vivo','penalties':'ao_vivo','in progress':'ao_vivo','finished':'finalizado','finished after penalties':'finalizado','finished after extra time':'finalizado','awarded':'finalizado','postponed':'adiado','cancelled':'cancelado','suspended':'interrompido','interrupted':'interrompido','abandoned':'interrompido'}
HL_COMP={'serie a':'Brasileirão Série A','serie b':'Brasileirão Série B','serie c':'Brasileirão Série C','serie d':'Brasileirão Série D','copa do brasil':'Copa do Brasil','supercopa do brasil':'Supercopa do Brasil','copa do nordeste':'Copa do Nordeste','copa verde':'Copa Verde','paulista a1':'Paulistão','paulista':'Paulistão','carioca 1':'Carioca','carioca':'Carioca','mineiro 1':'Mineiro','mineiro':'Mineiro','gaucho 1':'Gauchão','gaucho':'Gauchão','paranaense 1':'Paranaense','paranaense':'Paranaense','catarinense 1':'Catarinense','catarinense':'Catarinense','goiano 1':'Goiano','goiano':'Goiano','baiano 1':'Baiano','baiano':'Baiano','pernambucano 1':'Pernambucano','pernambucano':'Pernambucano','cearense 1':'Cearense','cearense':'Cearense','alagoano':'Alagoano','matogrossense':'Mato-Grossense','paraense':'Paraense'}
# Nome usado pela fonte (sem acento, minúsculo) -> nome do app. Clubes do Brasil e de Portugal; os demais passam por adopt().
CLUB={'se palmeiras':'Palmeiras','cr flamengo':'Flamengo','sao paulo fc':'São Paulo','sao paulo':'São Paulo','sc corinthians paulista':'Corinthians','ca mineiro':'Atlético-MG','atletico mineiro':'Atlético-MG','atletico mg':'Atlético-MG','botafogo fr':'Botafogo','fluminense fc':'Fluminense','santos fc':'Santos','gremio fbpa':'Grêmio','gremio':'Grêmio','sc internacional':'Internacional','ec bahia':'Bahia','cr vasco da gama':'Vasco','vasco da gama':'Vasco','cruzeiro ec':'Cruzeiro','fortaleza ec':'Fortaleza','ec vitoria':'Vitória','vitoria':'Vitória','ca paranaense':'Athletico-PR','atletico paranaense':'Athletico-PR','athletico paranaense':'Athletico-PR','rb bragantino':'Red Bull Bragantino','red bull bragantino':'Red Bull Bragantino','mirassol fc':'Mirassol','coritiba fbc':'Coritiba','chapecoense af':'Chapecoense','chapecoense sc':'Chapecoense','clube do remo':'Remo','ceara sc':'Ceará','ceara':'Ceará','sc recife':'Sport','sport recife':'Sport','ec juventude':'Juventude','atletico goianiense':'Atlético-GO','atletico go':'Atlético-GO','criciuma ec':'Criciúma','criciuma':'Criciúma','cuiaba ec':'Cuiabá','cuiaba':'Cuiabá','america mineiro':'América-MG','america mg':'América-MG','goias ec':'Goiás','goias':'Goiás','avai fc':'Avaí','avai':'Avaí','nautico recife':'Náutico','nautico':'Náutico','operario pr':'Operário-PR','sao bernardo':'São Bernardo','botafogo sp':'Botafogo-SP','maringa':'Maringá','ferroviaria':'Ferroviária','inter de limeira':'Inter de Limeira','novorizontino':'Novorizontino','gremio novorizontino':'Novorizontino',
 'sport lisboa e benfica':'Benfica','sl benfica':'Benfica','sporting clube de portugal':'Sporting','sporting cp':'Sporting','sporting clube de braga':'Braga','sc braga':'Braga','fc porto':'Porto','gd estoril praia':'Estoril','cd santa clara':'Santa Clara','cf estrela da amadora':'Estrela da Amadora','cs maritimo':'Marítimo','fc arouca':'Arouca','cd nacional':'Nacional','casa pia ac':'Casa Pia','fc famalicao':'Famalicão','fc alverca':'Alverca','vitoria sc':'Vitória de Guimarães','cd tondela':'Tondela'}
AFFIX={'fc','cf','afc','sc','ec','ac','ca','cd','ud','sd','rc','rcd','as','ss','ssc','us','sv','vfb','vfl','tsg','fsv','1','04','05','1899','de','do','da','the','club','clube','cfc','bc','calcio','futbol','football','balompie'}
def _fold(x):
 from server import fold
 return fold(x)
BR_ONLY={'athletic club':'Athletic'} # em outros países, Athletic Club é o de Bilbao
def club(name,br=False):
 from collectors import club_name
 name=str(name or '').strip();return (br and BR_ONLY.get(_fold(name))) or CLUB.get(_fold(name)) or club_name(name)
def tokens(name):
 t=set(_fold(name).split());return (t-AFFIX) or t
def same_club(a,b):
 """Só usada com data e competição iguais e nos dois lados do confronto ao mesmo tempo."""
 x,y=tokens(a),tokens(b);return x==y or x<=y or y<=x
def adopt(existing,g):
 """Se outra fonte já trouxe este jogo com nomes parecidos, reaproveita o registro em vez de duplicar."""
 for r in existing:
  if r['date']==g['date'] and _fold(r['competition'])==_fold(g['competition']) and same_club(r['home'],g['home']) and same_club(r['away'],g['away']):
   if r['key']!=g['key']:g=dict(g,home=r['home'],away=r['away'],competition=r['competition'],key=r['key'])
   if g['provider_id'] and r.get('provider_id') and g['provider_id'].split(':')[0]!=r['provider_id'].split(':')[0]:g=dict(g,provider_id=r['provider_id'])
   return g
 return g
def when_brt(value):
 from server import BRT
 return dt.datetime.fromisoformat(value.replace('Z','+00:00')).astimezone(BRT)
def football_data(x,seen):
 from server import clean
 comp=FD_COMP.get((x.get('competition') or {}).get('code'));status=FD_STATUS.get(x.get('status'))
 if not comp or not status:return None
 w=when_brt(x['utcDate']);ft=(x.get('score') or {}).get('fullTime') or {};on=status in ('ao_vivo','finalizado')
 rd=FD_STAGE.get(x.get('stage')) or (f"Rodada {x['matchday']}" if type(x.get('matchday')) is int else '')
 sc=x.get('score') or {}
 if on and sc.get('duration')=='PENALTY_SHOOTOUT':
  # na fonte, o placar final soma os pênaltis: separa os dois
  a,b,c=(sc.get(k) or {} for k in ('regularTime','extraTime','penalties'))
  if type(a.get('home')) is int and type(a.get('away')) is int:
   ft={k:a[k]+(b.get(k) or 0) for k in ('home','away')}
   if type(c.get('home')) is int and type(c.get('away')) is int:rd=' · '.join(v for v in (rd,f"Pênaltis: {c['home']} x {c['away']}") if v)
 if x['status']=='PAUSED':rd=' · '.join(v for v in (rd,'Intervalo') if v)
 return clean({'date':w.date().isoformat(),'time':'' if x['status']=='SCHEDULED' else w.strftime('%H:%M'),'home':club(x['homeTeam'].get('name')),'away':club(x['awayTeam'].get('name')),'competition':comp,'status':status,'hs':ft.get('home') if on else None,'as':ft.get('away') if on else None,'note':rd,'source':'football-data.org','provider_id':'fd:'+str(x['id']),'priority':1,'observed_at':seen})
def highlightly(x,seen,unmapped=None):
 from server import clean
 lg=x.get('league') or {};name=str(lg.get('name') or '');comp=HL_COMP.get(_fold(name))
 if ((x.get('country') or {}).get('code') or '').upper()!='BR':return None
 if not comp:
  if unmapped is not None and name:unmapped.add(name[:80])
  return None
 st=x.get('state') or {};status=HL_STATUS.get(str(st.get('description') or '').strip().lower())
 if not status:return None
 w=when_brt(x['date']);m=re.fullmatch(r'\s*(\d{1,2})\s*-\s*(\d{1,2})\s*',str((st.get('score') or {}).get('current') or ''));on=status in ('ao_vivo','finalizado')
 clock=st.get('clock');note=' · '.join(v for v in (str(x.get('round') or '').replace('Regular Season - ','Rodada '),'Intervalo' if str(st.get('description')).strip().lower()=='half time' else f"{clock}'" if status=='ao_vivo' and type(clock) is int else '') if v)
 return clean({'date':w.date().isoformat(),'time':'' if str(st.get('description')).lower()=='to be announced' else w.strftime('%H:%M'),'home':club((x.get('homeTeam') or {}).get('name'),True),'away':club((x.get('awayTeam') or {}).get('name'),True),'competition':comp,'status':status,'hs':int(m[1]) if m and on else None,'as':int(m[2]) if m and on else None,'note':note,'source':'Highlightly','provider_id':'hl:'+str(x['id']),'priority':2,'observed_at':seen})
def rows(items,fn,*a):
 out=[]
 for x in items:
  try:g=fn(x,*a)
  except (KeyError,TypeError,ValueError,AttributeError):continue
  if g:out.append(g)
 return out
def live_window(games,now,filt=lambda g:True):
 """Há jogo perto de começar ou em andamento? Fora disso não se gasta consulta."""
 from server import BRT
 for g in games:
  if not filt(g) or g['status'] in ('finalizado','cancelado','adiado'):continue
  if g['status']=='ao_vivo':return True
  if not g.get('time'):continue
  k=dt.datetime.fromisoformat(f"{g['date']}T{g['time']}").replace(tzinfo=BRT).timestamp()
  if -600<=now-k<=3*3600:return True
 return False
def saving_interval(games,now,filt,left,floor=300,reserve=10):
 """Reparte as consultas que sobraram pelos minutos de jogo que ainda faltam até a cota virar (0h UTC).
 Jogos no mesmo horário contam uma vez só, porque uma consulta traz todos."""
 from server import BRT
 end=(int(now)//86400+1)*86400;spans=[]
 for g in games:
  if not filt(g) or g['status'] in ('finalizado','cancelado','adiado') or not g.get('time'):continue
  k=dt.datetime.fromisoformat(f"{g['date']}T{g['time']}").replace(tzinfo=BRT).timestamp();a,b=max(now,k-600),min(end,k+7800)
  if a<b:spans.append((a,b))
 total=0;last=now
 for a,b in sorted(spans):
  if b>last:total+=b-max(a,last);last=b
 usable=left-reserve
 return 3600 if usable<=0 else int(min(3600,max(floor,total/usable)))
RESULT=re.compile(r'^\s*(.{2,40}?)\s+(\d{1,2})\s*[xX×]\s*(\d{1,2})\s+(.{2,40}?)\s*(?:[:|,–—(].*)?$')
def blog_results(posts,games,seen):
 """Lê "Casa 2 x 1 Fora" no começo do título. Só fecha jogo que já está na agenda e começou há mais de 100 minutos;
 nunca cria partida, nunca adivinha campeonato e nunca muda resultado já registrado."""
 import html
 from server import BRT,clean
 out=[]
 for p in posts:
  try:
   m=RESULT.match(html.unescape(re.sub(r'<[^>]+>','',p['title']['rendered'])).replace('\xa0',' '))
   if not m:continue
   posted=dt.datetime.fromisoformat(p['date_gmt']).replace(tzinfo=dt.timezone.utc).timestamp();h,a=_fold(club(m[1])),_fold(club(m[4]));found=[]
   for g in games:
    if g['status'] not in ('previsto','ao_vivo') or not g.get('time') or (_fold(g['home']),_fold(g['away']))!=(h,a):continue
    k=dt.datetime.fromisoformat(f"{g['date']}T{g['time']}").replace(tzinfo=BRT).timestamp()
    if 6000<=posted-k<=36*3600:found.append(g)
   if len(found)==1:out.append(clean({**found[0],'status':'finalizado','hs':int(m[2]),'as':int(m[3]),'post':p['id'],'source':'Editorial: título da matéria','priority':max(2,found[0]['priority']),'observed_at':seen}))
  except (KeyError,TypeError,ValueError,AttributeError):continue
 return [g for g in out if g]
