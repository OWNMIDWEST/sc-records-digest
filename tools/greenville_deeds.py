"""Greenville deeds: turn the file that greenville_deeds.js saves (list, detail text, page-1 scans) into digest records.
usage: greenville_deeds.py <saved .bin> <out.json>"""
import sys,json,re,struct,subprocess,tempfile,os,time,requests
from concurrent.futures import ThreadPoolExecutor as TP
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import rod,weekly
def unpack(p):
    b=open(p,'rb').read(); n=struct.unpack('<I',b[:4])[0]; H=json.loads(b[4:4+n]); o=4+n; I={}
    for k,s in H['images']: I[k]=b[o:o+s]; o+=s
    return H,I
def ocr(b):
    with tempfile.NamedTemporaryFile(suffix='.png') as f:
        f.write(b); f.flush(); return subprocess.run(['tesseract',f.name,'-','--psm','6'],capture_output=True,text=True,env={**os.environ,'OMP_THREAD_LIMIT':'1'}).stdout
MID=r'\b([A-Z]{0,2}\d{3,4}|[A-Z]\d{3})\s?[.,]\s?(\d{2})\s?[-–—]\s?(\d{2})\s?[-–—]\s?(\d{3})\s?[.,]\s?(\d{2})\b'
def mapids(t):
    t=re.sub(r'(?<=[-–.])\s*\n\s*|\n(?=[-–.])','',t)
    A=[f'{a}{b}{c}{d}{e}' for a,b,c,d,e in re.findall(MID,t)]
    # written without dashes: only when it follows "tax map" or "TMS"
    A+=[re.sub(r'\W','',x) for x in re.findall(r'(?:Tax\s*Map|TMS|TMP|Parcel|PIN|Map)\b[^\dA-Z]{0,4}(?:No|Number|ID|#|Nos)?[^\dA-Z]{0,8}([A-Z]{0,2}\d{11,13})\b',t,re.I)]
    return [x for x in dict.fromkeys(A) if len(x)==13]
def address(t):
    s=re.sub(r'\s+',' ',t)
    for k in (r"Grantee.{0,3}s?.{0,3}\s*(?:Mailing |Tax )?Address(?:es)?(?: is| are)?",r'(?:Mail |Send )?Tax (?:Bills?|Notices?|Statements?) (?:to be sent |sent |mailed )?to',r'Grantee.{0,3}s? Mailing Address',r'Mailing address of grantees?'):
        m=re.search(k+r'\W+(.{8,150}?\b\d{5}\b)',s,re.I)
        if not m: continue
        a=re.sub(r'\s*[)\]|(]\s*',' ',m[1]).strip(' :;.,-'); n=re.search(r'(\d+[A-Za-z]?\s+\S+.*|P\.? ?O\.? ?Box.*)',a,re.I); a=n[1] if n else ''
        if re.search(r'\b[A-Za-z .]{2,20},? \d{5}$',a) and 'property' not in a.lower() and len(a)<110: return re.sub(r'\s+',' ',a)
    return ''
F=lambda t,k:(re.search(r'(?m)^\s*'+k+r'[ \t]*:?[ \t]*(.*)$',t) or ['',''])[1].strip()

G='https://www.gcgis.org/arcgis3/rest/services/GCGIA/GCGIA_FeatureAccess/MapServer/10/query'
def gis(where):
    for i in range(3):
        try: return [f['attributes'] for f in requests.get(G,params=dict(where=where,outFields='PIN,STRNUM,LOCATE,OWNAM1,OWNAM2,TAXMKTVAL,FAIRMKTVAL',returnGeometry='false',f='json'),timeout=60).json()['features']]
        except Exception: time.sleep(3)
    return None
def names(g,k,stop):
    m=re.search(k+r':(.*?)(?:'+stop+')',g,re.S); return [weekly.tc(x.strip()) for x in m[1].split('\n') if x.strip()] if m else []
