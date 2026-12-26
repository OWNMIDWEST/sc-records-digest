"""Weekly SC records digest.  usage: digest.py <FridayYYYY-MM-DD> <site_dir> [oconee_saved_tool_output.json]
Greenville probate, Pickens deeds, Spartanburg deeds run here; Oconee rows come from the browser step."""
import sys,json,re,os,datetime,html,traceback
import weekly,rod,spart,pickens_scan
def pk(R):
    for k,day,x,F in R:
        g=lambda *n:[v for z in n for v in F.get(z,[])]
        am=(F.get('Consideration') or [''])[0]; de=' '.join(F.get('Description',[])); m=re.match(r'\$([\d,]+\.\d\d)',de); v=float((am or (m and m[1]) or '0').replace('$','').replace(',',''))
        a,b=g('Grantor','Mortgagor','Defendant','Owner'),g('Grantee','Mortgagee','Plaintiff'); t=x['DocType']
        r=dict(county='Pickens',cat=rod.kind(t),type=(F.get('Doc Type') or [t])[0].split(' - ')[-1],date=day,doc=k,book=x['BookType']+' '+x['BookPage'],**{'from':a or [x['DirectName']],'to':b or [x['IndirectName']]},legal=de,mapid=', '.join(dict.fromkeys(F.get('TMS Number',[]))),amount=v or None)
        yield pickens_scan.apply(r,F['_scan']) if '_scan' in F else r
def sb(O):
    for x in O.values():
        yield dict(county='Spartanburg',cat='Deed of distribution' if re.search(r'DEED OF DISTRIBUTION',x.get('head',''),re.I) else rod.kind(x['type']),type=x['type'].title(),date=x['date'],doc=x['id'],book=x['book'],**{'from':x['from'],'to':x['to']},legal=x['legal'],mapid=x.get('mapid',''),amount=x.get('amount'),toaddr=x.get('toaddr',''),**({'addr':x['addr']} if x.get('addr') else {}),note='. '.join(n for n in ({'tax stamp':'Price figured from the deed tax stamp','deed':'Read from the scanned deed','scan':'Largest dollar figure on the scan','mortgage':'Loan amount read from the scan'}.get(x.get('amt'),'Read from the scan' if x.get('mapid') else ''),'Grantee address is on the deed but hard to read' if x.get('hand') else '') if n))
def oc(p):
    t=open(p).read(); t=json.loads(t)[0]['text'] if t.lstrip().startswith('[\n  {') else t; A=json.loads(t[:t.rindex(']')+1]); n=int(A[0].split()[1])
    R=[r.split('|') for a in A[1:] if a.strip('.') for r in a.split(';;')]; assert len(R)==n,(len(R),n)
    N=lambda s:[] if s=='N/A' else [re.sub(r'\+\d+ , and (\d+) more',r' and \1 more',s)]
    for i,a,b,t,d,doc,leg,ser,bk,pg in R:
        leg=re.sub(r'\+\d+ , and (\d+) more',r' and \1 more',leg).replace('Subdivision- Name: ','')
        yield dict(county='Oconee',cat=rod.kind(t),type=t.title(),date=weekly.iso(d),doc=doc,book=f'{ser} {bk}/{pg}',**{'from':N(a),'to':N(b)},legal='' if leg=='N/A' else leg,mapid='',amount=None,note='Price and map ID aren’t on the county’s list view')
def main(W,S,ocf=None,probate=True):
    J=lambda f:json.load(open(f'{S}/data/{f}.json')); log={}
    if probate and not ocf: weekly.main(W,S)   # with an Oconee file, only Oconee is added
    eds=J('editions'); ed=J(W); prev=J(eds[1]) if len(eds)>1 else {'recordings':[]}
    have={(r['county'],r['doc']) for r in ed['recordings']+prev['recordings']}
    a=(datetime.date.fromisoformat(ed['start'])-datetime.timedelta(4 if len(eds)>1 else 0)).isoformat(); b=min(W,datetime.date.today().isoformat())
    for name,fn in (('Pickens',lambda:pk(rod.pickens(a,b,{d for c,d in have if c=='Pickens'}))),('Spartanburg',lambda:sb(spart.main(a,b,{d for c,d in have if c=='Spartanburg'}))),('Oconee',lambda:oc(ocf) if ocf else [])):
        if bool(ocf)!=(name=='Oconee'): continue
        try:
            new=[r for r in fn() if (r['county'],r['doc']) not in have]; ed['recordings']+=new; log[name]=len(new)
        except Exception as e: log[name]='FAILED '+repr(e)[:200]; traceback.print_exc()
    for r in ed['recordings']:
        r['from']=[weekly.tc(z) for z in r['from']]; r['to']=[weekly.tc(z) for z in r['to']]
    ed['through']=max([ed['through']]+[r['date'] for r in ed['recordings']])
    json.dump(ed,open(f'{S}/data/{W}.json','w'),ensure_ascii=False,separators=(',',':')); print('NEW RECORDINGS',log); from collections import Counter
    print(Counter(r['county']+' '+r['cat'] for r in ed['recordings']).most_common())
if __name__=='__main__': main(sys.argv[1],sys.argv[2],*sys.argv[3:4])
