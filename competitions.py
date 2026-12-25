"""Partial competition summaries. Never represent official standings."""
import re, unicodedata
EURO={'Premier League','La Liga','Serie A (Itália)','Bundesliga','Ligue 1','Liga Portugal','Champions League','Europa League','Copa da Liga Inglesa','Championship','Eredivisie'}
LEAGUES={'Brasileirão Série A','Brasileirão Série B','Premier League','La Liga','Serie A (Itália)','Bundesliga','Ligue 1','Liga Portugal','Championship','Eredivisie'}
def key(s):return ''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c))
def season(g):
    try:
        y,m=map(int,g['date'].split('-')[:2]); assert 1900<=y<=2200 and 1<=m<=12
    except (ValueError,KeyError,TypeError,AssertionError):return ''
    if g['competition'] in EURO:return f'{y if m>=7 else y-1}/{y+1 if m>=7 else y}'
    return str(y)
def summarize(games):
    groups={}
    for g in games:
        s=season(g)
        if not s:continue
        groups.setdefault((g['competition'],s),{})[(g['date'],key(g['home']),key(g['away']))]=g
    out=[]
    for (name,s),matches in sorted(groups.items()):
        teams={};players={};finished=0
        def team(n):return teams.setdefault(key(n),dict(name=n,j=0,v=0,e=0,d=0,gp=0,gc=0,p=0))
        for g in matches.values():
            h,a=g.get('hs'),g.get('as')
            if g['status']!='finalizado' or type(h) is not int or type(a) is not int or min(h,a)<0 or key(g['home'])==key(g['away']):continue
            finished+=1
            if name in LEAGUES:
                x,z=team(g['home']),team(g['away']);x['j']+=1;z['j']+=1;x['gp']+=h;x['gc']+=a;z['gp']+=a;z['gc']+=h
                if h==a:
                    for r in (x,z):r['e']+=1;r['p']+=1
                else:
                    w,l=(x,z) if h>a else (z,x);w['v']+=1;w['p']+=3;l['d']+=1
            seen=set()
            for e in g.get('events',[]):
                if e.get('type') not in ('gol','gol_penalti') or e.get('cancelled') or not e.get('player','').strip() or e.get('side') not in ('home','away') or not e.get('id') or e['id'] in seen:continue
                seen.add(e['id']);club=g[e['side']];p=players.setdefault((key(e['player']),key(club)),dict(name=e['player'],team=club,goals=0));p['goals']+=1
        out.append(dict(competition=name,season=s,coverage='partial',official=False,match_count=len(matches),finished_count=finished,standings=sorted(teams.values(),key=lambda r:(-r['p'],-r['v'] if name.startswith('Brasileirão') else 0,r['gc']-r['gp'],-r['gp'],r['name'])),scorers=sorted(players.values(),key=lambda r:(-r['goals'],r['name']))))
    return out
