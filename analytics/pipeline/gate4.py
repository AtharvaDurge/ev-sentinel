"""Gate 4: full-row chronological forecasts, quality ablation, intervals and offline exports."""
import argparse
import gzip
import json
import os
from pathlib import Path
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name]='2'

import numpy as np
import pandas as pd
from joblib import dump
from sklearn.ensemble import HistGradientBoostingRegressor
from gate3 import (ROOT, SEED, MONTHS, GROUPS, read_inputs, flat_flags, incident_mask,
                   tags, make_features, cluster_profiles, add_static, matrix)

QUALITY = {"flat_streak":"I_flatline", "prior_saturation":"I_saturation",
           "occupancy_utilization_gap":"I_gap", "gap_mean_6":"I_gap"}
FACTORS = GROUPS + list(dict.fromkeys(QUALITY.values()))
CONFIGS = [(45,23,.1), (65,15,.08), (35,31,.12)]
METHODS = ["persistence","daytype_median","ML"]
MODELS = ["last_available","last_week","daytype_median","similar_scaled"]


def asof_mask(y,util,cutoff,raw=False):
    """The fit may know only labels through cutoff-1, including mask construction."""
    earlier=y.loc[y.index<cutoff]
    f,_=flat_flags(earlier)
    i=incident_mask(earlier,util.loc[earlier.index])
    bad=pd.DataFrame(False,index=y.index,columns=y.columns)
    bad.iloc[:len(earlier)]=(f|i).to_numpy()
    fit=np.broadcast_to(((y.index>=pd.Timestamp('2022-09-08'))&(y.index<cutoff))[:,None],y.shape).copy()
    if not raw:fit &= ~bad.to_numpy()
    return fit,bad


def calendar_slices(idx):
    c=tags(idx)
    before=c.filter(like='before_').any(axis=1).to_numpy()|c.pre_spring_travel.to_numpy()
    holiday=c.holiday.ne('none').to_numpy()
    return {'overall':np.ones(len(idx),bool),'holiday_or_pre':holiday|before,
            'holiday':holiday,'pre_holiday':before,'spring_festival':c.holiday.eq('Spring Festival').to_numpy(),
            'weekday':idx.dayofweek<5,'weekend':idx.dayofweek>=5,
            'workday':c.day_type.eq('workday').to_numpy(),'ordinary_weekend':c.day_type.eq('weekend').to_numpy(),
            'makeup':c.makeup.to_numpy()}


def scalable_baselines(y,horizon):
    """Past same-hour day-type references, level-adjusted with no weather matching.

    A reference's own 24h level ends at its historical issue time. No retrospective
    mask or future measurement enters either baseline. Lists are shared across zones.
    """
    arr=y.to_numpy(np.float32); T,Z=arr.shape
    dt=tags(y.index).day_type.to_numpy()
    roll=y.rolling(24,min_periods=24).mean().to_numpy(np.float32)
    last=y.shift(horizon).to_numpy(np.float32)
    med=last.copy(); scaled=last.copy(); refs=[[] for _ in range(T)]; fallback=['latest']*T
    for t in range(horizon+24,T):
        issue=t-horizon
        dates=t-24*np.arange(1,57)
        dates=dates[(dates-horizon>=23)&(dates<=issue)]
        if not len(dates):continue
        matched=dates[dt[dates]==dt[t]]
        source='same_daytype'
        if len(matched)<3:
            ordinary=dates[dt[dates]!='holiday']
            matched=ordinary if len(ordinary) else dates
            source='fallback_ordinary' if len(ordinary) else 'fallback_any'
        normal=np.median(roll[matched-horizon],axis=0)
        level=roll[issue]
        # Stabilize very low denominator and clamp multiplier, fixed before tests.
        ratio=np.clip(np.divide(level,normal,out=np.ones_like(level),where=normal>=.01),.25,4.)
        med[t]=np.median(arr[matched],axis=0)
        scaled[t]=np.clip(med[t]*ratio,0,1)
        refs[t]=matched.tolist();fallback[t]=source
    return {'last_available':last,'last_week':y.shift(168).to_numpy(np.float32),
            'daytype_median':med,'similar_scaled':scaled},refs,fallback


