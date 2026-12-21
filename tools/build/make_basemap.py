"""Build a local Shenzhen basemap from OpenStreetMap (Overpass), never model data.

Run: python -m pip install requests shapely
     python tools/build/make_basemap.py
Cache is resumable. Publication is atomic at the manifest level; failed requests
do not replace the working map. All vectors use the same EPSG:3857 affine.
"""
from __future__ import annotations
import argparse, datetime, hashlib, html, json, math, os, random, shutil, sys, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
APP=ROOT/'app'; OUT=APP/'basemap'; CACHE=ROOT/'tools/build/osm_cache'
R=6378137.0
ENDPOINT='https://overpass-api.de/api/interpreter'
DISTRICTS={'福田区':'Futian','罗湖区':'Luohu','南山区':'Nanshan','宝安区':"Bao'an",'龙岗区':'Longgang','龙华区':'Longhua','盐田区':'Yantian','坪山区':'Pingshan','光明区':'Guangming','大鹏新区':'Dapeng'}
NAMES=list(DISTRICTS.values())
# Original illustrated cartography: muted sage hills, blue-grey urban areas,
# turquoise coast, pale road hierarchy. All outlines come from OSM.
PALETTES={
 'day':dict(water='#5394a6',land='#a7bca8',sand='#d5d5b0',built='#b6c1ca',park='#89a98a',river='#73a7b3',major='#f2f4e9',casing='#aab7b1',minor='#e4ece5',rail='#81968f',district='#9aaea4',text='#ecf2e8',roadtext='#627b79',halo='#6d8980',building='#abbac4'),
 'night':dict(water='#122b40',land='#2e4745',sand='#657263',built='#3a4956',park='#355647',river='#26465a',major='#91a8a2',casing='#384f51',minor='#627d78',rail='#677c7a',district='#556e69',text='#c0d0c6',roadtext='#a6b8b5',halo='#263e3d',building='#414f5a')}
LAYERS=['water','land','parks','roads_major','roads_minor','labels']
def merc(lon,lat):
    return R*math.radians(lon),R*math.log(math.tan(math.pi/4+math.radians(max(-85.05112878,min(85.05112878,lat)))/2))
def bounds(zones):
    a,b=min(z['longitude'] for z in zones),max(z['longitude'] for z in zones)
    c,d=min(z['latitude'] for z in zones),max(z['latitude'] for z in zones)
    return [a-(b-a)*.05,c-(d-c)*.05,b+(b-a)*.05,d+(d-c)*.05]
def metadata(zones):
    w,s,e,n=bounds(zones);x0,y0=merc(w,s);x1,y1=merc(e,n)
    width=1600;height=width*(y1-y0)/(x1-x0)
    return dict(available=True,bbox=[w,s,e,n],projection='EPSG:3857',earth_radius_m=R,
                extent_m=[x0,y0,x1,y1],width=width,height=height,layer_order=LAYERS,
                palettes=['day','night'],detail_threshold=2.2,source='OpenStreetMap contributors',attribution='© OpenStreetMap contributors')
def xy(meta,lon,lat):
    x,y=merc(lon,lat);l,b,r,t=meta['extent_m'];return ((x-l)*meta['width']/(r-l),(t-y)*meta['height']/(t-b))
def tile_boxes(box,step):
    w,s,e,n=box
    nx=max(1,math.ceil((e-w)/step));ny=max(1,math.ceil((n-s)/step))
    for j in range(ny):
        for i in range(nx):yield (w+(e-w)*i/nx,s+(n-s)*j/ny,w+(e-w)*(i+1)/nx,s+(n-s)*(j+1)/ny)
def query(b,buildings=False):
    w,s,e,n=b;bb=f'({s:.7f},{w:.7f},{n:.7f},{e:.7f})'
    filters=['["natural"="coastline"]','["natural"~"^(water|wood|wetland|bay)$"]','["waterway"~"^(river|canal|riverbank)$"]','["landuse"~"^(forest|grass|meadow|recreation_ground|village_green|residential|commercial|industrial|retail)$"]','["leisure"~"^(park|garden|nature_reserve|golf_course)$"]','["highway"~"^(motorway|trunk|primary|secondary|tertiary)(_link)?$"]','["railway"~"^(rail|subway|light_rail)$"]']
    poly=filters[1:5]
    district='^(福田区|罗湖区|南山区|宝安区|龙岗区|龙华区|盐田区|坪山区|光明区|大鹏新区)$'
    parts=[f'way{f}{bb};' for f in filters]+[f'relation{f}{bb};' for f in poly]
    parts += [f'relation["boundary"="administrative"]["name"~"{district}"]{bb};',f'node["place"]["name"~"{district}"]{bb};']
    if buildings:parts.append(f'way["building"]{bb};')
    return '[out:json][timeout:100][maxsize:134217728];('+''.join(parts)+');out geom;'
