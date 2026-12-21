import fs from 'node:fs';
import {spawn} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
import assert from 'node:assert/strict';
const folder=path.resolve(import.meta.dirname,'..','..'), fixtures=JSON.parse(fs.readFileSync(path.join(folder,'tools/build/ui_samples.json'),'utf8'));
const chrome=process.env.CHROME_EXE||'C:/Program Files/Google/Chrome/Application/chrome.exe', port=9338, profile='C:/workspace/ev-sentinel-test-'+Date.now();
const proc=spawn(chrome,['--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--remote-debugging-port='+port,'--user-data-dir='+profile,'--window-size=1440,900','about:blank'],{windowsHide:true,stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));let ws,serial=0,pending=new Map(),errors=[];
async function ready(fn,ms=15000){const until=Date.now()+ms;while(Date.now()<until){try{const a=await fn();if(a)return a}catch{}await sleep(100)}throw Error('Timed out')}
function send(method,params={}){return new Promise((resolve,reject)=>{let id=++serial;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}))})}
async function evalJS(expression){const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);return r.result.value}
async function shot(name){let r=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync('C:/workspace/ev-'+name+'.png',Buffer.from(r.data,'base64'))}
const results=[];
try{
 const tab=await ready(async()=>{let r=await fetch('http://127.0.0.1:'+port+'/json/list');return (await r.json()).find(t=>t.type==='page')});
 ws=new WebSocket(tab.webSocketDebuggerUrl);await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j});ws.onmessage=({data})=>{const m=JSON.parse(data);if(m.id){const p=pending.get(m.id);if(p){pending.delete(m.id);m.error?p.reject(Error(m.error.message)):p.resolve(m.result)}}else if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.exception?.description||m.params.exceptionDetails.text);else if(m.method==='Log.entryAdded'&&m.params.entry.level==='error')errors.push(m.params.entry.text);else if(m.method==='Runtime.consoleAPICalled'&&m.params.type==='error')errors.push(m.params.args.map(a=>a.description||a.value).join(' '))};
 await send('Runtime.enable');await send('Log.enable');await send('Page.enable');
 for(const [name,url] of [['file',pathToFileURL(path.join(folder,'index.html')).href],['http','http://127.0.0.1:8765/index.html']]){
 errors=[];await send('Page.navigate',{url});await ready(()=>evalJS('!!window.EV_LAB && document.readyState==="complete"'));
 let start=await evalJS('performance.getEntriesByType("navigation")[0].loadEventEnd');if(name==='file')await shot('start');
 let first=await evalJS('(async()=>{let s=performance.now();document.querySelector("[data-mode=driver]").click();while(!EV_APP.state.data)await new Promise(r=>setTimeout(r,10));return performance.now()-s})()');
 assert.equal(await evalJS('EV_APP.mapRenderer.zoneCount'),275);
 for(const f of fixtures.samples){const values=await evalJS('(async()=>{const f='+JSON.stringify(f)+';const a=EV_APP;await a.setMoment(f.date,f.horizon,f.hour);a.selectZone(f.zone);document.querySelector("#reveal").click();return ["prediction","actual","lower","upper"].map(k=>Number(document.querySelector("#detail-"+k).dataset.bp))})()');assert.deepEqual(values,[f.prediction,f.actual,f.lower,f.upper],JSON.stringify(f))}
 const sat=await evalJS('(async()=>{const f='+JSON.stringify(fixtures.saturated)+';await EV_APP.setMoment(f.date,f.horizon,f.hour);EV_APP.selectZone(f.zone);document.querySelector("#reveal").click();return {warning:!!document.querySelector("#confidence-warning"),actual:Number(document.querySelector("#detail-actual").dataset.bp)}})()');assert.equal(sat.warning,true);assert.equal(sat.actual,10000);
 if(name==='file')await shot('driver');
 await evalJS('document.querySelector("#operator-mode").click()');await ready(()=>evalJS('!document.querySelector("#operator-side").hidden && document.querySelectorAll(".pulse-row").length===3'));if(name==='file')await shot('operator');
 await evalJS('document.querySelector("#accuracy-detail").open=true');await ready(()=>evalJS('!!document.querySelector("#hour-errors svg")'));
 await evalJS('document.querySelector("#evidence-mode").click()');
 for(const t of ['normal','lastweek','factors','holidays','odd','models','failures','limits']){await evalJS('document.querySelector("[data-tab='+t+']").click()');await ready(()=>evalJS('!!document.querySelector("#lab-content .source")'));if(t==='normal')await ready(()=>evalJS('!document.querySelector("#references")?.textContent.includes("Loading")'));assert.ok(await evalJS('document.querySelector("#lab-content h2").textContent.length>0'));if(t==='models'&&name==='file')await shot('models')}
 await evalJS('document.querySelector("[data-tab=failures]").click()');await ready(()=>evalJS('!!document.querySelector("#lab-failure")'));
 for(const option of ['saturation','precision','adaptive']){await evalJS('(()=>{let s=document.querySelector("#lab-failure");s.value="'+option+'";s.dispatchEvent(new Event("change"))})()');await ready(()=>evalJS('!!document.querySelector("#lab-content .source")'))}
 await sleep(300);assert.deepEqual(errors,[],name+' console errors');
 results.push({protocol:name,initial_load_ms:Math.round(start),first_day_render_ms:Math.round(first),random_zone_hours:10,values_per_zone_hour:4,saturated_warning:sat.warning,evidence_tabs:8,console_errors:errors.length});console.log(JSON.stringify(results.at(-1)));
 }
 fs.writeFileSync(path.join(folder,'tools/build/browser_test_results.json'),JSON.stringify(results,null,2));
}finally{ws?.close();proc.kill()}
