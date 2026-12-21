"""Rescue a fully rendered but oversized SVG staging map without any network call.

This rasterizer handles only the M/L/Z paths, solid fills, strokes and rects
emitted by our own make_basemap.py. It is not a general SVG renderer.
Text labels are retained as the original SVG.
"""
from __future__ import annotations
import argparse,datetime,json,math,re,shutil,tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy as np
from PIL import Image,ImageDraw,ImageChops
from make_basemap import metadata,xy,LAYERS
from terrain import NOTICE,DISCLAIMER,SOURCE,LICENSE
ROOT=Path(__file__).resolve().parents[2]
PALETTES=('day','night');LEVELS=('overview','detail')
PAIR=re.compile(r'(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)')
def paths(d,sx,sy):
    for piece in d.split('M')[1:]:
        points=[(float(x)*sx,float(y)*sy) for x,y in PAIR.findall(piece)]
        if len(points)>1:yield points,piece.rstrip().endswith('Z')
def bounds(points,W,H):
    x0=max(0,math.floor(min(x for x,_ in points))-1);y0=max(0,math.floor(min(y for _,y in points))-1)
    x1=min(W,math.ceil(max(x for x,_ in points))+2);y1=min(H,math.ceil(max(y for _,y in points))+2)
    return x0,y0,x1,y1
def fill_evenodd(image,subpaths,color):
    W,H=image.size;mask=Image.new('1',(W,H),0)
    for pts,closed in subpaths:
        if len(pts)<3:continue
        x0,y0,x1,y1=bounds(pts,W,H)
        if x1<=x0 or y1<=y0:continue
        ring=Image.new('1',(x1-x0,y1-y0),0);ImageDraw.Draw(ring).polygon([(x-x0,y-y0) for x,y in pts],fill=1)
        old=mask.crop((x0,y0,x1,y1));mask.paste(ImageChops.logical_xor(old,ring),(x0,y0))
    image.paste(color,(0,0,W,H),mask)
def dash_line(draw,pts,fill,width,pattern):
    idx=0;remaining=pattern[0];on=True
    for a,b in zip(pts,pts[1:]):
        dx,dy=b[0]-a[0],b[1]-a[1];length=math.hypot(dx,dy)
        if length<1e-6:continue
        pos=0.0
        while pos<length-1e-6:
            step=min(remaining,length-pos)
            if on:draw.line([(a[0]+dx*pos/length,a[1]+dy*pos/length),(a[0]+dx*(pos+step)/length,a[1]+dy*(pos+step)/length)],fill=fill,width=width)
            pos+=step;remaining-=step
            if remaining<1e-6:
                idx=(idx+1)%len(pattern);remaining=pattern[idx];on=not on
