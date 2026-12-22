'use strict';
/* Optional, deterministic replay assistant. No network or local-file fetches. */
(() => {
const percent = n => (n / 100).toFixed(2) + '%';
const count = n => Math.round(n).toLocaleString('en-US');
const hour = n => String(n).padStart(2, '0') + ':00';
const supported = mode => mode === 'driver'
  ? 'I can recommend nearby zones, compare road distances, find quiet zones or estimated free ports, compare zones, show details, find the best archived forecast hour, and explain reliability.'
  : 'I can brief the network, find pressure or spare capacity, compare hours, list later archived pressure, show zone details, measure errors so far, and explain reliability.';
const QUESTIONS=Object.freeze({
  driver:Object.freeze([
    {id:'recommend',label:'Recommend a charging zone',command:'recommend a zone'},
    {id:'why',label:'Why this recommendation?',command:'why this one'},
    {id:'closest',label:'Closest zone by checked road routes',command:'closest zone'},
    {id:'quietest',label:'Quietest nearby zone',command:'quietest zone'},
    {id:'free',label:'Most estimated free ports nearby',command:'most free ports'},
    {id:'compare',label:'Compare two zones',command:'compare',zones:2},
    {id:'details',label:'Details of a zone',command:'details of',zones:1},
    {id:'best',label:'Best archived forecast hour for a zone',command:'best hour for',zones:1},
    {id:'reliability',label:'How reliable are these forecasts?',command:'how reliable is this'}
  ].map(q=>Object.freeze(q))),
  operator:Object.freeze([
    {id:'brief',label:'Network briefing',command:'network briefing'},
    {id:'pressure',label:'Where is pressure highest?',command:'where is pressure highest'},
    {id:'spare',label:'Where is spare capacity?',command:'where is spare capacity'},
    {id:'change',label:'What changed since the previous hour?',command:'what changed since last hour'},
    {id:'later',label:'Which zones exceed 80% later on this date?',command:'which zones pass 80% later'},
    {id:'details',label:'Details of a zone',command:'details of',zones:1},
    {id:'errors',label:'Largest forecast errors so far today',command:'where was the forecast most wrong so far'},
    {id:'reliability',label:'How reliable are these forecasts?',command:'how reliable is this'}
  ].map(q=>Object.freeze(q)))
});
function intent(input,mode) {
  const q=String(input).toLowerCase().trim().replace(/[?.!]+$/,'').replace(/\s+/g,' ');
  if(!q)return mode==='driver'?'recommend':'brief';
  const fixed=QUESTIONS[mode]?.find(row=>row.command===q&&!row.zones);
  if(fixed)return fixed.id;
  if(/^details(?: of)? zone \d+$/.test(q))return 'details';
  if(mode==='driver') {
    if(/^compare zone \d+ and (?:zone )?\d+$/.test(q))return 'compare';
    if(/^best hour(?: for)? zone \d+$/.test(q))return 'best';
    const aliases={'recommend':'recommend','closest':'closest','how reliable':'reliability'};
    if(Object.hasOwn(aliases,q))return aliases[q];
  }else if(mode==='operator'&&q==='briefing')return 'brief';
  return 'unsupported';
}
function create(A) {
  const S = A.state, Z = A.Z;
  let epoch = 0, lastRecommendation = null, pending = null, navigation = 0, navigating = false;
  function signature() {
    return JSON.stringify([S.mode,S.date,S.hour,S.h,S.radius,S.point,S.pointEdge,S.departureMode,S.reveal,A.driverActualAllowed?.(),S.data?.date,S.data?.horizon]);
  }
  function cancel() { epoch++; }
  function snapshot() {
    if (!S.data || S.data.date !== S.date || S.data.horizon !== S.h) return null;
    const d = S.data, t = S.hour, allowActual=S.mode==='operator'||(A.driverActualAllowed ? A.driverActualAllowed() : S.reveal);
    return {key:signature(), mode:S.mode, date:S.date, hour:t, h:S.h, data:d,
      radius:S.radius, point:S.point && [...S.point], edge:S.pointEdge, departure:S.departureMode,
      reveal:S.mode === 'driver' && (A.driverActualAllowed ? A.driverActualAllowed() : S.reveal),
      context:`Historical replay · ${S.date} ${hour(t)} · ${S.h}-hour forecast lead`,
      rows:Z.map((z,i)=>({i,id:z.id,ports:z.ports,p:A.value(i),free:A.free(i),
        observed:allowActual?A.actual(i,t):undefined,lower:d.lower[A.ix(i)],upper:d.upper[A.ix(i)],low:!!d.low_confidence_asof[A.ix(i)],words:A.busyWords(A.value(i))}))};
  }
  function near(c, includeFull = false) {
    return A.nearbyZones(c.point,c.radius,'distance').map(r=>({...c.rows[r.i],dist:r.dist})).filter(r=>includeFull || r.free >= 1);
  }
  async function routes(c, rows, valid) {
    const checked = [], successes = [];
    let graph;
    try { graph = await A.getRouting(); } catch { return {checked,successes}; }
    for (const row of rows) {
      if (!valid() || navigating) break;
      checked.push(row.i);
      try {
        const r = await graph.route(A.mapRenderer.project(...c.point), A.mapRenderer.project(Z[row.i].longitude,Z[row.i].latitude), {departureMode:c.departure,startEdge:c.edge});
        if (!valid()) break;
        if (!r.ok || (!r.coverageComplete && r.routeUncertain) || !r.points?.length) continue;
        const geo = r.points.map(p=>window.EV_MAP.unproject(A.mapRenderer.meta,...p));
        const km = geo.slice(1).reduce((s,p,j)=>s+A.hav(geo[j],p),0);
        successes.push({...row,km,routeUncertain:r.routeUncertain,endKm:A.hav(geo.at(-1),[Z[row.i].longitude,Z[row.i].latitude])});
      } catch { /* The shared routing worker may replace a queued request. */ }
    }
    successes.sort((a,b)=>a.km-b.km || a.i-b.i);
    return {checked,successes};
  }
  function card(c, row, title, reason = '') {
    const i=row.i, hasActual=c.mode==='operator'||c.reveal;
    return {i,title, text:`Zone ${row.id}: predicted ${percent(row.p)} (${row.words.toLowerCase()}); forecast range ${percent(row.lower)}–${percent(row.upper)}. Estimated free ports ${count(row.free)} / ${count(row.ports)}.`+
      (row.km !== undefined ? ` Road distance ${row.km.toFixed(2)} km.` : row.dist !== undefined ? ` Straight-line distance ${row.dist.toFixed(2)} km; road distance not checked.` : '')+
      (row.endKm > .01 ? ` End access gap ${row.endKm.toFixed(2)} km is not a mapped driving road.` : '')+
      (row.routeUncertain ? ' Mapped route needs review; entrance or detour is uncertain.' : '')+
      (row.low ? ' Low-confidence forecast.' : '')+
      (hasActual ? ` Recorded occupancy at selected hour ${percent(row.observed)}.` : ''), reason};
  }
  function alternatives(c, best, candidates) {
    const result=[];
    const quieter=candidates.filter(r=>r.i!==best.i && r.p<best.p).sort((a,b)=>a.p-b.p||a.dist-b.dist)[0];
    const more=candidates.filter(r=>r.i!==best.i && r.free>best.free).sort((a,b)=>b.free-a.free||a.dist-b.dist)[0];
    if(quieter)result.push(card(c,quieter,'Quieter alternative',`Lower predicted occupancy; ${quieter.dist.toFixed(2)} km straight line versus ${best.dist.toFixed(2)} km for the recommendation. Road distance and forecast confidence may change the choice.`));
    if(more)result.push(card(c,more,'More estimated free ports',`More estimated free ports; predicted occupancy ${percent(more.p)} versus ${percent(best.p)} for the recommendation. Straight-line distance ${more.dist.toFixed(2)} km versus ${best.dist.toFixed(2)} km; route not checked.`));
    return {cards:result,text:(!quieter?' No candidate is quieter.':'')+(!more?' No candidate has more estimated free ports.':'')};
  }
  async function driver(c, kind, valid) {
    if(!c.point)return {text:'Click a mapped road to place your car. Then I can compare nearby zones.'};
    const candidates=near(c), all=near(c,true);
    if(kind==='why')kind='recommend';
    if(!candidates.length && kind!=='closest')return {text:`No zones within the selected ${c.radius} km radius have at least one estimated free port. Increase the radius or move the car.`};
    let chosen, checked=[], compromise=false;
    if(kind==='recommend') {
      const preferred=candidates.filter(r=>r.upper<8000&&!r.low);
      if(preferred.length) {
        const result=await routes(c,preferred.slice(0,5),valid); checked=result.checked; chosen=result.successes[0];
      } else {
        compromise=true;
        const lowest=candidates.slice().sort((a,b)=>a.p-b.p||a.dist-b.dist)[0];
        const result=await routes(c,[lowest],valid);checked=result.checked;chosen=result.successes[0];
      }
    } else if(kind==='closest') {
      if(!all.length)return {text:`No zones in the selected ${c.radius} km radius. Increase the radius or move the car.`};
      const result=await routes(c,all.slice(0,5),valid);checked=result.checked;chosen=result.successes[0];
    } else {
      chosen=candidates.slice().sort(kind==='free'?(a,b)=>b.free-a.free||a.dist-b.dist:(a,b)=>a.p-b.p||a.dist-b.dist)[0];
      const result=await routes(c,[chosen],valid);checked=result.checked;chosen=result.successes[0];
    }
    const checkText=checked.length?' Road routes checked: '+checked.map(i=>'Zone '+Z[i].id).join(', ')+'.':'';
    if(!chosen)return {text:'No usable road route was found for the checked zones. A dashed direction indicator is not a driving route.'+checkText,checked};
    const reason=kind==='closest'?'Shortest successful road route among the checked zones; other zones were not routed.':compromise?'Compromise: no candidate has both an upper forecast range below 80% and no low-confidence flag. This candidate has the lowest predicted occupancy.':kind==='recommend'?'Shortest successful road route among the nearest eligible zones checked. Upper forecast range is below 80%, with no forecast-time low-confidence flag.':kind==='free'?'Most estimated free ports among candidates in the selected radius.':'Lowest predicted occupancy among candidates in the selected radius.';
    const alt=kind==='recommend'?alternatives(c,chosen,candidates):{cards:[],text:''};
    if(kind==='recommend')lastRecommendation={key:c.key,i:chosen.i};
    return {text:reason+checkText+alt.text,cards:[card(c,chosen,kind==='closest'?'Closest checked road route':'Suggested zone',reason),...alt.cards],checked,selected:chosen.i};
  }
  async function operator(c,kind,valid) {
    const rows=c.rows,ports=Z.reduce((n,z)=>n+z.ports,0),weighted=rows.reduce((n,r)=>n+r.p*r.ports,0)/ports;
    let change=null, previousLabel='';
    if(c.hour>0) {
      change=weighted-Z.reduce((n,z,i)=>n+c.data.prediction[A.ix(i,c.hour-1)]*z.ports,0)/ports;
      previousLabel=hour(c.hour-1);
    } else {
      const j=A.D.indexOf(c.date);
      if(j>0)try {
        const d=await A.loadDay(A.D[j-1],c.h);
        if(!valid())return null;
        change=weighted-Z.reduce((n,z,i)=>n+d.prediction[A.ix(i,23)]*z.ports,0)/ports;
        previousLabel=A.D[j-1]+' '+hour(23);
      }catch { /* Leave the previous-hour comparison explicitly unavailable. */ }
    }
    const delta=change===null?'Previous-hour comparison unavailable.':`Change from ${previousLabel}: ${change>=0?'+':''}${(change/100).toFixed(2)} percentage points.`;
    if(kind==='later') {
      const future=rows.map(r=>{
        let t=c.hour+1;while(t<24&&c.data.prediction[A.ix(r.i,t)]<=8000)t++;
        return {...r,t};
      }).filter(r=>r.t<24);
      return {text:`Archived forecasts after the selected hour on this date, inspected after the fact: ${future.length} zones exceed 80%. These are not live alerts.`,cards:future.map(r=>card(c,r,'Later archived pressure',`First later forecast above 80% at ${hour(r.t)}: ${percent(c.data.prediction[A.ix(r.i,r.t)])}. Card values use the selected hour.`)),later:future.map(r=>({i:r.i,t:r.t}))};
    }
    if(kind==='errors') {
      const ranked=rows.map(r=>{
        let total=0;for(let t=0;t<=c.hour;t++)total+=Math.abs(c.data.prediction[A.ix(r.i,t)]-A.actual(r.i,t));
        return {...r,mae:total/(c.hour+1)/100};
      }).sort((a,b)=>b.mae-a.mae||a.i-b.i);
      return {text:`Largest mean absolute forecast errors on this date, from ${hour(0)} through ${hour(c.hour)} only. Flagged observations are included.`,cards:ranked.slice(0,3).map(r=>card(c,r,'Largest error so far',`Measured MAE ${r.mae.toFixed(3)} occupancy percentage points.`)),errors:ranked.slice(0,3).map(r=>({i:r.i,mae:r.mae}))};
    }
    const pressured=rows.slice().sort((a,b)=>b.p*b.ports-a.p*a.ports||a.i-b.i).slice(0,3);
    const spare=rows.slice().sort((a,b)=>b.free-a.free||a.i-b.i).slice(0,3);
    const cards=[];
    if(kind!=='spare') for(const r of pressured) {
      cards.push(card(c,r,'Pressured — estimated occupied ports',`${count(r.ports-r.free)} estimated occupied ports.`));
      const redirect=rows.filter(a=>a.i!==r.i&&a.p<5000&&a.free>=1).map(a=>({...a,dist:A.hav([Z[r.i].longitude,Z[r.i].latitude],[Z[a.i].longitude,Z[a.i].latitude])})).filter(a=>a.dist<=3).sort((a,b)=>a.dist-b.dist||a.i-b.i)[0];
      if(redirect)cards.push(card(c,redirect,`Possible redirect from Zone ${r.id}`,`${redirect.dist.toFixed(2)} km straight line from the pressured zone. No guarantee drivers will move; road access not checked.`));
      else cards[cards.length-1].reason+=' No possible redirect below 50% predicted with free ports within 3 km straight line.';
    }
    if(kind!=='pressure')for(const r of spare)cards.push(card(c,r,'Underused — estimated free ports','Ranked by estimated free ports, rather than occupancy percentage.'));
    const flagged=rows.map(r=>{
      const f=c.data.flags[A.ix(r.i)],names=[];
      if(f&1)names.push('flatline');if(f&2)names.push('possible reporting issue');if(f&4)names.push('at recorded capacity');if(r.low)names.push('low-confidence forecast');
      return {...r,names};
    }).filter(r=>r.names.length);
    const flagCounts=[['flatline',1],['possible reporting issue',2],['at recorded capacity',4]].map(([name,bit])=>`${rows.filter(r=>c.data.flags[A.ix(r.i)]&bit).length} ${name}`);
    flagCounts.push(`${rows.filter(r=>r.low).length} low-confidence forecast`);
    return {text:`Predicted port-weighted network occupancy ${percent(weighted)}. ${delta} ${rows.filter(r=>r.p>8000).length} zones above 80% predicted. Pressure ranks estimated occupied ports; underuse ranks estimated free ports. Flags at the selected hour: ${flagCounts.join('; ')}.`,cards:kind==='change'?[]:cards,
      flags:flagged.map(r=>card(c,r,'Check data',r.names.join('; '))),weighted,change,above:rows.filter(r=>r.p>8000).length};
  }
  async function answer(input='') {
    const ticket=++epoch,c=snapshot(),valid=()=>ticket===epoch&&signature()===c?.key;
    if(!c)return {text:'Waiting for the selected replay data. Try again when the day has loaded.',context:`Historical replay · ${S.date} ${hour(S.hour)} · ${S.h}-hour forecast lead`};
    const kind=intent(input,c.mode);let response;
    const missing=[...String(input).matchAll(/\bzone\s*(\d+)\b/gi)].map(m=>m[1]).find(id=>!Z.some(z=>String(z.id)===id));
    if(missing&&kind!=='unsupported')response={text:`Zone ${missing} is not in the loaded Shenzhen zones. Choose an ID shown on the map. ${supported(c.mode)}`};
    else if(kind==='unsupported')response={text:'The loaded replay cannot answer that. '+supported(c.mode)};
    else if(kind==='reliability') {
      try {
        const e=await A.evidenceData();if(!valid())return null;
        const m=e.metrics.find(r=>r.horizon===c.h&&r.model==='ML'&&r.sample==='clean'&&r.segment==='overall');
        const cov=(sample,segment)=>e.coverage.find(r=>r.horizon===c.h&&r.model==='ML'&&r.sample===sample&&r.segment===segment);
        const overall=cov('clean','overall'),nearFull=cov('clean','actual_ge80'),full=cov('clean_saturated','overall');
        response={text:m&&overall&&nearFull&&full?`Pooled retrospective evaluation for this forecast lead: clean MAE ${m.mae_pp.toFixed(3)} occupancy percentage points. Measured interval coverage ${ (overall.coverage*100).toFixed(2)}%; near full capacity (recorded occupancy ≥80%) ${(nearFull.coverage*100).toFixed(2)}%; saturated ${(full.coverage*100).toFixed(2)}%. Coverage is weaker near full capacity. These archive-wide measurements are not a guarantee for this hour or zone. Estimated free ports are not reservations; occupancy cannot tell us waiting time.`:'The loaded evidence does not contain the required error and coverage measurements. '+supported(c.mode)};
      }catch {response={text:'The saved evidence could not be loaded. '+supported(c.mode)};}
    } else if(['details','compare','best'].includes(kind)) {
      const ids=[...String(input).matchAll(/\b(?:zone\s*)?(\d+)\b/gi)].map(m=>m[1]);
      const indices=ids.map(id=>Z.findIndex(z=>String(z.id)===id));
      const unknown=indices.findIndex(i=>i<0);
      if(unknown>=0)response={text:`Zone ${ids[unknown]} is not in the loaded Shenzhen zones. Choose an ID shown on the map. ${supported(c.mode)}`};
      else if(kind==='compare'&&indices.length!==2)response={text:'Give two zone IDs to compare.'};
      else {
        const chosen=indices.length?indices:S.zone!==null?[S.zone]:[];
        if(!chosen.length)response={text:'Give a zone ID or select a zone on the map.'};
        else if(kind==='best') {
          const i=chosen[0];let t=0;
          for(let h=1;h<24;h++)if(c.data.prediction[A.ix(i,h)]<c.data.prediction[A.ix(i,t)])t=h;
          response={text:`This compares archived forecasts after the fact across this date. Zone ${Z[i].id} has its lowest predicted occupancy at ${hour(t)}: ${percent(c.data.prediction[A.ix(i,t)])}. Card values use the selected hour.`,cards:[card(c,c.rows[i],'Zone details')],bestHour:t};
        }else response={text:kind==='compare'?'Same selected replay hour and forecast lead. Lower occupancy and more estimated free ports can favour different zones.':'Values for the selected replay hour.',cards:chosen.map(i=>card(c,c.rows[i],'Zone details'))};
      }
    }else response=c.mode==='driver'?await driver(c,kind,valid):await operator(c,kind,valid);
    if(!valid()||!response)return null;
    return {...response,context:c.context,key:c.key,mode:c.mode};
  }
  function choose(id,zone=null,other=null) {
    const q=QUESTIONS[S.mode]?.find(q=>q.id===id);
    const valid=i=>Number.isInteger(i)&&i>=0&&i<Z.length;
    if(!q||q.zones&&(!valid(zone)||q.zones===2&&(!valid(other)||zone===other)))return Promise.resolve(null);
    const command=q.command+(q.zones?' zone '+Z[zone].id:'')+(q.zones===2?' and zone '+Z[other].id:'');
    return answer(command);
  }
  function reset() {
    cancel();navigation++;navigating=false;pending=null;lastRecommendation=null;
  }
  async function navigate(i, driveIn3d=false) {
    if(S.mode!=='driver'||!Number.isInteger(i)||!Z[i])return {ok:false,text:'Choose a driver charging zone.'};
    cancel();const token=++navigation;pending=null;
    if(!S.point){pending=i;return {ok:false,pending:true,text:'Click a mapped road to place your car. I will continue to the zone you picked.'};}
    navigating=true;
    const context=()=>JSON.stringify([S.mode,S.date,S.hour,S.h,S.radius,S.point,S.pointEdge,S.departureMode]);
    const routeContext=context();
    try {
      // selectZone owns the existing route token, details drawer, arrows and map fit.
      A.closeDrawer?.();S.compareMode=false;
      await A.selectZone(i);
      if(token!==navigation||S.zone!==i||context()!==routeContext)return {stale:true};
      const r=S.route;
      if(!r?.ok||r.zone!==i)return {ok:false,text:`No road route to Zone ${Z[i].id}. A dashed line is direction only. The drive was not started.`};
      if(driveIn3d&&!A.is3d())await A.switch3d();
      if(token!==navigation||S.zone!==i||S.route!==r||context()!==routeContext)return {stale:true};
      if(A.is3d())A.startDrive();
      return {ok:true,i,drive:!A.is3d(),text:`Zone ${Z[i].id} selected. Road route ${r.km.toFixed(2)} km. ${A.is3d()?'Drive route animation started.':'Use Drive in 3D to animate this route.'}`};
    }finally{if(token===navigation)navigating=false;}
  }
  return {answer,choose,reset,snapshot,signature,cancel,navigate,get pending(){return pending;},clearPending(){pending=null;},get navigating(){return navigating;},get recommendation(){return lastRecommendation;}};
}
window.EV_CHAT_ENGINE={create,intent,questions:QUESTIONS};
if(!window.EV_APP || !document.getElementById('assistant-panel') || !document.getElementById('assistant-toggle'))return;
const A=window.EV_APP,engine=create(A),$=id=>document.getElementById(id),panel=$('assistant-panel'),toggle=$('assistant-toggle');
let opened=false,mode=null,key='',refreshTimer=null,revision=0,turn=0,manualRouting=false,working=false;
const histories={driver:[],operator:[]};
panel.innerHTML='<div class="assistant-heading"><div><strong>Replay assistant</strong><small>Offline · saved data only</small></div><div class="assistant-header-actions"><button id="assistant-clear" type="button">Clear all</button><button id="assistant-close" type="button" aria-label="Close assistant">×</button></div></div><div id="assistant-questions"><label for="assistant-question">Choose a question</label><select id="assistant-question" aria-label="Supported questions"></select><div id="assistant-zone-fields" hidden><label for="assistant-zone">Zone</label><select id="assistant-zone" aria-label="First zone"></select><div id="assistant-second-zone-field" hidden><label for="assistant-second-zone">Second zone</label><select id="assistant-second-zone" aria-label="Second zone"></select></div></div><button id="assistant-run" type="button" disabled>Show answer</button></div><div id="assistant-context"></div><div id="assistant-transcript" role="region" aria-label="Assistant conversation" tabindex="0"><p id="assistant-empty" class="muted">Choose a question to get started.</p><div id="assistant-current" role="status" aria-live="polite"></div><div id="assistant-log" role="log" aria-live="polite"></div></div>';
function renderAnswer(el,r) {
  el.replaceChildren();
  const context=document.createElement('small');context.className='assistant-stamp';context.textContent=r.context||engine.snapshot()?.context||'';el.append(context);
  const p=document.createElement('p');p.textContent=r.text;el.append(p);
  function addCards(parent,cards) {
    for(const card of cards||[]) {
      const box=document.createElement('div');box.className='assistant-card';
      const title=document.createElement('strong');title.textContent=card.title;box.append(title);
      const body=document.createElement('p');body.textContent=card.text;box.append(body);
      if(card.reason){const reason=document.createElement('p');reason.className='assistant-reason';reason.textContent=card.reason;box.append(reason);}
      const button=document.createElement('button');button.type='button';button.dataset.chatZone=card.i;
      button.textContent=mode==='driver'?'Navigate here':'Show on map';button.setAttribute('aria-label',button.textContent+' — Zone '+A.Z[card.i].id);
      button.onclick=()=>{if(mode==='driver')navigate(card.i);else{A.closeDrawer();A.state.compareMode=false;A.selectZone(card.i);A.mapRenderer.focusZone(card.i);}};
      box.append(button);parent.append(box);
    }
  }
  addCards(el,r.cards);
  if(r.flags?.length){const details=document.createElement('details'),summary=document.createElement('summary');summary.textContent='Zones with flags worth checking';details.append(summary);addCards(details,r.flags);el.append(details);}
  if(r.drive){const b=document.createElement('button');b.textContent='Drive in 3D';b.onclick=()=>navigate(r.i,true);el.append(b);}
}

function renderLog(){
  const log=$('assistant-log');log.replaceChildren();
  for(const item of histories[mode]||[]) {
    const q=document.createElement('p');q.className='assistant-question';q.textContent=item.q;log.append(q);
    const a=document.createElement('div');a.className='assistant-answer';renderAnswer(a,item.r);log.append(a);
  }
  $('assistant-empty').hidden=!!$('assistant-current').textContent||!!(histories[mode]?.length);
}
function option(select,value,label){
  const el=document.createElement('option');el.value=value;el.textContent=label;select.append(el);
}
function questions(){
  const select=$('assistant-question');select.replaceChildren();option(select,'','Choose a question…');
  for(const q of QUESTIONS[mode])option(select,q.id,q.label);
  select.value='';
  for(const id of ['assistant-zone','assistant-second-zone']) {
    const field=$(id);field.replaceChildren();option(field,'','Choose a zone…');
    A.Z.forEach((z,i)=>option(field,String(i),'Zone '+z.id));
    field.value=Number.isInteger(A.state.zone)?String(A.state.zone):'';
  }
  updateQuestion();
}
function zoneIndex(id){
  const value=$(id).value;
  return /^\d+$/.test(value)&&Number(value)<A.Z.length?Number(value):null;
}
function updateQuestion(){
  const q=QUESTIONS[mode]?.find(q=>q.id===$('assistant-question').value);
  $('assistant-zone-fields').hidden=!q?.zones;
  $('assistant-second-zone-field').hidden=q?.zones!==2;
  const first=zoneIndex('assistant-zone'),second=zoneIndex('assistant-second-zone');
  $('assistant-run').disabled=working||!q||!!q.zones&&(first===null||q.zones===2&&(second===null||first===second));
}
async function refresh(){
  if(!opened||!['driver','operator'].includes(A.state.mode)||engine.navigating)return;
  if(A.state.route?.loading){$('assistant-current').textContent='The selected road route is loading. The summary will refresh when it finishes.';$('assistant-empty').hidden=true;return;}
  const seq=++revision,expected=engine.signature();
  $('assistant-current').textContent='Reading selected replay data…';$('assistant-empty').hidden=true;
  const r=await engine.choose(mode==='driver'?'recommend':'brief');
  if(opened&&r&&seq===revision&&expected===engine.signature())renderAnswer($('assistant-current'),r);
}
function sync(){
  const active=['driver','operator'].includes(A.state.mode);toggle.hidden=!active;
  if(!active){close();return;}
  if(!opened)return;
  if(mode!==A.state.mode){
    mode=A.state.mode;engine.reset();key='';turn++;working=false;manualRouting=false;
    $('assistant-current').replaceChildren();questions();renderLog();
  }
  panel.dataset.palette=$('map-stage').dataset.palette;
  const next=engine.signature(),routeReady=manualRouting&&A.state.route&&!A.state.route.loading;
  if(routeReady)manualRouting=false;
  if(next===key&&!routeReady)return;
  key=next;revision++;engine.cancel();clearTimeout(refreshTimer);
  $('assistant-context').textContent=engine.snapshot()?.context||'Loading selected replay…';
  if(engine.pending!==null&&A.state.point){const i=engine.pending;engine.clearPending();navigate(i);return;}
  refreshTimer=setTimeout(refresh,180);
}
function close(){
  opened=false;panel.hidden=true;toggle.setAttribute('aria-expanded','false');$('workspace').classList.remove('chat-open');
  clearTimeout(refreshTimer);revision++;turn++;working=false;engine.cancel();engine.clearPending();
}
function open(){
  if(!['driver','operator'].includes(A.state.mode))return;
  opened=true;panel.hidden=false;toggle.setAttribute('aria-expanded','true');$('workspace').classList.add('chat-open');
  mode=A.state.mode;key='';$('assistant-current').replaceChildren();questions();renderLog();sync();
}
async function ask(id=$('assistant-question').value){
  const q=QUESTIONS[mode]?.find(q=>q.id===id);
  if(!opened||!q||working)return false;
  const first=zoneIndex('assistant-zone'),second=zoneIndex('assistant-second-zone');
  if(q.zones&&(first===null||q.zones===2&&(second===null||first===second)))return false;
  const seq=++turn,currentMode=mode;working=true;updateQuestion();
  clearTimeout(refreshTimer);revision++;
  if($('assistant-current').textContent==='Reading selected replay data…')$('assistant-current').replaceChildren();
  try{
    const r=await engine.choose(id,first,second);
    if(!r||!opened||seq!==turn||mode!==currentMode)return false;
    const label=q.label+(q.zones?' — Zone '+A.Z[first].id:'')+(q.zones===2?' and Zone '+A.Z[second].id:'');
    histories[mode].push({q:label,r});if(histories[mode].length>12)histories[mode].shift();renderLog();
    $('assistant-transcript').scrollTop=$('assistant-transcript').scrollHeight;
    return true;
  }finally{if(seq===turn){working=false;updateQuestion();}}
}
function clearAll(){
  clearTimeout(refreshTimer);revision++;turn++;engine.reset();manualRouting=false;working=false;
  histories.driver.length=0;histories.operator.length=0;key=engine.signature();
  $('assistant-current').replaceChildren();$('assistant-log').replaceChildren();$('assistant-empty').hidden=false;
  $('assistant-transcript').scrollTop=0;questions();
}
async function navigate(i,drive=false){
  const seq=++turn,currentMode=mode;working=false;updateQuestion();
  clearTimeout(refreshTimer);revision++;
  const c=engine.snapshot(),result=await engine.navigate(i,drive);
  if(!opened||mode!==currentMode||seq!==turn||result.stale)return;
  $('assistant-empty').hidden=true;renderAnswer($('assistant-current'),{...result,context:c?.context||''});
}
toggle.onclick=()=>opened?close():open();$('assistant-close').onclick=close;
$('assistant-clear').onclick=clearAll;$('assistant-run').onclick=()=>ask();
for(const id of ['assistant-question','assistant-zone','assistant-second-zone'])$(id).onchange=updateQuestion;
new MutationObserver(()=>{panel.dataset.palette=$('map-stage').dataset.palette;}).observe($('map-stage'),{attributes:true,attributeFilter:['data-palette']});
function routeStarted(){
  if(!opened||engine.navigating)return;
  manualRouting=A.state.mode==='driver'&&!!A.state.point;engine.cancel();revision++;clearTimeout(refreshTimer);
}
window.EV_CHAT={sync,open,close,ask,clearAll,navigate,engine,routeStarted,get opened(){return opened;}};
sync();
})();
