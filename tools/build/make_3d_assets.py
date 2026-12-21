"""Build offline 3D assets from the existing EV Sentinel OSM and Copernicus caches.
No browser fetch or external CDN. Optional cached building ways can be provided.
"""
from pathlib import Path
import argparse,base64,io,json,math,time,urllib.parse,urllib.request
from PIL import Image
import numpy as np
from terrain import make_grid
ROOT=Path(__file__).resolve().parents[2]
def build(root,dem_cache,osm_cache):
    meta=json.loads((root/'app/basemap/basemap.json').read_text(encoding='utf8'))
    if meta['projection']!='EPSG:3857':raise ValueError('Expected Web Mercator basemap.')
    paths=sorted(dem_cache.glob('*.tif'))
    if not paths:raise FileNotFoundError('No cached Copernicus DEM GeoTIFFs. Build the basemap with terrain first.')
    dem,tf=make_grid(paths,meta,256)
    valid=np.isfinite(dem)&(dem>-1000)&(dem<9000)
    if valid.mean()<.98:raise ValueError(f'Insufficient DEM coverage: {valid.mean():.1%}')
    values=np.round(np.where(valid,np.maximum(0,dem),0)).astype('<i2')
    tex={}
    for pal in ('day','night'):
        layers=['water','land','parks','terrain','roads_major','roads_minor']
        out=None
        for layer in layers:
            with Image.open(root/'app/basemap'/f'{pal}_detail_{layer}.png') as im:
                im=im.convert('RGBA')
                if out is None:out=im
                else:out.alpha_composite(im.resize(out.size,Image.Resampling.LANCZOS))
        buf=io.BytesIO();out.convert('RGB').save(buf,format='JPEG',quality=91,optimize=True)
        tex[pal]='data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()
    # Cached genuine OSM building polygon rings only. Missing heights are explicitly estimated.
    l,b,r,t=meta['extent_m'];R=6378137
    def project(p):
        x=R*math.radians(p['lon']);y=R*math.log(math.tan(math.pi/4+math.radians(p['lat'])/2))
        return [(x-l)*meta['width']/(r-l),(t-y)*meta['height']/(t-b)]
    buildings={}
    for f in sorted(osm_cache.glob('*.json')):
        try:els=json.loads(f.read_text(encoding='utf8')).get('elements',[])
        except (ValueError,OSError):continue
        for e in els:
            tags=e.get('tags',{});geom=e.get('geometry',[])
            if e.get('type')!='way' or tags.get('building','no') in ('no','roof') or len(geom)<4 or not all(geom):continue
            if geom[0]!=geom[-1]:continue
            pts=[project(p) for p in geom[:-1]]
            if not all(0<=x<=meta['width'] and 0<=y<=meta['height'] for x,y in pts):continue
            area=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(pts,pts[1:]+pts[:1])))/2
            if area<.015:continue
            try:height=float(str(tags.get('height','')).replace(' m',''));measured=True
            except ValueError:
                try:height=float(tags.get('building:levels',3))*3.2
                except ValueError:height=9.6
                measured=False
            if 0<height<700:buildings[e['id']]=[area,round(height,1),measured,[[round(x,3),round(y,3)] for x,y in pts]]
    # Limit footprint count to keep a city-wide scene responsive, largest first.
    footprint=sorted(buildings.values(),key=lambda x:-x[0])[:8000]
    data={'meta':{'projection':meta['projection'],'extent_m':meta['extent_m'],'width':meta['width'],'height':meta['height']},
          'grid':{'cols':values.shape[1],'rows':values.shape[0],'heights':base64.b64encode(values.tobytes()).decode(),'min_m':int(values.min()),'max_m':int(values.max()),'valid_fraction':float(valid.mean())},
          'textures':tex,'buildings':[[h,measured,pts] for _,h,measured,pts in footprint],
          'source':'Copernicus DEM cached GeoTIFFs; OpenStreetMap cached basemap and optional building ways'}
    p=root/'app/js/terrain3d-data.js';p.write_text('window.EV_3D_ASSETS='+json.dumps(data,separators=(',',':'))+';\n',encoding='utf8')
    report={'grid':[values.shape[1],values.shape[0]],'elevation_m':[int(values.min()),int(values.max())],'coverage':float(valid.mean()),'building_footprints':len(footprint),'asset_bytes':p.stat().st_size}
    (root/'tools/build/terrain3d_results.json').write_text(json.dumps(report,indent=2),encoding='utf8');print(report)
def fetch_buildings(root, cache, endpoint, tile):
    """Optional online build only; cache successful tiles and split failed tiles."""
    cache.mkdir(parents=True,exist_ok=True)
    w,s,e,n=json.loads((root/'app/basemap/basemap.json').read_text(encoding='utf8'))['bbox']
    def fetch(w,s,e,n,depth=0):
        key='buildings_'+('_'.join(f'{x:.5f}' for x in (w,s,e,n)))+'.json'
        path=cache/key
        if path.exists():
            try:
                if isinstance(json.loads(path.read_text(encoding='utf8')).get('elements'),list):return
            except (ValueError,OSError):pass
        query=f'[out:json][timeout:90];way["building"]({s},{w},{n},{e});out geom;'
        for attempt in range(2):
            try:
                print(f'Building tile {key}, attempt {attempt+1}',flush=True)
                req=urllib.request.Request(endpoint,data=urllib.parse.urlencode({'data':query}).encode(),headers={'User-Agent':'EV-Sentinel offline research map builder'})
                with urllib.request.urlopen(req,timeout=130) as response:data=json.load(response)
                if 'remark' in data or not isinstance(data.get('elements'),list):raise ValueError(data.get('remark','Unexpected response'))
                temp=path.with_suffix('.tmp');temp.write_text(json.dumps(data,separators=(',',':')),encoding='utf8');temp.replace(path)
                time.sleep(2);return
            except (OSError,ValueError) as exc:
                print(f'  {exc}',flush=True);time.sleep(5*(attempt+1))
        if depth>=2:
            print('  Tile unavailable; retaining previously cached building coverage.',flush=True);return
        m=(w+e)/2;k=(s+n)/2
        for box in [(w,s,m,k),(m,s,e,k),(w,k,m,n),(m,k,e,n)]:fetch(*box,depth+1)
    cols=math.ceil((e-w)/tile);rows=math.ceil((n-s)/tile)
    for i in range(cols):
        for j in range(rows):fetch(w+(e-w)*i/cols,s+(n-s)*j/rows,w+(e-w)*(i+1)/cols,s+(n-s)*(j+1)/rows)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dem-cache',type=Path,default=ROOT/'tools/build/dem_cache')
    p.add_argument('--osm-cache',type=Path,default=ROOT/'tools/build/osm_cache')
    p.add_argument('--fetch-buildings',action='store_true',help='Optional online download of OSM building ways; cached and resumable')
    p.add_argument('--endpoint',default='https://overpass-api.de/api/interpreter')
    p.add_argument('--tile',type=float,default=.08)
    a=p.parse_args()
    if a.tile<=0:p.error('--tile must be positive')
    if a.fetch_buildings:fetch_buildings(ROOT,a.osm_cache,a.endpoint,a.tile)
    build(ROOT,a.dem_cache,a.osm_cache)
