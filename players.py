import re
"""Source-attributed squad snapshots; no inferred current contracts."""
import datetime as dt
import math,re
from urllib.parse import urlsplit
from clubs import key

def txt(x,n=160):
 return x.strip()[:n] if isinstance(x,str) else ''

def snapshot(raw,now):
 if not isinstance(raw,dict):raise ValueError('invalid squad')
 club=txt(raw.get('club'));source=txt(raw.get('source'),300);seen=raw.get('observed_at')
 if not club or not source or type(seen) not in (int,float) or not math.isfinite(seen) or not 0<seen<=now+60:raise ValueError('invalid metadata')
 players=raw.get('players');out=[];ids=set()
 if not isinstance(players,list) or not 0<len(players)<=100:raise ValueError('invalid players')
 for p in players:
  if not isinstance(p,dict):raise ValueError('invalid player')
  ident=txt(p.get('id'),100);name=txt(p.get('name'))
  if not ident or not name or ident in ids:raise ValueError('missing or duplicate identity')
  ids.add(ident);birth=txt(p.get('birth_date'),10)
  if birth:
   try:
    d=dt.date.fromisoformat(birth);today=dt.datetime.fromtimestamp(now,dt.timezone.utc).date()
    if not dt.date(1900,1,1)<=d<=today:raise ValueError()
   except ValueError:birth=''
  photo=txt(p.get('photo'),1000);url=urlsplit(photo)
  if url.scheme!='https' or not url.hostname or not txt(p.get('photo_source'),300):photo=''
  num=p.get('number');career=[]
  for c in (p.get('career') if isinstance(p.get('career'),list) else [])[:100]:
   if isinstance(c,dict) and txt(c.get('club')) and txt(c.get('source')):career.append({k:txt(c.get(k),300) for k in ('club','period','source')})
  stats=[]
  for st in (p.get('statistics') if isinstance(p.get('statistics'),list) else [])[:100]:
   if not isinstance(st,dict) or not all(txt(st.get(k)) for k in ('season','competition','source')):continue
   values={k:st[k] for k in ('games','goals','assists','minutes','yellow_cards','red_cards') if type(st.get(k)) is int and 0<=st[k]<=100000}
   if values:stats.append({**{k:txt(st[k],300) for k in ('season','competition','source')},**values})
  age=p.get('age_reported');age_day=txt(p.get('age_observed'),10);age_ok=type(age) is int and 14<=age<=70 and bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}',age_day));height=p.get('height_cm');out.append(dict(age_reported=age if age_ok else None,age_observed=age_day if age_ok else '',id=ident,name=name,full_name=txt(p.get('full_name')),birth_place=txt(p.get('birth_place')),height_cm=height if type(height) is int and 100<=height<=250 else None,birth_date=birth,nationality=txt(p.get('nationality')),position=txt(p.get('position'),60),number=num if type(num) is int and 0<=num<=99 else None,photo=photo,photo_source=txt(p.get('photo_source'),300) if photo else '',career=career,statistics=stats))
 return dict(club=club,source=source,observed_at=seen,coverage='complete_reported' if raw.get('complete') is True else 'partial',players=out)

def roster(games,club,stored=None):
 if stored:return stored
 # Historical names only, not a current squad. Only confirmed lineups.
 found={}
 for g in sorted(games,key=lambda g:g.get('date',''),reverse=True):
  for side in ('home','away'):
   if key(g.get(side,''))!=key(club):continue
   d=g.get('lineups',{}).get(side,{})
   if not d.get('confirmed'):continue
   for p in d.get('starters',[])+d.get('bench',[]):
    name=txt(p.get('name'))
    if name:found.setdefault(key(name),dict(name=name,number=p.get('number'),position=p.get('position',''),last_seen=g.get('date'),source=d.get('source','')))
 return dict(club=club,coverage='historical',players=list(found.values()),source='Escalações confirmadas disponíveis')
