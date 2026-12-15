# PronoNinja : met la page a jour (cotes Totelepep + forme football-data.org)
import re,json,os,time,subprocess,unicodedata,difflib,urllib.request,urllib.error,datetime
API=os.environ.get('API_BASE','https://api.football-data.org/v4')
SLEEP=float(os.environ.get('API_SLEEP','7'))
TOKEN=os.environ.get('FOOTBALL_DATA_TOKEN','').strip()
rep=[]
# 1) PDF Totelepep -> matchs
subprocess.run(['pdftotext','-layout','Fixtures.pdf','fx.txt'],check=True)
junk=('BookNo','Full Time','Even First','Draw Draw','RULES','ODDS ARE','(10%','Website','Football Odds','To Score','Both Teams','DateTime','Saturday','Sunday','Monday','Tuesday','Wednesday','Thursday','Friday')
lg='';M=[]
for l in open('fx.txt',encoding='utf8').read().split('\n'):
    s=' '.join(l.split())
    if 'Book No' in s and '1-0' in s: break
    m=re.match(r'^(\d\d)/(\d\d)/(\d{4}) (\d\d:\d\d) (.+?) (\d{5,6}) ([\d.]+) ([\d.]+) ([\d.]+)(.*)$',s)
    if not m:
        if ' - ' in s and not s.startswith(junk) and not re.match(r'^\d',s): lg=s
        continue
    d,mo,y,t,name,_,a,b,c,rest=m.groups()
    if ' v ' not in name: continue
    h,aw=name.split(' v ',1);g=[];cur=None
    for tk in rest.split():
        if re.fullmatch(r'\d{5,6}',tk): cur=[];g.append(cur)
        elif cur is not None: cur.append(tk)
    ou=next((x for x in g if len(x)==3 and x[0][0] in '+-'),None)
    after=g[g.index(ou)+1:] if ou else []
    r={'k':f'{y}-{mo}-{d}T{t}:00+04:00','g':lg,'h':h.strip(),'a':aw.strip(),'o':[float(a),float(b),float(c)]}
    if ou: r['ou']=[float(v) for v in ou]
    dc=[x for x in after if len(x)==3 and '.' in x[0]];bt=[x for x in after if len(x)==2 and '.' in x[0] and '.' in x[1]]
    if dc: r['dc']=[float(v) for v in dc[0]]
    if bt: r['bt']=[float(v) for v in bt[0]]
    M.append(r)
# 2) forme + classements (football-data.org)
CODES={"England - Premier League":"PL","England - Championship":"ELC","Spain - LaLiga":"PD","Italy - Serie A":"SA","Germany - Bundesliga":"BL1","France - Ligue 1":"FL1","Netherlands - Eredivisie":"DED","Portugal - Liga Portugal":"PPL"}
try: ALIAS=json.load(open('aliases.json',encoding='utf8'))
except Exception: ALIAS={}
STOP={'fc','cf','afc','ac','sc','cd','ud','rcd','rc','sd','club','de','the','fk','sv','ssc','as','us','ca','ss','ssd','calcio','1','04','05','bsc','vfb','vfl','tsg','sk'}
def norm(x):
    x=unicodedata.normalize('NFKD',x).encode('ascii','ignore').decode().lower()
    return ' '.join(w for w in re.sub(r'[^a-z0-9 ]',' ',x).split() if w not in STOP)
def best(name,cands):
    if name in ALIAS and ALIAS[name] in cands: return ALIAS[name]
    n=norm(name);bn,bs=None,0
    for c in cands:
        k=norm(c);sc=difflib.SequenceMatcher(None,n,k).ratio();a,b=set(n.split()),set(k.split())
        if a and b and (a<=b or b<=a): sc=max(sc,.9)
        if len(a&b)>=2: sc=max(sc,.85)
        if sc>bs: bn,bs=c,sc
    if bs<.72:
        for w in [w for w in n.split() if len(w)>=5]:
            c=[x for x in cands if w in norm(x).split()]
            if len(c)==1: return c[0]
    return bn if bs>=.72 else None
