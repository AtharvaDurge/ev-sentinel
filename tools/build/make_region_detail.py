from pathlib import Path
import json,math,requests
from shapely.geometry import shape,box
from shapely import make_valid
ROOT=Path(__file__).resolve().parents[2];CACHE=ROOT/'tools/build/world_cache';CACHE.mkdir(exist_ok=True)
BASE='https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/'
FILES={'urban':'ne_10m_urban_areas','lakes':'ne_10m_lakes','rivers':'ne_10m_rivers_lake_centerlines','roads':'ne_10m_roads'}
m=json.loads((ROOT/'app/basemap/basemap.json').read_text(encoding='utf8'));l,b,r,t=m['extent_m'];w=m['width'];h=m['height'];R=6378137

def xy(lon,lat):
    x=R*math.radians(lon);y=R*math.log(math.tan(math.pi/4+math.radians(max(-85.05112878,min(85.05112878,lat)))/2));return [(x-l)*w/(r-l),(t-y)*h/(t-b)]

def line(coords):return 'M'+'L'.join(f'{x:.1f},{y:.1f}' for x,y in (xy(*v[:2]) for v in coords))

def path(g):
    if g.is_empty:return ''
    if g.geom_type=='Polygon':return ''.join(line(ring.coords)+'Z' for ring in [g.exterior,*g.interiors])
    if g.geom_type=='LineString':return line(g.coords)
    return ''.join(path(p) for p in getattr(g,'geoms',[]))

region=box(100,10,130,35);out={}
for kind,name in FILES.items():
    p=CACHE/(name+'.geojson')
    if not p.exists():
        print('Downloading',name,flush=True);resp=requests.get(BASE+name+'.geojson',timeout=(15,100));resp.raise_for_status();p.write_bytes(resp.content)
    features=json.loads(p.read_text(encoding='utf8'))['features'];items=[]
    for f in features:
        if not f['geometry']:continue
        g=shape(f['geometry']);a,c,d,e=g.bounds
        if d<100 or a>130 or e<10 or c>35:continue
        if not g.is_valid:g=make_valid(g)
        g=g.intersection(region).simplify(.0015,preserve_topology=True);v=path(g)
        if v:items.append(v)
    out[kind]=items;print(kind,len(items),flush=True)
p=ROOT/'app/js/region-detail.js';p.write_text('window.EV_REGION_DETAIL='+json.dumps(out,ensure_ascii=True,separators=(',',':'))+';\n',encoding='utf8');print('Regional detail',p.stat().st_size,'bytes',flush=True)
