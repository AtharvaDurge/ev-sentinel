"""Synthetic hill test; no artificial geography is installed in the app."""
import json,tempfile
from pathlib import Path
import numpy as np
from PIL import Image,TiffImagePlugin
from shapely.geometry import box
from terrain import make_grid,raster_relief,tile_urls,build_terrain
from make_basemap import metadata,APP
def main():
    z=json.loads((APP/'data/zones.json').read_text(encoding='utf8'))
    m=metadata(z)
    w,s,e,n=m['bbox'];left,bottom,right,top=m['extent_m']
    # Source raster in geographic coordinates, must reproject to precisely the SVG bounds.
    x,y=np.meshgrid(np.linspace(-1,1,240),np.linspace(-1,1,160))
    data=(30+650*np.exp(-5*(x*x+y*y))).astype(np.float32)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'synthetic_dem.tif'
        tags=TiffImagePlugin.ImageFileDirectory_v2()
        tags[33550]=((e-w)/240,(n-s)/160,0.0);tags[33922]=(0.0,0.0,0.0,w,n,0.0)
        tags[34735]=(1,1,0,3,1024,0,1,2,1025,0,1,1,2048,0,1,4326)
        Image.fromarray(data).save(p,tiffinfo=tags,compression='tiff_deflate')
        dem,tf=make_grid([p],m,320)
        assert np.isfinite(dem).mean()>.98
        land=box(left,bottom,right,top)
        water=box(left,bottom,(left+right)/2,top)
        built=box((left+right)/2,bottom,right,bottom+(top-bottom)*.25)
        images,coverage=raster_relief(dem,tf,m,land,water,built)
        assert coverage>.98
        for name,im in images.items():
            rgba=np.array(im);assert rgba.shape[:2]==dem.shape
            assert np.max(rgba[:,:155,3])==0,'Shade must not cover water'
            assert np.max(rgba[:,170:,3])>0,'Hillshade must not be empty'
            assert np.max(rgba[...,3])<=int(.35*255)+1
            f=Path(d)/(name+'.png');im.save(f,optimize=True,compress_level=9)
            alpha=np.array(Image.open(f).convert('RGBA'))[...,3]
            assert alpha[:,:155].max()==0
        assert len(list(tile_urls(m['bbox'])))==2
        assert not build_terrain(m,{},land,Path(d),Path(d),disabled=True)['available']
        result={'source':'synthetic test only, not published','reprojection_shape':list(dem.shape),'land_coverage':coverage,'water_mask':True,'alpha_budget':True,'png_export':True,'dem_tile_urls':list(tile_urls(m['bbox'])),'no_terrain_fallback':True}
        (APP.parent/'tools/build/terrain_test_results.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