def api(p):
    for _ in range(3):
        try:
            rq=urllib.request.Request(API+p,headers={'X-Auth-Token':TOKEN})
            with urllib.request.urlopen(rq,timeout=30) as r: d=json.load(r)
            time.sleep(SLEEP);return d
        except urllib.error.HTTPError as e:
            rep.append(f'{p}: HTTP {e.code}')
            if e.code in (400,403,404): return None
            time.sleep(20)
        except Exception as e: rep.append(f'{p}: {e}');time.sleep(10)
def stats(rs):
    n=len(rs);pc=lambda xs:None if not xs else round(100*sum(xs)/len(xs))
    H=[x for x in rs if x[0]];A=[x for x in rs if not x[0]]
    return [''.join('W' if g>a else 'D' if g==a else 'L' for _,g,a in rs),
      f"{sum(g for _,g,a in rs)/n:.1f}|{sum(a for _,g,a in rs)/n:.1f}".replace('.',','),
      pc([g>a for _,g,a in rs]),pc([g+a>2 for _,g,a in rs]),pc([g>0 and a>0 for _,g,a in rs]),
      pc([g>a for _,g,a in H]),pc([g>a for _,g,a in A]),pc([g>0 for _,g,a in H]),pc([g>0 for _,g,a in A]),
      pc([g+a>1 for _,g,a in rs]),pc([g+a<2 for _,g,a in rs])]
FM={"Atletico Madrid":{"10":["WWLLWWWLLD","1,9|1,5",50,50,50]},"Valencia CF":{"10":["WLDDLWLWDW","1,2|1,1",40,50,40]}}
STAND={}
if TOKEN:
    for lgname,code in CODES.items():
        mine={x['h'] for x in M if x['g']==lgname}|{x['a'] for x in M if x['g']==lgname}
        if not mine: continue
        d=api(f'/competitions/{code}/matches?status=FINISHED')
        if d and d.get('matches'):
            ms=sorted(d['matches'],key=lambda x:x['utcDate']);names={x['homeTeam']['name'] for x in ms}|{x['awayTeam']['name'] for x in ms}
            for t in mine:
                an=best(t,names)
                if not an: rep.append(f'Equipe non reconnue ({lgname}): {t}');continue
                rs=[]
                for x in ms:
                    f=x['score']['fullTime']
                    if f['home'] is None: continue
                    if x['homeTeam']['name']==an: rs.append((True,f['home'],f['away']))
                    elif x['awayTeam']['name']==an: rs.append((False,f['away'],f['home']))
                if len(rs)>=5: FM[t]={"10":stats(rs[-10:]),"5":stats(rs[-5:])}
        st=api(f'/competitions/{code}/standings')
        if st:
            tb=next((x for x in st.get('standings',[]) if x.get('type')=='TOTAL'),None)
            if tb:
                an={r['team']['name'] for r in tb['table']};rev={}
                for t in mine:
                    k=best(t,an)
                    if k: rev[k]=t
                STAND[lgname]=[[r['team'].get('shortName') or r['team']['name'],r['playedGames'],r['won'],r['draw'],r['lost'],f"{r['goalDifference']:+d}",f"{r['goalsFor']}:{r['goalsAgainst']}",r['points'],rev.get(r['team']['name'],'')] for r in tb['table']]
else: rep.append('Pas de jeton FOOTBALL_DATA_TOKEN : forme et classements ignorés.')
# 3) page
now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=4))).strftime('%d/%m/%Y %H:%M')
h=open('template.html',encoding='utf8').read()
for k,v in {'__M__':json.dumps(M,ensure_ascii=False,separators=(',',':')),'__FM__':json.dumps(FM,ensure_ascii=False,separators=(',',':')),'__STAND__':json.dumps(STAND,ensure_ascii=False,separators=(',',':')),'__UPDATED__':now}.items(): h=h.replace(k,v)
open('index.html','w',encoding='utf8').write(h)
rep.insert(0,f'{now} : {len(M)} matchs, {len({x["g"] for x in M})} championnats, forme pour {len(FM)} équipes, classements: {len(STAND)}')
open('report.txt','w',encoding='utf8').write('\n'.join(rep))
print('\n'.join(rep))
