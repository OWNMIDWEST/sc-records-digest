"""Pickens scans: open each document's PDF the way the county's own viewer does, read it, and pull out price, addresses and map ID."""
import re,os,glob,time,subprocess,tempfile,weekly
B='https://www.pickensscrod.us/AcclaimWeb'
WANT=('Deed','Deed of distribution','Mortgage','Lien','Lis pendens or foreclosure')
def ocr(pdf,pages):
    with tempfile.TemporaryDirectory() as d:
        open(d+'/a.pdf','wb').write(pdf); subprocess.run(['pdftoppm','-r','200','-gray','-l',str(pages),d+'/a.pdf',d+'/o','-png'],capture_output=True)
        return '\n'.join(subprocess.run(['tesseract',f,'-','--psm','6'],capture_output=True,text=True,env={**os.environ,'OMP_THREAD_LIMIT':'1'}).stdout for f in sorted(glob.glob(d+'/o*.png')))
def text(S,i,kind,doc):
    """scan text for one document, or '' when the county didn't serve it. S must have just opened the document's detail page"""
    u=f'{B}/details/documentdetails/{i}'
    for n in range(2):
        try:
            S.get(f'{B}/Image/StartImageRetrieval/{i}/0',headers={'X-Requested-With':'XMLHttpRequest','Referer':u},timeout=120)
            r=S.get(f'{B}/Image/DocumentPdfAllPages/{i}',headers={'Referer':u},timeout=120); time.sleep(.5)
            if r.content[:4]==b'%PDF':
                t=ocr(r.content,4 if kind=='Mortgage' else 6); m=re.search(r'Inst\w*\.? ?# ?(\d{9})\b',t)
                if not m or m[1]==doc: return t   # the number printed on the scan must be this document's
        except Exception: pass
        time.sleep(3)
    return ''
STATES=dict(zip('Alabama,Arizona,Arkansas,California,Colorado,Connecticut,Delaware,Florida,Georgia,Illinois,Indiana,Kentucky,Louisiana,Maryland,Massachusetts,Michigan,Minnesota,Mississippi,Missouri,New Jersey,New York,North Carolina,Ohio,Oklahoma,Pennsylvania,South Carolina,Tennessee,Texas,Virginia,Washington,Wisconsin'.split(','),'AL,AZ,AR,CA,CO,CT,DE,FL,GA,IL,IN,KY,LA,MD,MA,MI,MN,MS,MO,NJ,NY,NC,OH,OK,PA,SC,TN,TX,VA,WA,WI'.split(',')))
num=lambda s:float(s.replace(',','').replace(' ',''))
USD=r'\$\s{0,3}(\d{1,3}(?:\s?,\s?\d{3}|\s\d{3}(?=[ .,]))+(?:\s?\.\s?\d\d)?|\d+\.\d\d)'
ADDR=r'((?:\d+[A-Za-z]?(?:-\d+)?\.?\s+[A-Za-z0-9]|P\.? ?O\.? ?B)[^$:;()"]{4,90}?\b[A-Za-z .]{2,20},? \d{5})\b(?:-\d{4})?'
def tidy(a):
    a=re.sub(r'\[[^\]]*\]|[|}{_]',' ',a); a=re.sub(r'\s+',' ',a).strip(' ,.;'); a=re.sub(r'\s+,',',',re.sub(r'\s\d[Cc]ity\w*|(?<=\d)\.(?= )|(?<=[a-z])\.(?=,)','',a))
    if a.isupper(): a=re.sub(r'\b(Ne|Nw|Se)\b',lambda m:m[0].upper(),weekly.tc(a))
    a=re.sub(r'\s+',' ',re.sub(r'[‘’"]| - |(?<=[ ,.])\.','  ',a)); a=re.sub(r'(?:\s*[.,])*\s*,\s*(?:[.,]\s*)*',', ',a)
    # garbled handwriting: odd symbols, or too few words to be a street and a town
    if re.search(r"[^A-Za-z0-9 .,#'&/-]",a) or (not re.match(r'P\.? ?O',a,re.I) and len(re.findall(r'[A-Za-z0-9]+',a))<6): return ''
    return '' if len(a)>95 or not re.search(r'\b[A-Z]{2},? \d{5}$',a) or re.search(r'propert|grantee|grantor|hereby|book|page|plat',a,re.I) else re.sub(r',? ([A-Z]{2}),? (\d{5})$',r', \1 \2',a)