def fit(X,target,config):
    it,leaves,lr=config
    model=HistGradientBoostingRegressor(loss='absolute_error',max_iter=it,max_leaf_nodes=leaves,
        learning_rate=lr,early_stopping=False,random_state=SEED)
    model.fit(X,target)
    return model


def predict(model,X,anchor):
    return np.clip(model.predict(X)+anchor,0,1).astype(np.float32)


def choices(streak,gap,params):
    """Method 0 persistence, 1 median, 2 ML. Only the as-of streak/gap matter."""
    length,threshold,normal,warning,severe=params
    state=np.where(streak>=length,2,np.where(np.abs(gap)>=threshold,1,0))
    return np.choose(state,[normal,warning,severe]).astype(np.uint8)


def choose_policy(y,pred,streak,gap):
    # A small family of switches. Severe run always uses day-type median;
    # warning uses persistence or median; ordinary uses ML or persistence.
    from itertools import product
    policies=list(product((6,12,24),(.15,.30),(0,2),(0,1),(1,)))
    # Include all-ML normal with conservative severe switch, no retrospective flags.
    return min(policies,key=lambda p:np.mean(abs(np.take_along_axis(pred,choices(streak,gap,p)[:,None],axis=1)[:,0]-y)))


def quantile(scores,coverage=.90):
    x=np.sort(np.asarray(scores,float)); n=len(x)
    return float(x[min(n-1,int(np.ceil((n+1)*coverage))-1)]) if n else 1.


def evaluate(records,base,actual,pred,capacity,masks,slices):
    for sample,keep in masks.items():
        for segment,s in slices.items():
            ix=keep&s&np.isfinite(actual)&np.isfinite(pred)
            if not ix.any():continue
            e=(pred[ix]-actual[ix])*100; weights=capacity[ix]
            records.append(dict(**base,sample=sample,segment=segment,n=int(ix.sum()),
                ports=int(weights.sum()),mae_pp=float(np.mean(abs(e))),
                capacity_weighted_mae_pp=float(np.average(abs(e),weights=weights)),
                rmse_pp=float(np.sqrt(np.mean(e**2))),bias_pp=float(e.mean())))


def coverage_rows(records,base,actual,lo,hi,cap,masks,slices):
    for sample,keep in masks.items():
        for segment,s in slices.items():
            ix=keep&s
            if not ix.any():continue
            covered=(actual[ix]>=lo[ix])&(actual[ix]<=hi[ix]); width=(hi[ix]-lo[ix])*100
            records.append(dict(**base,sample=sample,segment=segment,n=int(ix.sum()),ports=int(cap[ix].sum()),
                coverage=float(covered.mean()),capacity_weighted_coverage=float(np.average(covered,weights=cap[ix])),
                mean_width_pp=float(width.mean())))


def explain(model,xt,anchor,names,xbg,records,horizon,month):
    """Monte Carlo interventional permutation SHAP, sampled rows/background.
    The model output is clipped occupancy, including the persistence anchor as
    its own coalition player. Each path telescopes exactly; finite permutations
    approximate Shapley values and may synthesize correlated feature combinations.
    """
    rng=np.random.default_rng(SEED); k=min(64,len(xt)); rows=rng.choice(len(xt),k,replace=False)
    x=xt[rows]; a=anchor[rows]; d=x.shape[1]; out=np.zeros((k,d+1)); base=np.zeros(k)
    for _ in range(12):
        bg=xbg[rng.integers(len(xbg),size=k)].copy()
        ba=bg[:,names.index('lag'+str(horizon))].copy()
        previous=predict(model,bg,ba);base+=previous
        for j in rng.permutation(d+1):
            if j==d:ba=a.copy()
            else:bg[:,j]=x[:,j]
            now=predict(model,bg,ba);out[:,j]+=now-previous;previous=now
    out/=12;base/=12
    err=float(np.max(np.abs(base+out.sum(axis=1)-predict(model,x,a))))
    for j,name in enumerate(names+['persistence_anchor']):
        records.append(dict(horizon=horizon,month=month,feature=name,mean_abs_shap_pp=float(np.mean(np.abs(out[:,j]))*100),
            mean_shap_pp=float(out[:,j].mean()*100),n=k,permutations=12,max_additivity_error_pp=err*100))


