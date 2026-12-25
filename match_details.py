"""Validated, source-attributed optional match detail snapshots."""
import math
STAT_KEYS={'possession','shots','shots_on_target','corners','fouls','offsides','yellow_cards','red_cards','passes','pass_accuracy','saves','xg'}
PERCENT={'possession','pass_accuracy'}
def text(value,n=150):return value.strip()[:n] if isinstance(value,str) else ''
def meta(d,source,now):
 if not isinstance(d,dict):return None
 seen=d.get('observed_at')
 if type(seen) not in (int,float) or not math.isfinite(seen) or not 0<seen<=now+60:return None
 src=text(d.get('source') or source,300)
 return {'source':src,'observed_at':seen} if src else None
def players(items,limit):
 if not isinstance(items,list):return []
 out=[];names=set()
 for p in items[:limit]:
  if not isinstance(p,dict):continue
  name=text(p.get('name'));num=p.get('number')
  if not name or name.casefold() in names:continue
  names.add(name.casefold());out.append({'name':name,'number':num if type(num) is int and 0<=num<=99 else None,'position':text(p.get('position'),50)})
 return out
def details(g,source,now):
 result={}; lineups=g.get('lineups')
 if isinstance(lineups,dict):
  sides={}
  for side in ('home','away'):
   d=lineups.get(side);m=meta(d,source,now)
   if not m:continue
   starters=players(d.get('starters'),11);bench=players(d.get('bench'),30);names={p['name'].casefold() for p in starters}
   if not starters:continue
   sides[side]={**m,'formation':text(d.get('formation'),25),'coach':text(d.get('coach')),'confirmed':d.get('confirmed') is True,'starters':starters,'bench':[p for p in bench if p['name'].casefold() not in names]}
  if sides:result['lineups']=sides
 d=g.get('statistics');m=meta(d,source,now)
 if m and isinstance(d.get('values'),dict):
  values={}
  for k,pair in d['values'].items():
   if k not in STAT_KEYS or not isinstance(pair,dict):continue
   v={}
   for side in ('home','away'):
    x=pair.get(side)
    if type(x) in (int,float) and math.isfinite(x) and 0<=x<=(100 if k in PERCENT else 100000) and (k in PERCENT or k=='xg' or type(x) is int):v[side]=x
   if v:values[k]=v
  if values:result['statistics']={**m,'values':values}
 return result
def merge_details(old,new):
 result={};sides={}
 for side in ('home','away'):
  a=old.get('lineups',{}).get(side);b=new.get('lineups',{}).get(side)
  if a and b: sides[side]=b if b['observed_at']>=a['observed_at'] and (b['confirmed'] or not a['confirmed']) else a
  elif a or b:sides[side]=a or b
 if sides:result['lineups']=sides
 a=old.get('statistics');b=new.get('statistics')
 if a and b: result['statistics']=b if b['observed_at']>=a['observed_at'] else a
 elif a or b:result['statistics']=a or b
 return result
