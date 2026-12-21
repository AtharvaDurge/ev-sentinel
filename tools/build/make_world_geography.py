from pathlib import Path
import requests, json,math,sys, argparse
from shapely.geometry import shape,box,LineString
from shapely import make_valid
from make_basemap import district_name
ROOT=Path(__file__).resolve().parents[2]
BASE='https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/'
R=6378137

def get(name,cache):
    p=cache/(name+'.geojson')
    if not p.exists():
        print('Downloading',name,flush=True)
        r=requests.get(BASE+name+'.geojson',timeout=(15,120));r.raise_for_status();p.write_bytes(r.content)
    return json.loads(p.read_text(encoding='utf8'))['features']

def merc(lon,lat):
    return R*math.radians(lon),R*math.log(math.tan(math.pi/4+math.radians(max(-85.05112878,min(85.05112878,lat)))/2))

def run(source):
    cache=ROOT/'tools/build/world_cache';cache.mkdir(exist_ok=True)
    m=json.loads((source/'app/basemap/basemap.json').read_text(encoding='utf8'));l,b,r,t=m['extent_m'];w=m['width'];h=m['height']
    def xy(lon,lat):
        x,y=merc(lon,lat);return [(x-l)*w/(r-l),(t-y)*h/(t-b)]
    def path(g):
        if g.is_empty:return ''
        if g.geom_type=='Polygon':
            return ''.join('M'+'L'.join(f'{x:.1f},{y:.1f}' for x,y in (xy(*v[:2]) for v in ring.coords))+'Z' for ring in [g.exterior,*g.interiors])
        return ''.join(path(p) for p in getattr(g,'geoms',[]))
    def boundaries(fs,region,tol):
        out=[]
        for f in fs:
            g=shape(f['geometry']);g=make_valid(g) if not g.is_valid else g
            if not g.intersects(region):continue
            g=g.intersection(region).simplify(tol,preserve_topology=True);p=path(g)
            if p:out.append(p)
        return out
    world=get('ne_50m_admin_0_countries',cache)
    region=get('ne_10m_admin_0_countries',cache)
    cities=get('ne_10m_populated_places',cache)
    # Keep exact district label nodes from the user's already-downloaded OSM data.
    districts={};roads={}
    for p in (source/'tools/build/osm_cache').glob('*.json'):
        for e in json.loads(p.read_text(encoding='utf8')).get('elements',[]):
            tag=e.get('tags',{});name=district_name(tag)
            if name and e['type']=='node':districts[name]=[name,e['lon'],e['lat']]
            if e['type']=='way' and tag.get('highway') and e.get('geometry'):
                name=tag.get('name:en') or tag.get('name');coords=[(q['lon'],q['lat']) for q in e['geometry'] if q and 'lon' in q]
                if not name or len(coords)<2:continue
                g=LineString(coords).intersection(box(*m['bbox']))
                if g.is_empty:continue
                if g.geom_type=='MultiLineString':g=max(g.geoms,key=lambda x:x.length)
                if g.geom_type!='LineString' or g.length<.001:continue
                pt=g.interpolate(.5,normalized=True);priority={'motorway':0,'trunk':1,'primary':2,'secondary':3,'tertiary':4}.get(tag['highway'],5)
                key=(name,round(pt.x/.017),round(pt.y/.017));item=(priority,-g.length,name,round(pt.x,6),round(pt.y,6))
                if key not in roads or item<roads[key]:roads[key]=item
    assert len(districts)==10, districts
    road_labels=[[n,x,y,rank] for rank,_,n,x,y in sorted(roads.values())[:4800]]
    countries=[]
    for f in world:
        p=f['properties'];x,y=p.get('LABEL_X'),p.get('LABEL_Y');name=p.get('NAME') or p.get('NAME_EN');rank=p.get('LABELRANK',7)
        if x is not None and y is not None and name and abs(float(y))<=85:countries.append([name,float(x),float(y),rank,p.get('POP_EST',0)])
    places=[]
    for f in cities:
        p=f['properties'];x,y=f['geometry']['coordinates'];name=p.get('NAME_EN') or p.get('NAME');rank=p.get('SCALERANK',10);pop=p.get('POP_MAX',0)
        if name and (rank<=3 or 95<=x<=135 and 5<=y<=45 and rank<=7):places.append([name,x,y,rank,pop])
    obj=dict(source='Natural Earth 5.x (public domain); OSM district and road labels from cached Overpass geometry',world=boundaries(world,box(-180,-85.05112878,180,85.05112878),.027),region=boundaries(region,box(100,10,130,35),.0012),countries=countries,cities=places,districts=list(districts.values()),roads=road_labels)
    dst=ROOT/'app/js/world-geography.js';dst.write_text('window.EV_GEOGRAPHY='+json.dumps(obj,ensure_ascii=True,separators=(',',':'))+';\n',encoding='utf8');print('World geography',len(obj['world']),'countries; region',len(obj['region']),'features; labels:',len(countries),len(places),len(districts),len(road_labels),'bytes',dst.stat().st_size,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source-project',type=Path,default=ROOT);args=p.parse_args();run(args.source_project)
