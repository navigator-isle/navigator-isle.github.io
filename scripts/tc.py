#!/usr/bin/env python3
"""Tropical cyclones from GDACS (current + last 7 days) -> navwarn/tc.json"""
import json,sys,datetime,urllib.request
OUT=sys.argv[1] if len(sys.argv)>1 else 'navwarn/tc.json'
def get(u):return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'passage-planner'}),timeout=60))
now=datetime.datetime.utcnow();fr=(now-datetime.timedelta(days=7)).strftime('%Y-%m-%d');to=now.strftime('%Y-%m-%d')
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
            if gm['type']=='LineString':l=[[round(c[1],3),round(c[0],3)] for c in gm['coordinates']];lines.append(l);track+=l
            elif gm['type']=='Polygon' and cl.startswith('Poly_'):polys.append({'c':cl[5:],'r':[[round(c[1],3),round(c[0],3)] for c in gm['coordinates'][0]]})
            elif gm['type']=='Point' and 'Centroid' in cl:s['c']=[gm['coordinates'][1],gm['coordinates'][0]]
        s['lines']=lines;s['polys']=polys;s['track']=track[::max(1,len(track)//200)]
    except Exception as e:print('geom',s['id'],e)
    out.append(s)
json.dump({'updated':now.strftime('%Y-%m-%dT%H:%MZ'),'source':'GDACS (JRC / UN-OCHA) – tracks from JTWC / NHC / RSMCs','storms':out},open(OUT,'w'),separators=(',',':'))
print(len(out),'storms')