def compact(im,out,precision=4):
    # Quantise colour channels only; exact transparent pixels remain transparent.
    a=np.array(im.convert('RGBA'))
    a[...,:3]=np.minimum(255,((a[...,:3].astype(np.uint16)+precision//2)//precision)*precision).astype(np.uint8)
    a[...,3]=np.minimum(255,((a[...,3].astype(np.uint16)+precision//2)//precision)*precision).astype(np.uint8)
    a[a[...,3]==0,:3]=0
    Image.fromarray(a,'RGBA').save(out,optimize=True,compress_level=9)
def rasterize(source,out,width,height,precision=4):
    root=ET.parse(source).getroot();view=list(map(float,root.attrib['viewBox'].split()))
    if view[:2]!=[0,0]:raise ValueError('Unexpected SVG viewBox')
    # Supersample for smooth pale roads and coastlines; no geospatial simplification.
    ss=2;W=width*ss;H=height*ss;sx=W/view[2];sy=H/view[3]
    im=Image.new('RGBA',(W,H),(0,0,0,0))
    for node in root:
        tag=node.tag.split('}')[-1];a=node.attrib
        if tag=='rect':ImageDraw.Draw(im).rectangle((0,0,W,H),fill=a['fill']);continue
        if tag!='path':raise ValueError(f'Unsupported geometry element: {tag}')
        if a.get('fill','none')!='none':fill_evenodd(im,paths(a['d'],sx,sy),a['fill'])
        stroke=a.get('stroke')
        if stroke and stroke!='none':
            draw=ImageDraw.Draw(im);sw=max(1,round(float(a.get('stroke-width',1))*(sx+sy)/2))
            dash=[float(s)*(sx+sy)/2 for s in a.get('stroke-dasharray','').split()]
            for pts,closed in paths(a['d'],sx,sy):
                if closed:pts.append(pts[0])
                if dash:dash_line(draw,pts,stroke,sw,dash)
                else:draw.line(pts,fill=stroke,width=sw,joint='curve')
    im=im.resize((width,height),Image.Resampling.LANCZOS)
    compact(im,out,precision)
def run(source,output,budget=15_000_000):
    source=Path(source);output=Path(output);stage=source/'tools/build/basemap_staging'
    source_z=json.loads((source/'app/data/zones.json').read_text(encoding='utf8'))
    out_z=json.loads((output/'app/data/zones.json').read_text(encoding='utf8'))
    if source_z!=out_z:raise ValueError('Source and destination zone coordinates differ')
    m=metadata(source_z);expected=[f'{p}_{l}_{s}.svg' for p in PALETTES for l in LEVELS for s in LAYERS]
    for name in expected:
        f=stage/name
        if not f.is_file():raise FileNotFoundError(f'Missing staged map layer {name}')
        root=ET.parse(f).getroot()
        view=list(map(float,root.attrib['viewBox'].split()))
        if view[:2]!=[0,0] or abs(view[2]-m['width'])>1e-4 or abs(view[3]-m['height'])>1e-4:raise ValueError('SVG not in expected project extent')
    tnames=[f'{p}_{l}_terrain.png' for p in PALETTES for l in LEVELS]
    terrain=all((stage/x).is_file() for x in tnames)
    if terrain:
        for name in tnames:
            with Image.open(stage/name) as pic:pic.verify()
    print(f'Located all 24 SVG layers; terrain: {terrain}. No network requests.',flush=True)
    out=output/'app/basemap';out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output/'tools/build') as tmp:
        tmp=Path(tmp)
        # Overview and detail use the same exact affine as the SVG source. Separate
        # files preserve the detail road hierarchy; labels stay vectors at both scales.
        for width,precision in [(1600,4),(1400,8),(1200,8),(1000,16)]:
            height=round(width*m['height']/m['width']);names=[]
            for name in expected:
                if name.endswith('_labels.svg'):
                    shutil.copy2(stage/name,tmp/name);names.append(name);continue
                dest=name.replace('.svg','.png');print('Converting',name,'->',width,'px',flush=True)
                rasterize(stage/name,tmp/dest,width,height,precision);names.append(dest)
            if terrain:
                for name in tnames:
                    with Image.open(stage/name) as pic:
                        pic=pic.convert('RGBA')
                        # Preserve alpha during sizing, using the original zero-mask.
                        if pic.width>width:
                            mask=pic.getchannel('A').point(lambda a:255 if a else 0)
                            size=(width,round(width*pic.height/pic.width));pic=pic.resize(size,Image.Resampling.LANCZOS)
                            pic.putalpha(ImageChops.multiply(pic.getchannel('A'),mask.resize(size,Image.Resampling.NEAREST)))
                        compact(pic,tmp/name,precision);names.append(name)
            total=sum((tmp/name).stat().st_size for name in names)
            print(f'Combined layers: {total/1e6:.2f} MB',flush=True)
            if total<=budget:break
        else:raise RuntimeError('Compact maps still exceed the requested budget. No map was replaced.')
        m.update(available=True,style='Illustrated Shenzhen / staged OSM raster recovery',vector_extension='png',
                 raster_width=width,layer_bytes=total,generated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                 provenance='Rasterised real OSM SVGs from completed staging; original path coordinates unchanged',
                 alignment_checks=[dict(zone=z['id'],longitude=z['longitude'],latitude=z['latitude'],pixel=list(xy(m,z['longitude'],z['latitude']))) for z in [source_z[i] for i in (0,len(source_z)//4,len(source_z)//2,3*len(source_z)//4,len(source_z)-1)]])
        m['district_names']=sorted({n.text for n in ET.parse(stage/'day_overview_labels.svg').getroot() if n.text})
        m['terrain']={'available':terrain,'reason':'Existing staged terrain' if terrain else 'No complete terrain staging'}
        if terrain:
            m['layer_order']=['water','land','parks','terrain','roads_major','roads_minor','labels']
            m['terrain'].update(source='Copernicus DEM GLO-30',source_url=SOURCE,license_url=LICENSE,attribution=NOTICE,disclaimer=DISCLAIMER,files=tnames,layer_bytes=sum((tmp/n).stat().st_size for n in tnames))
        credits='© OpenStreetMap contributors. https://www.openstreetmap.org/copyright\n'
        if terrain:credits+='\n'+NOTICE+'\n'+DISCLAIMER+'\nSource: '+SOURCE+'\nLicense: '+LICENSE+'\n'
        for name in names:shutil.copy2(tmp/name,out/name)
        (out/'CREDITS.txt').write_text(credits,encoding='utf8')
        (out/'basemap.json').write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf8')
        path=output/'app/js/basemap-manifest.js';p=path.with_suffix('.tmp')
        p.write_text('window.EV_BASEMAP='+json.dumps(m,ensure_ascii=True,separators=(',',':'))+';\n',encoding='utf8');p.replace(path)
        print(f'Published {total/1e6:.2f} MB. All {len(names)} layers preserved, including terrain: {terrain}',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-project',default=str(ROOT));p.add_argument('--output-project',default=str(ROOT))
    a=p.parse_args();run(a.source_project,a.output_project)
