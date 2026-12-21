"""Minimal dependency-free OSM PBF reader for ordinary zlib/raw OSM extracts.
OpenStreetMap PBF schema: https://wiki.openstreetmap.org/wiki/PBF
Only node coordinates, tags, ways, and relations are decoded. No external DLL.
"""
from itertools import accumulate
import struct
import zlib

def varint(data, i):
    x=0;shift=0
    while i<len(data):
        b=data[i];i+=1;x|=(b&127)<<shift
        if b<128:return x,i
        shift+=7
        if shift>=70:raise ValueError('Invalid protobuf varint')
    raise ValueError('Truncated protobuf varint')

def fields(data):
    i=0
    while i<len(data):
        key,i=varint(data,i);number=key>>3;wire=key&7
        if not number:raise ValueError('Invalid protobuf field')
        if wire==0:v,i=varint(data,i)
        elif wire==2:
            n,i=varint(data,i);end=i+n
            if end>len(data):raise ValueError('Truncated protobuf field')
            v=data[i:end];i=end
        elif wire in (1,5):
            n=8 if wire==1 else 4;v=data[i:i+n];i+=n
            if len(v)!=n:raise ValueError('Truncated fixed field')
        else:raise ValueError(f'Unsupported protobuf wire type {wire}')
        yield number,v

def zigzag(v):return (v>>1)^-(v&1)
def signed(v):return v-(1<<64) if v>=1<<63 else v

def packed(data, zig=False):
    if isinstance(data,int):
        yield zigzag(data) if zig else data;return
    i=0
    # inline the hot loop for dense node arrays.
    while i<len(data):
        v=data[i];i+=1
        if v>=128:
            v&=127;shift=7
            while True:
                if i>=len(data):raise ValueError('Truncated packed varint')
                b=data[i];i+=1;v|=(b&127)<<shift
                if b<128:break
                shift+=7
                if shift>=70:raise ValueError('Invalid packed varint')
        yield (v>>1)^-(v&1) if zig else v

def unpacked_values(items,number,zig=False):
    for k,v in items:
        if k==number:yield from packed(v,zig)

def blobs(path):
    with open(path,'rb') as f:
        while True:
            head=f.read(4)
            if not head:break
            if len(head)!=4:raise ValueError('Partial PBF header')
            n=struct.unpack('>I',head)[0]
            if not 0<n<=65536:raise ValueError('Unexpected PBF header size')
            header_raw=f.read(n)
            if len(header_raw)!=n:raise ValueError('Partial PBF blob header')
            header=dict(fields(header_raw));size=header[3]
            if not 0<size<=32*1024*1024:raise ValueError('Unexpected PBF blob size')
            raw=f.read(size)
            if len(raw)!=size:raise ValueError('Partial PBF blob')
            blob=dict(fields(raw))
            if 1 in blob:data=blob[1]
            elif 3 in blob:
                if not 0<=blob.get(2,0)<=32*1024*1024:raise ValueError('Invalid uncompressed PBF size')
                data=zlib.decompress(blob[3])
                if len(data)!=blob[2]:raise ValueError('PBF blob size mismatch')
            else:raise ValueError('Unsupported PBF compression (expected raw/zlib)')
            yield header[1],data,f.tell()

