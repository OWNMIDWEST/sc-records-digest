import requests,re,html,json,time,os,subprocess,sys,tempfile,glob,threading
from concurrent.futures import ThreadPoolExecutor as TP
from rod import fl,kind
MTG=('4','6','46','10')
B='https://search.spartanburgdeeds.com/'
def sess():
    S=requests.Session(); S.get(B+'index.php',timeout=40); t=S.post(B+'index.php',data={'Accept':'Accept'},timeout=40).text
    return S,re.search(r'content\.php\?(\d+)',t)[1],t
PACE=threading.Semaphore(2)   # never more than 2 requests at a time; the reading itself can use more processors
def ocr(pdf,pages=6):
    with tempfile.TemporaryDirectory() as d:
        open(d+'/a.pdf','wb').write(pdf); subprocess.run(['pdftoppm','-r','150','-gray','-l',str(pages),d+'/a.pdf',d+'/o','-png'],capture_output=True); o=[]
        for f in sorted(glob.glob(d+'/o*.png')): o.append(subprocess.run(['tesseract',f,'-','--psm','6'],capture_output=True,text=True,env={**os.environ,'OMP_THREAD_LIMIT':'1'}).stdout)
    return '\n'.join(o)
def read(t,ty):
    import pickens_scan as P
    r={}; ids=[]; full=t
    for m in re.finditer(r'\b(\d{1,2})\s?[-–]\s?(\d{2})\s?[-–]\s?(\d{2})\s?[-–]\s?(\d{3})(?:[.,]\s?(\d{2}))?\b',t):
        v=f'{m[1]}-{m[2]}-{m[3]}-{m[4]}'+(f'.{m[5]}' if m[5] else '')
        if v not in ids: ids.append(v)
    ids=[i for i in ids if '.' in i or not any(j.startswith(i+'.') for j in ids)]
    r['mapid']=', '.join(ids[:4])
    money=[float(x.replace(',','')) for x in re.findall(r'\$\s{0,3}(\d{1,3}(?:,\d{3})+(?:\.\d\d)?|\d+\.\d\d)',t)]
    if not ids:
        m=re.search(r'\b(\d{1,2}-\d{2}-\d{2}) parcels? ((?:\d{3}\.\d\d,?\s*(?:and )?)+)',t)
        if m: r['mapid']=', '.join(f'{m[1]}-{v}' for v in re.findall(r'\d{3}\.\d\d',m[2])[:6])
    c=re.search(r'unty Tax\w*:?\s*\$?\s*([\d,]+\.\d\d)',t[:1500]); rep=[v for v in dict.fromkeys(money) if v>=1000 and money.count(v)>=2]
    if ty=='1' and c:
        p=round(float(c[1].replace(',',''))/1.10*1000/500)*500   # deed stamp: $1.10 county per $1,000, in $500 steps
        near=[x for x in money if x>100 and p-500<x<=p+.01]
        r['amount']=near[0] if near else (p or None); r['amt']='deed' if near else 'tax stamp'
    elif ty=='1' and rep: r['amount']=max(rep); r['amt']='deed'
    elif ty in('20','19','49','68','86') and money: r['amount']=max(money); r['amt']='scan'
    m=re.search(r"Grantee.{0,3}s?.{0,3}\s*(?:Mailing )?Address\W+(.{8,140}?\d{5})",re.sub(r'\s+',' ',t),re.I)
    if m and re.match(r'(\d|P\.? ?O)',m[1].strip(' :;.,')) and re.search(r' [A-Z]{2},? \d{5}$',m[1]) and 'property' not in m[1].lower(): r['toaddr']=m[1].strip(' :;.,')
    k='Mortgage' if ty in MTG else 'Deed of distribution' if re.search('DEED OF DISTRIBUTION',full[:1500],re.I) else 'Deed' if ty in('1','2','47') else ''
    if k:
        x=P.read(full,k)
        if k=='Mortgage' and x.get('amount'): r['amount']=x['amount']; r['amt']='mortgage'
        elif ty=='46' and money: r['amount']=max(money); r['amt']='scan'
        if k=='Deed of distribution': r.pop('toaddr',None)
        if k!='Mortgage' and not r.get('toaddr') and x.get('toaddr'): r['toaddr']=x['toaddr']
        if x.get('hand') and not r.get('toaddr'): r['hand']=True
        if x.get('addr'): r['addr']=x['addr']
    return r
