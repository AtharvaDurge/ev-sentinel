"""Optional Copernicus DEM relief for the EV Sentinel OSM basemap.

No database, credentials or API key. Cached GeoTIFFs are inputs, never shipped.
Elevation is a surface model, not measured terrain at each individual street.
"""
from __future__ import annotations
import math
from pathlib import Path
import time
from dataclasses import dataclass
NOTICE=('Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.')
DISCLAIMER='The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30.'
SOURCE='https://copernicus-dem-30m.s3.amazonaws.com/readme.html'
LICENSE='https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf'
TERRAIN_STYLES={
    'day':((45,81,65),(181,207,167),.35),
    'night':((12,28,31),(80,116,94),.31)
}
def tile_urls(bbox,metres=30):
    w,s,e,n=bbox
    res=10 if metres==30 else 30
    for lat in range(math.floor(s),math.ceil(n)):
        for lon in range(math.floor(w),math.ceil(e)):
            ident=f'Copernicus_DSM_COG_{res}_{"N" if lat>=0 else "S"}{abs(lat):02d}_00_{"E" if lon>=0 else "W"}{abs(lon):03d}_00_DEM'
            yield f'https://copernicus-dem-{metres}m.s3.amazonaws.com/{ident}/{ident}.tif'
def download(url,cache,timeout=24):
    import requests
    path=cache/url.rsplit('/',1)[-1];temporary=path.with_suffix('.part')
    if path.exists():
        try:
            validate_tile(path);return path
        except Exception:
            print('  Invalid cached DEM; downloading again.',flush=True)
    for attempt in range(2):
        try:
            print('Elevation tile:',path.name,flush=True)
            started=time.monotonic();n=0
            with requests.get(url,stream=True,headers={'User-Agent':'EV-Sentinel-educational-basemap/2.0'},timeout=(10,timeout)) as response:
                response.raise_for_status()
                with temporary.open('wb') as file:
                    for chunk in response.iter_content(1<<20):
                        if not chunk:continue
                        n+=len(chunk)
                        if n>180_000_000 or time.monotonic()-started>150:
                            raise RuntimeError('DEM tile exceeded transfer budget')
                        file.write(chunk)
            validate_tile(temporary)
            temporary.replace(path);return path
        except Exception as exc:
            temporary.unlink(missing_ok=True)
            if isinstance(exc,requests.HTTPError) and exc.response is not None and exc.response.status_code in (401,403,404):
                raise
            if attempt==1:raise
            print('  DEM retry:',str(exc)[:160],flush=True);time.sleep(3)
    raise RuntimeError('DEM download did not complete')
@dataclass(frozen=True)
class Grid:
    left:float
    top:float
    a:float
    e:float
def geotiff_info(im):
    """Read the documented geographic, north-up Copernicus GeoTIFF tags.
    PixelIsArea tiepoints refer to pixel corners; PixelIsPoint to pixel centres.
    Reject unexpected CRS or affine rather than misplacing elevation.
    """
    tags=im.tag_v2
    scale=tags.get(33550);tie=tags.get(33922);keys=tags.get(34735)
    if not scale or not tie or not keys or 34264 in tags:
        raise ValueError('DEM TIFF missing north-up geographic affine or GeoKeys')
    inline={int(keys[i]):int(keys[i+3]) for i in range(4,len(keys)-3,4) if keys[i+1]==0 and keys[i+2]==1}
    if inline.get(2048)!=4326 or inline.get(1024,2)!=2:
        raise ValueError('DEM must be WGS84 geographic EPSG:4326')
    sx,sy=float(scale[0]),float(scale[1]);i,j,_,lon,lat,_=map(float,tie[:6])
    if sx<=0 or sy<=0:raise ValueError('Invalid DEM pixel sizes')
    pixel=inline.get(1025,1)
    if pixel not in (1,2):raise ValueError('Invalid GeoTIFF raster type')
    half=.5 if pixel==1 else 0
    x0=lon-i*sx+half*sx;y0=lat+j*sy-half*sy
    if not (-180.01<=x0<=180.01 and -90.01<=y0<=90.01):raise ValueError('Unexpected DEM origin')
    return x0,y0,sx,sy