def load_road_elements(path, meta, drivable, blocked_node):
    """Read the local bbox plus padding; every retained edge uses real OSM IDs."""
    w,s,e,n=meta['bbox'];pad=.015
    west,south,east,north=(round(x*1e9) for x in (w-pad,s-pad,e+pad,n+pad))
    locs={};ways=[];barriers=[];relations=[];way_ids=set()
    total=path.stat().st_size;next_progress=0;seen_header=False;stage=0
    def store(i,lat,lon,tags):
        if south<=lat<=north and west<=lon<=east:
            locs[i]=(lon/1e9,lat/1e9)
            if tags and blocked_node(tags):barriers.append({'type':'node','id':i,'tags':tags})
    def tag_dict(items,strings):
        keys=list(unpacked_values(items,2));vals=list(unpacked_values(items,3))
        if len(keys)!=len(vals):raise ValueError('Mismatched OSM tag columns')
        return {strings[k]:strings[v] for k,v in zip(keys,vals)}
    for kind,raw,pos in blobs(path):
        if kind==b'OSMHeader':
            required={v for k,v in fields(raw) if k==4}
            unsupported=required-{b'OsmSchema-V0.6',b'DenseNodes',b'Sort.Type_then_ID',b'LocationsOnWays'}
            if unsupported:raise ValueError(f'Unsupported required OSM features: {unsupported}')
            seen_header=True;continue
        if kind!=b'OSMData':continue
        if not seen_header:raise ValueError('OSMHeader missing')
        block=list(fields(raw));info=dict(block)
        strings=[v.decode('utf-8') for k,v in fields(info[1]) if k==1]
        gran=info.get(17,100);laoff=signed(info.get(19,0));looff=signed(info.get(20,0))
        for groupid,grp in block:
            if groupid!=2:continue
            for entity,payload in fields(grp):
                if entity in (1,2) and stage>0:raise ValueError('Unsorted PBF: nodes after ways; use a sorted OSM extract')
                if entity==2:
                    items=list(fields(payload))
                    ids=accumulate(unpacked_values(items,1,True));lats=accumulate(unpacked_values(items,8,True));lons=accumulate(unpacked_values(items,9,True))
                    # Dense tags are separate: a zero terminates each node's tag list.
                    tag_values=list(unpacked_values(items,10));tag_i=0
                    for nid,lat,lon in zip(ids,lats,lons,strict=True):
                        la=laoff+gran*lat;lo=looff+gran*lon
                        inside=south<=la<=north and west<=lo<=east
                        tags={}
                        if tag_values:
                            while tag_i<len(tag_values) and tag_values[tag_i]!=0:
                                k,v=tag_values[tag_i:tag_i+2];tag_i+=2
                                if inside:tags[strings[k]]=strings[v]
                            if tag_i>=len(tag_values):raise ValueError('Dense node tags missing separator')
                            tag_i+=1
                        if inside:store(nid,la,lo,tags)
                    if tag_values and tag_i!=len(tag_values):raise ValueError('Dense tag count mismatch')
                elif entity==1:
                    items=list(fields(payload));d=dict(items)
                    la=laoff+gran*zigzag(d[8]);lo=looff+gran*zigzag(d[9])
                    if south<=la<=north and west<=lo<=east:store(zigzag(d[1]),la,lo,tag_dict(items,strings))
                elif entity==3:
                    if stage>1:raise ValueError('Unsorted PBF: ways after relations')
                    stage=1
                    items=list(fields(payload));tags=tag_dict(items,strings)
                    if not drivable(tags):continue
                    refs=list(accumulate(unpacked_values(items,8,True)))
                    if not any(i in locs for i in refs):continue
                    ident=dict(items)[1]
                    geom=[{'lon':locs[i][0],'lat':locs[i][1]} if i in locs else None for i in refs]
                    ways.append({'type':'way','id':ident,'nodes':refs,'geometry':geom,'tags':tags});way_ids.add(ident)
                elif entity==4:
                    stage=2
                    items=list(fields(payload));tags=tag_dict(items,strings)
                    if tags.get('type')!='restriction':continue
                    refs=list(accumulate(unpacked_values(items,9,True)));roles=list(unpacked_values(items,8));types=list(unpacked_values(items,10))
                    if not len(refs)==len(roles)==len(types):raise ValueError('Mismatched relation members')
                    if not any(t==1 and i in way_ids for t,i in zip(types,refs)):continue
                    members=[{'type':('node','way','relation')[t],'ref':i,'role':strings[r]} for t,i,r in zip(types,refs,roles)]
                    relations.append({'type':'relation','id':dict(items)[1],'tags':tags,'members':members})
        if pos>=next_progress:
            print(f'  PBF {100*pos/total:5.1f}% | {len(locs):,} local nodes | {len(ways):,} road ways | {len(relations):,} turn relations',flush=True)
            next_progress=pos+max(1,total//20)
    if not seen_header or not locs or not ways:raise ValueError('No local road data found in PBF')
    print(f'Extracted {len(ways):,} road ways, {len(barriers):,} barriers, {len(relations):,} turn relations.',flush=True)
    return ways+barriers+relations
