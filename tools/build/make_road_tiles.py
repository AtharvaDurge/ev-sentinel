"""Prepartition the existing offline road index into compact, lazy-decodable tiles."""
import argparse,base64,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def tile_data(road,cell=16):
    q=road['quantization'];groups={};bounds={};longest=0
    for kind,encoded in enumerate(road['segments']):
        for a,b,c,d in struct.iter_unpack('<4H',base64.b64decode(encoded)):
            x=(a+c)/(2*q);z=(b+d)/(2*q);key=f'{int(x//cell)},{int(z//cell)}'
            bins=groups.setdefault(key,[bytearray(),bytearray(),bytearray()])
            bins[kind].extend(struct.pack('<4H',a,b,c,d))
            v=bounds.setdefault(key,[min(a,c),min(b,d),max(a,c),max(b,d)]);v[0]=min(v[0],a,c);v[1]=min(v[1],b,d);v[2]=max(v[2],a,c);v[3]=max(v[3],b,d)
            longest=max(longest,abs(c-a)/(2*q),abs(d-b)/(2*q))
    return {'version':1,'cell':cell,'q':q,'extent_m':road['extent_m'],'width':road['width'],'height':road['height'],'counts':road['counts'],'max_half_span':longest,'bounds':bounds,'tiles':{k:[base64.b64encode(v).decode('ascii') for v in g] for k,g in groups.items()}}
def publish(source,target):
    raw=source.read_text(encoding='utf8');road=json.loads(raw.split('=',1)[1].strip().rstrip(';'))
    data=tile_data(road);tmp=target.with_suffix('.tmp');tmp.write_text('window.EV_ROAD_TILES='+json.dumps(data,separators=(',',':'))+';\n',encoding='utf8');tmp.replace(target)
    print('Road tiles:',len(data['tiles']),'segments:',sum(data['counts']),'bytes:',target.stat().st_size)
    return data
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,default=ROOT/'app/js/road-geometry.js');p.add_argument('--output',type=Path,default=ROOT/'app/js/road-tiles.js');a=p.parse_args();publish(a.source,a.output)