def validate_tile(path):
    from PIL import Image
    with Image.open(path) as im:
        if im.format!='TIFF' or im.width<2 or im.height<2:raise ValueError('Invalid elevation TIFF')
        geotiff_info(im)
def make_grid(paths,meta,width):
    import numpy as np
    from PIL import Image
    height=max(2,round(width*meta['height']/meta['width']))
    l,b,r,t=meta['extent_m'];tf=Grid(l,t,(r-l)/width,-(t-b)/height)
    dem=np.full((height,width),np.nan,dtype=np.float32)
    radius=6378137.0
    x=l+(np.arange(width)+.5)*tf.a;y=t+(np.arange(height)+.5)*tf.e
    longitude=np.degrees(x/radius);latitude=np.degrees(2*np.arctan(np.exp(y/radius))-np.pi/2)
    for path in paths:
        with Image.open(path) as im:
            x0,y0,sx,sy=geotiff_info(im)
            source=np.asarray(im,dtype=np.float32)
        if source.ndim!=2:raise ValueError('Expected single-band elevation TIFF')
        col=(longitude-x0)/sx;row=(y0-latitude)/sy
        cols=np.flatnonzero((col>=-.5)&(col<=source.shape[1]-.5))
        rows=np.flatnonzero((row>=-.5)&(row<=source.shape[0]-.5))
        if not len(cols) or not len(rows):continue
        c=np.clip(col[cols],0,source.shape[1]-1);q=np.clip(row[rows],0,source.shape[0]-1)
        ci=np.floor(c).astype(int);ri=np.floor(q).astype(int);cf=c-ci;rf=q-ri
        cj=np.minimum(ci+1,source.shape[1]-1);rj=np.minimum(ri+1,source.shape[0]-1)
        out=np.zeros((len(rows),len(cols)),np.float32);weight=np.zeros_like(out)
        for rr,cc,ww in [(ri,ci,(1-rf[:,None])*(1-cf[None,:])),(ri,cj,(1-rf[:,None])*cf[None,:]),(rj,ci,rf[:,None]*(1-cf[None,:])),(rj,cj,rf[:,None]*cf[None,:])]:
            a=source[np.ix_(rr,cc)];valid=np.isfinite(a)&(a>-1000)&(a<9000)
            out+=np.where(valid,a,0)*ww;weight+=valid*ww
        buf=np.divide(out,weight,out=np.full_like(out,np.nan),where=weight>.99)
        old=dem[np.ix_(rows,cols)];dem[np.ix_(rows,cols)]=np.where(np.isfinite(buf),buf,old)
    return dem,tf
def softened(values,valid,np):
    # Small separable Gaussian-like convolution; weighted so voids never create false cliffs.
    def blur(z):
        for axis in (0,1):
            if axis==0:
                a=np.pad(z,((2,2),(0,0)),mode='edge')
                z=(a[:-4]+4*a[1:-3]+6*a[2:-2]+4*a[3:-1]+a[4:])/16
            else:
                a=np.pad(z,((0,0),(2,2)),mode='edge')
                z=(a[:,:-4]+4*a[:,1:-3]+6*a[:,2:-2]+4*a[:,3:-1]+a[:,4:])/16
        return z
    denominator=blur(valid.astype(np.float32))
    return np.divide(blur(np.where(valid,values,0)),denominator,out=np.zeros_like(values),where=denominator>.01)
