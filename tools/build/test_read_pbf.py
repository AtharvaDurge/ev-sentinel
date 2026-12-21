"""Exercise raw + zlib PBF decoding without external packages."""
import struct,tempfile,zlib
from pathlib import Path
from read_pbf import load_road_elements
from make_routing_graph import drivable,blocked_node,publish
def vi(v):
    b=bytearray()
    while v>=128:b.append((v&127)|128);v>>=7
    b.append(v);return bytes(b)
def zz(v):return (v<<1) if v>=0 else ((-v<<1)-1)
def v(k,n):return vi(k<<3)+vi(n)
def b(k,data):return vi(k<<3|2)+vi(len(data))+data
def pack(k,values,delta=False,z=False):
    if delta:values=[a-b for a,b in zip(values,[0]+values[:-1])]
    return b(k,b''.join(vi(zz(x) if z else x) for x in values))
def block(kind,payload,z=False):
    blob=v(2,len(payload))+b(3,zlib.compress(payload)) if z else b(1,payload)
    header=b(1,kind)+v(3,len(blob));return struct.pack('>I',len(header))+header+blob
strings=['','highway','residential','barrier','bollard','type','restriction','no_right_turn','from','via','to','oneway','yes']
st=b(1,b''.join(b(1,x.encode()) for x in strings))
# Dense nodes are in 100 nanodegree units.
dense=pack(1,[10,11,12],True,True)+pack(8,[225000000,225000010,225000020],True,True)+pack(9,[1140000000,1140000010,1140000020],True,True)+pack(10,[0,3,4,0,0])
node=v(1,zz(13))+v(8,zz(225000030))+v(9,zz(1140000030))
ways=b(3,v(1,100)+pack(2,[1,11])+pack(3,[2,12])+pack(8,[10,11],True,True))+b(3,v(1,101)+pack(2,[1])+pack(3,[2])+pack(8,[11,12,13],True,True))
relation=v(1,200)+pack(2,[5,6])+pack(3,[6,7])+pack(8,[8,9,10])+pack(9,[100,11,101],True,True)+pack(10,[1,0,1])
data=block(b'OSMHeader',b(4,b'OsmSchema-V0.6')+b(4,b'DenseNodes'))+block(b'OSMData',st+b(2,b(2,dense)+b(1,node)),True)+block(b'OSMData',st+b(2,ways),True)+block(b'OSMData',st+b(2,b(4,relation)))
meta={'bbox':[113.99,22.49,114.01,22.51]}
with tempfile.TemporaryDirectory() as td:
    f=Path(td)/'fixture.osm.pbf';f.write_bytes(data)
    out=load_road_elements(f,meta,drivable,blocked_node)
    byid={x['id']:x for x in out}
    assert set(byid)=={100,101,11,200}
    assert byid[100]['nodes']==[10,11] and byid[100]['geometry'][0]=={'lon':114.0,'lat':22.5}
    assert byid[100]['tags']['oneway']=='yes'
    assert byid[11]['tags']=={'barrier':'bollard'}
    assert byid[101]['nodes']==[11,12,13]
    assert byid[200]['members'][1]=={'type':'node','ref':11,'role':'via'}
print('PBF raw/zlib, dense/plain nodes, coordinates, tags, way refs and relation member tests passed.')
