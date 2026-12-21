"""Build EV Sentinel road files from a locally downloaded OSM PBF.
Python standard library only. This script does not download or contact a server.
Run: python -S tools/build/build_full_road_graph.py [--pbf path/to/guangdong-latest.osm.pbf]
"""
from pathlib import Path
import argparse, hashlib, json, tempfile
from make_routing_graph import publish as graph_publish, drivable, blocked_node
from make_road_index import publish as index_publish
from make_road_levels import export as grade_export
from make_road_tiles import publish as tile_publish

ROOT=Path(__file__).resolve().parents[2]
URL='https://download.geofabrik.de/asia/china/guangdong-latest.osm.pbf'

def digest(path):
    h=hashlib.md5()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def read_osm(path,meta):
    from read_pbf import load_road_elements
    print('Reading verified PBF using the standard-library parser (no external DLL)...',flush=True)
    return load_road_elements(path,meta,drivable,blocked_node)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--pbf',type=Path);a=ap.parse_args()
    meta=json.loads((ROOT/'app/basemap/basemap.json').read_text(encoding='utf8'))
    path=a.pbf or ROOT/'tools/build'/'osm_cache'/'guangdong-latest.osm.pbf'
    if not path.is_file():raise FileNotFoundError(f'Local PBF not found: {path}. Download it first or pass --pbf.')
    elements=read_osm(path,meta)
    target=ROOT/'app/js'
    with tempfile.TemporaryDirectory(dir=target) as td:
        stage=Path(td);graph_publish(meta,iter(elements),stage/'routing-graph.js');idx=index_publish(meta,iter(elements),stage/'road-geometry.js')
        raw=(stage/'routing-graph.js').read_text(encoding='utf8');graph=json.loads(raw[raw.index('=')+1:].strip().rstrip(';'))
        # Strong guard: never silently publish the old arterial-only partial network.
        if idx['counts'][2]<1000 or 'residential' not in graph['coverage'] or graph['restriction_counts']['relations']<1:
            raise RuntimeError('Unexpected local-road/turn-restriction coverage. Existing graph retained.')
        graph['coverage_complete']=True
        graph['coverage_note']='Complete regional PBF extract imported; OSM itself is not guaranteed complete. Graph clipped to Shenzhen display bounds.'
        graph['source']='OpenStreetMap contributors, Geofabrik Guangdong PBF; shortest mapped road path, not verified navigation.'
        (stage/'routing-graph.js').write_text('window.EV_ROUTING_DATA='+json.dumps(graph,separators=(',',':'))+';\n',encoding='utf8')
        grade=grade_export(meta,elements,graph)
        (stage/'road-levels.js').write_text('window.EV_ROAD_LEVELS='+json.dumps(grade,separators=(',',':'))+';\n',encoding='utf8')
        tiles=tile_publish(stage/'road-geometry.js',stage/'road-tiles.js')
        report={'road_tile_count':len(tiles['tiles']),'grade_segment_counts':grade['counts'],'source':str(path),'source_url':URL,'source_md5':digest(path),'nodes':graph['node_count'],'segments':graph['edge_count'],'road_classes':graph['coverage'],'road_index_counts':idx['counts'],'restrictions':graph['restriction_counts'],'complete_import':True,'limitations':graph['coverage_note']}
        # Publish only after both outputs and quality checks have succeeded.
        for name in ('routing-graph.js','road-geometry.js','road-levels.js','road-tiles.js'):(stage/name).replace(target/name)
    (ROOT/'tools/build'/'pbf_routing_report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report,indent=2),flush=True);print('Full road graph published. Open the app; no internet needed for routing.',flush=True)
if __name__=='__main__':main()
