'use strict';
(() => {
const A=window.EV_APP, C=window.EV_CHARGE, {state,$,Z}=A, panel=$('charge-planner'), form=$('charge-form'), result=$('charge-results'), status=$('charge-status');
if(!panel||!form)return;
let config=null, generation=0, checked=[], progress=null, ranking=null, tariffPromise=null, tariff=null, tariffError=false, autoSelecting=false, autoAllowed=true, selectedChoice=null, plannedPoint=null, lastMoment='', manualZone=null;
const labels={nearest:'Nearest',cheapest:'Cheapest',quietest:'Quietest'};
const sameMoment=()=>state.data?.date===state.date&&state.data?.horizon===state.h;
const fmt=(x,d=1)=>Number.isFinite(x)?x.toFixed(d):'Unavailable';
const yuan=x=>Number.isFinite(x)?'¥'+x.toFixed(2):'Unavailable';
const pointKey=()=>JSON.stringify([state.point,state.pointEdge,state.departureMode,state.radius]);
function readConfig(){const read=n=>{const field=form.elements.namedItem(n);return field.value.trim()===''?NaN:Number(field.value)};return Object.fromEntries(['current','target','capacity','range','speed','power'].map(n=>[n,read(n)]))}
function loadTariffs(){
 if(tariff)return Promise.resolve(tariff);
 if(tariffPromise)return tariffPromise;
 tariffPromise=new Promise((resolve,reject)=>{
  if(window.EV_TARIFF_DATA){resolve(window.EV_TARIFF_DATA);return}
  const s=document.createElement('script');s.src='data/generated/prices.js';s.onload=()=>{s.remove();resolve(window.EV_TARIFF_DATA)};s.onerror=()=>{s.remove();reject(Error('Tariff file unavailable'))};document.head.append(s);
 }).then(d=>{tariff=C.decodeTariffs(d,Z,A.D);tariffError=false;delete window.EV_TARIFF_DATA;return tariff}).catch(e=>{tariffPromise=null;tariffError=true;return null});
 return tariffPromise;
}
function lowWarning(){return config?.current<20?'<div class="charge-warning">Battery below 20%. Prefer a nearby zone with predicted free ports; keep extra margin.</div>':''}
function summary(){
 if(!config)return '';
 return 'Battery '+config.current+'% → '+config.target+'% · '+config.capacity+' kWh · '+config.range+' km full range · '+config.speed+' km/h · '+config.power+' kW · '+C.RESERVE+'% arrival reserve.';
}
function makeRow(i,r){
 if(!r?.ok||!sameMoment())return null;
 const price=tariff?tariff(state.date,state.hour,i):null;
 const e=C.estimate(config,r.km,price,A.free(i),A.value(i)/100);
 return e?{...e,i,route:r}:null;
}
function optionsHtml(compact=false){
 if(!ranking||!ranking.recommended)return '';
 return '<div class="charge-options'+(compact?' compact':'')+'">'+Object.entries(labels).map(([k,label])=>{const r=ranking.options[k],best=k===ranking.recommended,active=!!r&&selectedChoice===k&&state.zone===r.i;return '<button type="button" class="charge-option '+(best?'recommended ':'')+(active?'active':'')+'" data-plan-choice="'+k+'" '+(!r?'disabled':'')+' aria-pressed="'+active+'"><span class="charge-option-title">'+label+(best?' <span class="charge-best">Recommended</span>':'')+'</span>'+(r?'<strong>Zone '+A.esc(Z[r.i].id)+'</strong><small>'+fmt(r.km,1)+' km · '+yuan(r.cost)+' · '+fmt(r.busy,1)+'% busy</small>':'<small>Unavailable</small>')+'</button>'}).join('')+'</div>';
}
function renderProgress(){
 panel.hidden=state.mode!=='driver'||!state.point;
 if(panel.hidden)return;
 if(!config){status.textContent='Enter your current battery percentage to find reachable zones.';result.innerHTML='';return}
 if(progress){status.textContent='Checking mapped routes '+progress.done+'/'+progress.total+'…';result.innerHTML=lowWarning()+'<progress max="'+Math.max(1,progress.total)+'" value="'+progress.done+'"></progress>';return}
 if(!ranking){status.textContent='Comparing reachable zones…';result.innerHTML=lowWarning();return}
 const counts=checked.length+' road routes checked · '+ranking.reachable.length+' reachable';
 status.textContent=ranking.reachable.length?counts:'No reachable zone in the shortlist · '+checked.length+' routes checked.';
 const msg=ranking.reachable.length?'':'No zone in the checked shortlist is reachable with the '+C.RESERVE+'% reserve. Try a wider radius or search more zones. Do not rely on a dashed route.';
 result.innerHTML=lowWarning()+(msg?'<div class="charge-warning">'+msg+'</div>':'')+(ranking.reachable.length&&!ranking.hasFree?'<div class="charge-warning">None of the reachable zones is predicted to have at least one free port. Availability is not guaranteed.</div>':'')+(tariffError?'<div class="charge-warning">Historical tariffs unavailable. Cheapest and cost estimates are unavailable.</div>':'')+optionsHtml()+'<p class="footnote">'+A.esc(summary())+'</p><p class="footnote">Ranked within the checked shortlist. Recommended option has the lowest estimated travel + charge time among the three choices with at least one predicted free port, if available. No queue time or station-entry guarantee.</p>'+(moreCandidates().length?'<button type="button" class="ghost small" id="charge-more">Check '+Math.min(C.LIMIT,moreCandidates().length)+' more nearby zones</button>':'');
}
function moreCandidates(){
 if(!config||!state.point)return [];
 const seen=new Set(checked.map(r=>r.i));
 // Straight-line shortlist uses the selected radius, then actual routed km determine reachability.
 return A.nearbyZones(state.point,state.radius,'distance').filter(r=>!seen.has(r.i));
}
function rerank(){
 if(!config||progress||!sameMoment())return;
 ranking=C.rank(checked.map(x=>makeRow(x.i,x.route)).filter(Boolean));renderProgress();
}
function selectChoice(k){
 const r=ranking?.options[k];if(!r)return;
 selectedChoice=k;autoSelecting=true;
 try{A.selectZone(r.i)}finally{autoSelecting=false}
 renderProgress();
}
async function scan(append=false, auto=true){
 if(!config||state.mode!=='driver'||!state.point)return;
 const token=++generation, origin=[...state.point],edge=state.pointEdge,mode=state.departureMode;
 plannedPoint=pointKey();autoAllowed=auto;
 if(!append){if(selectedChoice&&ranking?.options[selectedChoice]?.i===state.zone)A.clearPlannerRoute();checked=[];ranking=null;selectedChoice=null;manualZone=null}
 const candidates=moreCandidates().slice(0,C.LIMIT);
 progress={done:0,total:candidates.length};renderProgress();
 // Load prices and routes concurrently; route searches use one serialized shared graph.
 const prices=loadTariffs();
 for(const row of candidates){
  if(token!==generation||state.mode!=='driver'||pointKey()!==plannedPoint)return;
  let r;try{r=await A.computeRoute(row.i,origin,edge,mode)}catch(e){r={ok:false,reason:'Road search unavailable'}}
  if(token!==generation||state.mode!=='driver'||pointKey()!==plannedPoint)return;
  checked.push({i:row.i,route:r});progress.done++;renderProgress();
 }
 await prices;
 if(token!==generation||state.mode!=='driver'||pointKey()!==plannedPoint)return;
 progress=null;rerank();
 if(autoAllowed&&ranking?.recommended){selectChoice(ranking.recommended)}
 else if(state.zone!==null)A.refreshDrawer();
}
function reset(){
 generation++;config=null;checked=[];progress=null;ranking=null;selectedChoice=null;plannedPoint=null;manualZone=null;lastMoment='';renderProgress();
}
function placed(){
 reset();form.elements.namedItem('current').value='';panel.hidden=false;
 $('side-inner').hidden=false;$('side-collapse').textContent='Collapse';$('side-collapse').setAttribute('aria-expanded','true');
 form.elements.namedItem('current').focus({preventScroll:true});
 panel.scrollIntoView({block:'nearest'});
}
function refresh(){
 if(state.mode!=='driver'||!state.point){panel.hidden=true;return}
 panel.hidden=false;
 if(!config){renderProgress();return}
 const key=[state.date,state.h,state.hour].join('|');
 if(!sameMoment())return;
 if(key!==lastMoment){lastMoment=key;if(!progress)rerank()}
}
function changed(){
 if(!state.point)return;
 if(config){scan(false,true)}else renderProgress();
}
function details(i,route){
 if(!config||!route?.ok||state.mode!=='driver'||!sameMoment())return '';
 const r=makeRow(i,route);if(!r)return '';
 const title='Battery & charging plan';
 const tiles=[['Road distance',fmt(r.km,2)+' km'],['Travel time',fmt(r.travel,0)+' min'],['Arrival battery',r.arrival<0?'Would run out':fmt(r.arrival,1)+'%'],['Energy needed',fmt(r.energy,1)+' kWh'],['Charging time',fmt(r.charge,0)+' min'],['Total time',fmt(r.total,0)+' min'],['Charging cost',yuan(r.cost)],['Predicted free ports',fmt(r.free,1)]];
 return '<section class="charge-detail"><div class="eyebrow">ESTIMATED TRIP</div><h3>'+title+'</h3>'+lowWarning()+(!r.reachable?'<div class="charge-warning">This route does not leave the required '+C.RESERVE+'% battery reserve.</div>':'')+(r.route.routeUncertain?'<div class="charge-warning">Mapped route is uncertain; review its access points.</div>':'')+(r.free<1?'<div class="charge-warning">Fewer than one predicted free port. Charging may require waiting.</div>':'')+optionsHtml(true)+'<div class="charge-metrics">'+tiles.map(([label,val])=>'<div><small>'+label+'</small><strong>'+A.esc(val)+'</strong></div>').join('')+'</div><p class="footnote">Tariff '+(r.price===null?'unavailable':yuan(r.price)+' / kWh')+' at '+state.date+' '+A.hr(state.hour)+' (energy + service). All times and costs are estimates. No waiting time, charging taper, losses or time-varying prices. Road distance excludes unverified access gap.</p><p class="footnote">'+A.esc(summary())+'</p><button type="button" class="ghost small" data-plan-edit>Edit battery & assumptions</button></section>';
}
form.addEventListener('submit',e=>{
 e.preventDefault();A.pauseReplay();
 const p=readConfig();
 if(!C.validate(p)){status.textContent='Enter valid battery/target percentages and positive capacity, range, speed and charger power.';return}
 config=p;scan(false,true);
});
document.addEventListener('click',e=>{
 const choice=e.target.closest('[data-plan-choice]');if(choice&&!choice.disabled){selectChoice(choice.dataset.planChoice);return}
 if(e.target.closest('[data-plan-edit]')){A.closeDrawer();panel.scrollIntoView({block:'nearest'});form.elements.namedItem('current').focus();return}
 if(e.target.closest('#charge-more')&&config&&!progress)scan(true,true);
});
window.EV_PLANNER={placed,reset,refresh,changed,details,mode(mode){if(mode!=='driver')reset()},manualSelection(i){if(!autoSelecting){autoAllowed=false;selectedChoice=null;manualZone=i;renderProgress()}},getState:()=>({config,checked:checked.map(x=>({i:x.i,ok:x.route?.ok,km:x.route?.km})),progress,ranking:ranking?{recommended:ranking.recommended,options:ranking.options,reachable:ranking.reachable.length}:null,selectedChoice,tariffLoaded:!!tariff})};
refresh();
})();
