import requests,json,re,html,time,sys,os,datetime
from concurrent.futures import ThreadPoolExecutor as TP
# usage: weekly.py <FridayYYYY-MM-DD> <site_dir>   Greenville probate: new cases + Rule 4 changes
iso=lambda s:datetime.datetime.strptime(s,'%m/%d/%Y').date().isoformat() if s else ''
flat=lambda t:re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',re.sub(r'(?is)<(script|style).*?</\1>','',t))))
def body(t):
    m=re.search(r'Case Details \((\w+)\) (.*?)County Home',flat(t)); return m[2] if m and re.search(r'File Date: \d',m[2]) else None
def get(c):
    for i in range(3):
        try: b=body(requests.get('https://www.greenvillecounty.org/appsas400/Probate/SearchDetails.aspx?CaseNumber='+c,timeout=40).text)
        except Exception: b=None
        if b: time.sleep(.6); return b
        time.sleep(2+2*i)
G=lambda b,x,z:(re.search(x+r':\s*(.*?)\s*(?='+z+')',b.partition('Parties Involved')[0]) or ['',''])[1].strip()
status=lambda b:G(b,'Status','Case Type').replace('Affidvt','Affidavit')
closed=lambda b:iso((re.search(r'Closed Date:\s*(\d[\d/]*)',b) or ['',''])[1])
def tc(s):
    s=re.sub(r"[A-Za-z']+",lambda m:m[0].capitalize(),s); s=re.sub(r'\bMc([a-z])',lambda m:'Mc'+m[1].upper(),s)
    s=re.sub(r'\b(Sc|Ga|Tn|Fl|Il|Ca|Co|Va|Nc|Ny|Tx|Oh|Md|Nj|Pa|Iii|Ii|Iv|Sw|Po|Llc)\b',lambda m:m[0].upper(),s).replace('P O Box','PO Box').replace('P.O. Box','PO Box')
    s=re.sub(r'(\d)(St|Nd|Rd|Th)\b',lambda m:m[1]+m[2].lower(),s)
    return re.sub(r' ([A-Z]{2} \d{5})$',r', \1',s)
def nm(s):
    a,_,b=[x.strip() for x in s.partition(',')]; m=re.match(r'(.*) (JR|SR|III|II|IV|ESQ)$',b)
    return tc(f'{m[1]} {a} {m[2]}' if m else f'{b} {a}'.strip())
def cat(s):
    if s.startswith('306') or s=='Will Probated Only': return 'Will filed only'
    if 'Exempl' in s: return 'Out-of-county copy'
    if 'Small' in s: return 'Small estate'
    return 'Estate, no will' if 'No Will' in s else 'Estate, with will' if 'Will' in s else s or 'Other'
DR={'NORTH','SOUTH','EAST','WEST','N','S','E','W'}; ST={'ROAD','DRIVE','STREET','LANE','COURT','CIRCLE','WAY','AVENUE','BOULEVARD','PLACE','TRAIL','RD','DR','ST','LN','CT','CIR','AVE','BLVD'}
def gis(addr,ln):
    m=re.match(r'(\d+)([A-Z]?)\s+(.*?)\s+(GREENVILLE|GREER|SIMPSONVILLE|TAYLORS|FOUNTAIN INN|TRAVELERS REST|PIEDMONT|MARIETTA|MAULDIN|CLEVELAND|PELZER|LANDRUM|CAMPOBELLO) SC \d+',addr)
    if not m: return dict(note='No Greenville County street address')
    unit=bool(m[2]) or bool(re.search(r'\b(APT|LOT|UNIT|STE)\b',m[3])); a=re.split(r'\b(?:APT|LOT|UNIT|STE)\b',m[3])[0].split()
    while len(a)>1 and a[0] in DR: a=a[1:]
    if len(a)>1 and a[-1] in ST: a=a[:-1]
    s=' '.join(a).replace("'","''"); fs=None
    for i in range(3):
        try: fs=[f['attributes'] for f in requests.get('https://www.gcgis.org/arcgis3/rest/services/GCGIA/GCGIA_FeatureAccess/MapServer/10/query',params=dict(where=f"STRNUM='{m[1]}' AND LOCATE LIKE '{s}%'",outFields='PIN,LOCATE,OWNAM1,OWNAM2,TAXMKTVAL,FAIRMKTVAL',returnGeometry='false',f='json'),timeout=60).json()['features']]; break
        except Exception: time.sleep(3)
    if fs is None: return dict(note='Parcel lookup failed')
    own=lambda f:f"{f['OWNAM1'] or ''} {f['OWNAM2'] or ''}".strip()
    ex=[f for f in fs if (f['LOCATE'] or '').strip()==s] or fs; mine=[f for f in ex if re.search(r'\b'+re.escape(ln)+r'\b',own(f))]
    p=mine[0] if len(mine)==1 else ex[0] if len(ex)==1 and not unit else None
    if not p: return dict(note='Unit or rental address' if unit else f'{len(ex)} parcels matched')
    if p in mine: return dict(mapid=p['PIN'],tax=p['TAXMKTVAL'],fmv=p['FAIRMKTVAL'],match=True)
    if (p['FAIRMKTVAL'] or 0)>3e6: return dict(note='Care facility or complex: '+tc(own(p)))
    return dict(mapid=p['PIN'],tax=p['TAXMKTVAL'],fmv=p['FAIRMKTVAL'],note='Owner of record: '+tc(own(p)))