def split_box(box):
    w,s,e,n=box
    if (e-w)*math.cos(math.radians((s+n)/2))>n-s:
        m=(w+e)/2;return [(w,s,m,n),(m,s,e,n)]
    m=(s+n)/2;return [(w,s,e,m),(w,m,e,n)]
def cached_elements(box,args,depth=0):
    key=hashlib.sha256(query(box,args.buildings).encode()).hexdigest()[:24]
    p=CACHE/(key+'.json')
    if p.exists():
        try:
            data=json.loads(p.read_text(encoding='utf8'))
            if not data.get('remark') and isinstance(data.get('elements'),list):return data['elements']
        except (OSError,ValueError):pass
    if depth<args.split_depth:
        # Older builds cache successful children without a parent marker.
        parts=[cached_elements(b,args,depth+1) for b in split_box(box)]
        if all(p is not None for p in parts):return [e for part in parts for e in part]
    return None
def fetch_tile(box,args,depth=0):
    import requests
    q=query(box,args.buildings)
    key=hashlib.sha256(q.encode()).hexdigest()[:24];p=CACHE/(key+'.json')
    cached=cached_elements(box,args,depth)
    if cached is not None:return cached
    if args.cache_only:raise RuntimeError(f'Missing OSM cache for {box}. Resume online with the same --tile value.')
    last=None
    for attempt in range(3):
        try:
            time.sleep(args.delay if attempt==0 else min(60,4*2**attempt+random.random()))
            print('Overpass tile',tuple(round(v,4) for v in box),'attempt',attempt+1,flush=True)
            response=requests.post(args.endpoint,data={'data':q},headers={'User-Agent':'EV-Sentinel-offline-educational-basemap/1.0','Accept':'application/json'},timeout=(20,130))
            if response.status_code in (400,401,403,406):raise PermissionError(f'Overpass HTTP {response.status_code}: {response.text[:160]}')
            if response.status_code==429:
                wait=response.headers.get('Retry-After','')
                if wait.isdigit():time.sleep(min(180,int(wait)))
                raise RuntimeError('Overpass rate limited (429)')
            response.raise_for_status()
            try:data=response.json()
            except ValueError as exc:
                raise RuntimeError('Overpass returned non-JSON (HTTP '+str(response.status_code)+', '+response.headers.get('Content-Type','unknown')+'). Retrying.') from exc
            if data.get('remark') or 'elements' not in data:raise RuntimeError(str(data.get('remark','Incomplete response')))
            tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(data,separators=(',',':')),encoding='utf8');tmp.replace(p);return data['elements']
        except PermissionError:raise
        except (requests.RequestException,ValueError,RuntimeError) as exc:last=exc;print('  ',str(exc)[:220],flush=True)
    if depth>=args.split_depth:raise RuntimeError(f'Tile failed after subdivision: {box}: {last}')
    return [f for sub in split_box(box) for f in fetch_tile(sub,args,depth+1)]
def district_name(tags):
    name=tags.get('name:en','').replace(' New District','').replace(' District','')
    if name in NAMES:return name
    return DISTRICTS.get(tags.get('name'))
