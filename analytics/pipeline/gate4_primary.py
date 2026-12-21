"""Promote the fitted standalone ML forecasts; calibrate ML-only intervals.

This does not fit on test observations. Adaptive forecasts remain historical
secondary fields. All diagnostic/retrospective flags are display metadata.
"""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='2'
import argparse, ast, gzip, json
from pathlib import Path
import numpy as np
import pandas as pd
from joblib import load
from gate4 import (ROOT,MONTHS,read_inputs,make_features,flat_flags,incident_mask,asof_mask,
                   cluster_profiles,add_static,matrix,fit,predict,quantile,calendar_slices,tags,coverage_rows)


def bp(x):return np.rint(np.clip(x,0,1)*10000).astype(int).tolist()


def low_confidence(actual,pred,anchor,bits,streak,gap):
    """Retrospective display flag, and a separately labelled as-of warning."""
    asof=(pred>=.8)|(anchor>=.8)|(streak>=24)|(abs(gap)>=.30)
    display=asof|(actual>=.8)|((bits&7)!=0)
    return display,asof


def write_gzip(path, data):
    tmp=path.with_suffix(path.suffix+'.tmp')
    with gzip.open(tmp,'wt',encoding='utf-8',compresslevel=6) as f:json.dump(data,f,separators=(',',':'),allow_nan=False)
    os.replace(tmp,path)


def typical_profile(y,fitmask,daytype):
    """Zone-major 24-hour clean means, with explicit null and supporting counts."""
    arr=y.to_numpy();out={}
    for dt in ('workday','weekend','holiday'):
        vals=[];counts=[]
        for hour in range(24):
            rows=(daytype==dt)&(y.index.hour==hour); eligible=fitmask[rows];v=arr[rows]
            n=eligible.sum(axis=0); total=np.where(eligible,v,0).sum(axis=0)
            mean=np.divide(total,n,out=np.zeros(len(n)),where=n>0)
            vals.append([int(round(q*10000)) if nn else None for q,nn in zip(mean,n)]);counts.append(n.tolist())
        out[dt]={'occupancy':np.asarray(vals,dtype=object).T.tolist(),'n':np.asarray(counts).T.tolist()}
    return out


def daily_network(m,y,cap,f,a,c):
    invalid=f|a; ok=~invalid; weights=cap.to_numpy()[None,:]
    raw_occ=m['occupancy'].to_numpy();raw_util=m['duration'].to_numpy()
    pre_holiday=calendar_slices(y.index)['pre_holiday']
    rows=[]
    for date in y.index.normalize().unique():
        ix=y.index.normalize()==date; good=ok[ix];den=float((good*weights).sum()); all_den=float(ix.sum()*cap.sum()); i=np.flatnonzero(ix)[0]
        rows.append(dict(date=str(date.date()),hours=int(ix.sum()),occupancy=float(raw_occ[ix].sum()/all_den),utilisation=float(raw_util[ix].sum()/all_den),
            occupancy_clean=float(np.where(good,raw_occ[ix],0).sum()/den) if den else None,
            utilisation_clean=float(np.where(good,raw_util[ix],0).sum()/den) if den else None,
            flagged_zone_hours=int(invalid[ix].sum()),incident_zone_hours=int(a[ix].sum()),flatline_zone_hours=int(f[ix].sum()),
            anomaly=int(invalid[ix].any()),incident=int(a[ix].any()),holiday=str(c.holiday.iloc[i]),is_holiday=int(c.holiday.iloc[i]!='none'),
            pre_holiday=int(pre_holiday[i]),day_type=str(c.day_type.iloc[i])))
    return pd.DataFrame(rows)


def pool_coverage(d):
    q=d.copy();q['covered']=q.coverage*q.n;q['weighted_covered']=q.capacity_weighted_coverage*q.ports;q['width_sum']=q.mean_width_pp*q.n
    qs=q.groupby(['horizon','model','sample','segment'],as_index=False)[['n','ports','covered','weighted_covered','width_sum']].sum()
    qs['coverage']=qs.covered/qs.n;qs['capacity_weighted_coverage']=qs.weighted_covered/qs.ports;qs['mean_width_pp']=qs.width_sum/qs.n
    return qs


