"""Gate 3: shared chronological benchmarks and factor ablation, Shenzhen only."""
import os
for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[name]="2"
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import logit
from sklearn.cluster import KMeans
from sklearn.metrics import (adjusted_rand_score, average_precision_score, brier_score_loss,
                             precision_score, recall_score, f1_score, roc_auc_score)
from sklearn.ensemble import HistGradientBoostingRegressor, HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.feature_selection import mutual_info_regression
from sklearn.preprocessing import StandardScaler
from gate2 import (read_inputs, flat_flags, calendar, causal_regime, change_points,
                   zone_types, ROOT)

SEED=42
GROUPS=["A_time","B_calendar","C_weather","D_price","E_infrastructure","F_spatial",
        "G_history","H_regime","I_quality","J_activity"]
MONTHS=pd.date_range("2022-11-01","2023-02-01",freq="MS")


def incident_mask(occ,util):
    """Predeclared investigation windows from Gate 2, retrospective only."""
    mask=pd.DataFrame(False,index=occ.index,columns=occ.columns)
    dec=(occ.index.normalize()==pd.Timestamp("2022-12-09"))
    # Observed network jumps and low active utilisation on the three documented hours.
    mask.loc[dec & occ.index.hour.isin([10,12,13])]=True
    start=pd.Timestamp("2023-02-01"); end=pd.Timestamp("2023-02-04")
    if start in occ.index and end-pd.Timedelta(hours=1) in occ.index:
        window=occ.loc[(occ.index>=start)&(occ.index<end)]
        zones=window.eq(0).all() & occ.loc[start-pd.Timedelta(hours=1)].gt(0)
        mask.loc[window.index,zones]=True
    return mask


def tags(index):
    c=calendar(index)
    # One-day anticipatory window, because Jan 21 starts the official holiday.
    c["pre_spring_travel"]=index.normalize()==pd.Timestamp("2023-01-20")
    return c


def make_features(m,w,cap,adj,horizon):
    """Target timestamp t. Source measurements available through t-horizon."""
    y=m["occupancy"].div(cap,axis=1)
    util=m["duration"].div(cap,axis=1)
    price=m["e_price"]+m["s_price"]
    T,Z=y.shape
    fields={}; groups={}
    def add(name,value,group):
        a=np.asarray(value,dtype=np.float32)
        if a.ndim==1:
            a=np.broadcast_to(a[:,None],(T,Z))
        fields[name]=a
        groups[name]=group
    idx=y.index
    for name,a in {"hour_sin":np.sin(2*np.pi*idx.hour/24),"hour_cos":np.cos(2*np.pi*idx.hour/24),
                   "weekday":idx.dayofweek,"month":idx.month,"trend":np.arange(T)/24,
                   "month_end":idx.is_month_end}.items():
        add(name,a,"A_time")
    for name,a in pd.get_dummies(tags(idx),dtype=int).items():add(name,a,"B_calendar")
    for name,a in w.items():
        add("weather_"+name,a.shift(horizon),"C_weather")
        add("oracle_weather_"+name,a,"oracle")
    add("rain_past3",w.nRAIN.shift(horizon).rolling(3).max(),"C_weather")
    for name,a in {"electricity":m["e_price"],"service":m["s_price"],"total_price":price,
                   "price_vs_recent":price-price.rolling(168).mean()}.items():
        add(name,a.shift(horizon),"D_price")
    for name,a in {"oracle_electricity":m["e_price"],"oracle_service":m["s_price"],"oracle_total_price":price}.items():
        add(name,a,"price_oracle")
    graph=(adj.to_numpy().astype(bool)|adj.to_numpy().T.astype(bool))
    np.fill_diagonal(graph,False)
    graph2=(graph.astype(int)@graph.astype(int)>0)&~graph
    np.fill_diagonal(graph2,False)
    for label,g in (("1hop",graph),("2hop",graph2)):
        d=g.sum(axis=1)
        weights=np.divide(g,d[:,None],out=np.zeros(g.shape,dtype=float),where=d[:,None]>0)
        for n,v,group in [("occupancy",y,"F_spatial"),("price",price,"D_price")]:
            a=v.shift(horizon).to_numpy()@weights.T
            a[:,d==0]=np.nan
            add(label+"_"+n,a,group)
    for lag in sorted({horizon,horizon+1,horizon+2,max(horizon,24),168}):
        add("lag"+str(lag),y.shift(lag),"G_history")
    for hrs in (6,24,168):
        history=y.shift(horizon).rolling(hrs)
        for stat in ("mean","std","max"):
            add(f"roll_{hrs}_{stat}",getattr(history,stat)(),"G_history")
    _,streak=flat_flags(y)
    add("flat_streak",streak.shift(horizon),"I_quality")
    add("prior_saturation",y.shift(horizon).eq(1),"I_quality")
    add("occupancy_utilization_gap",(y-util).shift(horizon),"I_quality")
    add("gap_mean_6",(y-util).shift(horizon).rolling(6).mean(),"I_quality")
    for n,v in [("utilization",util),("energy_per_port",m["volume"].div(cap,axis=1))]:
        add(n,v.shift(horizon),"J_activity")
        add(n+"_24mean",v.shift(horizon).rolling(24).mean(),"J_activity")
    # A completed-day feature from the midnight of the issue day, never the target day.
    issue=idx-pd.Timedelta(hours=horizon)
    r=causal_regime(m["occupancy"],cap)
    for name,a in r.items():add(name,a.reindex(issue.normalize()),"H_regime")
    return y,fields,groups


