from pathlib import Path
import pandas as pd
import json
from powerbi import generate

root=Path(__file__).resolve().parent
out=root/'results'
def run():
    data={f.stem:pd.read_csv(f) for f in out.glob('*.csv') if f.stem in
          ['forecast_metrics','fault_metrics','clean_history','coverage','explanations','selection','anomaly_impact','significance']}
    encoded=json.dumps({k:json.loads(v.to_json(orient='records',double_precision=9)) for k,v in data.items()})
    main=root.parent
    build=main/'build'
    build.mkdir(exist_ok=True)
    (build/'research.html').write_text((main/'templates'/'research.html').read_text(encoding='utf8').replace('/*JSON*/',encoded),encoding='utf8')
    from sys import path as sys_path
    if str(main) not in sys_path: sys_path.insert(0,str(main))
    from dashboard_entry import generate as generate_dashboard
    generate_dashboard(build)
    f=data['forecast_metrics']
    a=data['fault_metrics']
    p=f.pivot(index=['month','scope'],columns='model',values='mae')
    def pooled(name,scope):
        s=f[(f.model==name)&(f.scope==scope)]
        return (s.mae*s.n).sum()/s.n.sum(),s.over20.sum(),(s.busy_mae*s.busy_n).sum()/s.busy_n.sum()
    rows=[]
    for scope in ['seen','heldout']:
        for name in ['Latest','Boost','Adaptive','Filtered','Blend','Weekly']:
            rows.append([scope,name,*pooled(name,scope)])
    results=pd.DataFrame(rows,columns=['scope','method','MAE','over20','busy_MAE'])
    base,large,busy=pooled('Latest','seen')
    model,rare,high=pooled('Adaptive','seen')
    budget=a[a.budget==1].groupby(['scope','method'])[['alerts','hits','clean_hits','clean_faults','priority_cost']].sum().reset_index()
    def table(frame):
        return '\n~~~\n'+frame.to_string(index=False,float_format=lambda x:f'{x:.4f}')+'\n~~~\n'
    report=f"""# EV charging research | Atharva Durge, VJTI

## Should we switch forecasts?
For 220 training zones, adaptive selection changed mean absolute error from {base:.3f} to {model:.3f} percentage points ({100*(base-model)/base:.2f}% reduction). Errors above 20 points changed from {large:,} to {rare:,}. Busy MAE changed from {busy:.3f} to {high:.3f}. The selector optimizes average loss, so users prioritizing congested periods should examine the busy column before choosing a model.
{table(results)}
## What does a reserved alert budget buy?
At a 1% budget, the following counts sum across three separate quarterly rankings. Priority cost assigns one unit to a false alert, five to an ordinary miss and twenty to a clean-history miss. These are scenario weights.
{table(budget)}
## Interval reliability
The target is 90% coverage. Width is in percentage points. The busy subset is defined from observed outcomes for evaluation only.
{table(data['coverage'])}
## What the boosting models use
Mean absolute group contributions on the last test folds, measured in occupancy points for forecasts and score units for faults.
{table(data['explanations'])}
## Anomaly audit
The busy share is measured on the target corresponding to each flagged or retained historical input. Target occupancy is excluded from the detector.
{table(data['anomaly_impact'])}
## Statistical checks
Negative forecast differences favour the first method. Positive differences in hits per day favour the first policy. Labels such as 2021-04 identify quarter starts. Intervals are unadjusted. The q_bh column adjusts the exploratory p values across the reported family.
{table(data['significance'])}
"""
    (out/'Report.md').write_text(report,encoding='utf8')
    manuscript=(root/'Methods.md').read_text(encoding='utf8')
    (out/'Paper.md').write_text(manuscript.replace('<!--RESULTS-->',report[report.index('## Should'):]),encoding='utf8')
    tex=(root/'Slides.tex').read_text(encoding='utf8')
    for marker,frame in [('FORECAST',results),('ALERT',budget)]:
        lines=[' & '.join(f'{v:.3f}' if isinstance(v,float) else str(v) for v in row)+r'\\' for row in frame.itertuples(index=False,name=None)]
        tex=tex.replace('@@'+marker+'@@','\n'.join(lines))
    (out/'Research.tex').write_text(tex,encoding='utf8')
    generate(out)
    print('Dashboard, report, manuscript, Beamer and Power BI sources generated.')
if __name__=='__main__': run()

