"""Open-data import. Never treats historical data as live events."""
import datetime as dt
import re,unicodedata
from zoneinfo import ZoneInfo

BASE = 'https://raw.githubusercontent.com/openfootball/football.json/master/'
SOURCES = {'en.1': ('Premier League', 'Europe/London'), 'de.1': ('Bundesliga', 'Europe/Berlin'), 'es.1': ('La Liga', 'Europe/Madrid'), 'it.1': ('Serie A (Itália)', 'Europe/Rome'), 'fr.1': ('Ligue 1', 'Europe/Paris')}
BRT=ZoneInfo('America/Sao_Paulo')

def season_for(day):
    start=day.year if day.month>=7 else day.year-1
    return f'{start}-{(start+1)%100:02d}'

SHORT={"bayer 04 leverkusen": "Bayer Leverkusen", "sc freiburg": "Freiburg", "fc bayern munchen": "Bayern de Munique", "bayern munchen": "Bayern de Munique", "fc augsburg": "Augsburg", "sv 07 elversberg": "Elversberg", "sv elversberg": "Elversberg", "tsg 1899 hoffenheim": "Hoffenheim", "sv werder bremen": "Werder Bremen", "1 fc koln": "Colônia", "1 fsv mainz 05": "Mainz 05", "vfb stuttgart": "Stuttgart", "hamburger sv": "Hamburgo", "sc paderborn 07": "Paderborn", "fc schalke 04": "Schalke 04", "1 fc union berlin": "Union Berlin", "vfl wolfsburg": "Wolfsburg", "1 fc heidenheim 1846": "Heidenheim", "fc st pauli": "St. Pauli", "fc st pauli 1910": "St. Pauli", "real madrid cf": "Real Madrid", "fc barcelona": "Barcelona", "como 1907": "Como", "real betis balompie": "Betis", "real betis": "Betis", "galatasaray sk": "Galatasaray", "fc internazionale milano": "Inter de Milão", "club brugge kv": "Club Brugge", "villarreal cf": "Villarreal", "fenerbahce sk": "Fenerbahçe", "club atletico de madrid": "Atlético de Madrid", "atletico madrid": "Atlético de Madrid", "fk shakhtar donetsk": "Shakhtar Donetsk", "lask linz": "LASK", "viking fk": "Viking", "ssc napoli": "Napoli", "lille osc": "Lille", "fk bodo glimt": "Bodø/Glimt", "as roma": "Roma", "racing club de lens": "Lens", "rc lens": "Lens", "sk slavia praha": "Slavia Praga", "pae aek": "AEK Atenas", "feyenoord rotterdam": "Feyenoord", "sabah fk": "Sabah", "sk slovan bratislava": "Slovan Bratislava", "athletic club": "Athletic Bilbao", "real sociedad de futbol": "Real Sociedad", "deportivo alaves": "Alavés", "rcd espanyol de barcelona": "Espanyol", "rayo vallecano de madrid": "Rayo Vallecano", "real racing club de santander": "Racing Santander", "rc deportivo la coruna": "Deportivo La Coruña", "ca osasuna": "Osasuna", "valencia cf": "Valencia", "getafe cf": "Getafe", "rc celta de vigo": "Celta de Vigo", "levante ud": "Levante", "elche cf": "Elche", "malaga cf": "Málaga", "rcd mallorca": "Mallorca", "girona": "Girona", "olympique de marseille": "Olympique de Marselha", "paris fc": "Paris FC", "paris": "Paris FC", "olympique lyonnais": "Lyon", "as monaco": "Monaco", "stade rennais fc 1901": "Rennes", "stade brestois 29": "Brest", "fc lorient": "Lorient", "ogc nice": "Nice", "es troyes ac": "Troyes", "rc strasbourg alsace": "Strasbourg", "aj auxerre": "Auxerre", "angers sco": "Angers", "le havre ac": "Le Havre", "ss lazio": "Lazio", "ac milan": "Milan", "frosinone calcio": "Frosinone", "bologna fc 1909": "Bologna", "atalanta bc": "Atalanta", "ac monza": "Monza", "cagliari calcio": "Cagliari", "genoa cfc": "Genoa", "us sassuolo calcio": "Sassuolo", "us lecce": "Lecce", "acf fiorentina": "Fiorentina", "udinese calcio": "Udinese", "parma calcio 1913": "Parma", "sc heerenveen": "Heerenveen", "fc twente 65": "Twente", "nec": "NEC Nijmegen", "fc groningen": "Groningen", "sbv excelsior": "Excelsior", "sc cambuur leeuwarden": "Cambuur", "fc utrecht": "Utrecht", "telstar 1963": "Telstar", "willem ii tilburg": "Willem II"}
def _key(n):
    n=''.join(c for c in unicodedata.normalize('NFKD',n.replace('ø','o').replace('Ø','O').casefold()) if not unicodedata.combining(c))
    return ' '.join(re.findall(r'[a-z0-9]+',n))
def club_name(name):
    short=SHORT.get(_key(name))
    if short:return short
    name=re.sub(r'\s+(?:AFC|FC)$','',name.strip(),flags=re.I)
    name=re.sub(r'^AFC\s+','',name,flags=re.I)
    return {'Tottenham Hotspur':'Tottenham','Hull City':'Hull City','Brighton & Hove Albion':'Brighton'}.get(name) or SHORT.get(_key(name),name)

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