def cluster_profiles(y,mask,cutoff,train_zones,seed=SEED):
    """24 hourly means by zone, fitted exclusively on earlier eligible labels."""
    hist=y.loc[y.index<cutoff].where(~mask.loc[mask.index<cutoff])
    profile=hist.groupby(hist.index.hour).mean().T
    fallback=profile.loc[train_zones].median().fillna(0)
    profile=profile.fillna(fallback)
    scale=StandardScaler().fit(profile.loc[train_zones])
    model=KMeans(n_clusters=3,n_init=15,random_state=seed).fit(scale.transform(profile.loc[train_zones]))
    labels=pd.Series(model.predict(scale.transform(profile)),index=y.columns)
    return labels,profile


def add_static(fields,groups,cap,info,profile,labels):
    T=next(iter(fields.values())).shape[0]; Z=len(cap)
    def put(n,a):
        fields[n]=np.broadcast_to(np.asarray(a,dtype=np.float32)[None,:],(T,Z))
        groups[n]="E_infrastructure"
    stations=info.groupby("TAZID").station_id.nunique();stations.index=stations.index.astype(str)
    put("capacity",cap)
    put("station_count",stations.reindex(cap.index))
    # Geographical centre proximity is derived from known locations, not demand.
    loc=info.groupby("TAZID")[["longitude","latitude"]].mean();loc.index=loc.index.astype(str)
    loc=loc.reindex(cap.index)
    put("longitude",loc.longitude);put("latitude",loc.latitude)
    put("profile_mean",profile.mean(axis=1));put("profile_amplitude",profile.max(axis=1)-profile.min(axis=1))
    for c in range(3):put("profile_cluster_"+str(c),labels.eq(c))