def collect(elements,meta):
    from shapely.geometry import LineString,Polygon,Point,box
    from shapely.ops import unary_union,polygonize
    from shapely import make_valid
    extent=box(*meta['extent_m'])
    result={k:[] for k in ['coast','water','park','built','major','minor','rail','waterline','district','district_labels','road_labels','building']}
    def line(geometry):
        points=[merc(p['lon'],p['lat']) for p in geometry if p and 'lon'in p]
        return LineString(points) if len(points)>1 else None
    def polys(lines):
        return list(polygonize(unary_union(lines))) if lines else []
    def safe(g):
        if g is None or g.is_empty:return None
        try:g=make_valid(g).intersection(extent)
        except Exception:return None
        return g if not g.is_empty else None
    def record(k,g,t=None):
        g=safe(g)
        if g is not None:result[k].append((g,t or {}))
    for item in elements:
        tags=item.get('tags',{});typ=item['type'];name=district_name(tags)
        if typ=='node':
            if name:record('district_labels',Point(merc(item['lon'],item['lat'])),{'label':name})
            continue
        if typ=='way':
            g=line(item.get('geometry',[]))
            if g is None:continue
            if tags.get('natural')=='coastline':
                # Keep original orientation and complete way, clip only later.
                result['coast'].append((g,tags));continue
            highway=tags.get('highway','')
            if highway:
                k='minor' if highway.startswith('tertiary') else 'major';record(k,g,tags)
                if tags.get('name') or tags.get('name:en'):record('road_labels',g,tags)
                continue
            if tags.get('railway'):record('rail',g,tags);continue
            if tags.get('waterway') in ('river','canal') and not g.is_ring:record('waterline',g,tags);continue
            if not g.is_ring:continue
            geom=Polygon(g)
        elif typ=='relation':
            outer=[];inner=[]
            for member in item.get('members',[]):
                ln=line(member.get('geometry',[])) if member.get('geometry') else None
                if ln is not None:(inner if member.get('role')=='inner' else outer).append(ln)
            pg=polys(outer)
            if not pg:continue
            geom=unary_union(pg)
            if inner:
                holes=polys(inner)
                if holes:geom=geom.difference(unary_union(holes))
        else:continue
        if name and tags.get('boundary')=='administrative':
            clipped=safe(geom)
            if clipped is not None:
                record('district',geom.boundary,tags);record('district_labels',clipped.representative_point(),{'label':name})
        natural=tags.get('natural');land=tags.get('landuse');leisure=tags.get('leisure')
        if natural in ('water','bay','wetland') or tags.get('waterway')=='riverbank':record('water',geom,tags)
        elif natural=='wood' or land in ('forest','grass','meadow','recreation_ground','village_green') or leisure:record('park',geom,tags)
        elif land in ('residential','commercial','industrial','retail'):record('built',geom,tags)
        elif tags.get('building'):record('building',geom,tags)
    return result
def land_faces(features,meta):
    """Polygonize coastline + box; OSM coastline direction puts land on the left.
    Clip first, then classify each closed face using nearest directed segment.
    Reject an open coastline that does not divide the box rather than fake land.
    """
    from shapely.geometry import LineString,box
    from shapely.ops import unary_union,polygonize
    from shapely.strtree import STRtree
    extent=box(*meta['extent_m'])
    lines=[];segs=[]
    for line,_ in features['coast']:
        cl=line.intersection(extent)
        if cl.is_empty:continue
        lines.append(cl)
        p=list(line.coords)
        segs.extend(LineString([a,b]) for a,b in zip(p,p[1:]) if a!=b)
    if not lines or not segs:raise RuntimeError('No usable OSM coastline in Shenzhen bbox; map not published.')
    faces=list(polygonize(unary_union([extent.boundary,*lines])))
    if len(faces)<2:raise RuntimeError('Coastline did not form usable land/water faces; keep fallback and inspect cache.')
    tree=STRtree(segs);land=[]
    for f in faces:
        p=f.representative_point();seg=segs[int(tree.nearest(p))];a,b=list(seg.coords)
        cross=(b[0]-a[0])*(p.y-a[1])-(b[1]-a[1])*(p.x-a[0])
        if cross>0:land.append(f)
    if not land or len(land)==len(faces):raise RuntimeError('Coastline classification returned no mixed land and water; not publishing.')
    return unary_union(land)
