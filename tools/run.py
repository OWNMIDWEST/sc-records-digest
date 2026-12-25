"""Friday run. Reads last week's working data from Supabase, runs the county scripts, saves the new week and a backup.
Needs SUPABASE_URL and SUPABASE_SECRET_KEY. Logs are public, so only counts and error types are printed, never records."""
import os,re,sys,io,glob,json,uuid,contextlib,datetime,requests
from zoneinfo import ZoneInfo
os.chdir(os.environ.get('RUNNER_TEMP','/tmp')); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import digest,weekly,anderson
U=os.environ['SUPABASE_URL'].rstrip('/'); K=os.environ['SUPABASE_SECRET_KEY']
H={'apikey':K}
if not K.startswith('sb_'): H['Authorization']='Bearer '+K
def get(p):
    r=requests.get(U+'/rest/v1/'+p,headers=H,timeout=60); r.raise_for_status(); return r.json()
def put(t,row):
    row['updated_at']=datetime.datetime.now(datetime.timezone.utc).isoformat()
    requests.post(U+'/rest/v1/'+t,headers={**H,'Prefer':'resolution=merge-duplicates'},json=row,timeout=120).raise_for_status()
ALL=('Greenville','Anderson','Pickens','Spartanburg')
now=lambda:datetime.datetime.now(datetime.timezone.utc).isoformat()
load=lambda f:json.load(open(f'site/data/{f}.json'))
def save(f,o): json.dump(o,open(f'site/data/{f}.json','w'),ensure_ascii=False)
def quiet(fn,*a):
    """run a county script with its output held back (public logs must not show records)"""
    log=io.StringIO(); err=''
    with contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):
        try: fn(*a)
        except Exception as e: err=type(e).__name__
    return log.getvalue(),err
def blank(W,prev):   # start an empty week so the deed offices still get theirs
    if W in load('editions'): return
    t=datetime.date.today().isoformat(); a=(datetime.date.fromisoformat(prev['through'])+datetime.timedelta(1)).isoformat()
    save(W,dict(prev,week=W,start=a,through=a,pulled=t,probates=[],recordings=[],rule4=[],rule4base=False)); save('editions',[W]+load('editions'))
def greenville(W,weeks):
    R=dict(county='Greenville',kind='probate',status='failed',new=0,note=''); prev=load(weeks[0]); last=prev['lastCase']['Greenville']; had=len(load(W)['probates']) if weeks[0]==W else 0
    if not weekly.get(last): R['note']='The probate site did not answer or refused the request'
    else:
        n=len(load('status')); L,err=quiet(weekly.main,W,'site'); m=re.search(r"'recheck_failed': (\d+)",L)
        if err or not m: R['note']='The probate step stopped early ('+(err or 'no result')+')'
        else:
            miss=int(m[1]); R.update(status='ok' if miss<=max(20,n*.02) else 'part',listed=n,new=len(load(W)['probates'])-had,note=f'{miss} of {n:,} open cases did not load and will be retried' if miss else f'All {n:,} open cases re-checked')
    blank(W,prev); return R
def anderson_probate(W):
    R=dict(county='Anderson',kind='probate',status='failed',new=0,note=''); ed=load(W); today=datetime.date.today()
    t=[r['started_at'] for r in get('runs?select=started_at,results&order=started_at.desc&limit=60') if any(x['county']=='Anderson' and x['status'] in('ok','part') for x in r['results'])]
    a=min(ed['start'],max((datetime.date.fromisoformat(t[0][:10])-datetime.timedelta(4)),today-datetime.timedelta(35)).isoformat()) if t else ed['start']
    known={r['case'] for x in get(f'editions?select=data&order=week.desc&limit=8') for r in x['data']['probates'] if r['county']=='Anderson'}|{r['case'] for r in ed['probates'] if r['county']=='Anderson'}
    res=[]; _,err=quiet(lambda:res.append(anderson.main(a,today.isoformat(),known)))
    if err: R['note']='The estate site did not answer, refused the request or changed its pages ('+err+')'; return R
    new,listed,bad=res[0]; R.update(status='failed' if not listed else 'part' if bad else 'ok',listed=listed,new=len(new),note='The site answered but listed no estates' if not listed else f'{bad} cases did not load' if bad else f'{listed} estates listed')
    ed['probates']+=new; ed['through']=max([ed['through']]+[r['filed'] for r in new])
    for c in ed['coverage']:
        if c['county']=='Anderson': c['probate']=['Live','New estates, parties and dates; no map ID yet']; c['deeds']=['Not allowed','The county’s deed site bans automated tools']
    save(W,ed); return R
def since(c):
    """when a county's last good run was over a week ago, go back to it (35 days at most) and skip what is already saved"""
    t=[r['started_at'] for r in get('runs?select=started_at,results&order=started_at.desc&limit=60') if any(x['county']==c and x['kind']=='deeds' and x['status'] in('ok','part') for x in r['results'])]
    today=datetime.date.today(); a=datetime.date.fromisoformat(t[0][:10])-datetime.timedelta(4) if t else today-datetime.timedelta(14)
    a=max(a,today-datetime.timedelta(35)).isoformat()
    return a,{r['doc'] for x in get(f'editions?select=data&week=gte.{a}') for r in x['data']['recordings'] if r['county']==c}
