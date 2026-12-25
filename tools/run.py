"""Friday run. Reads last week's working data from Supabase, runs the county scripts, saves the new week and a backup.
Needs SUPABASE_URL and SUPABASE_SECRET_KEY. Logs are public, so only counts and error types are printed, never records."""
import os,re,sys,io,json,contextlib,datetime,requests
from zoneinfo import ZoneInfo
os.chdir(os.environ.get('RUNNER_TEMP','/tmp')); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import digest
U=os.environ['SUPABASE_URL'].rstrip('/'); K=os.environ['SUPABASE_SECRET_KEY']
H={'apikey':K}
if not K.startswith('sb_'): H['Authorization']='Bearer '+K
def get(p):
    r=requests.get(U+'/rest/v1/'+p,headers=H,timeout=60); r.raise_for_status(); return r.json()
def put(t,row):
    row['updated_at']=datetime.datetime.now(datetime.timezone.utc).isoformat()
    requests.post(U+'/rest/v1/'+t,headers={**H,'Prefer':'resolution=merge-duplicates'},json=row,timeout=120).raise_for_status()
def main():
    d=datetime.datetime.now(ZoneInfo('America/New_York')).date(); W=(os.environ.get('WEEK') or (d-datetime.timedelta((d.weekday()-4)%7)).isoformat()).strip()
    assert datetime.date.fromisoformat(W).weekday()==4,'the week must end on a Friday'
    os.makedirs('site/data',exist_ok=True); save=lambda f,o:json.dump(o,open(f'site/data/{f}.json','w'),ensure_ascii=False)
    weeks=[x['week'] for x in get('editions?select=week&order=week.desc')]
    assert weeks and W>=weeks[0],'only the newest week can be updated'
    for x in get('editions?select=week,data&order=week.desc&limit=2'): save(x['week'],x['data'])
    save('editions',weeks); save('status',get('state?key=eq.status&select=data')[0]['data'])
    old=json.load(open(f'site/data/{weeks[0]}.json')); before=len(old['recordings']) if weeks[0]==W else 0
    log=io.StringIO()
    with contextlib.redirect_stdout(log),contextlib.redirect_stderr(log): digest.main(W,'site')
    ed=json.load(open(f'site/data/{W}.json')); by={}
    for r in ed['recordings']: by[r['county']]=by.get(r['county'],0)+1
    bad=[l.split(':')[0] for l in log.getvalue().splitlines() if l.startswith(('requests.','ValueError','KeyError','AssertionError','json.','ConnectionError'))]
    for name in ('Pickens','Spartanburg'):
        if f"'{name}': 'FAILED" in log.getvalue(): bad.append(name+' deeds')
    # how many documents each county actually listed, so an empty answer isn't mistaken for a quiet week
    L=log.getvalue(); seen={'Pickens':sum(int(m[1]) for m in re.finditer(r'^\d{4}-\d\d-\d\d (\d+) \d+$',L,re.M)),'Spartanburg':sum(int(m[1]) for m in re.finditer(r'^\d+ .*\D (\d+)$',L,re.M) if ' docs,' not in m[0])}
    miss=re.search(r"'recheck_failed': (\d+)",L); print('Documents listed by county:',seen,'| Greenville cases that did not load:',miss[1] if miss else 'unknown')
    bad+=[c+' listed nothing' for c,n in seen.items() if not n]
    if not miss or int(miss[1])>100: bad.append('Greenville probate re-check')
    put('editions',dict(week=W,data=ed)); put('state',dict(key='status',data=json.load(open('site/data/status.json'))))
    print(f"Week {W}: {len(ed['probates'])} probates, {len(ed.get('rule4') or [])} Rule 4, {len(ed['recordings'])} recordings ({len(ed['recordings'])-before} new)",by)
    acts=[]
    while True:
        p=get(f'activity?select=at,email,action,detail&order=id&limit=1000&offset={len(acts)}'); acts+=p
        if len(p)<1000: break
    full=dict(app='SC records digest',made=datetime.datetime.now(datetime.timezone.utc).isoformat(),editions=[get(f'editions?select=week,data&week=eq.{w}')[0] for w in dict.fromkeys([W]+weeks)],watch=get('watch?select=name,kind,terms'),people=get('members?select=email,name,role'),activity=acts)
    requests.post(f'{U}/storage/v1/object/backups/sc-records-{W}.json',headers={**H,'x-upsert':'true','Content-Type':'application/json'},data=json.dumps(full,ensure_ascii=False).encode(),timeout=120).raise_for_status(); print('Backup saved')
    if bad: print('PROBLEMS:',', '.join(dict.fromkeys(bad))); sys.exit(1)
if __name__=='__main__':
    try: main()
    except SystemExit: raise
    except Exception as e: print('FAILED',type(e).__name__,str(e) if isinstance(e,AssertionError) else getattr(getattr(e,'response',None),'status_code','')); sys.exit(1)
