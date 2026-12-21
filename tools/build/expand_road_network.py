"""Download missing local roads ONCE, then rebuild offline road graph and click index.
Existing forecasts, basemap, SQL and caches are not modified. Resumable per tile.
"""
import argparse, json, math, time, urllib.request, urllib.parse, tempfile, sys
from pathlib import Path
from make_routing_graph import publish as publish_graph
from make_road_index import publish as publish_index
ROOT = Path(__file__).resolve().parents[2]
def run(args):
    meta=json.loads((ROOT/'app/basemap/basemap.json').read_text(encoding='utf8'))
    w,s,e,n=meta['bbox']; cache=args.cache; cache.mkdir(parents=True,exist_ok=True)
    missing=[]; complete=[]; expected=0; visited=0
    def get(w,s,e,n,depth=0):
        k='routing_full_'+'_'.join(f'{x:.6f}' for x in (w,s,e,n))+'.json'
        p=cache/k
        if p.exists():
            try:
                data=json.loads(p.read_text(encoding='utf8'))
                if isinstance(data.get('elements'),list) and not data.get('remark'):
                    complete.append(k);return
            except (OSError,ValueError):pass
        query=f'[out:json][timeout:{args.timeout}];(way["highway"~"^(motorway|trunk|primary|secondary|tertiary)(_link)?$|^(residential|unclassified|living_street|service)$"]({s},{w},{n},{e});rel["type"="restriction"]({s},{w},{n},{e}););out geom;'
        for attempt,endpoint in enumerate([args.endpoint]+([args.fallback] if args.fallback and args.fallback!=args.endpoint else [])):
            try:
                print(f'{k}: attempt {attempt+1} on {endpoint}',flush=True)
                req=urllib.request.Request(endpoint,data=urllib.parse.urlencode({'data':query}).encode(),headers={'User-Agent':'EV-Sentinel offline road-data builder'})
                with urllib.request.urlopen(req,timeout=args.timeout+20) as response: data=json.load(response)
                if data.get('remark') or not isinstance(data.get('elements'),list):raise ValueError(data.get('remark','Invalid Overpass response'))
                tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(data,separators=(',',':')),encoding='utf8');tmp.replace(p);complete.append(k);time.sleep(2);return
            except (OSError,ValueError) as exc:
                print(f'  {exc}',flush=True);time.sleep(4*(attempt+1))
        if depth>=2:missing.append(k);return
        m=(w+e)/2;k=(s+n)/2
        for b in ((w,s,m,k),(m,s,e,k),(w,k,m,n),(m,k,e,n)):
            if len(missing)>=args.max_failed:
                missing.append("unvisited:"+",".join(map(str,b)));continue
            get(*b,depth+1)
    if not args.cached_only:
        cols=math.ceil((e-w)/args.tile);rows=math.ceil((n-s)/args.tile);expected=cols*rows
        for i in range(cols):
            if len(missing)>=args.max_failed:break
            for j in range(rows):
                if len(missing)>=args.max_failed:break
                visited+=1
                print(f"Road tile {visited}/{expected}",flush=True)
                get(w+(e-w)*i/cols,s+(n-s)*j/rows,w+(e-w)*(i+1)/cols,s+(n-s)*(j+1)/rows)
        if len(missing)>=args.max_failed:print('Stopping after repeated tile failures. Cached results will be reused on the next run.',flush=True)
    def elements():
        for p in (cache/name for name in sorted(set(complete))):
            try:data=json.loads(p.read_text(encoding='utf8'))
            except (OSError,ValueError):continue
            if not data.get('remark'):yield from data.get('elements',[])
    report={'successful_tiles':len(complete),'failed_tiles':missing,'cached_only':args.cached_only,'top_level_tiles':expected,'visited_top_level_tiles':visited,'complete':not args.cached_only and not missing and visited==expected,'stopped_early':len(missing)>=args.max_failed,'note':'Node-via restrictions supported; via-way/conditional restrictions and actual charging entrances are not guaranteed.'}
    # Do not replace the working graph with a partial download. Cached tiles survive for retry.
    if not report['complete']:
        (ROOT/'tools/build/expanded_roads_report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        print(report,flush=True)
        print('Road download incomplete. Existing app graph retained. Rerun the same command to resume.',flush=True)
        return 2
    with tempfile.TemporaryDirectory(dir=ROOT/'app/js') as scratch:
        stage=Path(scratch)
        publish_graph(meta,elements(),stage/'routing-graph.js')
        index=publish_index(meta,elements(),stage/'road-geometry.js')
        raw=(stage/'routing-graph.js').read_text(encoding='utf8')
        graph=json.loads(raw[raw.index('=')+1:].strip().rstrip(';'))
        report['road_classes']=graph['coverage'];report['restrictions']=graph['restriction_counts'];report['local_segments']=index['counts'][2]
        if report['local_segments']<100 or not {'residential','unclassified'}.intersection(graph['coverage']):
            report['complete']=False
            (ROOT/'tools/build/expanded_roads_report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
            print('Local-road coverage unexpectedly sparse; existing graph retained.',flush=True)
            return 2
        graph['coverage_complete']=True
        (stage/'routing-graph.js').write_text('window.EV_ROUTING_DATA='+json.dumps(graph,separators=(',',':'))+';\n',encoding='utf8')
        for name in ('routing-graph.js','road-geometry.js'):(stage/name).replace(ROOT/'app/js'/name)
    (ROOT/'tools/build/expanded_roads_report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(report,flush=True)
    return 0
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,default=ROOT/'tools/build/osm_cache')
    p.add_argument('--endpoint',default='https://overpass-api.de/api/interpreter')
    p.add_argument('--fallback',default='https://overpass.private.coffee/api/interpreter')
    p.add_argument('--timeout',type=int,default=65)
    p.add_argument('--max-failed',type=int,default=5)
    p.add_argument('--tile',type=float,default=.08)
    p.add_argument('--cached-only',action='store_true')
    a=p.parse_args()
    if a.tile<=0 or a.timeout<=0 or a.max_failed<=0:p.error('Tile, timeout and max-failed must be positive')
    sys.exit(run(a))
