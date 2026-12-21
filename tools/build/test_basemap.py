"""Geometry tests with real zone locations plus a synthetic coastline fixture.
The fixture is for tests only and is never published as Shenzhen geography.
"""
import json,math,tempfile
from pathlib import Path
from make_basemap import APP,metadata,xy,merc,land_faces,render,collect,LAYERS
from shapely.geometry import LineString
def check():
    zones=json.loads((APP/'data/zones.json').read_text(encoding='utf8'));meta=metadata(zones)
    left,bottom,right,top=meta['extent_m'];w,h=meta['width'],meta['height']
    checks=[]
    for i in [0,len(zones)//4,len(zones)//2,3*len(zones)//4,len(zones)-1]:
        z=zones[i];x,y=xy(meta,z['longitude'],z['latitude'])
        # Independent equivalent Web Mercator identity, not the builder's log/tan.
        u=6378137*math.radians(z['longitude']);v=6378137*math.asinh(math.tan(math.radians(z['latitude'])))
        ex=(u-left)*w/(right-left);ey=(top-v)*h/(top-bottom)
        error=math.hypot(x-ex,y-ey);assert error<1e-8
        assert 0<=x<=w and 0<=y<=h
        checks.append({'zone':z['id'],'lon':z['longitude'],'lat':z['latitude'],'pixel':[x,y],'projection_error_px':error})
    cx=(left+right)/2
    # Northbound coast means land occupies the west half of the test box.
    features={k:[] for k in ['coast','water','park','built','major','minor','rail','waterline','district','district_labels','road_labels','building']}
    features['coast']=[(LineString([(cx,bottom-500),(cx,top+500)]),{})]
    land=land_faces(features,meta);assert abs(land.area/((right-left)*(top-bottom))-.5)<1e-9
    assert land.centroid.x<cx
    with tempfile.TemporaryDirectory() as t:
        p=Path(t);render(meta,features,land,p)
        files=list(p.glob('*.svg'));assert len(files)==24
        from xml.etree.ElementTree import parse
        for f in files:assert parse(f).getroot().attrib['viewBox'].startswith('0 0 1600')
    # Synthetic OSM geometry, solely exercises classification of tags.
    z=zones[0];lat=z['latitude'];lon=z['longitude']
    nodes=[{'lat':lat,'lon':lon},{'lat':lat+.003,'lon':lon+.003}]
    el=[{'type':'way','id':1,'tags':{'highway':'primary','name':'TEST'},'geometry':nodes}]
    c=collect(el,meta);assert len(c['major'])==1 and len(c['road_labels'])==1
    result={'zone_alignment_checks':checks,'synthetic_coastline_orientation':'pass','svg_layers_rendered_and_parsed':24,'osm_tag_classification':'pass','actual_osm_geography_verified':False}
    (APP.parent/'tools/build/basemap_test_results.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(result,indent=2))
if __name__=='__main__':check()