def similar_baselines(y,m,w,horizon,k=7):
    """Rolling prior days, matched day type/hour, issue weather and lagged price.
    No retrospective masks or future reference rows. Exclude long observed flatlines.
    """
    T,Z=y.shape
    arr=y.to_numpy()
    total=(m["e_price"]+m["s_price"]).to_numpy()
    weather=w[["T","nRAIN"]].to_numpy(float)
    daytype=tags(y.index).day_type.to_numpy()
    _,streak=flat_flags(y);streak=streak.to_numpy()
    network=arr.mean(axis=1)
    prefix=np.r_[0,np.cumsum(network)]
    # Retrospective February incident is usable only once the three-day run is observed.
    incidents=incident_mask(y,m["duration"]).to_numpy()
    dec=(y.index.normalize()==pd.Timestamp("2022-12-09"))&y.index.hour.isin([10,12,13])
    feb_end=y.index.searchsorted(pd.Timestamp("2023-02-04"))
    med=np.full((T,Z),np.nan,np.float32)
    sim=med.copy()
    for t in range(horizon+24,T):
        issue=t-horizon
        dates=t-24*np.arange(1,57)
        dates=dates[(dates>=horizon)&(dates<=issue)]
        if not len(dates):continue
        # For ordinary targets, avoid holidays and makeup-day type mismatches.
        matched=dates[daytype[dates]==daytype[t]]
        if len(matched)<3:
            ordinary=dates[daytype[dates]!="holiday"]
            matched=ordinary if len(ordinary) else dates
        candidates=arr[matched].copy()
        candidates[streak[matched]>=24]=np.nan
        candidates[dec[matched]]=np.nan
        if issue>=feb_end:
            candidates[incidents[matched]]=np.nan
        # Avoid extreme occupancy-utilization divergence known at the comparison hour.
        past_issue=matched-horizon
        temp=abs(weather[past_issue,0]-weather[issue,0])/5
        rain=(weather[past_issue,1]>0)!=(weather[issue,1]>0)
        cost=temp[:,None]+rain[:,None]+abs(total[past_issue]-total[issue])/.25
        # Compare recent network level using only observations up to the issue time.
        last=np.maximum(0,past_issue-167)
        histlevel=(prefix[past_issue+1]-prefix[last])/(past_issue-last+1)
        nowlevel=(prefix[issue+1]-prefix[max(0,issue-167)])/(issue-max(0,issue-167)+1)
        cost+=abs(histlevel-nowlevel)[:,None]/.05
        cost[~np.isfinite(candidates)]=np.inf
        order=np.argsort(cost,axis=0)[:min(k,len(matched))]
        chosen=np.take_along_axis(candidates,order,axis=0)
        with np.errstate(invalid="ignore"):
            med[t]=np.nanmedian(candidates,axis=0)
            sim[t]=np.nanmedian(chosen,axis=0)
    # Match the float32 model target exactly: mixed precision previously created
    # nonzero residuals for unchanged occupancy (see Gate 4 precision diagnosis).
    latest=y.shift(horizon).to_numpy(np.float32)
    return {"last_available":latest,"last_week":y.shift(168).to_numpy(),
            "daytype_median":np.where(np.isfinite(med),med,latest),
            "similar_day":np.where(np.isfinite(sim),sim,latest)}


def subsets(flags,incident,y):
    return {"all":np.ones(y.shape,bool),"no_incidents":~incident,
            "clean":~(flags|incident),"clean_uncensored":~(flags|incident)&(y<1),
            "clean_saturated":~(flags|incident)&(y==1),"incident_only":incident}


def evaluate(rows,actual,pred,flags,incident,month,horizon,model,scope,train_mode):
    for sample,mask in subsets(flags,incident,actual).items():
        mask=mask&np.isfinite(actual)&np.isfinite(pred)
        if not mask.any():continue
        err=(pred[mask]-actual[mask])*100
        rows.append(dict(month=month,horizon=horizon,model=model,scope=scope,train_mode=train_mode,
                         sample=sample,n=int(mask.sum()),mae_pp=float(np.mean(abs(err))),
                         rmse_pp=float(np.sqrt(np.mean(err**2))),bias_pp=float(np.mean(err))))


def matrix(fields,names,rows,cols):
    return np.column_stack([fields[n][rows,cols] for n in names]).astype(np.float32,copy=False)


def sample_pairs(mask,max_n,seed=SEED):
    r,c=np.nonzero(mask)
    if len(r)>max_n:
        ix=np.random.default_rng(seed).choice(len(r),max_n,replace=False);r,c=r[ix],c[ix]
    return r,c


def fit_reg(fields,names,y,trainpairs,testpairs,residual=False,anchor=None):
    r,c=trainpairs; rr,cc=testpairs
    if residual:
        anchor=np.asarray(anchor,dtype=y.dtype)
    target=y[r,c]-(anchor[r,c] if residual else 0)
    ok=np.isfinite(target)
    model=HistGradientBoostingRegressor(loss="absolute_error",max_iter=45,max_leaf_nodes=23,
        learning_rate=.1,early_stopping=False,random_state=SEED)
    model.fit(matrix(fields,names,r[ok],c[ok]),target[ok])
    xp=matrix(fields,names,rr,cc)
    pred=model.predict(xp)+(anchor[rr,cc] if residual else 0)
    return model,np.clip(pred,0,1),xp


