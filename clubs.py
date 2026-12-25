"""Club profiles derived from available matches, not official full records."""
import unicodedata

def key(name):
    k=''.join(c for c in unicodedata.normalize('NFKD',str(name).casefold()) if not unicodedata.combining(c)).strip()
    return {'psg':'paris saint-germain','bragantino':'red bull bragantino','athletico':'athletico-pr','bayern':'bayern de munique'}.get(k,k)

def profile(games,name):
    k=key(name); seen=set(); matches=[]
    for g in games:
        h,a=key(g.get('home','')),key(g.get('away',''))
        if k not in (h,a):continue
        ident=(g.get('date'),g.get('competition'),h,a)
        if ident in seen:continue
        seen.add(ident);matches.append(g)
    matches.sort(key=lambda g:(g.get('date',''),g.get('time','')))
    results=[]
    for g in reversed(matches):
        if g.get('status')!='finalizado' or type(g.get('hs')) is not int or type(g.get('as')) is not int:continue
        a,b=(g['hs'],g['as']) if key(g['home'])==k else (g['as'],g['hs'])
        results.append({'game_key':g.get('key'),'result':'V' if a>b else 'D' if a<b else 'E'})
    return {'name':name,'coverage':'partial','match_count':len(matches),'competitions':sorted({g['competition'] for g in matches if g.get('competition')}),'matches':matches,'recent_form':results[:5],'institutional':None}
