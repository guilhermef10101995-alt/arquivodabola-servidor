"""Optional FCM transport. No sports data is obtained from Firebase."""
import hashlib,json,time,os
from datetime import timedelta
NEWS_WINDOW=3*3600
LABEL={'gol':'GOL','gol_penalti':'Gol de pênalti','gol_contra':'Gol contra','amarelo':'Cartão amarelo','vermelho':'Cartão vermelho','inicio':'Início da partida','intervalo':'Intervalo','fim':'Fim de jogo','var':'Revisão do VAR','gol_anulado':'Gol anulado'}
def payload(g,e):
    typ='gol_anulado' if e.get('cancelled') else e['type']
    if typ not in LABEL:return None
    raw=json.dumps([g['key'],e['id'],typ,e.get('player'),e.get('side'),e.get('minute')],ensure_ascii=False)
    eid=hashlib.sha256(raw.encode()).hexdigest()
    score=(e.get('hs'),e.get('as'))
    if any(v is None for v in score):score=(g.get('hs'),g.get('as'))
    scoretext=f'{score[0]} × {score[1]}' if all(v is not None for v in score) else '×'
    team=g.get(e.get('side'),'')
    title=' · '.join(x for x in (LABEL[typ],team,e.get('player',''),(e.get('minute','')+"′") if e.get('minute') else '') if x)
    return dict(event_id=eid,match=g['key'],type=typ,title=title,body=f"{g['home']} {scoretext} {g['away']} · {g['competition']}",home=g['home'],away=g['away'],competition=g['competition'],timestamp=str(int(e['observed_at'])))
def news_payload(post,now):
    """Matéria publicada no WordPress. O aparelho filtra por clube favorito e descarta repetidas pelo event_id."""
    import html,re,datetime as dt
    title=html.unescape(re.sub(r'<[^>]+>','',str((post.get('title') or {}).get('rendered') or ''))).strip()
    if type(post.get('id')) is not int or not title:return None
    seen=dt.datetime.fromisoformat(post['date_gmt']).replace(tzinfo=dt.timezone.utc).timestamp()
    if not 0<=now-seen<=NEWS_WINDOW:return None
    return dict(event_id=f"post-{post['id']}",post=str(post['id']),type='noticia',title='Arquivo da Bola',body=title[:200],timestamp=str(int(now)))
def dispatch_news(engine,posts,send=None,now=None):
    now=time.time() if now is None else now;send=send or deliver;count=0
    with engine.lock:state=engine.state.setdefault('push_sent',{})
    items=[]
    for post in posts:
        try:p=news_payload(post,now)
        except (ValueError,KeyError,TypeError,AttributeError):continue
        if p and p['event_id'] not in state:items.append(p)
    for p in items[:3]: # limite por ciclo: sem enxurrada quando várias matérias saem juntas
        send(p)
        with engine.lock:state[p['event_id']]=now;engine.save()
        count+=1
    return count
def deliver(data):
    import firebase_admin
    from firebase_admin import messaging
    try:firebase_admin.get_app()
    except ValueError:firebase_admin.initialize_app()
    return messaging.send(messaging.Message(topic='adb_events_v1',data=data,android=messaging.AndroidConfig(priority='high',ttl=timedelta(minutes=5))))
def dispatch(engine,send=deliver,now=None):
    now=time.time() if now is None else now
    with engine.lock:
        state=engine.state.setdefault('push_sent',{})
        candidates=[]
        for g in engine.state['games']:
            for e in g.get('events',[]):
                if e.get('quiet'):continue
                p=payload(g,e)
                if p and 0<=now-e['observed_at']<=300 and p['event_id'] not in state:candidates.append(p)
        if not engine.state.get('push_initialized'):
            state.update({p['event_id']:now for p in candidates});engine.state['push_initialized']=True;engine.save();return 0
    count=0
    for p in candidates:
        try:send(p)
        except Exception as e:engine.push_error=type(e).__name__;continue
        with engine.lock:
            state[p['event_id']]=now;engine.save()
        count+=1
    with engine.lock:
        engine.state['push_sent']={k:v for k,v in state.items() if now-v<86400*7};engine.save()
    return count
