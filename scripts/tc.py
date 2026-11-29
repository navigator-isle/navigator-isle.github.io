#!/usr/bin/env python3
"""Tropical cyclones from GDACS (current + last 7 days) -> navwarn/tc.json"""
import json,sys,datetime,urllib.request
OUT=sys.argv[1] if len(sys.argv)>1 else 'navwarn/tc.json'
import time,os
def get(u):
    for t in range(4):
        try:return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'passage-planner'}),timeout=60))
        except Exception as e:
            if t==3:raise
            time.sleep(10*(t+1))
OLD={}
try:OLD={x['id']:x for x in json.load(open(OUT))['storms']}
except Exception:pass
now=datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None);fr=(now-datetime.timedelta(days=7)).strftime('%Y-%m-%d');to=now.strftime('%Y-%m-%d')
ev=get(f'https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?eventlist=TC&alertlevel=Green;Orange;Red&fromDate={fr}&toDate={to}')
out=[]
for f in ev.get('features',[]):
    p=f['properties'];cur=str(p.get('iscurrent')).lower()=='true'
    s={'id':f"{p['eventid']}-{p['episodeid']}",'name':p.get('eventname') or p.get('name'),'alert':p.get('alertlevel'),'current':cur,'from':p.get('fromdate'),'to':p.get('todate'),
       'wind':(p.get('severitydata') or {}).get('severity'),'sev':(p.get('severitydata') or {}).get('severitytext'),'source':p.get('source'),'desc':p.get('htmldescription') or p.get('description'),
       'countries':', '.join(c.get('countryname','') for c in p.get('affectedcountries') or [])}
    try:
        g=get(p['url']['geometry']);lines=[];polys=[];track=[]
        for q in g.get('features',[]):
            cl=q['properties'].get('Class','');gm=q['geometry']
            if gm['type']=='LineString':l=[[round(c[1],3),round(c[0],3)] for c in gm['coordinates']];lines.append({'p':l,'f':bool(q['properties'].get('forecast')),'cat':q['properties'].get('polygonlabel'),'n':int(cl.split('_')[-1]) if cl.split('_')[-1].isdigit() else 0});track+=l
            elif gm['type']=='Polygon' and cl.startswith('Poly_'):polys.append({'c':cl[5:],'r':[[round(c[1],3),round(c[0],3)] for c in gm['coordinates'][0]]})
            elif gm['type']=='Point' and 'Centroid' in cl:s['c']=[gm['coordinates'][1],gm['coordinates'][0]]
        lines.sort(key=lambda x:x['n']);s['lines']=lines
        key=lambda q:(round(q[0],2),round(q[1],2));ends={key(l['p'][-1]) for l in lines};starts={key(l['p'][0]):l for l in lines}
        st=[l for l in lines if key(l['p'][0]) not in ends];ch=[];cur=st[0] if st else (lines[0] if lines else None);seen=set()
        while cur is not None and id(cur) not in seen:
            seen.add(id(cur));ch.append(cur);cur=starts.get(key(cur['p'][-1]))
        if len(ch)==len(lines):
            pts=[{'p':ch[0]['p'][0],'f':ch[0]['f'],'cat':ch[0]['cat']}]+[{'p':l['p'][-1],'f':l['f'],'cat':l['cat']} for l in ch]
            s['pts']=pts
        s['polys']=polys;s['track']=track[::max(1,len(track)//200)]
    except Exception as e:
        print('geom',s['id'],e);o=OLD.get(s['id'])
        if o:[s.setdefault(k,o[k]) for k in ('lines','polys','track','pts','c') if k in o]
    out.append(s)
json.dump({'updated':now.strftime('%Y-%m-%dT%H:%MZ'),'source':'GDACS (JRC / UN-OCHA) – tracks from JTWC / NHC / RSMCs','storms':out},open(OUT,'w'),separators=(',',':'))
print(len(out),'storms')