def json_write(path,value):
    path.write_text(json.dumps(value,separators=(',',':'),allow_nan=False),encoding='utf-8')


def run(archive,output,app):
    output.mkdir(parents=True,exist_ok=True);app.mkdir(parents=True,exist_ok=True)
    (app/'predictions').mkdir(exist_ok=True);(output/'models').mkdir(exist_ok=True)
    m,w,cap,info,*tail=read_inputs(archive); adj=tail[1]
    y=m['occupancy'].div(cap,axis=1); actual=y.to_numpy(np.float32)
    flags,streak=flat_flags(y);inc=incident_mask(y,m['duration']); f=flags.to_numpy(); a=inc.to_numpy()
    c=tags(y.index); slices_all=calendar_slices(y.index)
    poi=pd.read_csv(ROOT/'analytics/reports/gate2/zone_types.csv',index_col=0);poi.index=poi.index.astype(str)
    poi=poi.reindex(cap.index).zone_type.to_numpy()
    loc=info.groupby('TAZID')[['longitude','latitude']].mean();loc.index=loc.index.astype(str);loc=loc.reindex(cap.index)
    zones=[dict(id=str(z),ports=int(cap.iloc[j]),longitude=round(float(loc.longitude.iloc[j]),6),latitude=round(float(loc.latitude.iloc[j]),6),poi_type=str(poi[j])) for j,z in enumerate(cap.index)]
    json_write(app/'zones.json',zones)
    metrics=[];intervals=[];tuning=[];shap=[];switch=[];folds=[];shards=[];cluster_rows=[]; per_rows=[]
    checkpoint=app/'manifest.json'
    if checkpoint.exists() and (output/'splits.csv').exists():
        state=json.loads(checkpoint.read_text())
        if state.get('status')=='partial':
            collections=[('metrics',metrics),('interval_coverage',intervals),('hyperparameter_search',tuning),('shap',shap),('switch',switch),('splits',folds),('zone_types',cluster_rows),('per_zone_metrics',per_rows)]
            for n,dest in collections:dest.extend(pd.read_csv(output/(n+'.csv')).to_dict('records'))
            shards.extend(state['shards'])
    finished={(row['horizon'],row['month']) for row in folds}
    for h in (1,24):
        print('Preparing horizon',h,flush=True)
        _,fields,groups=make_features(m,w,cap,adj,h)
        groups.update(QUALITY)
        bases,refs,ref_mode=scalable_baselines(y,h)
        anchor=bases['last_available']
        for start in MONTHS:
            month=start.strftime('%Y-%m'); end=start+pd.offsets.MonthBegin(); cutoff=start-pd.Timedelta(hours=h-1)
            if (h,month) in finished:continue
            print('Fold',h,month,flush=True)
            fitmask,bad=asof_mask(y,m['duration'],cutoff)
            rawmask,_=asof_mask(y,m['duration'],cutoff,True)
            labels,profile=cluster_profiles(y,bad,cutoff,y.columns)
            # Deterministic cluster names ordered by mean training occupancy; compare fold-specific types.
            cluster_means=profile.mean(axis=1).groupby(labels).mean().sort_values()
            lookup={k:f'profile_{j}' for j,k in enumerate(cluster_means.index)}
            types=labels.map(lookup).to_numpy();add_static(fields,groups,cap,info,profile,labels)
            names=[n for n in fields if groups[n] in FACTORS]
            rr,cc=np.nonzero(np.broadcast_to(((y.index>=start)&(y.index<end))[:,None],y.shape))
            yy=actual[rr,cc];weights=cap.to_numpy()[cc];aa=anchor[rr,cc];xt=matrix(fields,names,rr,cc)
            masks={'all':np.ones(len(rr),bool),'clean':~(f[rr,cc]|a[rr,cc]),'incident_only':a[rr,cc],
                   'clean_saturated':~(f[rr,cc]|a[rr,cc])&(yy==1)}
            slices={k:v[rr] for k,v in slices_all.items()}
            typed={**slices,**{f'poi:{k}':poi[cc]==k for k in sorted(set(poi))},
                **{f'profile:{k}':types[cc]==k for k in sorted(set(types))}}
            # Explicitly distinguish true zone average (macro over per-zone means) from row average in CSV.
            def add_metric(model,mode,p,extra=False):
                evaluate(metrics,dict(horizon=h,month=month,model=model,train_mode=mode),yy,p,weights,masks,typed if extra else slices)
                if extra:
                    for sample,keep in masks.items():
                        for key,s in typed.items():
                            ix=keep&s
                            if not ix.any():continue
                            err=abs(p[ix]-yy[ix])*100
                            counts=np.bincount(cc[ix],minlength=len(cap)); sums=np.bincount(cc[ix],weights=err,minlength=len(cap))
                            for j in np.flatnonzero(counts):
                                per_rows.append(dict(horizon=h,month=month,model=model,sample=sample,segment=key,zone=str(y.columns[j]),n=int(counts[j]),sum_abs=float(sums[j])))
            for name,p in bases.items():add_metric(name,'baseline',p[rr,cc],True)
            tr,tc=np.nonzero(fitmask); xtr=matrix(fields,names,tr,tc); ytr=actual[tr,tc]; atr=anchor[tr,tc]
            assert np.isfinite(atr).all()
            # Match Gate 3's controlled sampling budget for ablations only. Final point models
            # below use xtr/ytr in full, and receive no sampling cap.
            ar=np.random.default_rng(SEED).choice(len(tr),min(100000,len(tr)),replace=False)
            xa=xtr[ar]; ya=ytr[ar]; an=atr[ar]
            full=fit(xa,ya-an,CONFIGS[0]); pf=predict(full,xt,aa);add_metric('ablation_full','clean',pf)
            # All group drops on both horizons, same sampled training rows and fixed config.
            for group in FACTORS:
                keep=[j for j,n in enumerate(names) if not (groups[n]==group or (group=='I_quality' and groups[n] in QUALITY.values()))]
                direct=group=='G_history'
                model=fit(xa[:,keep],ya if direct else ya-an,CONFIGS[0]);p=predict(model,xt[:,keep],0 if direct else aa)
                add_metric('minus_'+group,'clean',p);del model
            # Raw label sensitivity for all quality subgroups and their joint removal.
            ur,uc=np.nonzero(rawmask)
            # Refit static profiles on raw history too, so no retrospective mask in raw training.
            raw_bad=pd.DataFrame(False,index=y.index,columns=y.columns)
            rl,rp=cluster_profiles(y,raw_bad,cutoff,y.columns)
            raw_fields=fields.copy();raw_groups=groups.copy();add_static(raw_fields,raw_groups,cap,info,rp,rl)
            au=np.random.default_rng(SEED).choice(len(ur),min(100000,len(ur)),replace=False)
            xu=matrix(raw_fields,names,ur[au],uc[au]); tu=matrix(raw_fields,names,rr,cc); yu=actual[ur[au],uc[au]]-anchor[ur[au],uc[au]]
            for group in ['full','I_quality',*dict.fromkeys(QUALITY.values())]:
                keep=[j for j,n in enumerate(names) if groups[n]!=group and not(group=='I_quality' and groups[n] in QUALITY.values())]
                model=fit(xu[:,keep],yu,CONFIGS[0]);p=predict(model,tu[:,keep],aa)
                add_metric('ablation_full' if group=='full' else 'minus_'+group,'raw',p);del model
            del xu,tu,raw_fields,yu,xa,ya,an
            print('  ablation done',flush=True)
            # Chronological tuning window, then interval-calibration window. The tuning model's
            # labels stop before the first tuning target's issue time, static profiles too.
            tune_start=cutoff-pd.Timedelta(days=14); cal_start=cutoff-pd.Timedelta(days=7)
            pre_cut=tune_start-pd.Timedelta(hours=h-1)
            pre_fit,pre_bad=asof_mask(y,m['duration'],pre_cut)
            pl,pp=cluster_profiles(y,pre_bad,pre_cut,y.columns)
            pre_fields=fields.copy();pre_groups=groups.copy();add_static(pre_fields,pre_groups,cap,info,pp,pl)
            pr,pc=np.nonzero(pre_fit); xp=matrix(pre_fields,names,pr,pc);target=actual[pr,pc]-anchor[pr,pc]
            # Prefix cutoff only determines eligible clean tuning/calibration labels, not any feature.
            tune_end=cal_start-pd.Timedelta(hours=h-1)
            tune_eligible,_=asof_mask(y,m['duration'],tune_end)
            vr,vc=np.nonzero(tune_eligible & ((y.index>=tune_start)&(y.index<tune_end))[:,None]); xv=matrix(pre_fields,names,vr,vc)
            sr,sc=np.nonzero(fitmask & ((y.index>=cal_start)&(y.index<cutoff))[:,None]); xs=matrix(pre_fields,names,sr,sc)
            best=None;best_error=np.inf;best_config=None;best_p=None
            search_rows=np.random.default_rng(SEED).choice(len(pr),min(100000,len(pr)),replace=False)
            for config in CONFIGS:
                reg=fit(xp[search_rows],target[search_rows],config);pv=predict(reg,xv,anchor[vr,vc]);err=float(np.mean(abs(pv-actual[vr,vc]))*100)
                tuning.append(dict(horizon=h,month=month,iterations=config[0],leaves=config[1],learning_rate=config[2],mae_pp=err,n=len(vr),train_rows=len(search_rows)))
                if err<best_error:best,best_error,best_config,best_p=reg,err,config,pv
            best=fit(xp,target,best_config);best_p=predict(best,xv,anchor[vr,vc])
            vpred=np.column_stack([anchor[vr,vc],bases['daytype_median'][vr,vc],best_p]);
            policy=choose_policy(actual[vr,vc],vpred,fields['flat_streak'][vr,vc],fields['occupancy_utilization_gap'][vr,vc])
            # Calibration uses only prior held-out scores; final point model refits all clean rows.
            cs=predict(best,xs,anchor[sr,sc]); cp=np.column_stack([anchor[sr,sc],bases['daytype_median'][sr,sc],cs]);
            ca=cp[np.arange(len(sr)),choices(fields['flat_streak'][sr,sc],fields['occupancy_utilization_gap'][sr,sc],policy)]
            scores=abs(actual[sr,sc]-ca);q=quantile(scores)
            # Per day type with minimum 275 scores; rare types use pooled calibration.
            day=c.day_type.to_numpy();q_by={str(k):quantile(scores[day[sr]==k]) if (day[sr]==k).sum()>=275 else q for k in c.day_type.unique()}
            qv=np.array([q_by[k] for k in day[rr]],np.float32)
            final=fit(xtr,ytr-atr,best_config); ml=predict(final,xt,aa)
            stack=np.column_stack([aa,bases['daytype_median'][rr,cc],ml]); methods=choices(fields['flat_streak'][rr,cc],fields['occupancy_utilization_gap'][rr,cc],policy)
            pred=stack[np.arange(len(rr)),methods];lo=np.maximum(0,pred-qv);hi=np.minimum(1,pred+qv)
            add_metric('ML','clean',ml,True);add_metric('adaptive','clean',pred,True)
            coverage_rows(intervals,dict(horizon=h,month=month,model='adaptive'),yy,lo,hi,weights,masks,typed)
            switch.append(dict(horizon=h,month=month,streak_threshold=policy[0],gap_threshold=policy[1],normal=METHODS[policy[2]],warning=METHODS[policy[3]],severe=METHODS[policy[4]],persistence_count=int((methods==0).sum()),median_count=int((methods==1).sum()),ml_count=int((methods==2).sum()),pooled_radius_pp=q*100,daytype_radius_pp=json.dumps({k:v*100 for k,v in q_by.items()})))
            folds.append(dict(horizon=h,month=month,train_end_exclusive=str(cutoff),train_rows=len(tr),raw_rows=len(ur),ablation_clean_rows=len(ar),ablation_raw_rows=len(au),tune_fit_rows=len(pr),tune_start=str(tune_start),tune_end_exclusive=str(tune_end),cal_start=str(cal_start),calibration_rows=len(sr),test_rows=len(rr),config=str(best_config)))
            for j,z in enumerate(y.columns):cluster_rows.append(dict(horizon=h,month=month,zone=str(z),profile_type=types[j]))
            explain(final,xt,aa,names,xtr,shap,h,month)
            dump(dict(model=final,features=names,policy=policy,interval_radii=q_by,cutoff=cutoff,profile=profile,labels=labels),output/'models'/f'h{h}_{month}.joblib',compress=3)
            # One compressed JSON chunk per day and horizon: all zone-hours, fixed zone order.
            # Percent basis points; exact common reference-day list per hour. Anomaly flags are retrospective metadata only.
            for day0 in pd.unique(y.index[rr].normalize()):
                ix=np.asarray(y.index[rr].normalize()==day0); rows=np.unique(rr[ix]);
                def bp(v):return np.rint(v[ix]*10000).astype(int).tolist()
                bits=f[rr[ix],cc[ix]].astype(np.uint8) | (a[rr[ix],cc[ix]].astype(np.uint8)<<1) | ((yy[ix]==1).astype(np.uint8)<<2)
                bits|=(c.holiday.ne('none').to_numpy()[rr[ix]].astype(np.uint8)<<3)
                bits|=(slices_all['pre_holiday'][rr[ix]].astype(np.uint8)<<4)
                d=pd.Timestamp(day0).strftime('%Y-%m-%d'); fname=f'h{h}_{d}.json.gz'
                data=dict(date=d,horizon=h,zone_count=len(cap),hours=[int(y.index[r].hour) for r in rows],day_type=str(day[rows[0]]),holiday=str(c.holiday.iloc[rows[0]]),
                    pre_holiday=bool(slices_all['pre_holiday'][rows[0]]),reference_days=[[y.index[j].strftime('%Y-%m-%d') for j in refs[r]] for r in rows],
                    reference_mode=[ref_mode[r] for r in rows],actual=bp(yy),prediction=bp(pred),lower=bp(lo),upper=bp(hi),
                    method=methods[ix].tolist(),flags=bits.tolist())
                with gzip.open(app/'predictions'/fname,'wt',encoding='utf-8',compresslevel=6) as file:json.dump(data,file,separators=(',',':'),allow_nan=False)
                shards.append(dict(date=d,horizon=h,file='predictions/'+fname,rows=int(ix.sum())))
            # Incremental checkpoints.
            for name,rows0 in [('metrics',metrics),('interval_coverage',intervals),('hyperparameter_search',tuning),('shap',shap),('switch',switch),('splits',folds),('zone_types',cluster_rows),('per_zone_metrics',per_rows)]:
                pd.DataFrame(rows0).to_csv(output/(name+'.csv'),index=False)
            json_write(app/'manifest.json',dict(status='partial',shards=shards,zone_count=len(cap)))
            del xtr,xp,xt,pre_fields,final,full,best
            print('  forecasting and exports done',flush=True)
        del fields,bases
    finalize(output,app,shards,metrics,intervals,per_rows,cluster_rows)