def classification(fields,names,y,train,cal,testpairs,flags,incident,month,scope):
    tr,tc=sample_pairs(train,160000);cr,cc=np.nonzero(cal);rr,rc=testpairs
    yy=(y[tr,tc]==1).astype(int)
    if yy.min()==yy.max() or not len(cr):return []
    model=HistGradientBoostingClassifier(max_iter=55,max_leaf_nodes=23,early_stopping=False,random_state=SEED)
    model.fit(matrix(fields,names,tr,tc),yy)
    cp=np.clip(model.predict_proba(matrix(fields,names,cr,cc))[:,1],1e-6,1-1e-6)
    cy=(y[cr,cc]==1).astype(int)
    if cy.min()==cy.max():return []
    calibrator=LogisticRegression(C=1e3).fit(logit(cp).reshape(-1,1),cy)
    calibrated=calibrator.predict_proba(logit(cp).reshape(-1,1))[:,1]
    thresholds=np.unique(np.r_[np.quantile(calibrated,np.linspace(0,1,101)),.5])
    cutoff=max(thresholds,key=lambda a:f1_score(cy,calibrated>=a,zero_division=0))
    raw=np.clip(model.predict_proba(matrix(fields,names,rr,rc))[:,1],1e-6,1-1e-6)
    p=calibrator.predict_proba(logit(raw).reshape(-1,1))[:,1]
    actual=y[rr,rc]==1;rows=[]
    for sample,mask in [("all",np.ones(len(actual),bool)),("clean",~(flags[rr,rc]|incident[rr,rc]))]:
        a,b=actual[mask],p[mask]; alert=b>=cutoff
        if not a.any() or a.all():continue
        rows.append(dict(month=month,scope=scope,sample=sample,n=len(a),positives=int(a.sum()),alerts=int(alert.sum()),
            threshold=float(cutoff),precision=precision_score(a,alert,zero_division=0),recall=recall_score(a,alert),
            average_precision=average_precision_score(a,b),persistence_ap=average_precision_score(a,fields["lag1"][rr,rc][mask]==1),
            persistence_precision=precision_score(a,fields["lag1"][rr,rc][mask]==1,zero_division=0),
            persistence_recall=recall_score(a,fields["lag1"][rr,rc][mask]==1),
            roc_auc=roc_auc_score(a,b),brier=brier_score_loss(a,b),raw_brier=brier_score_loss(a,raw[mask])))
    return rows


def calendar_residuals(y,cap,flags,inc,types,output):
    c=tags(y.index)
    daily=c.groupby(c.index.normalize()).first()
    design=pd.get_dummies(daily[["holiday","day_type"]],dtype=float)
    design=design.join(pd.get_dummies(pd.Series(daily.index.dayofweek,index=daily.index,name="weekday"),prefix="weekday",dtype=float))
    design=design.join(daily[["makeup","pre_spring_travel"]].astype(float))
    X=np.column_stack([np.ones(len(design)),design.to_numpy()])
    rows=[]
    for scope,zones in [("network",cap.index),*[(k,v.index) for k,v in types.groupby("zone_type")]]:
        for sample,mask in [("all",pd.DataFrame(False,index=y.index,columns=zones)),("clean",(flags|inc)[zones])]:
            denom=(~mask).mul(cap[zones]).sum(axis=1).replace(0,np.nan)
            series=(y[zones].mul(cap[zones]).where(~mask).sum(axis=1,min_count=1)/denom).resample("D").mean()
            # full-period regression for retrospective explanation only.
            coef=np.linalg.lstsq(X,series.to_numpy(),rcond=None)[0]
            residual=series-pd.Series(X@coef,index=series.index)+series.mean()
            for penalty in (3,6):
                for a,b,level in change_points(residual,penalty):
                    rows.append(dict(scope=scope,sample=sample,penalty=penalty,start=a,end=b,calendar_adjusted_mean=level))
    pd.DataFrame(rows).to_csv(output/"calendar_adjusted_change_points.csv",index=False)


