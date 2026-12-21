"""Generate a compact decision report and app monthly tables from completed Gate 4."""
from pathlib import Path
import json
import pandas as pd
from gate3 import ROOT


def table(frame,columns):
    f=frame[columns].copy()
    for col in f.select_dtypes(include='number'):
        if f[col].dtype.kind=='f':f[col]=f[col].map(lambda n:f'{n:.4f}')
    return '| '+' | '.join(columns)+' |\n| '+' | '.join(['---']*len(columns))+' |\n'+'\n'.join('| '+' | '.join(str(v) for v in row)+' |' for row in f.itertuples(index=False,name=None))


def run(root=ROOT):
    p=root/'analytics/reports/gate4';app=root/'app/data'; manifest=json.loads((app/'manifest.json').read_text());assert manifest['status']=='complete'
    d=pd.read_csv(p/'metrics.csv');pool=pd.read_csv(p/'pooled_metrics.csv');cov=pd.read_csv(p/'pooled_coverage.csv');a=pd.read_csv(p/'ablation.csv');score=pd.read_csv(p/'factor_scorecard.csv');z=pd.read_csv(p/'per_zone_metrics.csv');folds=pd.read_csv(p/'splits.csv');sw=pd.read_csv(p/'switch.csv')
    k=['horizon','month','model','sample','segment'];z['zone_mae_pp']=z.sum_abs/z.n
    macro=z.groupby(k,as_index=False).zone_mae_pp.mean();monthly=d[d.model.isin(['last_available','last_week','daytype_median','similar_scaled','ML','adaptive'])].merge(macro,on=k,validate='one_to_one')
    monthly.to_csv(app/'monthly_metrics.csv',index=False,float_format='%.5f')
    pd.read_csv(p/'interval_coverage.csv').to_csv(app/'monthly_interval_coverage.csv',index=False,float_format='%.5f')
    models=['last_available','last_week','daytype_median','similar_scaled','ML','adaptive']
    report=['# EV Sentinel — Gate 4 results','**Status: completed for review; dashboard development not started.**',
            'Four monthly folds (November–February), 275 zones, 1-hour and rolling 24-hour lead. MAE in occupancy percentage points. Final model fits use every eligible clean row; controlled ablation fits retain the Gate 3 100k sample budget. Results are retrospective; no untouched external dataset.']
    for subset in ['clean','all']:
        results=pool[(pool['sample']==subset)&(pool.segment=='overall')&pool.model.isin(models)].copy();results['order']=results.model.map({m:i for i,m in enumerate(models)});results=results.sort_values(['horizon','order'])
        report.extend([f'## Pooled accuracy — {subset}',table(results,['horizon','model','n','mae_pp','capacity_weighted_mae_pp','zone_mae_pp','rmse_pp'])])
    report.extend(['## Monthly clean results',table(monthly.query("sample=='clean' and segment=='overall'").pivot(index=['horizon','month'],columns='model',values='mae_pp').reset_index(),['horizon','month']+models)])
    use=a.query("segment=='overall' and sample in ['all','clean'] and month!='2023-02' and group in ['I_quality','I_gap','I_flatline','I_saturation']")
    q=use.groupby(['horizon','train_mode','sample','group'],as_index=False).delta_pp.mean();q.to_csv(p/'quality_gate3_comparison.csv',index=False)
    report.extend(['## Quality group vs Gate 3', 'Mean Nov–Jan removal-minus-full MAE (positive indicates benefit). Gate 3 clean-trained/clean-test joint quality score was +0.386 pp; Gate 4 changes the fold-specific profile fit (all eligible zones rather than the designated 220), float precision of the residual anchor and historical median rules. Treat the changed score as a new controlled estimate, not an isolated causal effect of one code change. Raw means no retrospective training mask or profile exclusion; all means no retrospective evaluation mask. Trailing run length, gap and lagged saturation are prior-only predictors; completed-run masks are never input features.',table(q,['horizon','train_mode','sample','group','delta_pp'])])
    ss=score.query("sample=='clean' and train_mode=='clean' and segment=='overall'")
    report.extend(['## Full factor scorecard',table(ss,['horizon','group','mean_delta_pp','months_helpful','months','n']), 'Holiday, pre-holiday, Spring Festival, calendar weekdays/weekends, workdays and ordinary weekend results appear in factor_scorecard.csv with row counts and month counts. Small holiday sample sizes and correlated features prevent causal interpretation.'])
    sel=score.query("sample=='clean' and train_mode=='clean' and group in ['C_weather','D_price','B_calendar'] and segment in ['overall','holiday_or_pre','holiday','pre_holiday','spring_festival','weekday','weekend']")
    report.extend(['## Weather, price, calendar by day type',table(sel,['horizon','segment','group','mean_delta_pp','months','n']), 'Any negligible weather contribution should be interpreted as adding little/nothing beyond recent occupancy and the other predictors at this horizon, not as weather being irrelevant to actual demand.'])
    report.extend(['## Switch and calibration',table(sw,['horizon','month','streak_threshold','gap_threshold','normal','warning','severe','persistence_count','median_count','ml_count','pooled_radius_pp'])])
    report.extend(['## Nominal 90% intervals - measured coverage',table(cov.query("sample=='clean'"),['horizon','model','segment','n','coverage','capacity_weighted_coverage','mean_width_pp']), 'Empirical prior residual quantiles; refitting and serial dependence mean coverage is not formally guaranteed.'])
    report.extend(['## Training rows and selected parameters',table(folds,['horizon','month','train_rows','ablation_clean_rows','calibration_rows','test_rows','config'])])
    sh=pd.read_csv(p/'shap.csv');top=sh.groupby(['horizon','feature'],as_index=False).mean_abs_shap_pp.mean().sort_values(['horizon','mean_abs_shap_pp'],ascending=[True,False]).groupby('horizon').head(8)
    report.extend(['## Approximate permutation SHAP (top eight)',table(top,['horizon','feature','mean_abs_shap_pp']), 'Sampled paths include anchor as separate player. Attribution is predictive, not causal.'])
    sat=pd.read_csv(p/'saturation_rejected.csv');report.extend(['## Saturation classification: failed shipping criterion',table(sat,['month','average_precision','persistence_ap','beats_baseline']),'Failed in February. No saturation classifier or classifier scores are exported to the app.'])
    size=sum(x.stat().st_size for x in app.rglob('*') if x.is_file());report.extend(['## Offline app data',f'{len(manifest["shards"])} daily compressed shards; {sum(s["rows"] for s in manifest["shards"]):,} predictions; {size/1024**2:.2f} MiB total app data. Includes methods, intervals, flags, reference-day lists, coordinates, capacity, zone-type metrics, and factor scorecard. See README for decoding contract.'])
    primary=manifest.get('prediction_model')=='ML'
    report.extend(['## Decision', 'The full-row ML model has lower pooled MAE than the adaptive selector at both horizons. On all rows at 1h, the switch also loses to persistence. The selector should remain an experimental option; do not claim it is superior. '+('Primary predictions and intervals are standalone ML, adaptive fields are secondary. See PRIMARY_REVISION.md for the precision diagnosis and revised data contract. ' if primary else 'The exported prediction and interval arrays correspond to the adaptive experiment, not ML-only intervals. ')+'Do not claim 90% coverage for every subgroup. The saturation classifier is rejected. Gate 4 is complete for mentor review; final deployment and dashboard are not authorized by this analysis.'])
    if not primary:
        manifest['prediction_model']='adaptive_experiment'
        manifest['recommended_point_model']='ML (lower pooled MAE); ML-only intervals not exported'
    manifest['interval_limit']='empirical 90% nominal, subgroup coverage varies; see interval_coverage.csv'
    (app/'manifest.json').write_text(json.dumps(manifest,separators=(',',':'),allow_nan=False),encoding='utf-8')
    (p/'RESULTS.md').write_text('\n\n'.join(report)+'\n',encoding='utf-8')
    print('Summary written: analytics/reports/gate4/RESULTS.md')


if __name__=='__main__':run()