def deeds(W,pick):
    P,S=digest.rod.pickens,digest.spart.main
    def back(fn,c):
        def go(a,b,skip=()): s,known=since(c); return fn(min(a,s),b,set(skip)|known)
        return go
    digest.rod.pickens=back(P,'Pickens') if 'Pickens' in pick else lambda *a:[]
    digest.spart.main=back(S,'Spartanburg') if 'Spartanburg' in pick else lambda *a:{}
    try: return pull(W,pick)
    finally: digest.rod.pickens,digest.spart.main=P,S
def pull(W,pick):
    had={}
    for r in load(W)['recordings']: had[r['county']]=had.get(r['county'],0)+1
    L,err=quiet(digest.main,W,'site',None,False)
    seen={'Pickens':sum(int(m[1]) for m in re.finditer(r'^\d{4}-\d\d-\d\d (\d+) \d+$',L,re.M)),'Spartanburg':sum(int(m[1]) for m in re.finditer(r'^\d+ .*\D (\d+)$',L,re.M) if ' docs,' not in m[0])}
    out=[]
    for c in [c for c in ('Pickens','Spartanburg') if c in pick]:
        n=sum(r['county']==c for r in load(W)['recordings'])-had.get(c,0); R=dict(county=c,kind='deeds',status='ok',listed=seen[c],new=n,note='')
        f=re.search(rf"'{c}': [\"']FAILED (\w+)",L)
        if err or f: R.update(status='failed',note='The site did not answer, refused the request or changed its pages ('+(f[1] if f else err)+')')
        elif not seen[c]: R.update(status='failed',note='The site answered but listed no documents')
        elif c=='Spartanburg':
            x=[v for p in glob.glob('sb/*.json') for v in json.load(open(p)).values()]; b=sum(v.get('read')=='failed' for v in x)
            if b: R.update(status='part' if b>10 else 'ok',note=f'{b} scanned documents could not be opened, so price or map ID may be missing')
        out.append(R)
    return out
def main():
    d=datetime.datetime.now(ZoneInfo('America/New_York')).date(); W=(os.environ.get('WEEK') or (d-datetime.timedelta((d.weekday()-4)%7)).isoformat()).strip()
    assert datetime.date.fromisoformat(W).weekday()==4,'the week must end on a Friday'
    e=os.environ.get; only=[c.strip() for c in (e('ONLY') or '').split(',') if c.strip()]; assert all(c in ALL for c in only),'unknown county'
    run=dict(id=str(uuid.UUID(e('RUN_ID'))) if e('RUN_ID') else str(uuid.uuid4()),targets=only,week=W,started_at=now(),finished_at=None,status='running',results=[],url=f"https://github.com/{e('GITHUB_REPOSITORY')}/actions/runs/{e('GITHUB_RUN_ID')}" if e('GITHUB_RUN_ID') else ''); put('runs',run)
    try: work(W,run)
    except BaseException:
        run.update(status='failed',finished_at=now()); put('runs',run); raise
    run.update(status='ok' if all(r['status']=='ok' for r in run['results']) else 'problem',finished_at=now()); put('runs',run)
    if run['status']!='ok': sys.exit(1)   # GitHub then emails the owner
def work(W,run):
    os.makedirs('site/data',exist_ok=True)
    weeks=[x['week'] for x in get('editions?select=week&order=week.desc')]
    assert weeks and W>=weeks[0],'only the newest week can be updated'
    for x in get('editions?select=week,data&order=week.desc&limit=2'): save(x['week'],x['data'])
    save('editions',weeks); save('status',get('state?key=eq.status&select=data')[0]['data'])
    def store(): put('editions',dict(week=W,data=load(W))); put('state',dict(key='status',data=load('status')))
    pick=run['targets'] or ALL
    if 'Greenville' in pick: run['results'].append(greenville(W,weeks)); store(); put('runs',run)
    else: blank(W,load(weeks[0]))
    if 'Anderson' in pick: run['results'].append(anderson_probate(W)); store(); put('runs',run)
    if set(pick)&{'Pickens','Spartanburg'}: run['results']+=deeds(W,pick); store()
    for r in run['results']: print(f"{r['county']} {r['kind']}: {r['status']}, listed {r.get('listed','unknown')}, new {r['new']}. {r['note']}")
    acts=[]
    while True:
        p=get(f'activity?select=at,email,action,detail&order=id&limit=1000&offset={len(acts)}'); acts+=p
        if len(p)<1000: break
    full=dict(app='SC records digest',made=now(),editions=[get(f'editions?select=week,data&week=eq.{w}')[0] for w in dict.fromkeys([W]+weeks)],watch=get('watch?select=name,kind,terms'),people=get('members?select=email,name,role'),activity=acts)
    B=dict(county='Backup',kind='backup',status='ok',new=0,note='')
    try: requests.post(f'{U}/storage/v1/object/backups/sc-records-{W}.json',headers={**H,'x-upsert':'true','Content-Type':'application/json'},data=json.dumps(full,ensure_ascii=False).encode(),timeout=120).raise_for_status()
    except Exception: B.update(status='failed',note='The weekly copy was not saved')
    run['results'].append(B); print('Backup',B['status'])
if __name__=='__main__':
    try: main()
    except SystemExit: raise
    except Exception as e: print('FAILED',type(e).__name__,str(e) if isinstance(e,AssertionError) else getattr(getattr(e,'response',None),'status_code','')); sys.exit(1)
