"""Additional Gate 3 evidence: subgroup permutation and feature-level scorecard."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from gate3 import (GROUPS, MONTHS, SEED, read_inputs, flat_flags, incident_mask, make_features,
                   cluster_profiles, add_static, sample_pairs, fit_reg, ROOT, tags, calendar_residuals)


def main(archive,output):
    m,w,c,info,poi,adj,dist,dbf,shp=read_inputs(archive)
    y=m["occupancy"].div(c,axis=1)
    flag,_=flat_flags(y)
    incident=incident_mask(y,m["duration"].div(c,axis=1))
    actual=y.to_numpy(np.float32)
    _,fields,groups=make_features(m,w,c,adj,1)
    held=np.random.default_rng(SEED).choice(len(c),55,replace=False)
    seen=np.setdiff1d(np.arange(len(c)),held)
    poi_type=pd.read_csv(ROOT/"analytics/reports/gate2/zone_types.csv",index_col=0)
    poi_type.index=poi_type.index.astype(str)
    poi_type=poi_type.reindex(y.columns)
    anchor=y.shift().to_numpy()
    records=[]
    for start in MONTHS[:3]:
        end=start+pd.offsets.MonthBegin()
        print("Subgroup permutation",start.strftime("%Y-%m"),flush=True)
        train_time=(y.index>=pd.Timestamp("2022-09-08"))&(y.index<start)
        prefix=y.loc[y.index<start]
        f,_=flat_flags(prefix)
        inc=incident_mask(prefix,m["duration"].loc[prefix.index])
        clean=pd.DataFrame(False,index=y.index,columns=y.columns)
        clean.iloc[:len(prefix)]=(~(f|inc)).to_numpy()
        train=clean.to_numpy()&train_time[:,None]
        # Use prefix flags rather than excluding the warmup period for profile means.
        profile_mask=pd.DataFrame(False,index=y.index,columns=y.columns)
        profile_mask.iloc[:len(prefix)]=(f|inc).to_numpy()
        labels,profile=cluster_profiles(y,profile_mask,start,y.columns[seen])
        add_static(fields,groups,c,info,profile,labels)
        names=[n for n in fields if groups[n] in GROUPS]
        pairs=sample_pairs(train,100000)
        test=((y.index>=start)&(y.index<end))[:,None]&~(flag|incident).to_numpy()
        rr,cc=np.nonzero(test)
        model,pred,x=fit_reg(fields,names,actual,pairs,(rr,cc),True,anchor)
        cal=tags(y.index)
        segments={"workday":cal.day_type.to_numpy()[rr]=="workday","weekend":cal.day_type.to_numpy()[rr]=="weekend"}
        for group in poi_type.zone_type.unique():
            segments["poi_"+group]=poi_type.zone_type.to_numpy()[cc]==group
        for group in sorted(labels.unique()):
            segments["profile_"+str(group)]=labels.to_numpy()[cc]==group
        rng=np.random.default_rng(SEED)
        for label,mask in segments.items():
            eligible=np.flatnonzero(mask)
            if len(eligible)<100:continue
            ix=rng.choice(eligible,min(3000,len(eligible)),replace=False)
            bx=x[ix]; yy=actual[rr[ix],cc[ix]]; ba=anchor[rr[ix],cc[ix]]
            baseline=np.mean(abs(pred[ix]-yy))*100
            for group in GROUPS:
                columns=[i for i,n in enumerate(names) if groups[n]==group]
                changed=bx.copy()
                order=rng.permutation(len(ix))
                changed[:,columns]=bx[order][:,columns]
                a=ba[order] if group=="G_history" else ba
                score=np.mean(abs(np.clip(model.predict(changed)+a,0,1)-yy))*100
                records.append(dict(month=start.strftime("%Y-%m"),segment=label,group=group,n=len(ix),
                                    delta_mae_pp=score-baseline))
        if start==MONTHS[0]:
            # Descriptive segmentation with classes fixed from Sep-Oct profiles.
            folder=output/"profile_regime";folder.mkdir(exist_ok=True)
            calendar_residuals(y,c,flag,incident,labels.rename("zone_type").to_frame(),folder)
    pd.DataFrame(records).to_csv(output/"permutation_subgroups.csv",index=False)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--archive",type=Path,required=True)
    cli.add_argument("--output",type=Path,default=ROOT/"analytics/reports/gate3")
    args=cli.parse_args()
    main(args.archive,args.output)

