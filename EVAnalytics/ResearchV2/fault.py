from common import *

def run():
    d=read('select session,start,finish,post,driver,fault from charging_sessions order by start,session')
    for c in ['start','finish']:
        d[c]=pd.to_datetime(d[c])
    unseen=d.post.isin(hold(d.post))
    x=pd.DataFrame(dict(hour=d.start.dt.hour,weekday=d.start.dt.dayofweek,month=d.start.dt.month))
    for key in ['post','driver']:
        # Exclude held-out post records from shared driver histories.
        a=d if key=='post' else d[~unseen]
        a=a.sort_values([key,'finish','session'])
        g=a.groupby(key)
        a=a.assign(rate=g.fault.rolling(20,min_periods=1).mean().to_numpy(),count20=g.cumcount()+1)
        prev=pd.merge_asof(d[['start',key]],a[['finish',key,'rate','count20']].sort_values(['finish','count20']),
            by=key,left_on='start',right_on='finish',allow_exact_matches=False)
        assert (prev.finish.isna()|(prev.finish<d.start)).all()
        x[key+'_rate']=prev.rate.fillna(-1)
        x[key+'_n']=prev.count20.fillna(0)
        x[key+'_gap']=(prev.start-prev.finish).dt.total_seconds().fillna(-1)/3600
    clean=(x.post_n>=20)&(x.post_rate==0)
    y=d.fault
    summary=[]
    groups=[]
    for start in pd.date_range('2021-04-01','2021-10-01',freq='QS'):
        month=start.strftime('%Y-%m')
        print('Fault quarter starting',month,flush=True)
        train=(d.finish<start)&~unseen
        test=(d.start>=start)&(d.start<start+pd.offsets.QuarterBegin(startingMonth=1))
        def fit(mask):
            return Classifier(early_stopping=False,max_iter=65,max_leaf_nodes=15,random_state=42).fit(x[mask],y[mask])
        model=fit(train)
        specialist=fit(train&clean)
        joblib.dump([model,specialist],OUT/('fault_'+month+'.joblib'))
        q=d.loc[test,['session','start','post','fault']].copy()
        q['clean']=clean[test]
        q['scope']=np.where(unseen[test],'heldout','seen')
        q['History']=x.post_rate.mask(x.post_n==0,y[train].mean())
        q['Boost']=model.predict_proba(x[test])[:,1]
        q['Specialist']=specialist.predict_proba(x[test])[:,1]
        for scope,a in q.groupby('scope'):
            total=a.fault.sum()
            early=a[a.clean]
            other=a[~a.clean]
            for method in ['History','Boost','Specialist']:
                groups.append(dict(quarter=month,scope=scope,model=method,n=len(early),faults=early.fault.sum(),
                    prevalence=early.fault.mean(),clean_ap=average_precision_score(early.fault,early[method])))
            for budget in [1,5,10]:
                k=len(a)*budget//100
                for method in ['History','Boost','Reserve10','Reserve20','Reserve30']:
                    if method.startswith('Reserve'):
                        m=min(len(early),k*int(method[7:])//100)
                        m=max(m,k-len(other))
                        chosen=pd.concat([early.nlargest(m,'Specialist'),other.nlargest(k-m,'Boost')])
                    else:
                        chosen=a.nlargest(k,method)
                    assert len(chosen)==k and chosen.session.is_unique
                    q.loc[a.index,method+'_'+str(budget)]=a.index.isin(chosen.index).astype(int)
                    hit=chosen.fault.sum()
                    row=dict(quarter=month,scope=scope,method=method,budget=budget,n=len(a),alerts=k,
                        faults=total,hits=hit,false_alerts=k-hit,missed=total-hit,precision=hit/k,recall=hit/total,
                        clean_hits=chosen.loc[chosen.clean,'fault'].sum(),clean_faults=early.fault.sum(),
                        clean_alerts=chosen.clean.sum(),ap=average_precision_score(a.fault,a[method]) if method in ['History','Boost'] else None)
                    for ratio in [1,5,20]:
                        row['cost_'+str(ratio)]=(k-hit)+ratio*(total-hit)
                    row['priority_cost']=k-hit+5*(total-hit)+15*(early.fault.sum()-row['clean_hits'])
                    summary.append(row)
        q.to_csv(OUT/('fault_'+month+'.csv.gz'),index=False,float_format='%.8f')
        if month=='2021-10':
            explain(model,x[test].sample(128,random_state=42),x[train].sample(24,random_state=42),
                dict(calendar=['hour','weekday','month'],post_rate=['post_rate'],post_activity=['post_n','post_gap'],
                     driver=['driver_rate','driver_n','driver_gap']),'fault')
    write(summary,'fault_metrics')
    write(groups,'clean_history')
if __name__=='__main__': run()

