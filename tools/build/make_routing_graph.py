"""Build offline directed topology from cached OSM ways (no coordinate-only joins)."""
import argparse,base64,json,math,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
R=6378137;Q=32
CLASSES={'motorway','trunk','primary','secondary','tertiary','residential','unclassified','living_street','service'}
def motor_access(tags):
    # Most specific applicable motorcar tag overrides a generic one.
    return next((tags[k].lower() for k in ('motorcar','motor_vehicle','vehicle','access') if tags.get(k)), '')
def drivable(tags):
    return tags.get('highway','').removesuffix('_link') in CLASSES and motor_access(tags) not in {'no','private','delivery','customers','destination','agricultural','forestry','permit'} and tags.get('construction') is None
def blocked_node(tags):
    barrier=tags.get('barrier','')
    access=motor_access(tags)
    if access in {'yes','permissive','designated'}:return False
    return access in {'no','private','permit'} or barrier in {'bollard','block','bus_trap','cycle_barrier','fence','jersey_barrier','wall','swing_gate','lift_gate','gate'}
def publish(meta,elements,output):
    l,bottom,r,t=meta['extent_m']; w,h=meta['width'],meta['height']
    def xy(p):
        x=R*math.radians(p['lon']);y=R*math.log(math.tan(math.pi/4+math.radians(p['lat'])/2))
        return (round(Q*w*(x-l)/(r-l)),round(Q*h*(t-y)/(t-bottom)))
    ways={};restrictions={};barriers=set()
    for e in elements:
        tags=e.get('tags',{})
        if e.get('type')=='node' and blocked_node(tags):barriers.add(e['id']);continue
        if e.get('type')=='relation' and tags.get('type')=='restriction':
            restrictions[e['id']]=e;continue
        if e.get('type')!='way' or not drivable(tags):continue
        if len(e.get('nodes',[]))!=len(e.get('geometry',[])):continue
        if len(e.get('nodes',[]))>len(ways.get(e['id'],{}).get('nodes',[])):ways[e['id']]=e
    ids={};coords=[];edges={};access={};road_groups={};group_ids={};way_edges={}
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
            way_edges.setdefault(e['id'],set()).add((ia,ib))
            access[ia,ib]=max(access.get((ia,ib),0),int(tags.get('highway','').removesuffix('_link') not in ('motorway','trunk')))
            road_groups[ia,ib]=group if (ia,ib) not in road_groups or road_groups[ia,ib]==group else 0
    # Node-via OSM restrictions. Preserve original way and node IDs; no geometric joins.
    ordered_edges=list(edges);edge_ids={edge:i for i,edge in enumerate(ordered_edges)}
    outgoing={};incoming_by_node={}
    for (a,b),d in edges.items():
        i=edge_ids[a,b]
        if d&1:outgoing.setdefault(a,set()).add(i*2);incoming_by_node.setdefault(b,set()).add(i*2)
        if d&2:outgoing.setdefault(b,set()).add(i*2+1);incoming_by_node.setdefault(a,set()).add(i*2+1)
    forbidden=set();sequences=set();applied=0;via_applied=0;unsupported=0;conditional=0
    def arcs(way,via,incoming):
        result=set()
        for a,b in way_edges.get(way,()):
            i=edge_ids[a,b];d=edges[a,b]
            if (b if incoming else a)==via and d&1:result.add(i*2)
            if (a if incoming else b)==via and d&2:result.add(i*2+1)
        return result
    def arc_between(a,b):
        edge=(min(a,b),max(a,b));i=edge_ids.get(edge)
        if i is None:return None
        d=1 if a<b else 2
        return i*2+(d==2) if edges[edge]&d else None
    def via_paths(froms,viaways,tos):
        # Resolve ordered via ways using original shared node IDs only.
        chain=[froms[0],*viaways,tos[0]]
        if len(froms)!=1 or len(tos)!=1 or any(w not in ways for w in chain):return []
        junctions=[]
        for a,b in zip(chain,chain[1:]):
            shared=set(ways[a]['nodes'])&set(ways[b]['nodes'])
            if len(shared)!=1:return [] # ambiguous relation; do not invent connectivity
            j=ids.get(next(iter(shared)))
            if j is None:return []
            junctions.append(j)
        middle=[]
        for i,way in enumerate(viaways):
            nodes=[ids.get(v,-1) for v in ways[way]['nodes']]
            if nodes.count(junctions[i])!=1 or nodes.count(junctions[i+1])!=1:return []
            a,b=nodes.index(junctions[i]),nodes.index(junctions[i+1])
            selected=nodes[min(a,b):max(a,b)+1]
            if a>b:selected.reverse()
            if len(selected)<2 or -1 in selected:return []
            for u,v in zip(selected,selected[1:]):
                arc=arc_between(u,v)
                if arc is None:return []
                middle.append(arc)
        return [(a,*middle,b) for a in arcs(froms[0],junctions[0],True) for b in arcs(tos[0],junctions[-1],False)]
    for relation in restrictions.values():
        tags=relation.get('tags',{});value=tags.get('restriction:motorcar') or tags.get('restriction:motor_vehicle') or tags.get('restriction','')
        if any('conditional' in k for k in tags) or any(k in tags for k in ('day_on','day_off','hour_on','hour_off')):
            conditional+=1
            if not value:continue
        exceptions={x.strip() for x in tags.get('except','').replace(',',';').split(';')}
        if exceptions&{'motorcar','motor_vehicle','vehicle'}:continue
        members=relation.get('members',[])
        froms=[m['ref'] for m in members if m['role']=='from' and m['type']=='way']
        tos=[m['ref'] for m in members if m['role']=='to' and m['type']=='way']
        vias=[m['ref'] for m in members if m['role']=='via' and m['type']=='node']
        viaways=[m['ref'] for m in members if m['role']=='via' and m['type']=='way']
        # Ignore relations unrelated to the exported road subset; count incomplete relevant ones.
        if not any(w in way_edges for w in froms+tos+viaways):continue
        if viaways and not vias and froms and tos and value.startswith(('no_','only_')):
            paths=via_paths(froms,viaways,tos)
            if not paths:unsupported+=1;continue
            if value.startswith('no_'):sequences.update(paths)
            else:
                allowed={}
                for path in paths:
                    for i in range(1,len(path)):allowed.setdefault(path[:i],set()).add(path[i])
                for prefix,valid in allowed.items():
                    incoming=prefix[-1];edge=ordered_edges[incoming//2]
                    node=edge[0] if incoming%2 else edge[1]
                    sequences.update((*prefix,o) for o in outgoing.get(node,set())-valid)
            via_applied+=1;applied+=1;continue
        if len(vias)!=1 or viaways or not froms or not tos or not value.startswith(('no_','only_')):
            unsupported+=1;continue
        via=ids.get(vias[0])
        if via is None:unsupported+=1;continue
        ins=set().union(*(arcs(w,via,True) for w in froms));outs=set().union(*(arcs(w,via,False) for w in tos))
        if not ins or not outs:unsupported+=1;continue
        for i in ins:
            if value=='no_u_turn' and set(froms)==set(tos):
                forbidden.update((i,o) for o in outs if o==i^1)
            elif value.startswith('no_'):forbidden.update((i,o) for o in outs)
            else:forbidden.update((i,o) for o in outgoing.get(via,())-outs)
        applied+=1
    # A barrier blocks through movement but does not remove nearby approach geometry.
    for node in barriers:
        v=ids.get(node)
        if v is None:continue
        for o in outgoing.get(v,()):
            for i in incoming_by_node.get(v,()):
                if o!=(i^1):forbidden.add((i,o))
    pack=lambda fmt,rows:base64.b64encode(b''.join(struct.pack(fmt,*row) for row in rows)).decode()
    data={'projection':'EPSG:3857','extent_m':meta['extent_m'],'width':w,'height':h,'q':Q,'node_count':len(coords),'edge_count':len(edges),
          'nodes':pack('<2H',coords),'edges':pack('<2I',(e for e in edges)),'directions':base64.b64encode(bytes(edges.values())).decode(),'access':base64.b64encode(bytes(access[e] for e in edges)).decode(),'road_groups':pack('<I',((road_groups[e],) for e in edges)),
          'coverage':sorted({e['tags']['highway'] for e in ways.values()}),'forbidden_turns':pack('<2I',sorted(forbidden)),'forbidden_sequences':list(map(list,sorted(sequences))),'restriction_counts':{'relations':len(restrictions),'applied':applied,'via_way_applied':via_applied,'unsupported':unsupported,'conditional_skipped':conditional,'barriers':len(barriers),'forbidden_pairs':len(forbidden),'forbidden_sequences':len(sequences)},'source':'OpenStreetMap contributors, cached drivable ways; one-way, basic access, supported node- and via-way restrictions; conservative restricted access'}
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text('window.EV_ROUTING_DATA='+json.dumps(data,separators=(',',':'))+';\n',encoding='utf8')
    print('Routing graph:',len(coords),'nodes;',len(edges),'segments;',output.stat().st_size,'bytes; turn restrictions:',data['restriction_counts'])
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--cache',type=Path,default=ROOT/'tools/build/osm_cache');args=p.parse_args()
    def elements():
        for f in sorted(args.cache.glob('*.json')):
            obj=json.loads(f.read_text(encoding='utf8'))
            if not obj.get('remark'):yield from obj.get('elements',[])
    meta=json.loads((ROOT/'app/basemap/basemap.json').read_text(encoding='utf8'))
    publish(meta,elements(),ROOT/'app/js/routing-graph.js')

