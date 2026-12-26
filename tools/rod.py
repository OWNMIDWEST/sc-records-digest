import requests,re,html,json,time,datetime
from concurrent.futures import ThreadPoolExecutor as TP
fl=lambda t:re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',re.sub(r'(?is)<(script|style).*?</\1>','',t))))
def kind(t):
    t=t.upper()
    for p,k in ((r'DISTRIB|D/DIST','Deed of distribution'),(r'LIS PEND|FORECL|L/P','Lis pendens or foreclosure'),(r'JUDG','Judgment'),(r'SATIS|M/SAT|/SAT|CANCEL|RELEASE|REL\b','Satisfaction or release'),(r'POWER|POA|P/A','Power of attorney'),(r'UCC|FINANC','UCC filing'),(r'LIEN|L/|LEVY','Lien'),(r'MORT|MTG|MODIF|ASSIGN','Mortgage'),(r'PLAT','Plat'),(r'EASE|R/W|RIGHT OF WAY|COVEN|RESTRIC','Easement or covenant'),(r'DEED|TITLE','Deed')):
        if re.search(p,t): return k
    return 'Other'
def pickens(start,end,skip=()):
    B='https://www.pickensscrod.us/AcclaimWeb'; S=requests.Session(); H={'X-Requested-With':'XMLHttpRequest'}; out={}
    S.post(B+'/search/Disclaimer?st=/AcclaimWeb/search/SearchTypeRecordDate',data={'disclaimer':'true'},timeout=40)
    d=datetime.date.fromisoformat(start); rows={}
    while d.isoformat()<=end:
        if d.weekday()<5:
            S.post(B+'/search/SearchTypeRecordDate?Length=6',data={'RecordDate':d.strftime('%m/%d/%Y'),'X-Requested-With':'XMLHttpRequest'},headers=H,timeout=90)
            j=S.post(B+'/Search/GridResults',data={'page':1,'size':1000,'orderBy':'~','filter':'~','groupBy':'~'},headers=H,timeout=90).json(); n=0
            for x in j.get('data') or []:
                if x['InstrumentNumber'] not in rows and x['InstrumentNumber'] not in skip: rows[x['InstrumentNumber']]=(d.isoformat(),x); n+=1
            print(d,j.get('total'),n)
        d+=datetime.timedelta(1)
    import pickens_scan as scan
    def det(k):
        day,x=rows[k]
        for i in range(3):
            try: r=S.get(f"{B}/details/documentdetails/{x['TransactionItemId']}",timeout=40)
            except Exception: time.sleep(3); continue
            if r.ok and 'Instrument Number' in r.text: break
            time.sleep(2)
        t=r.text; time.sleep(.3)
        # labelled blocks, one value per line
        L=[re.sub(r'\s+',' ',z).strip() for z in html.unescape(re.sub(r'<[^>]+>','\n',re.sub(r'(?is)<(script|style).*?</\1>','',t))).replace('\xa0',' ').split('\n')]; L=[z for z in L if z]
        labs=('Record Date:','Book Type:','Book / Page:','Instrument Number:','Map #:','Number Of Pages:','Doc Type:','Consideration:','Description:','Related DocLink:','TMS Number:','Mailback:'); F={}; cur=None
        for z in L:
            if z in labs or re.fullmatch(r'(Grantor|Grantee|Mortgagor|Mortgagee|Plaintiff|Defendant|Direct|Indirect|From|To|[\w /]+):',z): cur=z[:-1]; F.setdefault(cur,[])
            elif cur: F[cur].append(z)
        c=kind(x['DocType'])
        if c in scan.WANT: F['_scan']=scan.text(S,x['TransactionItemId'],c,k)
        return k,day,x,F
    with TP(2) as ex: R=list(ex.map(det,rows))
    return R
if __name__=='__main__':
    R=pickens('2026-12-18','2026-12-24'); json.dump(R,open('pk/pickens_raw.json','w'))
    import collections; print(len(R),collections.Counter(x['DocType'] for _,_,x,_ in R).most_common()); print(collections.Counter(k for *_,F in R for k in F).most_common(40)); print(R[0][3]); print(R[3][3])
