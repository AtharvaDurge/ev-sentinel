"""Test joint removal of groups identified in Gate 3; exploratory follow-up."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from gate3 import (GROUPS, MONTHS, SEED, ROOT, read_inputs, flat_flags, incident_mask,
                   make_features, cluster_profiles, add_static, sample_pairs, fit_reg, evaluate)


def run(archive,output):
    m,w,cap,info,_,adj,*_=read_inputs(archive)
    y=m["occupancy"].div(cap,axis=1)
    actual=y.to_numpy(np.float32)
    flags,_=flat_flags(y);incident=incident_mask(y,m["duration"])
    f,a=flags.to_numpy(),incident.to_numpy()
    held=np.random.default_rng(SEED).choice(len(cap),55,replace=False)
    seen=np.setdiff1d(np.arange(len(cap)),held)
    hmask=np.zeros(y.shape,bool);hmask[:,held]=True
    score=pd.read_csv(output/"factor_scorecard.csv")
    keep=score.loc[score.recommendation.eq("retain_candidate"),"group"].tolist()
    records=[]
    for horizon in (1,24):
        _,fields,groups=make_features(m,w,cap,adj,horizon)
        anchor=y.shift(horizon).to_numpy()
        selected=keep if horizon==1 else [g for g in GROUPS if g not in ("C_weather","D_price")]
        assert "G_history" in selected
        for start in MONTHS:
            cutoff=start-pd.Timedelta(hours=horizon-1)
            end=start+pd.offsets.MonthBegin()
            print("Reduced",horizon,start.strftime("%Y-%m"),flush=True)
            earlier=y.loc[y.index<cutoff]
            pf,_=flat_flags(earlier)
            pi=incident_mask(earlier,m["duration"].loc[earlier.index])
            clean=np.zeros(y.shape,bool);clean[:len(earlier)]=~(pf|pi).to_numpy()
            clean &= ((y.index>=pd.Timestamp("2022-09-08"))&(y.index<cutoff))[:,None]
            mask=pd.DataFrame(False,index=y.index,columns=y.columns)
            mask.iloc[:len(earlier)]=(pf|pi).to_numpy()
            labels,profiles=cluster_profiles(y,mask,cutoff,y.columns[seen])
            add_static(fields,groups,cap,info,profiles,labels)
            names=[k for k in fields if groups[k] in selected]
            for scope in ("network","heldout_zones") if horizon==1 else ("network",):
                train=clean.copy()
                test=np.broadcast_to(((y.index>=start)&(y.index<end))[:,None],y.shape).copy()
                if scope=="heldout_zones":train &= ~hmask;test &= hmask
                pairs=sample_pairs(train,100000)
                rr,cc=np.nonzero(test)
                _,prediction,_=fit_reg(fields,names,actual,pairs,(rr,cc),True,anchor)
                evaluate(records,actual[rr,cc],prediction,f[rr,cc],a[rr,cc],start.strftime("%Y-%m"),
                         horizon,"reduced_candidate",scope,"clean")
    result=pd.DataFrame(records)
    result.to_csv(output/"reduced_metrics.csv",index=False)
    main=pd.read_csv(output/"forecast_metrics.csv")
    main=main[main.model.ne("reduced_candidate")]
    pd.concat([main,result],ignore_index=True).to_csv(output/"forecast_metrics.csv",index=False)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--archive",type=Path,required=True)
    cli.add_argument("--output",type=Path,default=ROOT/"analytics/reports/gate3")
    args=cli.parse_args()
    run(args.archive,args.output)

