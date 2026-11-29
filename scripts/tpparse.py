#!/usr/bin/env python3
"""Build T&P NM in force from UKHO annual NP247 T&P section + weekly NMs."""
import re,json,sys,os,glob,subprocess
HDR=re.compile(r'^(\d{1,5})\(([TP])\)/(\d{2})\b\s*(.*)$')
NUM=r'(\d{1,5})\(([TP])\)\s*/?\s*(\d{2})'
def txt(pdf,layout=False):
    a=['pdftotext']+(['-layout'] if layout else [])+[pdf,'-'];return subprocess.run(a,capture_output=True,text=True).stdout
def coord(s):
    s=s.replace("''",'"').replace('′','´').replace("'",'´').replace('’','´')
    P=r'(\d{1,3})\s*°\s*(\d{1,2})\s*´\s*(?:·\s*(\d+))?\s*(?:(\d{1,2}(?:\s*·\s*\d+)?)\s*")?\s*'
    out=[]
    for m in re.finditer(P+r'([NS])\.?\s*,?\s*'+P+r'([EW])',s):
        g=m.groups()
        def dd(d,mi,md,se):
            v=int(d)+int(mi)/60
            if md:v+=float('0.'+md)/60
            if se:v+=float(se.replace(' ','').replace('·','.'))/3600
            return v
        la=dd(*g[0:4])*(1 if g[4]=='N' else -1);lo=dd(*g[5:9])*(1 if g[9]=='E' else -1)
        if abs(la)<=90 and abs(lo)<=180:out.append([round(la,5),round(lo,5)])
    return out
def notices(t,src):
    L=t.split('\n');res=[];cur=None
    for i,l in enumerate(L):
        s=l.strip();m=HDR.match(s)
        # header: number alone or number + title; must be followed by a title in CAPS within 4 lines
        if m and (m.group(4)=='' or re.match(r'[A-Z]',m.group(4))):
            title=m.group(4).strip()
            j=i+1
            while not title and j<min(i+14,len(L)):
                c=L[j].strip()
                if HDR.match(c):break
                if re.match(r"^[A-ZÆØÅ][A-ZÆØÅ ,.'()&/-]{2,} - ",c):title=c
                j+=1
            if not title or ' - ' not in title or not title[:3].isupper():continue
            if cur:res.append(cur)
            cur={'n':f"{m.group(1)}({m.group(2)})/{m.group(3)}",'t':m.group(2),'title':title,'lines':[],'src':src};continue
        if cur is not None:
            cur['lines'].append(l)
            if re.match(r'^\s*Charts? affected',l):res.append(cur);cur=None
    if cur:res.append(cur)
    out=[]
    for c in res:
        body='\n'.join(x for x in c['lines'])
        body=re.sub(r'\n{3,}','\n\n',body).strip()
        ch=re.search(r'Charts? affected\s*[—–-]+\s*(.*)$',body,re.S)
        charts=[x.strip(' .') for x in re.split(r'\s*[-–—]\s+',ch.group(1).split('\n')[0]) if x.strip(' .')] if ch else []
        text=body[:ch.start()].strip() if ch else body
        text=re.sub(r'^\(\d+\)\s*$','',text,flags=re.M).strip()
        if text.startswith(c['title']):text=text[len(c['title']):].strip()
        out.append({'n':c['n'],'t':c['t'],'title':c['title'],'text':text,'pos':coord(text),'charts':[x.strip() for x in charts][:30],'src':c['src']})
    return out
def cancelled(t):
    S=set()
    for m in re.finditer(r'(?:Notices?|Former Notices?)\s+((?:'+NUM+r'(?:\s*(?:,|and)\s*)?)+)\s+(?:is|are)\s+(?:hereby\s+)?cancelled',t.replace('\n',' ')):
        for n in re.finditer(NUM,m.group(1)):S.add(f"{n.group(1)}({n.group(2)})/{n.group(3)}")
    return S
def inforce(t):
    m=re.search(r'TEMPORARY AND PRELIMINARY NOTICES\s+In Force\s+(\d{1,2}\s+\w+\s+\d{4})',t)
    if not m:return None
    a=t.find('No. of',m.end());b=t.find('GEOGRAPHICAL INDEX',a)
    if a<0 or b<0:return None
    blk=t[a:b];S={};area=None
    for line in blk.split('\n'):
        h=re.match(r'^\s*(\d{1,2})\.\s+([A-Z][A-Z ,&ÆØ\'-]+)',line)
        if h:area=int(h.group(1));continue
        for n in re.finditer(NUM,line):S.setdefault(f"{n.group(1)}({n.group(2)})/{n.group(3)}",area)
    return m.group(1),S
if __name__=='__main__':
    raw=sys.argv[1];outp=sys.argv[2]
    allN={};canc=set();lists=[]
    for n in notices(txt(os.path.join(raw,'tp_annual.pdf')),'NP247 2026'):allN[n['n']]=n
    wk=sorted(glob.glob(os.path.join(raw,'*wknm*.pdf')),key=lambda f:(os.path.basename(f)[6:8],os.path.basename(f)[:2]))
    weekly={}
    for f in wk:
        w=os.path.basename(f)[:2];y=os.path.basename(f)[6:8];t=txt(f)
        N=notices(t,f'Wk {w}/{y}');weekly[w]=N
        for n in N:allN[n['n']]=n
        canc|=cancelled(t)
        r=inforce(t)
        if r:lists.append((w,r[0],r[1]))
    print('notices parsed',len(allN),'cancel refs',len(canc),'in-force lists',[(a,b,len(c)) for a,b,c in lists])
    if lists:base_w,base_d,base=lists[-1]
    else:
        at=txt(os.path.join(raw,'tp_annual.pdf'));m=re.search(r'NOTICES IN FORCE ON (\d+\w*\s+\w+\s+\d{4})',at);a0=at.find('NUMERICAL INDEX');b0=at.find('GEOGRAPHICAL INDEX',a0+20)
        base={f"{n.group(1)}({n.group(2)})/{n.group(3)}":None for n in re.finditer(NUM,at[a0:b0 if b0>0 else a0+400000])};base_w='00';base_d=m.group(1) if m else 'start of year'
    S=set(base);AREA=dict(base)
    for w,N in weekly.items():
        if w>base_w:S|={n['n'] for n in N}
    later_canc=set()
    for f in wk:
        w=os.path.basename(f)[:2]
        if w>base_w:later_canc|=cancelled(txt(f))
    S-=later_canc
    res=[dict(allN[n],area=AREA.get(n)) for n in S if n in allN]
    miss=sorted(n for n in S if n not in allN)
    print('in force',len(S),'with text',len(res),'missing',len(miss),miss[:20])
    print('with positions',sum(1 for r in res if r['pos']))
    json.dump({'updated':base_d,'base':f'In-force list {base_d} (Wk {base_w})','count':len(res),'missing':miss,'notices':sorted(res,key=lambda r:(int(r['n'].split('/')[1]),int(r['n'].split('(')[0])))},open(outp,'w'),ensure_ascii=False,separators=(',',':'))