def rec(c,b):
    ppl=re.findall(r'Name:\s*(.*?)\s*Party Type:\s*(.*?)\s*Address:\s*(.*?)(?=\s*Name:|\s*$)',b.partition('Parties Involved')[2]); dec,ad=G(b,'Name','Party Type'),G(b,'Address','Date of Death'); d=G(b,'Date of Death','Date of Birth|Sex|Status')
    r=dict(county='Greenville',filed=iso(G(b,'File Date','Expiration')),died=iso(d) if re.fullmatch(r'[\d/]+',d) else '',prdate=iso(G(b,'PR Appointed Date','Closed Date')),closed=closed(b),cat=cat(G(b,'Case SubType','File Date')),case=c,status=status(b),name=nm(dec),addr=tc(ad),people=[dict(name=nm(p[0]),role=p[1],addr=tc(p[2])) for p in sorted(ppl,key=lambda p:p[1]=='Attorney')],mapid='',tax=None,fmv=None,match=False,note='')
    r.update(gis(ad,dec.split(',')[0].strip())); return r
# open cases worth re-reading each week; everything else is finished
live=lambda b:not closed(b) and status(b) in('Pending','Estates- I','Estates-Testate','Special Administrato','Determine Heirs','Bonded Fiduciary','Letter Sent')
def main(W,S):
    L=lambda f:json.load(open(f'{S}/data/{f}.json')); eds=L('editions'); prev=L(eds[0]); st=L('status'); today=datetime.date.today().isoformat()
    ed=prev if eds[0]==W else dict(prev,week=W,start=(datetime.date.fromisoformat(prev['through'])+datetime.timedelta(1)).isoformat(),probates=[],recordings=[],rule4=[],rule4base=False)
    last=prev['lastCase']['Greenville']; yr,n=int(last[:4]),int(last[-5:]); moved=0; fail=[]
    with TP(2) as ex:   # 1. Rule 4: re-read cases still open last week
        for c,b in zip(st,ex.map(get,list(st))):
            if not b: fail.append(c); continue
            s=status(b)
            if 'Rule 4' in s: ed['rule4'].append(dict(rec(c,b),was='' if st[c]=='first check' else st[c])); moved+=1
            st[c]=s if live(b) else None
            for p in ed['probates']:
                if p['case']==c: p.update(status=s,closed=closed(b),prdate=iso(G(b,'PR Appointed Date','Closed Date')))
    def run(y,k):       # 2. new cases, stop after 15 blanks in a row
        miss=new=0; top=None
        while miss<15:
            k+=1; c=f'{y}ES23{k:05d}'; b=get(c)
            if not b: miss+=1; continue
            miss=0; top=c; new+=1; ed['probates'].append(rec(c,b))
            if live(b): st[c]=status(b)
        return new,top
    got,top=run(yr,n)
    if int(today[:4])>yr: g2,t2=run(yr+1,0); got+=g2; top=t2 or top
    ed['lastCase']['Greenville']=top or last; ed['pulled']=today; ed['through']=max([p['filed'] for p in ed['probates']]+[ed['through'],ed['start']])
    if W not in eds: eds.insert(0,W)
    for f,o in((W,ed),('editions',eds),('status',{c:s for c,s in st.items() if s})): json.dump(o,open(f'{S}/data/{f}.json','w'),ensure_ascii=False,indent=0)
    print(dict(new=got,last=ed['lastCase'],edition_total=len(ed['probates']),moved_to_rule4=moved,recheck_failed=len(fail),parcel_failed=sum(p['note']=='Parcel lookup failed' for p in ed['probates']),watching=len(st)))
if __name__=='__main__': main(sys.argv[1],sys.argv[2])
