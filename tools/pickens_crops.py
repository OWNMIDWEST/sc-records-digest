"""Pictures of the address areas on Pickens deeds, for reading by eye when the handwriting beats the computer.
usage: pickens_crops.py <records.json> <out folder>   records.json: [{"doc","date","cat"}, ...]; writes sheet1.png, sheet2.png, ..."""
import sys,json,re,os,glob,time,subprocess,requests
from PIL import Image,ImageDraw
B='https://www.pickensscrod.us/AcclaimWeb'; H={'X-Requested-With':'XMLHttpRequest'}
def lines(f):
    t=subprocess.run(['tesseract',f,'-','--psm','6','tsv'],capture_output=True,text=True).stdout.splitlines()[1:]; L={}
    for w in (l.split('\t') for l in t):
        if len(w)>11 and w[11].strip(): L.setdefault((w[2],w[3],w[4]),[]).append((w[11],int(w[7])))
    return [(' '.join(x[0] for x in v),min(x[1] for x in v)) for v in L.values()]
def crops(f0,cat):
    out=[]; dod=cat=='Deed of distribution'
    for f in f0:
        im=Image.open(f); last=-999
        for s,y in lines(f):
            hit=(re.search(r'tax map number|beneficiaries named',s,re.I) if dod else re.search(r'grant[ea]e.{0,12}address|address.{0,12}grant[ea]e',s,re.I))
            if not hit or y-last<150: continue
            last=y; h=330 if 'eneficiaries' in s else 200; out.append(im.crop((0,max(0,y-60),im.width,min(im.height,y+h))))
        if len(out)>=(2 if dod else 1): break
    return out or [Image.open(f).resize((1275,1650)) for f in f0[:2]]   # no label found: show the first two pages
def main(src,out):
    R=json.load(open(src)); os.makedirs(out,exist_ok=True); S=requests.Session(); ids={}; P=[]
    S.post(B+'/search/Disclaimer?st=/AcclaimWeb/search/SearchTypeRecordDate',data={'disclaimer':'true'},timeout=40)
    for d in sorted({r['date'] for r in R}):
        S.post(B+'/search/SearchTypeRecordDate?Length=6',data={'RecordDate':f'{d[5:7]}/{d[8:]}/{d[:4]}','X-Requested-With':'XMLHttpRequest'},headers=H,timeout=90)
        for x in S.post(B+'/Search/GridResults',data={'page':1,'size':1000,'orderBy':'~','filter':'~','groupBy':'~'},headers=H,timeout=90).json().get('data') or []: ids[x['InstrumentNumber']]=x['TransactionItemId']
    for r in R:
        i=ids.get(r['doc']); u=f'{B}/details/documentdetails/{i}'
        if not i: print(r['doc'],'not listed'); continue
        S.get(u,timeout=40); S.get(f'{B}/Image/StartImageRetrieval/{i}/0',headers={**H,'Referer':u},timeout=120); q=S.get(f'{B}/Image/DocumentPdfAllPages/{i}',headers={'Referer':u},timeout=120).content; time.sleep(.6)
        if q[:4]!=b'%PDF': print(r['doc'],'scan did not open'); continue
        p=f"{out}/{r['doc']}"; open(p+'.pdf','wb').write(q); subprocess.run(['pdftoppm','-r','150','-gray','-l','6','-png',p+'.pdf',p]); f0=sorted(glob.glob(p+'-*.png'))
        for c in crops(f0,r['cat']):
            k=Image.new('RGB',(c.width,c.height+38),'white'); k.paste(c.convert('RGB'),(0,38)); ImageDraw.Draw(k).text((6,4),r['doc'],fill='red',font_size=28); P.append(k)
        for f in f0: os.remove(f)
    n=0; pg=[]
    def flush():
        nonlocal n,pg
        if not pg: return
        n+=1; s=Image.new('RGB',(max(c.width for c in pg),sum(c.height+6 for c in pg)),'red'); y=0
        for c in pg: s.paste(c,(0,y)); y+=c.height+6
        s.save(f'{out}/sheet{n}.png'); pg=[]
    for c in P:
        if sum(x.height for x in pg)+c.height>1700: flush()
        pg.append(c)
    flush(); print(len(R),'records,',len(P),'pictures,',n,'sheets')
if __name__=='__main__': main(*sys.argv[1:3])
