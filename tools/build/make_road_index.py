"""Export a compact, offline road hit-test index from the original OSM ways.
No network required when the original Overpass cache is present.
"""
import argparse, base64, json, math, struct
from pathlib import Path
from make_routing_graph import drivable

ROOT=Path(__file__).resolve().parents[2]
R=6378137
Q=8
MAJOR={'motorway','trunk','primary','secondary'}
MINOR={'tertiary'}
LOCAL={'residential','unclassified','living_street','service'}

def make_index(meta, elements):
    l,b,r,t=meta['extent_m']
    w,h=meta['width'],meta['height']
    def xy(p):
        x=R*math.radians(p['lon']); y=R*math.log(math.tan(math.pi/4+math.radians(p['lat'])/2))
        return (w*(x-l)/(r-l), h*(t-y)/(t-b))
    def clip(a,c):
        dx=c[0]-a[0];dy=c[1]-a[1];u,v=0.,1.
        for p,q in [(-dx,a[0]),(dx,w-a[0]),(-dy,a[1]),(dy,h-a[1])]:
            if p==0:
                if q<0:return
            elif p<0:u=max(u,q/p)
            else:v=min(v,q/p)
            if u>v:return
        return tuple(round(z*Q) for z in (a[0]+u*dx,a[1]+u*dy,a[0]+v*dx,a[1]+v*dy))
    segments=[set(),set(),set()]
    for e in elements:
        if e.get('type')!='way':continue
        tags=e.get('tags',{});kind=tags.get('highway','').removesuffix('_link')
        if kind not in MAJOR|MINOR|LOCAL or not drivable(tags):continue
        geom=e.get('geometry',[])
        for a,c in zip(geom,geom[1:]):
            if not a or not c:continue
            seg=clip(xy(a),xy(c))
            if seg and seg[:2]!=seg[2:]:
                segments[2 if kind in LOCAL else int(kind in MINOR)].add(min(seg,seg[2:]+seg[:2]))
    return {'projection':'EPSG:3857','extent_m':meta['extent_m'],'width':w,'height':h,'quantization':Q,
            'source':'OpenStreetMap contributors (Overpass cached road geometry)','counts':[len(x) for x in segments],
            'segments':[base64.b64encode(b''.join(struct.pack('<4H',*s) for s in sorted(group))).decode('ascii') for group in segments]}
def publish(meta,elements,output):
    data=make_index(meta,elements)
    if not sum(data['counts']):raise ValueError('No road segments found')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text('window.EV_ROADS='+json.dumps(data,separators=(',',':'))+';\n',encoding='utf8')
    print('Road segments (major, minor, local):',data['counts'],'bytes:',output.stat().st_size)
    return data
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,default=ROOT/'tools/build/osm_cache')
    args=p.parse_args()
    meta=json.loads((ROOT/'app/basemap/basemap.json').read_text(encoding='utf8'))
    def ways():
        for f in sorted(args.cache.glob('*.json')):
            data=json.loads(f.read_text(encoding='utf8'))
            if not data.get('remark'):
                yield from data.get('elements',[])
    publish(meta,ways(),ROOT/'app/js/road-geometry.js')
