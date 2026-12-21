"""Controlled Gate 3 -> Gate 4 bridge; identical evaluation observations in every arm."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='2'
import argparse, ast
from pathlib import Path
import numpy as np
import pandas as pd
from gate4 import (ROOT,SEED,MONTHS,GROUPS,QUALITY,FACTORS,CONFIGS,read_inputs,make_features,flat_flags,
                   incident_mask,asof_mask,cluster_profiles,add_static,matrix,fit)


def run(archive):
    out=ROOT/'analytics/reports/gate4';m,w,cap,info,*tail=read_inputs(archive)
    y=m['occupancy'].div(cap,axis=1); y64=y.to_numpy(np.float64); y32=y64.astype(np.float32)
    a64=y.shift(1).to_numpy(np.float64);a32=a64.astype(np.float32)
    f,_=flat_flags(y);incident=incident_mask(y,m['duration']); clean=~(f|incident).to_numpy()
    _,fields,groups=make_features(m,w,cap,tail[1],1)
    seen=np.setdiff1d(np.arange(len(cap)),np.random.default_rng(SEED).choice(len(cap),55,replace=False))
    splits=pd.read_csv(out/'splits.csv').query('horizon==1').set_index('month')
    old=pd.read_csv(ROOT/'analytics/reports/gate3/forecast_metrics.csv').query("horizon==1 and scope=='network' and model=='full_residual' and train_mode=='clean' and sample=='clean'").set_index('month')
    new=pd.read_csv(out/'metrics.csv').query("horizon==1 and model=='ML' and sample=='clean' and segment=='overall'").set_index('month')
    results=[]; audits=[]
    for start in MONTHS:
        month=start.strftime('%Y-%m'); cutoff=start;end=start+pd.offsets.MonthBegin()
        print('Diagnosing',month,flush=True)
        mask,bad=asof_mask(y,m['duration'],cutoff); tr,tc=np.nonzero(mask)
        # Explicit reconstruction of Gate 3's training mask, and same evaluation set.
        prefix=y.loc[y.index<cutoff];pf,_=flat_flags(prefix);pi=incident_mask(prefix,m['duration'].loc[prefix.index].div(cap,axis=1))
        g3mask=np.zeros(y.shape,bool);g3mask[:len(prefix)]=~(pf|pi).to_numpy();g3mask&=((y.index>=pd.Timestamp('2022-09-08'))&(y.index<cutoff))[:,None]
        assert np.array_equal(mask,g3mask)
        rr,cc=np.nonzero(np.broadcast_to(((y.index>=start)&(y.index<end))[:,None],y.shape)&clean)
        ar=np.random.default_rng(SEED).choice(len(tr),100000,replace=False)
        config=ast.literal_eval(splits.loc[month,'config']); assert len(rr)==old.loc[month,'n']==new.loc[month,'n']
        audits.append(dict(month=month,training_mask_identical=True,clean_test_n=len(rr),train_n=len(tr),
                           mixed_residual_nonzero_on_equal_occupancy=int(((y32[tr,tc]-a64[tr,tc])!=0)[y64[tr,tc]==a64[tr,tc]].sum()),
                           equal_occupancy_rows=int((y64[tr,tc]==a64[tr,tc]).sum()),
                           max_mixed_error_equal=float(np.max(abs((y32[tr,tc]-a64[tr,tc])[y64[tr,tc]==a64[tr,tc]])))))
        # A bridge path changes exactly one factor at each stage, with one-at-a-time arms
        # against the original reference in addition to the sequential path.
        arms=[('G3_reproduce',False,'mixed',False,CONFIGS[0]),
              ('only_profile_all',True,'mixed',False,CONFIGS[0]),
              ('only_float32',False,'float32',False,CONFIGS[0]),
              ('only_full_rows',False,'mixed',True,CONFIGS[0]),
              ('only_selected_config',False,'mixed',False,config),
              ('bridge_profile_precision',True,'float32',False,CONFIGS[0]),
              ('bridge_full_rows',True,'float32',True,CONFIGS[0]),
              ('G4_reproduce',True,'float32',True,config),
              ('coherent_float64_full',True,'float64',True,config)]
        # Fit profile once per scope; the features and row sets are identical otherwise.
        for scope in (False,True):
            labels,profile=cluster_profiles(y,bad,cutoff,y.columns if scope else y.columns[seen]);add_static(fields,groups,cap,info,profile,labels)
            names=[n for n in fields if groups[n] in GROUPS]
            g4groups={**groups,**QUALITY};assert names==[n for n in fields if g4groups[n] in FACTORS]
            xt=matrix(fields,names,rr,cc); xall=matrix(fields,names,tr,tc); xs=xall[ar]
            cached={}
            for name,profile_all,precision,full,cfg in arms:
                if profile_all!=scope:continue
                ix=slice(None) if full else ar
                target=(y64[tr,tc]-a64[tr,tc] if precision=='float64' else y32[tr,tc]-(a32[tr,tc] if precision=='float32' else a64[tr,tc]))
                cache=(precision,full,cfg)
                if cache in cached:p=cached[cache]
                else:
                    reg=fit(xall if full else xs,target[ix],cfg);p=np.clip(reg.predict(xt)+(a32[rr,cc] if precision=='float32' else a64[rr,cc]),0,1)
                    cached[cache]=p
                # Evaluate each arm on common float64 target; also original output precision for exact reproduction.
                mae=float(np.mean(abs(p-y64[rr,cc]))*100)
                reported=float(np.mean(abs((p.astype(np.float32) if precision=='float32' else p)-y32[rr,cc]))*100)
                results.append(dict(month=month,arm=name,n=len(rr),profile_all=scope,precision=precision,train_rows=len(tr) if full else len(ar),config=str(cfg),mae_pp=mae,protocol_reported_mae_pp=reported,
                                    old_gate3_mae_pp=old.loc[month,'mae_pp'],old_gate4_mae_pp=new.loc[month,'mae_pp']))
                print(name,round(mae,4),flush=True)
            del xall,xs,xt,cached
        pd.DataFrame(results).to_csv(out/'protocol_diagnosis.csv',index=False);pd.DataFrame(audits).to_csv(out/'protocol_audit.csv',index=False)
    d=pd.DataFrame(results); d['sum_abs']=d.mae_pp*d.n;d['reported_sum']=d.protocol_reported_mae_pp*d.n
    p=d.groupby('arm',as_index=False)[['n','sum_abs','reported_sum']].sum();p['mae_pp']=p.sum_abs/p.n;p['protocol_reported_mae_pp']=p.reported_sum/p.n
    p.to_csv(out/'protocol_diagnosis_pooled.csv',index=False)
    print(p[['arm','mae_pp']].to_string(index=False),flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('--archive',type=Path,required=True);run(cli.parse_args().archive)
