"""Offline replay compiler. Reads existing exports only; never trains or edits results."""
from pathlib import Path
import array, base64, csv, gzip, json, random, sys, math
from collections import defaultdict

ROOT=Path(__file__).resolve().parents[2]; DATA=ROOT/'app/data'; OUT=DATA/'generated'; REPORT=ROOT/'analytics/reports'

def read_csv(path):
    def convert(v):
        if v=='':return None
        if v in ('True','False'):return v=='True'
        try:return int(v)
        except ValueError:
            try:
                x=float(v);return x if math.isfinite(x) else None
            except ValueError:return v
    with path.open(encoding='utf-8-sig',newline='') as f:return [{k:convert(v) for k,v in row.items()} for row in csv.DictReader(f)]
def js(path,statement,obj):
    path.write_text(statement+json.dumps(obj,ensure_ascii=True,separators=(',',':'),allow_nan=False)+';\n',encoding='utf-8')
def encoded(vals,code):
    a=array.array(code,vals)
    if sys.byteorder!='little' and code=='H':a.byteswap()
    return base64.b64encode(a.tobytes()).decode('ascii')

def run(shard_reader=None):
    OUT.mkdir(exist_ok=True);(OUT/'days').mkdir(exist_ok=True);(OUT/'profiles').mkdir(exist_ok=True)
    manifest=json.loads((DATA/'manifest.json').read_text());zones=json.loads((DATA/'zones.json').read_text()); daily=read_csv(DATA/'daily_network.csv')
    assert manifest['prediction_model']=='ML' and len(zones)==manifest['zone_count']
    dates=sorted({s['date'] for s in manifest['shards']});zcount=len(zones)
    # Exact integer columns (already rounded by Gate 4), base64 packed little-endian.
    words=['actual','prediction','lower','upper','adaptive_prediction','adaptive_lower','adaptive_upper']
    bytes_=['flags','method','adaptive_method','low_confidence','low_confidence_asof']
    rng=random.Random(42); picks=rng.sample(range(len(manifest['shards'])),10);fixtures=[];sat=None
    hours=defaultdict(lambda:[0,0,0,0]); ports=[z['ports'] for z in zones]
    for j,s in enumerate(manifest['shards']):
        if shard_reader is None:
            with gzip.open(DATA/s['file'],'rt',encoding='utf-8') as f:d=json.load(f)
        else:d=shard_reader(s)
        key=f"{s['date']}_h{s['horizon']}";n=s['rows'];assert n==len(d['prediction'])==24*zcount
        payload={k:v for k,v in d.items() if k not in words+bytes_}
        payload['u16']={k:encoded(d[k],'H') for k in words};payload['u8']={k:encoded(d[k],'B') for k in bytes_}
        js(OUT/'days'/f'{key}.js',f'window.EV_DAY[{json.dumps(key)}]=',payload)
        for i in range(n):
            h=i//zcount;zone=i%zcount
            if not(d['flags'][i]&3):
                e=abs(d['actual'][i]-d['prediction'][i])/100;v=hours[(s['horizon'],h)];v[0]+=e;v[1]+=1;v[2]+=e*ports[zone];v[3]+=ports[zone]
            if sat is None and d['flags'][i]&4 and d['low_confidence_asof'][i]:sat=dict(date=s['date'],horizon=s['horizon'],hour=h,zone=zone,zone_id=zones[zone]['id'])
        if j in picks:
            i=rng.randrange(n);fixtures.append(dict(date=s['date'],horizon=s['horizon'],hour=i//zcount,zone=i%zcount,zone_id=zones[i%zcount]['id'],**{k:d[k][i] for k in words+bytes_}))
    with gzip.open(DATA/'typical_day_profiles.json.gz','rt') as f:prof=json.load(f)
    for fold in prof['folds']:
        key=f"{fold['month']}_h{fold['horizon']}";js(OUT/'profiles'/f'{key}.js',f'window.EV_PROFILE[{json.dumps(key)}]=',fold)
    types=read_csv(DATA/'zone_types.csv');meta=dict(zones=zones,dates=dates,daily=daily,types=types,zone_count=zcount,occupancy_scale=manifest['occupancy_scale'],flags=manifest['flags'],horizons=sorted({s['horizon'] for s in manifest['shards']}),reference_note=manifest['reference_days'])
    js(OUT/'meta.js','window.EV_META=',meta)
    # Supplemental evidence uses exact saved result exports, not fabricated holiday estimates.
    # Copy only the rows shown, with underlying source paths exposed in the UI.
    g4=REPORT/'gate4';g2=REPORT/'gate2';g3=REPORT/'gate3'
    evidence=dict(metrics=[r for r in read_csv(g4/'pooled_metrics.csv') if r['model'] in ['ML','adaptive','last_available','last_week','daytype_median','similar_scaled'] and r['sample'] in ['all','clean']],
      factors=[r for r in read_csv(g4/'factor_scorecard.csv') if r['sample']=='clean' and r['train_mode']=='clean' and r['segment']=='overall'],
      coverage=[r for r in read_csv(g4/'pooled_coverage.csv') if r['model']=='ML'],
      holidays=[r for r in read_csv(g2/'holiday_effects.csv') if r['sample']=='clean'],
      odd=read_csv(g2/'event_hourly.csv'),transitions=read_csv(g2/'incident_transitions.csv'),
      saturation=read_csv(g4/'saturation_rejected.csv'),protocol=read_csv(g4/'protocol_diagnosis_pooled.csv'),
      audit=read_csv(g4/'protocol_audit.csv'),splits=read_csv(g4/'splits.csv'),
      hours=[dict(horizon=h,hour=t,mae_pp=v[0]/v[1],capacity_weighted_mae_pp=v[2]/v[3],n=v[1]) for (h,t),v in sorted(hours.items())],
      sources={'metrics':'analytics/reports/gate4/pooled_metrics.csv','factors':'analytics/reports/gate4/factor_scorecard.csv','coverage':'analytics/reports/gate4/pooled_coverage.csv','holidays':'analytics/reports/gate2/holiday_effects.csv','odd':'analytics/reports/gate2/event_hourly.csv','transitions':'analytics/reports/gate2/incident_transitions.csv','saturation':'analytics/reports/gate4/saturation_rejected.csv','protocol':'analytics/reports/gate4/protocol_diagnosis_pooled.csv','audit':'analytics/reports/gate4/protocol_audit.csv','splits':'analytics/reports/gate4/splits.csv','hours':'app/data/predictions/*.json.gz (clean, exclude flag bits 1 and 2; exact exported occupancy basis points)'})
    js(OUT/'evidence.js','window.EV_EVIDENCE=',evidence)
    (ROOT/'tools/build/ui_samples.json').write_text(json.dumps(dict(samples=fixtures,saturated=sat),indent=2),encoding='utf-8')
    total=sum(f.stat().st_size for f in OUT.rglob('*.js'))
    print(f'Generated {len(manifest["shards"])} daily JS files, {len(prof["folds"])} profiles, {total/1024**2:.2f} MiB; no model outputs altered.')

if __name__=='__main__':run()