def after(s,keys):
    s=re.sub(r'\s+',' ',re.sub(r'\b([A-Z]{2})(?=\d{5}\b)',r'\1 ',re.sub(r'_|\s[:|)}](?=\s)',' ',s)))
    s=re.sub(r'(?:STATE OF SOUTH CAROLINA|COUNTY OF PICKENS)\s*[)}]?',' ',s); s=re.sub(r'\b('+'|'.join(STATES)+r'),? (?=\d{5}\b)',lambda m:STATES[m[1].title()]+' ',s,flags=re.I)
    for k in keys:
        for m in re.finditer(k+r'\W{0,6}'+r'(?:(?!P\.? ?O\.? ?B)[A-Z][^\d$:]{0,60}?)?'+ADDR,s,re.I):
            a=tidy(m[1])
            if a: return a
    return ''
def heir(t):
    """first beneficiary's address on the state's deed of distribution form, which prints two columns of Name and Address"""
    i=t.lower().find('beneficiaries named'); L=t[i:i+900].split('\n') if i>=0 else []
    for n,l in enumerate(L):
        m=re.match(r'\W*Address:\s*(\S.*?)\s*(?:Address:.*)?$',l)
        if m and n+1<len(L):
            a=tidy(re.sub(r'_',' ',m[1]+', '+L[n+1])); 
            if a and re.match(r'\d+ |P\.? ?O',a): return a
    return ''
def tail(r,f):
    a=after(f,(r'Property Address(?: is)?',r'(?:currently )?has the address of',r'(?:commonly|also) known as',r'Street Address'))
    if a and re.search(r'SC 29\d{3}$',a): r['addr']=a
    return r
