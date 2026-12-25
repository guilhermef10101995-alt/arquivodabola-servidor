"""Open-data import. Never treats historical data as live events."""
import datetime as dt
import re
from zoneinfo import ZoneInfo

BASE = 'https://raw.githubusercontent.com/openfootball/football.json/master/'
SOURCES = {'en.1': ('Premier League', 'Europe/London'), 'de.1': ('Bundesliga', 'Europe/Berlin'), 'es.1': ('La Liga', 'Europe/Madrid'), 'it.1': ('Serie A (Itália)', 'Europe/Rome'), 'fr.1': ('Ligue 1', 'Europe/Paris')}
BRT=ZoneInfo('America/Sao_Paulo')

def season_for(day):
    start=day.year if day.month>=7 else day.year-1
    return f'{start}-{(start+1)%100:02d}'

def club_name(name):
    name=re.sub(r'\s+(?:AFC|FC)$','',name.strip(),flags=re.I)
    name=re.sub(r'^AFC\s+','',name,flags=re.I)
    return {'Tottenham Hotspur':'Tottenham','Hull City':'Hull City','Brighton & Hove Albion':'Brighton'}.get(name,name)

def import_openfootball(data, league, today, observed_at):
    if not isinstance(data,dict) or not isinstance(data.get('matches'),list):
        raise ValueError('invalid dataset')
    comp,tz=SOURCES[league]; rows=[]
    for m in data['matches']:
        try:
            date=dt.date.fromisoformat(m['date']); home=club_name(m['team1']); away=club_name(m['team2'])
            if not home or not away or home==away:continue
            when=m.get('time',''); local=dt.datetime.fromisoformat(f'{date}T{when}').replace(tzinfo=ZoneInfo(tz)).astimezone(BRT) if re.fullmatch(r'\d\d:\d\d',when or '') else None
            score=m.get('score'); ft=score.get('ft') if isinstance(score,dict) else score
            valid=isinstance(ft,list) and len(ft)==2 and all(type(x) is int and 0<=x<=99 for x in ft)
            if valid and date>today:continue # future result cannot be true
            if not valid and date<today:continue # incomplete old result is not a scheduled match
            note=str(m.get('round',''))+' · Base aberta; sem atualização ao vivo'
            rows.append(dict(date=(local.date() if local else date).isoformat(),time=local.strftime('%H:%M') if local else '',competition=comp,home=home,away=away,status='finalizado' if valid else 'previsto',hs=ft[0] if valid else None,**{'as':ft[1] if valid else None},source='OpenFootball (domínio público)',note=note,observed_at=observed_at,priority=0))
        except (ValueError,TypeError,KeyError,AttributeError):continue
    return rows