LAW=re.compile(r'\b(Llc|Lp|Llp|Inc|Pllc|Na|Usa|Fsb|Dba|Aka|Fka)\b')
fix=lambda n:LAW.sub(lambda m:m[0].upper() if m[0]!='Inc' else 'Inc',n)
def records(H,I,known=()):
    L=[r.split('|') for r in H['list']]; det=H['det']; out=[]
    ids=[i for i in det if i in I]
    C='ocr.json'; T=json.load(open(C)) if os.path.exists(C) else {}; todo=[i for i in ids if i not in T]
    with TP(2) as ex: T.update(zip(todo,ex.map(lambda i:ocr(I[i]),todo)))
    json.dump(T,open(C,'w'))
    for doc,bk,pg,day,typ,a,b,leg,_ in L:
        if doc in known or typ=='VOIDED DOCUMENT': continue
        d=det.get(doc,{}); g,l,t=d.get('g',''),d.get('l',''),T.get(doc,'')
        m=re.search(r'Consideration:\s*\$([\d,]+\.\d\d)',g); v=float(m[1].replace(',','')) if m else None
        loan=not re.search('DEED|TITLE|CONTRACT',typ); ids_=mapids(l) or ([] if loan else mapids(t)); note=''
        if loan and doc in det:   # mortgages and liens: the amount is on the document page
            note='Amount from the county’s document page' if v else 'The county lists no amount for this document'
            if v and v<1000 and 'MORTGAGE' in typ: note=f'County lists ${v:,.2f}, which looks like a typo; not verified yet, so check the document'; v=None
        k='Deed of distribution' if typ=='DEED OF DISTRIBUTION' else rod.kind(typ)
        out.append(dict(county='Greenville',cat=k,type=typ.title(),date=weekly.iso(day),doc=doc,book=f'{bk}/{pg}',**{'from':[fix(x) for x in names(g,'Grantor','Grantee:') or [weekly.tc(x) for x in a.split('~') if x.strip(' ,')]],'to':[fix(x) for x in names(g,'Grantee','Return Address|$') or [weekly.tc(x) for x in b.split('~') if x.strip(' ,')]]},legal=leg.replace('~',' ').strip(' +'),mapid=', '.join(ids_[:4]),amount=v or None,toaddr=re.sub(r',\s*,',',',weekly.tc(address(t))) if k in('Deed','Deed of distribution') else '',note=note,_a=a,_deed=doc in det and not loan))
    return out
def enrich(R):
    """check map IDs with the county parcel layer; add street, taxable and market value; fall back to the seller's only parcel"""
    pins=list(dict.fromkeys(p for r in R for p in r['mapid'].split(', ') if p)); P={}
    for i in range(0,len(pins),60):
        for f in gis('PIN IN ('+','.join(f"'{p}'" for p in pins[i:i+60])+')') or []: P[f['PIN']]=f
        time.sleep(.5)
    for r in R:
        a=r.pop('_a'); deed=r.pop('_deed')
        if not deed: continue
        n=[]; ms=[p for p in r['mapid'].split(', ') if p]; fs=[P[p] for p in ms if p in P]
        if not ms and r['cat'] in('Deed','Deed of distribution'):
            s=a.split('~')[0]; w=s.split()
            if len(w)>=2 and not re.search(r'\b(LLC|INC|CORP|COMPANY|CO|LP|BANK|TRUST|TRUSTEE|ESTATE|COUNTY|CITY|CHURCH|ASSOCIATION|HOMES|PROPERTIES)\b',s):
                f=gis("OWNAM1 LIKE '"+' '.join(w[:3]).replace("'","''")+"%'"); time.sleep(.3)
                if f is not None and len(f)==1: fs=f; r['mapid']=f[0]['PIN']; n.append('Map ID is the seller’s only parcel by name; check the deed')
        elif ms: n.append('Map ID read from the deed' if len(fs)==len(ms) else 'Map ID read from the deed; not found in county parcels, so check it')
        if fs:
            st=[f"{(f['STRNUM'] or '').strip()} {weekly.tc((f['LOCATE'] or '').strip())}".strip() for f in fs]
            r['addr']=', '.join(dict.fromkeys(x for x in st if re.match(r'[1-9]',x))) or ''
            if not r['addr']: del r['addr']
            r['tax']=sum(f['TAXMKTVAL'] or 0 for f in fs); mv=sum(f['FAIRMKTVAL'] or 0 for f in fs)
            if mv: n.append(f'County market value ${mv:,}')
        if r['cat']=='Deed' and set(r['from'])&set(r['to']) and (r['amount'] or 0)>1000: n.insert(0,'County index names the same party on both sides; check the deed for the buyer')
        r['note']='. '.join(n)
    return R
if __name__=='__main__':
    H,I=unpack(sys.argv[1]); H['list']=json.load(open(sys.argv[3])) if len(sys.argv)>3 else H['list']; R=enrich(records(H,I)); json.dump(R,open(sys.argv[2],'w'),ensure_ascii=False)
    from collections import Counter
    M=[r for r in R if r['doc'] in H['det'] and r['cat'] in('Mortgage','Lien')]; print('mortgages and liens',len(M),'with amount',sum(bool(r['amount']) for r in M)); D=[r for r in R if r['doc'] in H['det'] and r not in M]; print(len(R),'records;',len(D),'deeds: price',sum(bool(r['amount']) for r in D),'over $100',sum((r['amount'] or 0)>100 for r in D),'map ID',sum(bool(r['mapid']) for r in D),'by name',sum('only parcel' in r['note'] for r in D),'unconfirmed',sum('not found' in r['note'] for r in D),'grantee address',sum(bool(r['toaddr']) for r in D),'parcel value',sum('tax' in r for r in D)); print(Counter(r['cat'] for r in R).most_common())
    ver=[r for r in D if r['date']<='2026-12-22']; print('verified',len(ver),'map',sum(bool(r['mapid']) for r in ver))
