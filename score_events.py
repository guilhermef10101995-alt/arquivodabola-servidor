"""Início, gol, gol anulado, intervalo e fim, deduzidos só da mudança real de placar e de situação entre duas consultas.
Sem autor nem minuto: isso só aparece quando a fonte informa."""
GOALS=('gol','gol_penalti','gol_contra')
def track(games,before,now):
 from live_details import kickoff
 count=0
 for g in games:
  o=before.get(g['key'])
  if not o or g['status'] not in ('ao_vivo','finalizado') or (o['status'],o.get('hs'),o.get('as'),o.get('note'))==(g['status'],g['hs'],g['as'],g['note']):continue
  k=kickoff(g);age=now-k if k else None
  if age is None or not -900<=age<=4*3600:continue # resultado antigo entrando na base não é novidade
  ev=g['events'];ids={e['id'] for e in ev}
  def add(i,typ,side='',quiet=False):
   nonlocal count
   while i in ids:i+="'"
   ids.add(i);count+=1;ev.append({'id':i,'type':typ,'side':side,'player':'','minute':'','detail':'','source':g['source'],'observed_at':now,'cancelled':False,'hs':g['hs'],'as':g['as'],'quiet':quiet})
  started=o['status']=='previsto'
  if started and g['status']=='ao_vivo' and 'placar:inicio' not in ids:add('placar:inicio','inicio',quiet=age>1200)
  if o['status'] in ('previsto','ao_vivo'):
   for side,f in (('home','hs'),('away','as')):
    a,b=(o.get(f) or 0),g[f]
    known=sum(e['type'] in GOALS and e['side']==side and not e.get('cancelled') for e in ev)
    for n in range(max(a,known)+1,b+1):add(f'placar:{side}{n}','gol',side,quiet=started)
    if b<a and not any(e['type']=='gol_anulado' and e['observed_at']>=now-900 for e in ev):
     for e in ev:
      if e['id'].startswith('placar:') and e['type']=='gol' and e['side']==side and not e.get('cancelled') and int(''.join(c for c in e['id'] if c.isdigit()))>b:e.update(cancelled=True,observed_at=now,hs=g['hs'],quiet=False,**{'as':g['as']})
  if 'Intervalo' in g['note'] and 'Intervalo' not in (o.get('note') or '') and 'placar:intervalo' not in ids:add('placar:intervalo','intervalo')
  if g['status']=='finalizado' and o['status']!='finalizado' and 'placar:fim' not in ids:add('placar:fim','fim')
 return count
