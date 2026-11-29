#!/usr/bin/env python3
"""Download ADMIRALTY weekly NMs + annual T&P (UKHO MSI, free) and build navwarn/tp.json (T&P notices in force)."""
import os,re,sys,json,datetime,urllib.request,urllib.parse,http.cookiejar,subprocess
BASE='https://msi.admiralty.co.uk/NoticesToMariners/'
RAW=sys.argv[1] if len(sys.argv)>1 else 'tpraw';OUT=sys.argv[2] if len(sys.argv)>2 else 'navwarn/tp.json'
os.makedirs(RAW,exist_ok=True)
cj=http.cookiejar.CookieJar();op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj));op.addheaders=[('User-Agent','Mozilla/5.0 passage-planner')]
def get(u,data=None,t=120):return op.open(u,data=data,timeout=t).read()
def ispdf(f):return os.path.exists(f) and open(f,'rb').read(4)==b'%PDF'
y=datetime.date.today().year
# annual T&P (in force at the start of the year)
ann=os.path.join(RAW,f'tp_annual_{y}.pdf')
if not ispdf(ann):
    h=get(BASE+'Annual').decode('utf8','ignore');m=re.search(r'DownloadFile\?[^"]*Temporary[^"]*',h)
    if m:open(ann,'wb').write(get(BASE+m.group(0).replace('&amp;','&'),t=300))
h=get(BASE+'Weekly').decode('utf8','ignore')
tok=re.search(r'__RequestVerificationToken" type="hidden" value="([^"]+)',h).group(1)
cur=int(re.search(r'id="hdnWeek" value="(\d+)"',h).group(1));cy=int(re.search(r'id="hdnYear" value="(\d+)"',h).group(1))
for w in range(1,cur+1):
    f=os.path.join(RAW,f'{w:02d}wknm{str(cy)[2:]}.pdf')
    if ispdf(f) and w<cur-1:continue
    for tr in range(4):
        try:
            p=get(BASE+'Weekly',urllib.parse.urlencode({'__RequestVerificationToken':tok,'year':cy,'week':w}).encode()).decode('utf8','ignore')
            m=re.search(r'fileName=\d+wknm\d+\.pdf[^"]*',p)
            if not m:continue
            d=get(BASE+'DownloadFile?'+m.group(0).replace('&amp;','&'),t=300)
            if d[:4]==b'%PDF':open(f,'wb').write(d);print('got',f,len(d));break
            print('week',w,'not a PDF, retry')
        except Exception as e:print('week',w,e)
        import time;time.sleep(5)
here=os.path.dirname(os.path.abspath(__file__))
import shutil
for f in os.listdir(RAW):
    if f.startswith('tp_annual_') and f!=f'tp_annual_{y}.pdf':os.remove(os.path.join(RAW,f))
shutil.copy(ann,os.path.join(RAW,'tp_annual.pdf')) if os.path.exists(ann) else None
subprocess.run([sys.executable,os.path.join(here,'tpparse.py'),RAW,OUT],check=True)