def raster_relief(dem,tf,meta,land,water=None,built=None):
    import numpy as np
    from PIL import Image,ImageDraw
    shape=dem.shape
    def mask(g):
        if g is None or g.is_empty:return np.zeros(shape,bool)
        image=Image.new('1',(shape[1],shape[0]),0);draw=ImageDraw.Draw(image)
        def ring(coords):return [((x-tf.left)/tf.a-.5,(y-tf.top)/tf.e-.5) for x,y in coords]
        def paint(poly):
            if poly.geom_type=='Polygon':
                draw.polygon(ring(poly.exterior.coords),fill=1)
                for hole in poly.interiors:draw.polygon(ring(hole.coords),fill=0)
            elif hasattr(poly,'geoms'):
                for item in poly.geoms:paint(item)
        paint(g)
        return np.asarray(image,dtype=bool)
    land_mask=mask(land)&~mask(water)
    valid=np.isfinite(dem)
    total=int(land_mask.sum())
    coverage=float((valid&land_mask).sum()/max(total,1))
    if total==0 or coverage<.98:raise RuntimeError(f'DEM covers only {coverage:.1%} of OSM land; flat fallback')
    elevation=softened(dem,valid,np)
    ground=math.cos(math.radians((meta['bbox'][1]+meta['bbox'][3])/2))
    dy,dx=np.gradient(elevation,max(.1,abs(tf.e)*ground),max(.1,abs(tf.a)*ground))
    # World coordinate axes are east and south. Light comes from northwest at 43 degrees.
    altitude=math.radians(43);light=math.cos(altitude)/math.sqrt(2);lz=math.sin(altitude)
    slope=np.hypot(dx,dy)
    illumination=np.clip((light*dx+light*dy+lz)/np.sqrt(1+slope*slope),0,1)
    tint=np.clip((elevation-22)/260,0,1)
    contrast=np.clip(np.abs(illumination-lz)*2,0,1)
    # Elevation tint is cartographic, not an assertion of actual vegetation.
    alpha_strength=(.62*tint+.38*contrast)*land_mask*valid
    alpha_strength*=np.where(mask(built),.22,1)
    images={}
    for palette,(dark,light,max_alpha) in TERRAIN_STYLES.items():
        mix=np.clip(.42+(illumination-lz)*1.8,0,1)
        rgb=np.asarray(dark,dtype=np.float32)[None,None,:]*(1-mix[...,None])+np.asarray(light,dtype=np.float32)[None,None,:]*mix[...,None]
        rgba=np.empty((*shape,4),dtype=np.uint8);rgba[...,:3]=np.clip(rgb,0,255).astype(np.uint8)
        rgba[...,3]=np.round(255*max_alpha*alpha_strength).astype(np.uint8)
        images[palette]=Image.fromarray(rgba,'RGBA')
    return images,coverage
def build_terrain(meta,features,land,out,cache,disabled=False):
    if disabled:return {'available':False,'reason':'Disabled by --no-terrain'}
    # Imports deliberately isolated; an absent wheel cannot prevent the vector map.
    try:
        import numpy
        from PIL import Image
        from shapely.ops import unary_union
    except ImportError as exc:
        print('Terrain skipped (optional dependencies missing):',exc,flush=True)
        return {'available':False,'reason':str(exc)}
    cache.mkdir(parents=True,exist_ok=True)
    try:
        def group(k):return unary_union([g for g,_ in features[k]]) if features[k] else None
        water=group('water');built=group('built')
        paths=[download(url,cache) for url in tile_urls(meta['bbox'])]
        dem,tf=make_grid(paths,meta,1600)
        rendered,coverage=raster_relief(dem,tf,meta,land,water,built)
        files=[]
        for palette,image in rendered.items():
            for level in ('overview','detail'):
                scaled=image if level=='detail' else image.resize((1000,round(1000*image.height/image.width)),Image.Resampling.LANCZOS)
                name=f'{palette}_{level}_terrain.png'
                # Palette quantisation can turn transparent ocean pixels translucent.
                # Preserve exact alpha; suppress resize bleed outside the land-relief mask.
                if level=='overview':
                    from PIL import ImageChops
                    mask=image.getchannel('A').point(lambda v:255 if v else 0).resize(scaled.size,Image.Resampling.NEAREST)
                    scaled.putalpha(ImageChops.multiply(scaled.getchannel('A'),mask))
                scaled.save(out/name,optimize=True,compress_level=9)
                files.append(name)
        return dict(available=True,source='Copernicus DEM GLO-30 (surface model)',source_url=SOURCE,license_url=LICENSE,
                    attribution=NOTICE,disclaimer=DISCLAIMER,coverage=coverage,tiles=[p.name for p in paths],files=files,
                    layer_bytes=sum((out/f).stat().st_size for f in files),projection='EPSG:3857')
    except Exception as exc:
        print('Terrain unavailable, continuing with OSM-only map:',str(exc)[:220],flush=True)
        for pal in TERRAIN_STYLES:
            for level in ('overview','detail'):(out/f'{pal}_{level}_terrain.png').unlink(missing_ok=True)
        return {'available':False,'reason':str(exc)[:220]}
