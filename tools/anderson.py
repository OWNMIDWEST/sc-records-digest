"""Anderson County estates, from the county's public probate inquiry (no sign-in)."""
import requests,re,html,json,time,datetime
from weekly import nm,tc,iso
B='https://govcloud2.hostedbyspartan.com/AndersonPRO/PublicProbate'
C=['WARANTNO','CseFilDt','PPTYNAME','PPTYTYPE','PROSNAME']
fl=lambda t:re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',t))).strip()
def name(s):
    s=s.replace('.',''); m=re.match(r'(.+?) (JR|SR|III|II|IV),\s*(.*)$',s); return nm(f'{m[1]}, {m[3]} {m[2]}' if m else s)
addr=lambda s:tc(re.sub(r',\s*([A-Z]{2} \d{5})',r' \1',s).strip())
def page(S,year,start):
    p=[('sEcho',1),('iColumns',5),('sColumns',','.join(C)),('iDisplayStart',start),('iDisplayLength',100),('iSortCol_0',1),('sSortDir_0','desc'),('iSortingCols',1),('AgencyId','04500'),('CaseNumber',f'{year}ES04')]
    p+=[(k,'') for k in('CaseType','CaseSubType','ClerkCode','LastName','FirstName','DispositionStatus')]+[(f'mDataProp_{i}',c) for i,c in enumerate(C)]
    r=S.get(B+'/Handlers/Data.asmx/CaseSearch',params=p,headers={'Content-Type':'application/json','X-Requested-With':'XMLHttpRequest'},timeout=60); r.raise_for_status()
    return json.loads(r.json()['d'])['aaData']
def case(S,x):
    u=f"{B}/pages/CaseDetailPage.aspx?AgencyId={x['APPCODE']}&CaseId={int(x['CMSCASE'])}&PartySeq={int(x['PPTYSEQ'])}"
    for i in range(3):
        try: t=S.get(u,timeout=40).text
        except requests.RequestException: t=''
        T={g:[[fl(c) for c in re.findall(r'<td[^>]*>(.*?)</td>',r,re.S)] for r in re.findall(r'<tr class="gridItem[^>]*>(.*?)</tr>',b,re.S)] for g,b in re.findall(r'id="[^"]*_(DetailsGrid|DefendantsGrid|PartiesGrid)"(.*?)</table>',t,re.S)}
        if T.get('DetailsGrid') and T.get('DefendantsGrid'): break
        time.sleep(3)
    else: return None
    main,who=T['DefendantsGrid'],{}
    d=next((p for p in main if p[1]=='DECEDENT'),main[0]); at={p[0]:p[3] for p in main}
    for n,role in [(p[0],p[1]) for p in main]+[tuple(p[:2]) for p in T.get('PartiesGrid',[])]:
        if n!=d[0] and role!='DECEDENT' and role not in who.setdefault(n,[]): who[n].append(role)
    R={r for v in who.values() for r in v}; rank=lambda v:min([('PERSONAL REPRESENTATIVE','SPECIAL ADMINISTRATOR','APPLICANT','AFFIANT').index(r) for r in v if r in('PERSONAL REPRESENTATIVE','SPECIAL ADMINISTRATOR','APPLICANT','AFFIANT')]+[9 if v==['ATTORNEY'] else 8 if v==['PREDECEASED HEIR'] else 5])
    cat='Small estate' if 'AFFIANT' in R else 'Estate, with will' if any('DEVISEE' in r for r in R) else 'Estate, no will' if 'INTESTATE HEIR' in R else 'Estate'
    ppl=[dict(name=name(n),role=', '.join(r.title() for r in sorted(v,key=lambda r:rank([r]))),addr=addr(at.get(n,''))) for n,v in sorted(who.items(),key=lambda z:rank(z[1]))]
    return dict(county='Anderson',filed=iso(x['CseFilDt']),died=iso(d[2]) if re.fullmatch(r'[\d/]+',d[2]) else '',prdate='',closed='',cat=cat,case=x['WARANTNO'].strip(),status=T['DetailsGrid'][0][1].capitalize(),name=name(d[0]),addr=addr(d[3]),people=ppl,mapid='',tax=None,fmv=None,match=False,note='Will or no will is judged from the parties listed. Map ID not looked up',url=u)
def main(a,b,skip=()):
    """estates filed from a to b; returns (new records, how many the site listed, how many didn't load)"""
    S=requests.Session(); S.get(B+'/pages/CaseSearchPage.aspx',timeout=40); rows={}
    for y in range(int(a[:4])-1,int(b[:4])+1):   # reopened older cases keep their old number, so last year is checked too
        n=0
        while True:
            P=page(S,y,n); n+=len(P); rows.update({x['WARANTNO'].strip():x for x in P if a<=iso(x['CseFilDt'])<=b})
            if len(P)<100 or iso(P[-1]['CseFilDt'])<a or n>2000: break
            time.sleep(.5)
    out,bad=[],0
    for k in sorted(set(rows)-set(skip)):
        r=case(S,rows[k]); time.sleep(.5)
        if r: out.append(r)
        else: bad+=1
    return out,len(rows),bad
