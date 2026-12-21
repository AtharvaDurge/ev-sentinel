"""Export grade-separated road display metadata for the exact existing routing graph.
No network, graph writes, or new dependencies. Uses the same verified local PBF.
"""
import argparse,base64,json,math,struct,hashlib
from pathlib import Path
from read_pbf import load_road_elements
from make_routing_graph import drivable,blocked_node
ROOT=Path(__file__).resolve().parents[2]
def tag_level(tags):
    bridge=tags.get('bridge','no') not in ('no','false','0','')
    tunnel=tags.get('tunnel','no') not in ('no','false','0','')
    try: level=int(tags.get('layer','0'))
    except (ValueError,TypeError):level=0
    if not level:level=1 if bridge else -1 if tunnel else 0
    return max(-5,min(5,level))
def export(meta,elements,graph):
    Q=graph['q'];R=6378137;l,b,r,t=meta['extent_m'];w,h=meta['width'],meta['height']
    def xy(p):
        x=R*math.radians(p['lon']);y=R*math.log(math.tan(math.pi/4+math.radians(p['lat'])/2))
        return round(Q*w*(x-l)/(r-l)),round(Q*h*(t-y)/(t-b))
    ways={}
    for e in elements:
        if e.get('type')=='way' and drivable(e.get('tags',{})) and len(e.get('nodes',[]))==len(e.get('geometry',[])) and len(e.get('nodes',[]))>len(ways.get(e['id'],{}).get('nodes',[])):ways[e['id']]=e
    ids={};coords=[];edges={}; levels={};classes={}
    def reg(n,p):
        if n not in ids:ids[n]=len(coords);coords.append(p)
        return ids[n]
    for e in ways.values():
        tags=e['tags'];level=tag_level(tags);kind=tags['highway'].removesuffix('_link');major=int(kind in ('motorway','trunk','primary','secondary'));kindcode=2 if major else 1 if kind=='tertiary' else 0
        for na,nb,pa,pb in zip(e['nodes'],e['nodes'][1:],e['geometry'],e['geometry'][1:]):
            if not pa or not pb or na==nb:continue
            a,c=xy(pa),xy(pb)
            if a==c or not all(0<=x<=w*Q and 0<=y<=h*Q for x,y in (a,c)):continue
            edge=tuple(sorted((reg(na,a),reg(nb,c))))
            edges[edge]=None
            levels.setdefault(edge,set()).add(level)
            classes[edge]=max(kindcode,classes.get(edge,0))
    # Verify exact node and edge ordering. Never pair grades with a different graph.
    node_bytes=b''.join(struct.pack('<2H',*p) for p in coords)
    edge_bytes=b''.join(struct.pack('<2I',*e) for e in edges)
    if node_bytes!=base64.b64decode(graph['nodes']) or edge_bytes!=base64.b64decode(graph['edges']):
        raise RuntimeError('PBF and installed graph do not match exactly; use the same extract as the graph import.')
    adj=[set() for _ in coords]
    # Ambiguous duplicate way metadata is not used to invent a deck.
    lev={e:next(iter(v)) if len(v)==1 else 0 for e,v in levels.items()}
    for (a,c),v in lev.items():adj[a].add(v);adj[c].add(v)
    def node_level(n,v):
        return min(adj[n],key=lambda x:abs(x)) if adj[n] and all(x*v>=0 for x in adj[n]) else 0
    records=[];counts={}
    for i,(a,c) in enumerate(edges):
        v=lev[a,c]
        if not v:continue
        A,C=coords[a],coords[c]
        records.append([i,*A,*C,v,node_level(a,v),node_level(c,v),classes[a,c]])
        counts[str(v)]=counts.get(str(v),0)+1
    return {'version':1,'q':Q,'extent_m':meta['extent_m'],'width':w,'height':h,'node_count':len(coords),'edge_count':len(edges),'graph_sha256':hashlib.sha256(node_bytes+edge_bytes).hexdigest(),'records':records,'counts':counts,'note':'OSM layers and bridge/tunnel tags; schematic heights, not measured clearances.'}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--pbf',type=Path,default=ROOT/'tools/build/osm_cache/guangdong-latest.osm.pbf');a=p.parse_args()
    meta=json.loads((ROOT/'app/basemap/basemap.json').read_text(encoding='utf8'))
    raw=(ROOT/'app/js/routing-graph.js').read_text(encoding='utf8')
    graph=json.loads(raw.split('=',1)[1].strip().rstrip(';'))
    elements=load_road_elements(a.pbf,meta,drivable,blocked_node)
    data=export(meta,elements,graph);target=ROOT/'app/js/road-levels.js';tmp=target.with_suffix('.tmp')
    tmp.write_text('window.EV_ROAD_LEVELS='+json.dumps(data,separators=(',',':'))+';\n',encoding='utf8');tmp.replace(target)
    print('Grade-separated segments:',len(data['records']),data['counts'],flush=True)
if __name__=='__main__':main()