def run(archive,output):
    output.mkdir(parents=True,exist_ok=True)
    m,w,cap,info,poi,adj,dist,dbf,shp=read_inputs(archive)
    y=m["occupancy"].div(cap,axis=1)
    flags,_=flat_flags(y);inc=incident_mask(y,m["duration"].div(cap,axis=1))
    tags(y.index).to_csv(output/"calendar.csv")
    inc.astype("uint8").to_csv(output/"incident_mask.csv.gz",compression="gzip")
    zone_types_df=pd.read_csv(ROOT/"analytics/reports/gate2/zone_types.csv",index_col=0);zone_types_df.index=zone_types_df.index.astype(str)
    calendar_residuals(y,cap,flags,inc,zone_types_df,output)
    actual=y.to_numpy(np.float32); f=flags.to_numpy(); a=inc.to_numpy()
    held=np.random.default_rng(SEED).choice(len(cap),55,replace=False)
    seen=np.setdiff1d(np.arange(len(cap)),held)
    splits=[];rows=[];classes=[];perm=[];clusters=[];screen=[];corr_rows=[];pdp=[]
    previous_labels=None
    for horizon in (1,24):
        print("Preparing horizon",horizon,flush=True)
        _,fields,groups=make_features(m,w,cap,adj,horizon)
        bases=similar_baselines(y,m,w,horizon)
        for start in MONTHS:
            month=start.strftime("%Y-%m"); end=start+pd.offsets.MonthBegin()
            print(horizon,month,flush=True)
            # At first target, only observations through the issue time can train models.
            cutoff=start-pd.Timedelta(hours=horizon-1)
            train_time=(y.index>=pd.Timestamp("2022-09-08"))&(y.index<cutoff)
            test_time=(y.index>=start)&(y.index<end)
            prefix_flags,_=flat_flags(y.loc[y.index<cutoff])
            prefix_inc=incident_mask(y.loc[y.index<cutoff],m["duration"].loc[y.index<cutoff].div(cap,axis=1))
            train_clean=np.zeros(y.shape,bool)
            train_clean[:len(prefix_flags)]=~(prefix_flags|prefix_inc).to_numpy()
            train_clean &= train_time[:,None]
            plain=np.broadcast_to(train_time[:,None],y.shape)
            holdmask=np.zeros(y.shape,bool);holdmask[:,held]=True
            type_mask=pd.DataFrame(False,index=y.index,columns=y.columns)
            type_mask.iloc[:len(prefix_flags)]=(prefix_flags|prefix_inc).to_numpy()
            labels,profile=cluster_profiles(y,type_mask,cutoff,y.columns[seen])
            # Compare earlier/later training-window clusters, labels permutation invariant.
            if horizon==1:
                early_cut=cutoff-pd.Timedelta(days=28)
                earlier,_=cluster_profiles(y,type_mask,early_cut,y.columns[seen])
                clusters.append(dict(month=month,ari_vs_earlier_28d=adjusted_rand_score(labels.iloc[seen],earlier.iloc[seen]),
                    ari_vs_previous_fold=adjusted_rand_score(labels.iloc[seen],previous_labels.iloc[seen]) if previous_labels is not None else np.nan,
                    sizes="|".join(str(int((labels==k).sum())) for k in range(3))))
                previous_labels=labels.copy()
                pd.DataFrame({"profile_cluster":labels,"heldout_target":holdmask[0]},index=y.columns).to_csv(output/f"profile_clusters_{month}.csv")
            add_static(fields,groups,cap,info,profile,labels)
            names=[n for n in fields if groups[n] in GROUPS]
            for scope in ("network","heldout_zones") if horizon==1 else ("network",):
                test=np.broadcast_to(test_time[:,None],y.shape).copy()
                training=train_clean.copy()
                if scope=="heldout_zones":test &= holdmask;training &= ~holdmask
                rr,cc=np.nonzero(test); testpairs=(rr,cc)
                yy=actual[rr,cc]; ff=f[rr,cc]; aa=a[rr,cc]
                for name,b in bases.items():
                    evaluate(rows,yy,b[rr,cc],ff,aa,month,horizon,name,scope,"baseline")
                pairs=sample_pairs(training,100000)
                anchor=bases["last_available"]
                model,pred,xp=fit_reg(fields,names,actual,pairs,testpairs,True,anchor)
                evaluate(rows,yy,pred,ff,aa,month,horizon,"full_residual",scope,"clean")
                # Compare full model trained with all labels, evaluated on the identical subsets.
                if scope=="network":
                    rawpairs=sample_pairs(plain,100000)
                    _,p,_=fit_reg(fields,names,actual,rawpairs,testpairs,True,anchor)
                    evaluate(rows,yy,p,ff,aa,month,horizon,"full_residual",scope,"raw")
                    candidate_groups=GROUPS if horizon==1 else ["C_weather","D_price"]
                    for group in candidate_groups:
                        drop=[n for n in names if groups[n]!=group]
                        # Removing the history group also removes the residual anchor.
                        resid=group!="G_history"
                        _,p,_=fit_reg(fields,drop,actual,pairs,testpairs,resid,anchor)
                        evaluate(rows,yy,p,ff,aa,month,horizon,"minus_"+group,scope,"clean")
                    for modelname,selected in [("minimal_time_history",["A_time","G_history"]),
                        ("calendar_weather_price_history",["A_time","B_calendar","C_weather","D_price","G_history"])]:
                        if horizon==24 and modelname=="calendar_weather_price_history":continue
                        subset=[n for n in names if groups[n] in selected]
                        _,p,_=fit_reg(fields,subset,actual,pairs,testpairs,True,anchor)
                        evaluate(rows,yy,p,ff,aa,month,horizon,modelname,scope,"clean")
                    for g,og in [("C_weather","oracle"),("D_price","price_oracle")]:
                        # Perfect target measurements, separate explicitly nondeployable scenarios.
                        ns=[n for n in names if groups[n]!=g]+[n for n in fields if groups[n]==og]
                        _,p,_=fit_reg(fields,ns,actual,pairs,testpairs,True,anchor)
                        evaluate(rows,yy,p,ff,aa,month,horizon,"perfect_"+g,scope,"oracle")
                if horizon==1:
                    cal_cut=cutoff-pd.Timedelta(days=14)
                    fitmask=training & (y.index<cal_cut)[:,None]
                    calm=training & (y.index>=cal_cut)[:,None]
                    # Refit profile cluster for classifier using classifier-training period only.
                    cls_mask=type_mask.copy()
                    earlier_flags,_=flat_flags(y.loc[y.index<cal_cut])
                    earlier_inc=incident_mask(y.loc[y.index<cal_cut],m["duration"].loc[y.index<cal_cut].div(cap,axis=1))
                    cls_mask.iloc[:len(earlier_flags)]=(earlier_flags|earlier_inc).to_numpy()
                    fitmask[:len(earlier_flags)]=~(earlier_flags|earlier_inc).to_numpy() & train_time[:len(earlier_flags),None]
                    if scope=="heldout_zones":fitmask &= ~holdmask
                    cl,pr=cluster_profiles(y,cls_mask,cal_cut,y.columns[seen])
                    cls_fields=fields.copy();cls_groups=groups.copy()
                    add_static(cls_fields,cls_groups,cap,info,pr,cl)
                    classes.extend(classification(cls_fields,names,actual,fitmask,calm,testpairs,f,a,month,scope))
                    if scope=="network":
                        rng=np.random.default_rng(SEED)
                        good=~(ff|aa)
                        inds=np.flatnonzero(good)
                        inds=rng.choice(inds,min(20000,len(inds)),replace=False)
                        samplex=xp[inds].copy(); sampley=yy[inds]; sampleanchor=anchor[rr[inds],cc[inds]]
                        initial=np.mean(abs(np.clip(model.predict(samplex)+sampleanchor,0,1)-sampley))*100
                        for group in GROUPS:
                            columns=[i for i,n in enumerate(names) if groups[n]==group]
                            changed=samplex.copy()
                            # Joint shuffle preserves within-group correlations (diagnostic only).
                            order=rng.permutation(len(inds));changed[:,columns]=samplex[order][:,columns]
                            anchor_changed=sampleanchor[order] if group=="G_history" else sampleanchor
                            error=np.mean(abs(np.clip(model.predict(changed)+anchor_changed,0,1)-sampley))*100
                            perm.append(dict(month=month,group=group,n=len(inds),delta_mae_pp=error-initial))
                        if month=="2022-11":
                            tr,tc=sample_pairs(training,12000)
                            X=matrix(fields,names,tr,tc)
                            med=np.nanmedian(X,axis=0);med=np.nan_to_num(med)
                            X=np.where(np.isfinite(X),X,med)
                            Y=actual[tr,tc]
                            mi=mutual_info_regression(X,Y,random_state=SEED)
                            corr=pd.DataFrame(X,columns=names).corr()
                            for j,name in enumerate(names):
                                pearson=pd.Series(X[:,j]).corr(pd.Series(Y))
                                screen.append(dict(feature=name,group=groups[name],pearson=pearson,mutual_information=mi[j]))
                                for other in names[j+1:]:
                                    value=corr.loc[name,other]
                                    if abs(value)>=.9:corr_rows.append(dict(feature=name,other=other,correlation=value))
                            for name in ["weather_T","total_price","occupancy_utilization_gap","lag1"]:
                                if name not in names:continue
                                j=names.index(name); temp=samplex[:2000].copy()
                                for val in np.nanquantile(temp[:,j],[.1,.25,.5,.75,.9]):
                                    temp[:,j]=val
                                    pdanchor=np.full(len(temp),val) if name=="lag1" else sampleanchor[:len(temp)]
                                    pdp.append(dict(feature=name,value=float(val),mean_prediction=float(np.mean(np.clip(model.predict(temp)+pdanchor,0,1)))))
                splits.append(dict(month=month,horizon=horizon,scope=scope,train_end_exclusive=str(cutoff),train_clean_rows=int(training.sum()),
                                   train_sample=len(pairs[0]),test_rows=len(rr)))
            # checkpoint incrementally
            pd.DataFrame(rows).to_csv(output/"forecast_metrics.csv",index=False)
            pd.DataFrame(classes).to_csv(output/"saturation_metrics.csv",index=False)
            pd.DataFrame(perm).to_csv(output/"permutation.csv",index=False)
            pd.DataFrame(splits).to_csv(output/"splits.csv",index=False)
            pd.DataFrame(clusters).to_csv(output/"cluster_stability.csv",index=False)
            pd.DataFrame(screen).to_csv(output/"univariate.csv",index=False)
            pd.DataFrame(corr_rows).to_csv(output/"correlation_pairs.csv",index=False)
            pd.DataFrame(pdp).to_csv(output/"partial_dependence.csv",index=False)
        del fields,bases
    metrics=pd.DataFrame(rows);p=pd.DataFrame(perm)
    tab=metrics.query("horizon == 1 and scope == 'network' and sample == 'clean' and train_mode == 'clean' and month != '2023-02'")
    pivot=tab.pivot(index="month",columns="model",values="mae_pp")
    score=[]
    for group in GROUPS:
        diff=pivot["minus_"+group]-pivot["full_residual"]
        effect=p[p.group.eq(group)&p.month.ne("2023-02")].delta_mae_pp
        score.append(dict(group=group,mean_ablation_delta_pp=diff.mean(),months_helpful=int(diff.gt(0).sum()),
                          months=len(diff),mean_permutation_delta_pp=effect.mean(),
                          recommendation="retain_candidate" if diff.mean()>.02 and diff.gt(0).sum()>=2 else "drop_or_test_interactions",
                          confidence="limited: three chronological months"))
    pd.DataFrame(score).to_csv(output/"factor_scorecard.csv",index=False)
    (output/"summary.json").write_text(json.dumps({"incident_cells":int(a.sum()),"incident_not_flatline":int((a&~f).sum()),
        "union_flagged":int((a|f).sum()),"heldout_zones":y.columns[held].tolist(),"train_sample_cap":100000,
        "test_months":[d.strftime("%Y-%m") for d in MONTHS]},indent=2))
    print("Gate 3 complete.",flush=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--archive",type=Path,required=True)
    cli.add_argument("--output",type=Path,default=ROOT/"analytics/reports/gate3")
    args=cli.parse_args()
    run(args.archive,args.output)

