"""Write one local entry page for the core and research views."""
from pathlib import Path


def generate(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    has_research = (out / "research.html").is_file()
    initial = "research" if has_research else "core"
    html = '''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>EV Sentinel | Dashboard</title>
<style>
*{box-sizing:border-box}body{margin:0;font:15px/1.5 "Segoe UI",Arial,sans-serif;background:#eff4f2;color:#153f37}
header{background:#073f36;color:#fff;padding:18px 4vw 16px}small{letter-spacing:.15em;color:#a5dfce;font-weight:700}
h1{font-size:27px;margin:3px 0 9px}nav{display:flex;gap:7px;flex-wrap:wrap}
button{background:#e3f0e9;color:#103d34;border:0;border-radius:6px;padding:8px 14px;font:inherit;cursor:pointer}
button[aria-selected=true]{background:#a9e990;font-weight:700}main{padding:12px 4vw}
#hint{margin:0 0 8px;color:#41665c}iframe{width:100%;height:calc(100vh - 183px);min-height:620px;
border:1px solid #d7e5de;border-radius:10px;background:white}p.note{font-size:12px;color:#58736a}
</style>
<header><small>EV SENTINEL</small><h1>Charging analytics and research</h1>
<nav><button id="research" type="button">Research experiments</button><button id="core" type="button">Charging overview</button></nav></header>
<main><p id="hint"></p><iframe id="view" title="EV Sentinel view"></iframe>
<p class="note">Jiaxing sessions and Shenzhen zone-hours are analyzed separately. Results are retrospective.</p></main>
<script>
const frame=document.querySelector('#view'),hint=document.querySelector('#hint');
function show(id){
  document.querySelectorAll('nav button').forEach(b=>b.setAttribute('aria-selected',String(b.id===id)));
  frame.src=id==='core'?'core.html':'research.html';
  frame.title=id==='core'?'Charging overview':'Research experiments';
  hint.textContent=id==='core'?'Sessions, energy, estimated load, utilization and baseline models.'
    :'Adaptive forecasting, fault review, anomaly impact, uncertainty and statistical tests.';
}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>show(b.id));
show('__INITIAL__');
</script></html>'''
    (out / "dashboard.html").write_text(html.replace("__INITIAL__", initial), encoding="utf8")


if __name__ == "__main__":
    generate(Path(__file__).resolve().parent / "build")