def render(meta,features,land,out,tol_factor=1,buildings=False):
    from shapely.geometry import box
    from shapely.ops import unary_union
    from shapely.geometry.base import BaseGeometry
    l,b,r,t=meta['extent_m'];w,h=meta['width'],meta['height'];extent=box(l,b,r,t)
    def pp(a):return f'{(a[0]-l)*w/(r-l):.2f},{(t-a[1])*h/(t-b):.2f}'
    def geometry_path(g):
        if g.is_empty:return ''
        kind=g.geom_type
        if kind=='Polygon':
            return ' '.join('M'+'L'.join(pp(p) for p in ring.coords)+'Z' for ring in [g.exterior,*g.interiors])
        if kind in ('LineString','LinearRing'):return 'M'+'L'.join(pp(p) for p in g.coords)
        if hasattr(g,'geoms'):return ' '.join(geometry_path(x) for x in g.geoms)
        return ''
    def union_group(k):
        return unary_union([g for g,_ in features[k]]) if features[k] else None
    waters,parks,built=map(union_group,['water','park','built'])
    if built is not None:built=built.intersection(land)
    if parks is not None:parks=parks.intersection(land)
    def area(g,tolerance,col,extras=''):
        if g is None:return ''
        d=geometry_path(g.simplify(tolerance,preserve_topology=True))
        return f'<path d="{d}" fill="{col}" fill-rule="evenodd" {extras}/>' if d else ''
    def strokes(group,tolerance,color,width,dash='',kind=None):
        paths=[]
        for g,tags in group:
            if kind is not None and tags.get('highway','').split('_')[0]!=kind:continue
            d=geometry_path(g.simplify(tolerance,preserve_topology=False))
            if d:paths.append(d)
        return f'<path d="{" ".join(paths)}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round" {dash}/>' if paths else ''
    def label(p,name,color,halo,size):
        x,y=pp(p.coords[0]).split(',')
        return f'<text x="{x}" y="{y}" text-anchor="middle" font-family="Arial,sans-serif" font-weight="700" font-size="{size}" fill="{color}" stroke="{halo}" stroke-width="1.8" paint-order="stroke">{html.escape(name)}</text>'
    for palette,P in PALETTES.items():
        for level in ('overview','detail'):
            tol=(22 if level=='overview' else 5)*tol_factor
            contents={key:'' for key in LAYERS}
            contents['water']=f'<rect width="{w}" height="{h}" fill="{P["water"]}"/>'
            contents['land']=area(land,tol,P['land'])
            contents['land']+=strokes([(g.intersection(extent),{}) for g,_ in features['coast']],tol,P['sand'],1.25)
            contents['land']+=area(built,tol,P['built'])
            contents['parks']=area(parks,tol,P['park'])+area(waters,tol,P['water'])+strokes(features['waterline'],tol,P['river'],.8)
            for kind,width in [('secondary',.75),('primary',1.15),('trunk',1.6),('motorway',2.2)]:
                contents['roads_major']+=strokes(features['major'],tol,P['casing'],width+0.45,kind=kind)+strokes(features['major'],tol,P['major'],width,kind=kind)
            contents['roads_minor']=strokes(features['district'],tol,P['district'],.65,'stroke-dasharray="4 4"')+strokes(features['rail'],tol,P['rail'],.65,'stroke-dasharray="2 2"')
            if level=='detail':
                contents['roads_minor']+=strokes(features['minor'],tol,P['minor'],.46)
                if buildings:contents['roads_minor']+=area(union_group('building'),tol,P['building'])
            if level=='overview':
                seen=set()
                for g,tag in sorted(features['district_labels'],key=lambda v:v[1]['label']):
                    name=tag['label']
                    if name not in seen:
                        contents['labels']+=label(g,name,P['text'],P['halo'],13);seen.add(name)
            else:
                # Sparse names from OSM only. Collision suppression in projected pixels.
                used=[];seen=set()
                for g,tag in sorted(features['road_labels'],key=lambda v:-v[0].length):
                    name=tag.get('name:en') or tag.get('name')
                    if not name or name in seen or g.length<1800:continue
                    p=g.representative_point() if g.geom_type!='LineString' else g.interpolate(.5,normalized=True)
                    x,y=map(float,pp(p.coords[0]).split(','))
                    if any(math.hypot(x-a,y-b)<50 for a,b in used):continue
                    used.append((x,y));seen.add(name);contents['labels']+=label(p,name,P['roadtext'],P['halo'],5.5)
                    if len(used)>=140:break
            for k,v in contents.items():
                path=out/f'{palette}_{level}_{k}.svg'
                path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h:.6f}" viewBox="0 0 {w} {h:.6f}">{v}</svg>',encoding='utf8')
