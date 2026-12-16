"""Build one presentation-ready entry page from saved result tables."""
import csv
import json
from pathlib import Path


def read(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def generate(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    results = out.parent / "ResearchV2" / "results"
    daily, peak, util = [read(out / f"{n}.csv") for n in ("daily", "peak", "util")]
    forecasts, faults = [read(results / f"{n}.csv") for n in ("forecast_metrics", "fault_metrics")]

    def weighted(model, field):
        selected = [r for r in forecasts if r["scope"] == "seen" and r["model"] == model]
        weight = "busy_n" if field == "busy_mae" else "n"
        count = sum(int(r[weight]) for r in selected)
        return sum(int(r[weight]) * float(r[field]) for r in selected) / count if count else None

    def hits(method, field):
        return sum(int(r[field]) for r in faults if r["scope"] == "seen" and r["budget"] == "1" and r["method"] == method)

    n = sum(int(r["sessions"]) for r in daily)
    stats = dict(sessions=n, energy=sum(float(r["energy"]) for r in daily)/1000,
        fault_rate=100*sum(int(r["faults"]) for r in daily)/n if n else None,
        peak=float(peak[0]["estimated_kw"]) if peak else None,
        utilization=float(util[0]["utilization"]) if util else None,
        baseline=weighted("Latest", "mae"), adaptive=weighted("Adaptive", "mae"),
        busy_baseline=weighted("Latest", "busy_mae"), busy_adaptive=weighted("Adaptive", "busy_mae"),
        boost_hits=hits("Boost", "hits"), reserve_hits=hits("Reserve10", "hits"),
        clean_hits=hits("Reserve10", "clean_hits"),
        research=(out / "research.html").exists(),
        forecasts=[dict(month=r["month"],scope=r["scope"],model=r["model"],mae=float(r["mae"]),
                        busy=float(r["busy_mae"]),over20=int(r["over20"])) for r in forecasts
                   if r["model"] in ("Latest", "Adaptive", "Boost")],
        alerts=[dict(quarter=r["quarter"],scope=r["scope"],method=r["method"],
                     budget=int(r["budget"]),alerts=int(r["alerts"]),hits=int(r["hits"]),
                     clean=int(r["clean_hits"])) for r in faults
                if r["method"] in ("Boost", "Reserve10")])
    template_path = out.parent / "templates" / "home.html"
    if template_path.exists():
        (out / "dashboard.html").write_text(
            template_path.read_text(encoding="utf-8").replace("__STATS__", json.dumps(stats)),
            encoding="utf-8")
        return
    html = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>EV Sentinel | Decision Lab</title>
<style>*{box-sizing:border-box}body{margin:0;background:#f3f8f5;color:#173630;font:15px/1.55 'Segoe UI',Arial,sans-serif}button{font:inherit;cursor:pointer}header{background:linear-gradient(120deg,#052f2c,#0b6153);color:white;padding:42px 5vw}.wrap{max-width:1200px;margin:auto}.eyebrow{color:#a5e6be;font-size:12px;letter-spacing:.2em;font-weight:800}h1{font-size:clamp(35px,5vw,60px);line-height:1.07;letter-spacing:-.04em;margin:10px 0}.lead{font-size:19px;color:#d6e9df;max-width:750px}main{max-width:1200px;margin:auto;padding:30px 24px 55px}h2{font-size:27px;margin:10px 0 16px}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.card,.kpi{background:white;border:1px solid #d9e6de;border-radius:15px;padding:20px;box-shadow:0 10px 26px #0a46300a}.tag{font-size:12px;font-weight:800;letter-spacing:.08em;color:#10705e}.card h3{font-size:24px;line-height:1.2;margin:10px 0}.card p{color:#526d62}.compare{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:17px 0}.compare div{background:#edf7ef;border-radius:9px;padding:10px}.compare small,.kpi span{display:block;color:#567166}.compare b{font-size:27px}.caution{background:#fff7e9;border-left:4px solid #dd9c37;padding:10px;border-radius:4px}.go{border:0;background:#0b6657;color:white;border-radius:8px;padding:10px 15px;font-weight:700}.kpis{display:grid;grid-template-columns:repeat(5,1fr);gap:10px}.kpi{padding:13px}.kpi b{font-size:22px;display:block}.kpi span{font-size:12px}.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:15px 0}.tabs button{border:1px solid #ccdcd1;background:white;border-radius:8px;padding:10px 14px}.tabs button[aria-selected=true]{background:#0b6657;color:white}iframe{display:none;width:100%;height:78vh;min-height:650px;border:1px solid #d9e6de;border-radius:12px;background:white}.note{font-size:13px;color:#62786e;margin-top:24px}@media(max-width:750px){.grid{grid-template-columns:1fr}.kpis{grid-template-columns:repeat(2,1fr)}}</style></head>
<body><header><div class="wrap"><div class="eyebrow">EV SENTINEL / DECISION LAB</div><h1>What happens in the next charging hour?</h1><p class="lead">Explore two operator decisions: anticipate crowded zones and use a limited review budget to investigate recorded charger-side faults.</p><button class="go" data-view="research">Explore the evidence ↓</button></div></header>
<main><h2>Two questions. Two datasets.</h2><div class="grid"><article class="card"><span class="tag">SHENZHEN · URBANEV · ZONE-HOURS</span><h3>How busy will a zone be next hour?</h3><p>Compare simple forecasts, gradient boosting and adaptive model choice on future hours.</p><div class="compare"><div><small>Latest-hour MAE</small><b id="baseline">—</b></div><div><small>Adaptive MAE</small><b id="adaptive">—</b></div></div><div class="caution" id="busy">Busy-hour errors are checked separately.</div><p><button class="go" data-view="research">Inspect forecasts →</button></p></article>
<article class="card"><span class="tag">JIAXING · CHARGING SESSIONS</span><h3>Which sessions deserve a closer look?</h3><p>Rank sessions with prior charger history and classifiers at a fixed review budget.</p><div class="compare"><div><small>Boost hits · 1% budget</small><b id="boost">—</b></div><div><small>Reserved policy · clean-history hits</small><b id="clean">—</b></div></div><div class="caution" id="tradeoff">A reserved alert list changes who is found and missed.</div><p><button class="go" data-view="research">Inspect alerts →</button></p></article></div>
<h2 style="margin-top:32px">Activity at a glance</h2><div class="kpis"><div class="kpi"><span>Jiaxing sessions</span><b id="sessions">—</b></div><div class="kpi"><span>Jiaxing MWh delivered</span><b id="energy">—</b></div><div class="kpi"><span>Recorded fault rate</span><b id="rate">—</b></div><div class="kpi"><span>Jiaxing estimated peak kW</span><b id="peak">—</b></div><div class="kpi"><span>Shenzhen utilization</span><b id="util">—</b></div></div>
<section id="details" style="margin-top:34px"><h2>Open the detailed views</h2><div class="tabs"><button data-view="research">Research experiments</button><button data-view="core">Charging overview</button><button id="close" hidden>Close view</button></div><iframe id="view" title="Detailed results"></iframe></section><p class="note">The datasets describe different cities and are analyzed separately. Peak load is estimated from session energy and duration. Fault scores rank recorded outcomes; they are not a physical diagnosis. Cost scenarios are illustrative.</p></main>
<script>const S=__STATS__,f=(x,d=2)=>x==null?'—':Number(x).toLocaleString('en-US',{maximumFractionDigits:d,minimumFractionDigits:d});function put(id,v){document.getElementById(id).textContent=v}put('sessions',f(S.sessions,0));put('energy',f(S.energy));put('rate',f(S.fault_rate)+'%');put('peak',f(S.peak));put('util',f(S.utilization)+'%');put('baseline',f(S.baseline)+' pp');put('adaptive',f(S.adaptive)+' pp');put('boost',f(S.boost_hits,0));put('clean',f(S.clean_hits,0));if(S.busy_baseline!=null)put('busy','Busy-hour MAE: '+f(S.busy_baseline)+' → '+f(S.busy_adaptive)+' pp. Lower is better.');if(S.boost_hits)put('tradeoff','Total hits at 1% budget: '+f(S.boost_hits,0)+' → '+f(S.reserve_hits,0)+'; clean-history hits: '+f(S.clean_hits,0)+'.');const frame=document.getElementById('view');function openView(k){if(k==='research'&&!S.research)k='core';frame.style.display='block';frame.src=k+'.html';document.querySelectorAll('.tabs [data-view]').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.view===k)));document.getElementById('close').hidden=false;document.getElementById('details').scrollIntoView({behavior:'smooth'})}document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>openView(b.dataset.view));document.getElementById('close').onclick=()=>{frame.style.display='none';frame.src='about:blank';document.getElementById('close').hidden=true};</script></body></html>'''
    (out / "dashboard.html").write_text(html.replace("__STATS__", json.dumps(stats)), encoding="utf-8")


if __name__ == "__main__":
    generate(Path(__file__).resolve().parent / "build")
