"""Synthetic original OSM topology tests; no network or pyosmium required."""
import json, math, tempfile, subprocess
from pathlib import Path
from make_routing_graph import publish, drivable
ROOT=Path(__file__).resolve().parents[2]
R=6378137
meta={'projection':'EPSG:3857','extent_m':[0,0,1000,1000],'width':100,'height':100}
coords={1:(10,10),2:(20,10),3:(30,10),4:(40,10),5:(30,40)}
def loc(n):
    x,y=coords[n];return {'lon':math.degrees(x*10/R),'lat':math.degrees(2*math.atan(math.exp((1000-y*10)/R))-math.pi/2)}
def road(id,nodes):return {'type':'way','id':id,'nodes':nodes,'geometry':[loc(n) for n in nodes],'tags':{'highway':'residential','oneway':'yes'}}
ways=[road(11,[1,2]),road(12,[2,3]),road(13,[3,4]),road(14,[3,5]),road(15,[5,4])]
def rel(value):
    return {'type':'relation','id':123,'tags':{'type':'restriction','restriction':value},'members':[{'type':'way','role':'from','ref':11},{'type':'way','role':'via','ref':12},{'type':'way','role':'to','ref':13}]}
assert drivable({'highway':'service','access':'private','motorcar':'yes'})
assert not drivable({'highway':'service','access':'destination'})
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for kind,elems in [('no',ways+[rel('no_right_turn')]),('only',ways+[rel('only_straight_on')]),('barrier',ways+[{'type':'node','id':2,'tags':{'barrier':'bollard'}}])]:
        publish(meta,elems,d/f'{kind}.js')
    code="""
const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');global.window=global;
const root=process.argv[1],dir=process.argv[2];vm.runInThisContext(fs.readFileSync(root+'/app/js/routing.js','utf8'));
const meta={projection:'EPSG:3857',extent_m:[0,0,1000,1000],width:100,height:100};
function graph(k){vm.runInThisContext(fs.readFileSync(dir+'/'+k+'.js','utf8'));return EV_ROUTING.create(EV_ROUTING_DATA,meta)}
let g=graph('no');assert.equal(EV_ROUTING_DATA.restriction_counts.via_way_applied,1);
let r=g.route([11,10],[40,10],{strictNearest:true});assert.ok(r.ok);assert.ok(r.roadLength>70);assert.ok(r.points.some(p=>p[1]===40));
assert.equal(g.route([11,10],[39,10],{strictNearest:true}).ok,false);
g=graph('only');assert.equal(EV_ROUTING_DATA.restriction_counts.via_way_applied,1);
r=g.route([11,10],[39,10],{strictNearest:true});assert.ok(r.ok);assert.equal(r.roadLength,28);
assert.equal(g.route([11,10],[30,35],{strictNearest:true}).ok,false);
g=graph('barrier');assert.equal(g.route([11,10],[39,10],{strictNearest:true}).ok,false);
console.log('Via-way no/only, barrier, access and topology tests passed.');
"""
    subprocess.run(['node','-e',code,str(ROOT).replace('\\','/'),str(d).replace('\\','/')],check=True)