def finalize(output,app,shards,metrics,intervals,per_rows,cluster_rows):
    d=pd.DataFrame(metrics); v=pd.DataFrame(per_rows)
    keys=['horizon','model','sample','segment']
    z=v.groupby(keys+['zone'],as_index=False)[['n','sum_abs']].sum();z['zone_mae_pp']=z.sum_abs/z.n
    macro=z.groupby(keys,as_index=False).zone_mae_pp.mean()
    d['sum_abs']=d.mae_pp*d.n;d['weighted_abs']=d.capacity_weighted_mae_pp*d.ports;d['sse']=d.rmse_pp**2*d.n
    p=d.groupby(keys+['train_mode'],as_index=False)[['n','ports','sum_abs','weighted_abs','sse']].sum()
    p['mae_pp']=p.sum_abs/p.n;p['capacity_weighted_mae_pp']=p.weighted_abs/p.ports;p['rmse_pp']=np.sqrt(p.sse/p.n)
    p=p.merge(macro,on=keys,how='left');p.to_csv(output/'pooled_metrics.csv',index=False)
    k=['horizon','month','sample','segment','train_mode'];f=d[d.model=='ablation_full'][k+['mae_pp','capacity_weighted_mae_pp']].rename(columns={'mae_pp':'full_mae','capacity_weighted_mae_pp':'full_weighted_mae'})
    a=d[d.model.str.startswith('minus_')].merge(f,on=k,validate='many_to_one');a['group']=a.model.str.removeprefix('minus_');a['delta_pp']=a.mae_pp-a.full_mae;a['weighted_delta_pp']=a.capacity_weighted_mae_pp-a.full_weighted_mae
    a.to_csv(output/'ablation.csv',index=False)
    score=a.groupby(['horizon','sample','segment','train_mode','group'],as_index=False).agg(mean_delta_pp=('delta_pp','mean'),mean_weighted_delta_pp=('weighted_delta_pp','mean'),months=('month','nunique'),n=('n','sum'),months_helpful=('delta_pp',lambda x:int((x>0).sum())))
    score.to_csv(output/'factor_scorecard.csv',index=False)
    q=pd.DataFrame(intervals);q['covered']=q.coverage*q.n;q['weighted_covered']=q.capacity_weighted_coverage*q.ports;q['width_sum']=q.mean_width_pp*q.n
    qs=q.groupby(['horizon','model','sample','segment'],as_index=False)[['n','ports','covered','weighted_covered','width_sum']].sum();qs['coverage']=qs.covered/qs.n;qs['capacity_weighted_coverage']=qs.weighted_covered/qs.ports;qs['mean_width_pp']=qs.width_sum/qs.n
    qs.to_csv(output/'pooled_coverage.csv',index=False)
    p[p.model.isin(MODELS+['ML','adaptive'])].to_csv(app/'metrics.csv',index=False,float_format='%.5f')
    qs.to_csv(app/'interval_coverage.csv',index=False,float_format='%.5f');score.to_csv(app/'factor_scorecard.csv',index=False,float_format='%.5f')
    pd.DataFrame(cluster_rows).to_csv(app/'zone_types.csv',index=False)
    sat=pd.read_csv(ROOT/'analytics/reports/gate3/saturation_metrics.csv');s=sat.query("scope=='network' and sample=='clean'").copy();s['beats_baseline']=s.average_precision>s.persistence_ap
    s.to_csv(output/'saturation_rejected.csv',index=False)
    assert not s.beats_baseline.all(), 'Revisit saturation shipping decision'
    json_write(app/'manifest.json',dict(status='complete',zone_count=275,shards=shards,layout='hour-major, zone order from zones.json',occupancy_scale=10000,
        methods=METHODS,flags={'flatline':1,'incident':2,'saturated':4,'holiday':8,'pre_holiday':16},interval_nominal=.9,
        saturation_classifier='not shipped; failed baseline gate',forecast_kind='retrospective monthly walk-forward',reference_days='same-hour median/scaled baseline candidates; informational when ML/persistence selected'))
    print('Gate 4 complete',flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('--archive',type=Path,required=True);cli.add_argument('--output',type=Path,default=ROOT/'analytics/reports/gate4');cli.add_argument('--app',type=Path,default=ROOT/'app/data');args=cli.parse_args();run(args.archive,args.output,args.app)
