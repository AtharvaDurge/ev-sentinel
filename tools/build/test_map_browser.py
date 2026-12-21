"""Optional real-browser acceptance on your PC after generating the OSM basemap.

python -m pip install playwright
python -m playwright install chromium
python tools/build/test_map_browser.py
Results and five actual screenshots are written to tools/build/map_browser/.
"""
import functools,http.server,json,threading,time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2];APP=ROOT/'app';OUT=ROOT/'tools/build/map_browser'
OUT.mkdir(exist_ok=True)
fixtures=json.loads((ROOT/'tools/build/ui_samples.json').read_text(encoding='utf8'))
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(APP)))
threading.Thread(target=server.serve_forever,daemon=True).start()
urls={'file':(APP/'index.html').as_uri(),'http':f'http://127.0.0.1:{server.server_port}/index.html'}
def run_page(browser,kind,url):
    page=browser.new_page(viewport={'width':1440,'height':900},device_scale_factor=1)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
    page.goto(url,wait_until='load');page.wait_for_function('!!window.EV_APP')
    page.locator('[data-mode="driver"]').click();page.wait_for_function('!!EV_APP.state.data')
    assert page.evaluate('EV_APP.mapRenderer.zoneCount')==275
    for f in fixtures['samples']:
        data=page.evaluate("""async f=>{const a=EV_APP;await a.setMoment(f.date,f.horizon,f.hour);a.selectZone(f.zone);document.querySelector('#reveal').click();return ['prediction','actual','lower','upper'].map(k=>+document.querySelector('#detail-'+k).dataset.bp)}""",f)
        assert data==[f[k] for k in ('prediction','actual','lower','upper')],f
    f=fixtures['saturated'];warning=page.evaluate("""async f=>{await EV_APP.setMoment(f.date,f.horizon,f.hour);EV_APP.selectZone(f.zone);document.querySelector('#reveal').click();return [!!document.querySelector('#confidence-warning'),+document.querySelector('#detail-actual').dataset.bp]}""",f);assert warning==[True,10000]
    page.locator('#drawer-close').click();page.evaluate("EV_APP.state.zone=null; EV_APP.state.compare=null; EV_APP.state.point=null; EV_APP.setMoment('2022-11-05',1,8)")
    expected=page.evaluate('EV_APP.mapRenderer.meta.available')
    if expected:page.wait_for_function('!document.querySelector("#osm-attribution").hidden || EV_APP.mapRenderer.stats().failed')
    if expected:assert not page.evaluate('EV_APP.mapRenderer.stats().failed')
    # Same projection on layer and data marks at multiple zoom/pan values.
    alignment=page.evaluate("""()=>{let m=EV_APP.mapRenderer, out=[];const ids=[0,68,137,206,274];for(let k of [1,2.5,5,9]){m.debugZoom(k,31,-17);for(let i of ids){let p=m.points[i],s=m.worldToScreen(...p),w=m.screenToWorld(...s),q=m.project(EV_APP.Z[i].longitude,EV_APP.Z[i].latitude);out.push(Math.max(Math.hypot(w[0]-p[0],w[1]-p[1]),Math.hypot(q[0]-p[0],q[1]-p[1])))}}m.reset();return Math.max(...out)}""")
    assert alignment<1e-7
    if expected:assert page.evaluate("""()=>EV_APP.mapRenderer.meta.alignment_checks.every(q=>Math.hypot(...EV_APP.mapRenderer.project(q.longitude,q.latitude).map((v,i)=>v-q.pixel[i]))<1e-7)""")
    for width,height in [(1366,768),(1920,1080)]:
        page.set_viewport_size({'width':width,'height':height});page.wait_for_timeout(200)
        assert page.evaluate("""()=>['#hour','#mini-calendar'].every(s=>{const r=document.querySelector(s).getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight+0.5&&r.height>0})"""),'Replay dock clipped'
    page.set_viewport_size({'width':1440,'height':900})
    screenshots=[]
    if kind=='file':
        for mode in ('driver','operator'):
            page.locator('#'+mode+'-mode').click();page.wait_for_timeout(250)
            for palette in ('day','night'):
                page.locator('[data-palette="'+palette+'"]').click();page.wait_for_timeout(250)
                if expected:page.wait_for_function(f'EV_APP.mapRenderer.stats().layer==="{palette}_overview"')
                dst=OUT/f'{mode}_{palette}.png';page.screenshot(path=str(dst));screenshots.append(dst.name)
        page.evaluate('EV_APP.mapRenderer.debugZoom(3,-300,-220)')
        if expected:page.wait_for_function('EV_APP.mapRenderer.stats().layer==="night_detail"')
        page.wait_for_timeout(250);dst=OUT/'zoomed_detail.png';page.screenshot(path=str(dst));screenshots.append(dst.name)
        await_play=page.evaluate("""async()=>{const a=EV_APP;await a.setMoment('2022-11-05',1,0);a.mapRenderer.debugZoom(2.5,-300,-180);a.mapRenderer.measureStart();document.querySelector('#play').click();return true}""")
        page.wait_for_function('EV_APP.state.hour===23 && !EV_APP.state.playing',timeout=20000)
        fps=page.evaluate('EV_APP.mapRenderer.measureStop()')
    else:fps=None
    assert not errors,errors
    out={'transport':kind,'real_browser':True,'spot_checks':10,'low_confidence_warning':True,'console_errors':errors,
        'projection_roundtrip_max_pixels':alignment,'real_osm_layers_loaded':expected,'laptop_and_1080p_dock':True,'fps_play_day_at_275_individual_zones':fps,'screenshots':screenshots}
    page.close();return out
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        results=[run_page(browser,k,u) for k,u in urls.items()]
        browser.close()
        (OUT/'results.json').write_text(json.dumps(results,indent=2),encoding='utf8');print(json.dumps(results,indent=2))
finally:server.shutdown()