def read(t,kind):
    """what the scan says: amount, amt (how it was found), toaddr, addr, mapid"""
    h=[m for m in re.finditer(r'Inst\w*\.? ?# ?(\d{9})\s+DocType',t)]; cut=next((m.start() for m in h[1:] if m[1]!=h[0][1]),None); t=t[:cut]   # stop at an older deed attached behind this one
    r={}; head=t[:700]; s=re.sub(r'\$\s?_+','$',re.sub(r'\s+',' ',t)); f=re.sub(r'\[[^\]]{2,30}\]',' ',s)
    ids=[re.sub(r'\s','','-'.join(m)) for m in re.findall(r'\b(\d{4})\s?[-–—]\s?(\d{2})\s?[-–—]\s?(\d{2})\s?[-–—]\s?(\d{4})\b',t)]
    if ids: r['mapid']=', '.join(list(dict.fromkeys(ids))[:4])
    if kind=='Deed':
        c=re.search(r'Cnty:?\s*\$?\s*([\d,]+\.\d\d)',head); money=[num(x) for x in re.findall(USD,s)]
        if c and num(c[1])>0:
            p=round(num(c[1])/1.10)*1000 if abs(num(c[1])/1.10-round(num(c[1])/1.10))<.01 else round(num(c[1])/.55)*500   # $1.10 county tax per $1,000, in $500 steps
            near=[x for x in money if x>100 and p-500<x<=p+.01]; r['amount']=near[0] if near else p; r['amt']='deed' if near else 'tax stamp'
        else:   # exempt from the deed tax: keep a price only when the deed states a real one
            m=re.search(r'consideration[^$]{0,140}?'+USD,s,re.I); r['exempt']=bool(re.search('EXEMPT',head))
            if m and num(m[1])>=1000: r['amount']=num(m[1]); r['amt']='deed'
    elif kind=='Mortgage':
        # a loan modification: the new balance, not the original loan
        for k in (r'increased from.{0,160}? to [^$]{0,90}?',r'new principal balance of [^$]{0,60}?will be (?:U\.? ?S\.? ?)?',r'New Principal Balance of the Note will be ',r'amount payable under ?the (?:Note|Loan Documents)[^$]{0,150}?is (?:U\.? ?S\.? ?)?',r'New Loan Amount\W{0,4}'):
            m=re.search(k+USD,s,re.I)
            if m and num(m[1])>=1000: r['amount']=num(m[1]); r['amt']='mortgage'; return tail(r,f)
        m=next((m for m in re.finditer(r'\$\s?(\d[\d,. ]{4,14}\d)[^A-Za-z$]{0,14}plus inter',s) if not re.search('exceed',s[max(0,m.start()-90):m.start()],re.I)),None); v=re.sub(r'\D','',m[1]) if m else ''
        if not m:   # FHA partial claims print the figure with no dollar sign: (U.S. 7,552.31)
            m=re.search(r'U\.? ?S\.? ?(\d[\d,. ]{3,13}[.,]\s?\d\d)\)',s); v=re.sub(r'\D','',m[1]) if m else ''
        if v and re.search(r'[.,]\s?\d\d$',m[1]) and 1000<=int(v)/100<5e7: r['amount']=int(v)/100; r['amt']='mortgage'
        for k in () if 'amount' in r else (r'(?:principal (?:sum|amount)|maximum (?:principal|amount|sum|indebtedness)|credit limit|indebted|to pay (?:to )?Lender|payment amount equal|a payment of|note amount|loan amount|sum of|amount of)[^$]{0,190}?',r'(?:not|never) (?:to )?exceed[^$]{0,150}?',r'(?:U\.? ?S\.? ?)'):
            m=re.search(k+USD,s,re.I)
            if m and num(m[1])>=1000: r['amount']=num(m[1]); r['amt']='mortgage'; break
    elif kind!='Deed of distribution':
        m=re.search(r'(?:in the amount of|sum of|amount due|total(?: due)?|balance)[^$]{0,120}?'+USD,s,re.I)
        if m: r['amount']=num(m[1]); r['amt']='lien'
    if kind in('Deed','Deed of distribution'):
        a=after(f,(r"Grantee.{0,3} Address\W{0,4}\d{4}-\d\d-\d\d-\d{4} Tax Map (?:No|Number)",r'Address of Grante[ek]s?(?:\(s\))?',r"Grantee(?:\(s\)|.{0,3}s)?.{0,3}\s*(?:Mailing |Tax |Current )?Address(?:es)?(?: is| are| for tax purposes)?",r'(?:mailing )?address of (?:the )?(?:within )?grantees?(?: is)?',r'(?:Mail |Send )?Tax (?:Bills?|Notices?|Statements?) (?:to be sent |sent |mailed )?to'))
        if kind=='Deed of distribution': a=heir(t)   # the grantee label only appears on attachments
        if a: r['toaddr']=a
        elif kind=='Deed of distribution' or re.search(r"grantee(?:\(s\)|.{0,3}s)?.{0,3}\s*(?:mailing )?address",s,re.I): r['hand']=True
    if kind=='Deed of distribution':
        m=re.search(r'\b(20\d\d)\s?-?\s?ES\s?-?\s?39\s?-?\s?0*(\d{1,5})\b',s); d=re.search(r'Decedent died on\W{0,6}([A-Z]+ \d{1,2}(?:st|nd|rd|th)?,? \d{4}|\d{1,2}/\d{1,2}/\d{4})',s,re.I)
        if m: r['case']=f'{m[1]}ES39{int(m[2]):05d}'
        if d: r['died']=d[1].title() if d[1][0].isalpha() else d[1]
    return tail(r,f)
def apply(r,t):
    """add what the scan says to a digest record; the county index wins where it already has a value"""
    if not t: r['note']='The scan did not open, so price and address may be missing'; return r
    x=read(t,r['cat']); n=[]
    if not r.get('amount') and x.get('amount'):
        r['amount']=x['amount']; n.append({'tax stamp':'Price figured from the deed tax stamp','deed':'Price read from the scanned deed','mortgage':'Loan amount read from the scan','lien':'Amount read from the scan'}[x['amt']])
    if x.get('exempt') and not r.get('amount'): n.append('Deed-tax exempt, no sale price')
    elif x.get('exempt') : n.append('Deed-tax exempt')
    if not r.get('mapid') and x.get('mapid'): r['mapid']=x['mapid']; n.append('Map ID read from the scan')
    if x.get('toaddr'): r['toaddr']=x['toaddr']; n.append('Grantee address read from the scan')
    elif x.get('hand'): n.append('Grantee address is on the deed but hard to read')
    if x.get('addr'): r['addr']=x['addr']
    if x.get('case'): n.append(f"Estate case {x['case']}"+(f", died {x['died']}" if x.get('died') else ''))
    r['note']='. '.join(n); return r
