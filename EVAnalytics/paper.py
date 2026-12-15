"""Rebuild the report, manuscript and Beamer results from the stored run."""
import json
from pathlib import Path

def write(out,tables):
    audit=json.loads((out/'audit.json').read_text())
    metrics=tables['scores']
    test=metrics[metrics.split=='test']
    forecast=test[test.task=='forecast'].sort_values('mae')
    fault=test[test.budget==1].sort_values('precision',ascending=False)
    a=forecast.set_index('model')
    b=fault.set_index('model')
    def show(frame,cols):
        return frame[cols].to_string(index=False,float_format=lambda x:f'{x:.4f}')
    forecast_text=show(forecast,['model','mae','rmse','busy_mae','busy_n'])
    fault_text=show(fault,['model','alerts','hits','precision','recall','ap','base'])
    summary=f"""# EV charging occupancy and charger fault alerts
Atharva Durge | VJTI | Research paper draft

## Abstract
We evaluate next-hour occupancy across {audit['zones']} Shenzhen zones and risk at plug-in across {audit['posts']} Jiaxing posts. Two independent retrospective tests compare statistical baselines with histogram gradient boosting. On {int(a.iloc[0].n):,} held-out zone-hours, {a.mae.idxmin()} had the smallest average absolute error ({a.mae.min():.3f} percentage points). At a 1% review budget, {b.precision.idxmax()} achieved the highest observed precision ({b.precision.max():.2%}). The results describe these data and these periods only.

## Research questions and prior work
Can a learned forecast improve on persistence during busy periods? Does filtering unusual training histories help? Does a classifier prioritize more recorded faults than a post's recent fault rate? Zhang et al. [1] and Li et al. [2] provide complementary session and occupancy records. Following Thango and Duan [3], we restrict features to information available by plug-in. We adapt the filtering question of Ghoreishi et al. [4] to zone occupancy, which has a different target and time scale than daily energy.

## Methods
We divide occupied counts by installed ports by zone. At target hour t the predictors include previous observations at 1, 2, 3, 24 and 168 hours, rolling means, calendar, capacity, and prior-hour weather and prices. Training ends December 2022, validation is January and testing February 2023. Each zone's busy cutoff is its training 90th percentile, with ties included. All zone-hours are equally weighted. Latest repeats the last reading. Weekly repeats the observation 168 hours before the target. HistoryOnly removes prices and weather together. Filtered removes {audit['filtered_training_rows']:,} training examples flagged by an Isolation Forest fitted on up to 60,000 training histories. Test observations remain identical.

Jiaxing training outcomes must be complete before July 2021. Validation uses July through September starts completed before October. Test starts are in Q4 2021. The positive class follows eight termination codes listed in audit.json. Models use calendar, tariff schedule, previous-day district weather and up to 20 earlier completed sessions per driver and post plus history counts. Previous labels update only after recorded completion. History ranks by post rate with the training prevalence for unseen posts. Fixed models score later records. Ties are resolved by session order. We select the top floor(0.01 N) retrospectively and report precision, recall and average precision (AP). No live threshold is inferred.

## Results
Forecast errors in percentage points. Lower is better.

~~~
{forecast_text}
~~~

Fault evaluation at 1% on {int(b.iloc[0].n):,} sessions. Rates are fractions. Base is the observed positive fraction.

~~~
{fault_text}
~~~

Boost minus Latest MAE was {a.loc['Boost','mae']-a.loc['Latest','mae']:+.3f} points. Filtering changed Boost busy-hour MAE by {a.loc['Filtered','busy_mae']-a.loc['Boost','busy_mae']:+.3f} points. Negative differences favor the first method in each comparison. Boost found {int(b.loc['Boost','hits']-b.loc['History','hits']):+d} additional true alerts versus History at the same budget. See metrics.csv for validation and 5% and 10% budgets.

## Interpretation and limitations
MAE describes typical absolute error while RMSE puts greater weight on large misses. Select the evaluation objective before deployment. High precision at a small budget can coexist with low recall. Fault labels are recorded outcomes with no inspection confirmation. District weather availability and immediate completion reporting are assumptions. Published UrbanEV preprocessing may include future-informed imputation. The two cities cannot establish transfer to other networks. A single test period does not establish statistical significance. Further work should repeat the comparisons across seasons and sites with time-block uncertainty estimates and validate operational effects against maintenance records.

## References
1. Zhang et al. (2025), Scientific Data. https://doi.org/10.1038/s41597-025-04982-1
2. Li et al. (2025), Scientific Data. https://doi.org/10.1038/s41597-025-04874-4
3. Thango and Duan (2026), World Electric Vehicle Journal. https://doi.org/10.3390/wevj17090482
4. Ghoreishi et al. (2026), Energy Reports. https://doi.org/10.1016/j.egyr.2026.109186
"""
    (out/'Paper.md').write_text(summary,encoding='utf8')
    s=tables['daily']
    (out/'Report.md').write_text(f"""# Operations report | VJTI
Jiaxing has {int(s.sessions.sum()):,} eligible sessions, {s.energy.sum():,.1f} kWh and {s.faults.sum()/s.sessions.sum():.2%} charger-side outcomes. Peak estimated hourly network power was {tables['peak'].estimated_kw.iloc[0]:,.1f} kW at {tables['peak'].hour.iloc[0]}. Each positive-duration transaction contributes proportionally to overlapping clock hours. Zero-duration records contribute to session KPIs but exclude {audit['excluded_load_kwh']:.2f} kWh from load reconstruction.

Shenzhen has {audit['zone_rows']:,} hourly zone observations. Utilization across installed port-hours was {tables['util'].utilization.iloc[0]:.2f}%. This assumes continuous installed capacity. Occupancy is a snapshot. UrbanEV volume is estimated. The two datasets describe separate networks.

Use dashboard.html for inspection. See audit.json for data exclusions and software versions.

"""+summary[summary.index('## Results'):],encoding='utf8')
    tex=(out.parent/'presentation.tex').read_text(encoding='utf8')
    def rows(frame,cols):
        return '\n'.join(r.model+' & '+' & '.join(f'{r[k]:.3f}' for k in cols)+r'\\' for _,r in frame.iterrows())
    replace={'FORECAST':rows(forecast,['mae','rmse','busy_mae']),'FAULT':rows(fault,['precision','recall','ap'])}
    for key,value in replace.items():
        tex=tex.replace('@@'+key+'@@',value)
    (out/'Results.tex').write_text(tex,encoding='utf8')