def run(args):
    import shapely
    zones=json.loads((APP/'data/zones.json').read_text(encoding='utf8'));meta=metadata(zones)
    CACHE.mkdir(parents=True,exist_ok=True)
    elements={}
    for tile in tile_boxes(meta['bbox'],args.tile):
        for e in fetch_tile(tile,args):elements[e['type'],e['id']]=e
    features=collect(elements.values(),meta);land=land_faces(features,meta)
    print('Features:',{k:len(v) for k,v in features.items()})
    staging=ROOT/'tools/build/basemap_staging';staging.mkdir(exist_ok=True)
    from terrain import build_terrain,NOTICE,DISCLAIMER,SOURCE,LICENSE
    terrain=build_terrain(meta,features,land,staging,ROOT/'tools/build/dem_cache',args.no_terrain)
    terrain_files=terrain.get('files',[])
    # All filenames are deterministic; only publish after every layer fits budget.
    for tolerance in (1,1.7,2.7,4.5):
        render(meta,features,land,staging,tolerance,args.buildings and tolerance==1)
        size=sum(p.stat().st_size for p in staging.glob('*.svg'))+sum((staging/f).stat().st_size for f in terrain_files)
        if size<=15_000_000:break
    else:
        # A strictly optional overlay must never block a valid OSM map.
        if terrain_files:
            terrain={'available':False,'reason':'15 MB total layer budget'}
            terrain_files=[]
            size=sum(p.stat().st_size for p in staging.glob('*.svg'))
        if size>15_000_000:raise RuntimeError('Layer budget exceeded 15 MB; try without --buildings.')
    meta.update(style='Illustrated Shenzhen / original OSM terrain cartography v2',terrain=terrain,generated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),endpoints=[args.endpoint],tolerance_factor=tolerance,layer_bytes=size,feature_counts={k:len(v) for k,v in features.items()},
        district_names=sorted({t['label'] for _,t in features['district_labels']}),alignment_checks=[dict(zone=z['id'],longitude=z['longitude'],latitude=z['latitude'],pixel=list(xy(meta,z['longitude'],z['latitude']))) for z in [zones[i] for i in (0,len(zones)//4,len(zones)//2,3*len(zones)//4,len(zones)-1)]])
    if terrain.get('available'):meta['layer_order']=['water','land','parks','terrain','roads_major','roads_minor','labels']
    OUT.mkdir(exist_ok=True)
    for p in staging.glob('*.svg'):shutil.copy2(p,OUT/p.name)
    for f in terrain_files:shutil.copy2(staging/f,OUT/f)
    for pal in PALETTES:
        for level in ('overview','detail'):
            f=f'{pal}_{level}_terrain.png'
            if f not in terrain_files:(OUT/f).unlink(missing_ok=True)
    credits='© OpenStreetMap contributors. https://www.openstreetmap.org/copyright\n'
    if terrain.get('available'):
        credits+='\n'+NOTICE+'\n'+DISCLAIMER+'\nSource: '+SOURCE+'\nLicense: '+LICENSE+'\n'
    (OUT/'CREDITS.txt').write_text(credits,encoding='utf8')
    (OUT/'basemap.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
    p=APP/'js/basemap-manifest.js';temp=p.with_suffix('.tmp')
    temp.write_text('window.EV_BASEMAP='+json.dumps(meta,ensure_ascii=True,separators=(',',':'))+';\n',encoding='utf8');temp.replace(p)
    from make_road_index import publish
    publish(meta,elements.values(),APP/'js/road-geometry.js')
    from make_routing_graph import publish as publish_routing
    publish_routing(meta,elements.values(),APP/'js/routing-graph.js')
    print(f'Published {size/1e6:.2f} MB in {OUT}. District labels: {meta["district_names"]}')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--endpoint',default=ENDPOINT);p.add_argument('--tile',type=float,default=.19)
    p.add_argument('--delay',type=float,default=2);p.add_argument('--split-depth',type=int,default=3)
    p.add_argument('--cache-only',action='store_true',help='Use existing OSM cache only (terrain may still download).')
    p.add_argument('--no-terrain',action='store_true',help='OSM-only map; skip optional Copernicus elevation download.')
    p.add_argument('--buildings',action='store_true',help='Optional, increases download and render cost.')
    a=p.parse_args()
    if not 0<a.tile<=.5 or a.delay<0 or a.split_depth<0:p.error('Invalid tile/delay/split-depth.')
    try:run(a)
    except Exception as e:print('Basemap not published:',e,file=sys.stderr);sys.exit(1)
