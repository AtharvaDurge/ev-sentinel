"""Build offline directed topology from cached OSM ways (no coordinate-only joins)."""
import argparse,base64,json,math,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
R=6378137;Q=32
CLASSES={'motorway','trunk','primary','secondary','tertiary'}
def publish(meta,elements,output):
    l,bottom,r,t=meta['extent_m']; w,h=meta['width'],meta['height']
    def xy(p):
        x=R*math.radians(p['lon']);y=R*math.log(math.tan(math.pi/4+math.radians(p['lat'])/2))
        return (round(Q*w*(x-l)/(r-l)),round(Q*h*(t-y)/(t-bottom)))
    ways={}
    for e in elements:
        tags=e.get('tags',{})
        if e.get('type')!='way' or tags.get('highway','').removesuffix('_link') not in CLASSES:continue
        if any(tags.get(k) in ('no','private') for k in ('access','vehicle','motor_vehicle','motorcar')):continue
        if len(e.get('nodes',[]))!=len(e.get('geometry',[])):continue
        if len(e.get('nodes',[]))>len(ways.get(e['id'],{}).get('nodes',[])):ways[e['id']]=e
    ids={};coords=[];edges={};access={};road_groups={};group_ids={}
    def register(node,pt):
        if node not in ids:ids[node]=len(coords);coords.append(pt)
        return ids[node]
    for e in ways.values():
        tags=e['tags']
        # Match opposite carriageways only on the same named/ref road and grade.
        name=(tags.get('name') or tags.get('name:en') or tags.get('ref') or '').strip().casefold()
        key=(name,tags.get('highway',''),tags.get('layer','0'),tags.get('bridge','no'),tags.get('tunnel','no'))
        group=group_ids.setdefault(key,len(group_ids)+1) if name else 0
        one=tags.get('oneway:motorcar',tags.get('oneway:motor_vehicle',tags.get('oneway',''))).lower()
        direction=2 if one=='-1' else 1 if one in ('yes','true','1') or (one not in ('no','false','0') and (tags.get('junction')=='roundabout' or tags.get('highway') in ('motorway','motorway_link'))) else 3
        for na,nb,pa,pb in zip(e['nodes'],e['nodes'][1:],e['geometry'],e['geometry'][1:]):
            if not pa or not pb or na==nb:continue
            a,b=xy(pa),xy(pb)
            if a==b or not all(0<=x<=w*Q and 0<=y<=h*Q for x,y in (a,b)):continue
            ia,ib=register(na,a),register(nb,b)
            if ia>ib:ia,ib=ib,ia;direction2=((direction&1)<<1)|((direction&2)>>1)
            else:direction2=direction
            edges[ia,ib]=edges.get((ia,ib),0)|direction2
            access[ia,ib]=max(access.get((ia,ib),0),int(tags.get('highway','').removesuffix('_link') not in ('motorway','trunk')))
            road_groups[ia,ib]=group if (ia,ib) not in road_groups or road_groups[ia,ib]==group else 0
    pack=lambda fmt,rows:base64.b64encode(b''.join(struct.pack(fmt,*row) for row in rows)).decode()
    data={'projection':'EPSG:3857','extent_m':meta['extent_m'],'width':w,'height':h,'q':Q,'node_count':len(coords),'edge_count':len(edges),
          'nodes':pack('<2H',coords),'edges':pack('<2I',(e for e in edges)),'directions':base64.b64encode(bytes(edges.values())).decode(),'access':base64.b64encode(bytes(access[e] for e in edges)).decode(),'road_groups':pack('<I',((road_groups[e],) for e in edges)),
          'source':'OpenStreetMap contributors, cached ways; major and tertiary roads; one-way and basic access tags'}
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text('window.EV_ROUTING_DATA='+json.dumps(data,separators=(',',':'))+';\n',encoding='utf8')
    print('Routing graph:',len(coords),'nodes;',len(edges),'segments;',output.stat().st_size,'bytes')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--cache',type=Path,default=ROOT/'build/osm_cache');args=p.parse_args()
    def elements():
        for f in sorted(args.cache.glob('*.json')):
            obj=json.loads(f.read_text(encoding='utf8'))
            if not obj.get('remark'):yield from obj.get('elements',[])
    meta=json.loads((ROOT/'app/basemap/basemap.json').read_text(encoding='utf8'))
    publish(meta,elements(),ROOT/'app/js/routing-graph.js')

