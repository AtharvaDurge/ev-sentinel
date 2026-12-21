"""Verify every generated field against the frozen Gate 4 exports."""
import json, gzip, base64, array, sys
from pathlib import Path
from make_data_js import read_csv
R=Path(__file__).resolve().parents[2]; D=R/'app/data'; G=D/'generated'
def read_js(p):
    return json.loads(p.read_text(encoding='utf-8').split('=',1)[1].strip().rstrip(';'))
def unpack(v,code):
    a=array.array(code); a.frombytes(base64.b64decode(v))
    if code=='H' and sys.byteorder!='little':a.byteswap()
    return list(a)
manifest=json.loads((D/'manifest.json').read_text());count=0
for s in manifest['shards']:
    with gzip.open(D/s['file'],'rt') as f: a=json.load(f)
    b=read_js(G/'days'/f"{s['date']}_h{s['horizon']}.js")
    for k,v in b.pop('u16').items():b[k]=unpack(v,'H')
    for k,v in b.pop('u8').items():b[k]=unpack(v,'B')
    assert a==b,s['file'];count+=s['rows']
e=read_js(G/'evidence.js')
filters={
 'metrics':lambda r:r['model'] in ['ML','adaptive','last_available','last_week','daytype_median','similar_scaled'] and r['sample'] in ['all','clean'],
 'factors':lambda r:r['sample']=='clean' and r['train_mode']=='clean' and r['segment']=='overall',
 'coverage':lambda r:r['model']=='ML',
 'holidays':lambda r:r['sample']=='clean'}
verified={}
for k in e['sources']:
    if k=='hours':continue
    src=read_csv(R/e['sources'][k]);expected=[r for r in src if filters.get(k,lambda r:True)(r)]
    assert expected==e[k],k;verified[k]=len(expected)
m=read_js(G/'meta.js')
assert m['daily']==read_csv(D/'daily_network.csv')
assert m['zones']==json.loads((D/'zones.json').read_text())
assert m['types']==read_csv(D/'zone_types.csv')
with gzip.open(D/'typical_day_profiles.json.gz','rt') as f:p=json.load(f)
for fold in p['folds']:assert fold==read_js(G/'profiles'/f"{fold['month']}_h{fold['horizon']}.js")
out={'daily_shards':len(manifest['shards']),'zone_hour_rows':count,'all_fields_exact':True,'evidence_csv_rows':verified,'training_profiles':len(p['folds']),'daily_network_rows':len(m['daily']),'zone_coordinates':len(m['zones'])}
(R/'tools/build/data_verification.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