def index(start,end):
    S,tok,t=sess(); f=t[t.find('id="it_form"'):]; f=f[:f.find('</form>')]
    us=lambda s:f'{s[5:7]}/{s[8:]}/{s[:4]}'; out={}
    for code,lab in re.findall(r'value="(\d+)" id="IT_\d+"[^>]*>\s*(?:<label[^>]*>)?\s*([^<]*)',f):
        r=S.post(B+'content.php?'+tok,data={'searchType':'it','start_date':us(start),'end_date':us(end),f'instType[InstCodes][{code}]':code},timeout=120); n=0
        for i,row in re.findall(r'<tr id="(\d+)"(.*?)</tr>',r.text,re.S):
            if i in out: continue
            td=re.findall(r'<td[^>]*>(.*?)</td>',row,re.S); pp=lambda x:[z for z in (re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>','',y))).replace('\xa0',' ').strip() for y in x.split('<br>')) if z]
            d=re.search(r'\d{4}-\d\d-\d\d',row)[0]; a,b=pp(td[5]),pp(td[6])
            if 'Party 2' in td[4]: a,b=b,a
            out[i]=dict(id=i,code=code,type=lab.strip(),date=d,book=re.sub(r'\s+',' ',fl(td[1])).strip(),legal=' '.join(pp(td[3])),**{'from':a,'to':b}); n+=1
        if n: print(code,lab.strip(),n,flush=True)
        time.sleep(.4)
    return out
def main(start,end,skip=()):
    os.makedirs('sb',exist_ok=True)
    p=f'sb/{start}_{end}.json'; out=json.load(open(p)) if os.path.exists(p) else index(start,end); out={k:v for k,v in out.items() if k not in skip}; json.dump(out,open(p,'w'))
    todo=[x for x in out.values() if x['code'] in('1','2','47','20','19','49','87','86')+MTG and 'read' not in x]; print(len(out),'docs,',len(todo),'to read',flush=True)
    def one(x):
        global_s=one.s.setdefault(__import__('threading').get_ident(),None) or sess(); one.s[__import__('threading').get_ident()]=global_s; S,tok,_=global_s
        for i in range(2):
            try:
                with PACE: g=S.post(B+'content.php?'+tok,data={'searchType':'details','inst_num':x['id']},timeout=60).text
                k=re.findall(r'view_image\.php\?key=\w+&(?:amp;)?type=pdf',g)
                if not k: x['read']='no image'; return
                with PACE: q=S.get(B+html.unescape(k[0]),timeout=90).content; time.sleep(.3)
                if q[:4]==b'%PDF': t=ocr(q,4 if x['code'] in MTG else 6); x.update(read(t,x['code'])); x['read']='ok'; x['head']=t[:1500]; open(f"sb/{x['id']}.txt",'w').write(t); return
            except Exception as e: x['err']=str(e)[:80]; one.s[__import__('threading').get_ident()]=sess(); S,tok,_=one.s[__import__('threading').get_ident()]
        x['read']='failed'
    one.s={}
    with TP(max(2,min(4,os.cpu_count() or 2))) as ex:
        for n,_ in enumerate(ex.map(one,todo)):
            if n%20==19: json.dump(out,open(p,'w')); print(n+1,flush=True)
    json.dump(out,open(p,'w')); D=[x for x in out.values() if x['code']=='1']
    print('deeds with tax',len(D),'price',sum(bool(x.get('amount')) for x in D),'confirmed in text',sum(x.get('amt')=='deed' for x in D),'map',sum(bool(x.get('mapid')) for x in D))
# returned for digest.py
_m=main
def main(*a):
    _m(*a[:3]); return {k:v for k,v in json.load(open(f'sb/{a[0]}_{a[1]}.json')).items() if len(a)<3 or k not in a[2]}
if __name__=='__main__': main(*sys.argv[1:3])