def run(archive):
    output=ROOT/'analytics/reports/gate4';app=ROOT/'app/data'
    manifest=json.loads((app/'manifest.json').read_text());assert manifest['status']=='complete'
    m,w,cap,info,*tail=read_inputs(archive);y=m['occupancy'].div(cap,axis=1);actual=y.to_numpy(np.float32)
    f,_=flat_flags(y);f=f.to_numpy();a=incident_mask(y,m['duration']).to_numpy();c=tags(y.index);day=c.day_type.to_numpy()
    poi=pd.read_csv(ROOT/'analytics/reports/gate2/zone_types.csv',index_col=0);poi.index=poi.index.astype(str);poi=poi.reindex(cap.index).zone_type.to_numpy()
    types=pd.read_csv(app/'zone_types.csv',dtype={'zone':str});slices_all=calendar_slices(y.index)
    splits=pd.read_csv(output/'splits.csv');original=pd.read_csv(output/'metrics.csv').query("model=='ML' and segment=='overall' and sample=='clean'")
    intervals=[];audit=[];profiles=[];confidence=[]
    for h in (1,24):
        _,fields,groups=make_features(m,w,cap,tail[1],h);anchor=y.shift(h).to_numpy(np.float32)
        for start in MONTHS:
            month=start.strftime('%Y-%m');end=start+pd.offsets.MonthBegin();cutoff=start-pd.Timedelta(hours=h-1)
            print('Primary export',h,month,flush=True)
            row=splits[(splits.horizon==h)&(splits.month==month)].iloc[0];config=ast.literal_eval(row.config)
            saved=load(output/'models'/f'h{h}_{month}.joblib');names=saved['features'];assert pd.Timestamp(saved['cutoff'])==cutoff
            train,bad=asof_mask(y,m['duration'],cutoff); assert train.sum()==row.train_rows
            # Reconstruct exactly the prior, held-out calibration predictions with the selected config.
            tune_start=cutoff-pd.Timedelta(days=14);cal_start=cutoff-pd.Timedelta(days=7)
            pre_cut=tune_start-pd.Timedelta(hours=h-1);pre_fit,pre_bad=asof_mask(y,m['duration'],pre_cut)
            pl,pp=cluster_profiles(y,pre_bad,pre_cut,y.columns);add_static(fields,groups,cap,info,pp,pl)
            pr,pc=np.nonzero(pre_fit);sr,sc=np.nonzero(train&((y.index>=cal_start)&(y.index<cutoff))[:,None]);
            assert len(pr)==row.tune_fit_rows and len(sr)==row.calibration_rows
            pre=fit(matrix(fields,names,pr,pc),actual[pr,pc]-anchor[pr,pc],config)
            cal=predict(pre,matrix(fields,names,sr,sc),anchor[sr,sc]);scores=abs(actual[sr,sc]-cal)
            q=quantile(scores);q_by={str(k):quantile(scores[day[sr]==k]) if (day[sr]==k).sum()>=275 else q for k in c.day_type.unique()}
            # Saved full-row model, no test-driven model selection or refitting.
            add_static(fields,groups,cap,info,saved['profile'],saved['labels'])
            rr,cc=np.nonzero(np.broadcast_to(((y.index>=start)&(y.index<end))[:,None],y.shape));yy=actual[rr,cc];weights=cap.to_numpy()[cc]
            ml=predict(saved['model'],matrix(fields,names,rr,cc),anchor[rr,cc]);qv=np.array([q_by[k] for k in day[rr]],np.float32);lo=np.maximum(0,ml-qv);hi=np.minimum(1,ml+qv)
            keep=~(f[rr,cc]|a[rr,cc]);mae=float(np.mean(abs(ml[keep]-yy[keep]))*100)
            old=original[(original.horizon==h)&(original.month==month)].iloc[0];assert int(keep.sum())==old.n and abs(mae-old.mae_pp)<1e-5,(mae,old.mae_pp)
            typ=types[(types.horizon==h)&(types.month==month)].set_index('zone').reindex(y.columns).profile_type.to_numpy()
            bits=f[rr,cc].astype(np.uint8)|(a[rr,cc].astype(np.uint8)<<1)|((yy==1).astype(np.uint8)<<2)
            bits|=(c.holiday.ne('none').to_numpy()[rr].astype(np.uint8)<<3);bits|=(slices_all['pre_holiday'][rr].astype(np.uint8)<<4)
            low,asof=low_confidence(yy,ml,anchor[rr,cc],bits,fields['flat_streak'][rr,cc],fields['occupancy_utilization_gap'][rr,cc]);bits|=low.astype(np.uint8)<<5
            masks={'all':np.ones(len(rr),bool),'clean':keep,'incident_only':a[rr,cc],'clean_saturated':keep&(yy==1)}
            typed={**{k:v[rr] for k,v in slices_all.items()},**{f'poi:{k}':poi[cc]==k for k in sorted(set(poi))},**{f'profile:{k}':typ[cc]==k for k in sorted(set(typ))},
                   'actual_ge80':yy>=.8,'predicted_ge80':ml>=.8,'low_confidence':low,'not_low_confidence':~low,'asof_warning':asof,'no_asof_warning':~asof,'flatline':f[rr,cc]}
            coverage_rows(intervals,dict(horizon=h,month=month,model='ML'),yy,lo,hi,weights,masks,typed)
            audit.append(dict(horizon=h,month=month,train_rows=int(train.sum()),calibration_rows=len(sr),mae_pp=mae,old_mae_pp=old.mae_pp,radii_pp=json.dumps({k:v*100 for k,v in q_by.items()}),low_confidence_rows=int(low.sum()),asof_warning_rows=int(asof.sum())))
            profiles.append(dict(horizon=h,month=month,train_end_exclusive=str(cutoff),day_types=typical_profile(y,train,day)))
            for d0 in pd.unique(y.index[rr].normalize()):
                ix=np.asarray(y.index[rr].normalize()==d0);d=pd.Timestamp(d0).strftime('%Y-%m-%d');path=app/'predictions'/f'h{h}_{d}.json.gz'
                with gzip.open(path,'rt',encoding='utf-8') as file:data=json.load(file)
                assert data['actual']==bp(yy[ix])
                if 'adaptive_prediction' not in data:
                    for key in ('prediction','lower','upper','method'):data['adaptive_'+key]=data[key]
                data.update(prediction=bp(ml[ix]),lower=bp(lo[ix]),upper=bp(hi[ix]),method=[2]*int(ix.sum()),flags=bits[ix].tolist(),low_confidence=low[ix].astype(np.uint8).tolist(),low_confidence_asof=asof[ix].astype(np.uint8).tolist())
                write_gzip(path,data)
            del pre
    pd.DataFrame(audit).to_csv(output/'primary_export_audit.csv',index=False)
    d=pd.read_csv(output/'interval_coverage.csv');d=pd.concat([d[d.model!='ML'],pd.DataFrame(intervals)],ignore_index=True);d.to_csv(output/'interval_coverage.csv',index=False)
    pooled=pool_coverage(d);pooled.to_csv(output/'pooled_coverage.csv',index=False)
    d.to_csv(app/'monthly_interval_coverage.csv',index=False,float_format='%.5f');pooled.to_csv(app/'interval_coverage.csv',index=False,float_format='%.5f')
    write_gzip(app/'typical_day_profiles.json.gz',dict(layout='zone-major, 24 hours per day type',occupancy_scale=10000,zone_count=len(cap),folds=profiles))
    daily_network(m,y,cap,f,a,c).to_csv(app/'daily_network.csv',index=False,float_format='%.6f')
    manifest.update(prediction_model='ML',recommended_point_model='ML',secondary_model='adaptive_experiment',
                    flags={**manifest['flags'],'low_confidence':32},
                    low_confidence='Retrospective display union: measured/predicted/latest occupancy >=80%, saturation, anomaly/flatline, or prior streak >=24 or abs gap >=30 pp. Not a feature or calibrated failure probability.',
                    low_confidence_asof='Forecast-time warning only: predicted/latest occupancy >=80%, prior streak >=24 or abs gap >=30 pp.',
                    intervals='ML-only empirical prior residual quantiles in lower/upper; secondary adaptive_lower/upper retain original adaptive intervals.',
                    typical_day_profiles='typical_day_profiles.json.gz',daily_network='daily_network.csv',
                    reference_days='Informational median/scaled baseline candidate dates; actually used only if adaptive_method=1.')
    (app/'manifest.json').write_text(json.dumps(manifest,separators=(',',':'),allow_nan=False),encoding='utf-8')
    print('Primary ML export complete',flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('--archive',type=Path,required=True);run(cli.parse_args().archive)
