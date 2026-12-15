from common import *

def run():
    d=read('select time,zone,occupancy,ports,e_price,s_price,temperature from zone_hourly order by zone,time')
    d.time=pd.to_datetime(d.time)
    g=d.groupby('zone')
    assert g.time.diff().dropna().eq(pd.Timedelta('1h')).all()
    x=pd.DataFrame(dict(hour=d.time.dt.hour,weekday=d.time.dt.dayofweek,ports=d.ports))
    for k in [1,2,24,168]:
        x['lag'+str(k)]=g.occupancy.shift(k)
    x['change']=(x.lag1-x.lag2).abs()
    x['volatility']=g.occupancy.transform(lambda a:a.shift().rolling(24).std())
    for col in ['e_price','s_price','temperature']:
        x[col]=g[col].shift()
    y=d.occupancy
    unseen=d.zone.isin(hold(d.zone))
    metrics,tests,impact,byzone=[],[],[],[]
    for start in pd.date_range('2022-12-01','2023-02-01',freq='MS'):
        month=start.strftime('%Y-%m')
        print('Occupancy',month,flush=True)
        cut=start-pd.Timedelta(days=35)
        cal=start-pd.Timedelta(days=14)
        train=(d.time<cut)&~unseen&x.lag168.notna()
        future=(d.time>=cut)&(d.time<start+pd.offsets.MonthBegin())
        test=future&(d.time>=start)
        threshold=d[train].groupby('zone').occupancy.quantile(.9)
        busy=y>=d.zone.map(threshold).fillna(y[train].quantile(.9))
        def learn(mask):
            return Regressor(max_iter=45,max_leaf_nodes=19,random_state=42,early_stopping=False).fit(x[mask],y[mask])
        model=learn(train)
        z=x.loc[train,['lag1','lag24','change','volatility']]
        iso=IsolationForest(n_estimators=40,contamination=.01,random_state=42).fit(z.sample(40000,random_state=42))
        flagged=pd.Series(False,index=d.index)
        flagged.loc[train]=iso.predict(z)<0
        filtered=learn(train&~flagged)
        for status,mask in [('removed',flagged),('retained',train&~flagged)]:
            impact.append(dict(month=month,status=status,n=mask.sum(),busy_share=busy[mask].mean(),
                mean_change=x.change[mask].mean(),mean_occupancy=y[mask].mean()))
        q=d.loc[future,['time','zone','occupancy']].copy()
        q['scope']=np.where(unseen[future],'heldout','seen')
        q['busy']=busy[future]
        q['Latest']=x.lag1
        q['Weekly']=x.lag168
        q['Boost']=model.predict(x[future]).clip(0,100)
        q['Filtered']=filtered.predict(x[future]).clip(0,100)
        q['Blend']=(q.Latest+q.Boost)/2
        features=x.loc[future,['change','volatility','hour','weekday','lag1']].assign(gap=(q.Boost-q.Latest).abs())
        meta=(q.time<cal)&(q.scope=='seen')
        choices=['Latest','Blend','Boost']
        err=q[choices].sub(q.occupancy,axis=0).abs()
        # Learn conditional expected absolute loss for each action on later observations.
        selectors={}
        loss={}
        for name in choices:
            fit=Regressor(max_iter=35,max_leaf_nodes=12,early_stopping=False,random_state=42)
            selectors[name]=fit.fit(features[meta],err.loc[meta,name])
            loss[name]=fit.predict(features)
        q['choice']=pd.DataFrame(loss,index=q.index).idxmin(axis=1)
        q['Adaptive']=np.select([q.choice==v for v in choices],[q[v] for v in choices],default=np.nan)
        residual=(q.Adaptive-q.occupancy).abs()
        r=residual[(q.time>=cal)&(q.time<start)&(q.scope=='seen')]
        radius=np.sort(r)[math.ceil(.9*(len(r)+1))-1]
        q=q[q.time>=start].copy()
        q['lower']=(q.Adaptive-radius).clip(lower=0)
        q['upper']=(q.Adaptive+radius).clip(upper=100)
        q['issued']=q.time-pd.Timedelta(hours=1)
        q.to_csv(OUT/('forecast_'+month+'.csv.gz'),index=False,float_format='%.7f')
        joblib.dump(dict(model=model,selector=selectors,radius=radius,isolation=iso,filtered=filtered),OUT/('forecast_'+month+'.joblib'))
        for scope,a in q.groupby('scope'):
            for name in choices+['Weekly','Filtered','Adaptive']:
                e=a[name]-a.occupancy
                metrics.append(dict(month=month,scope=scope,model=name,n=len(a),mae=e.abs().mean(),
                 rmse=np.sqrt((e**2).mean()),busy_mae=e[a.busy].abs().mean(),busy_n=a.busy.sum(),
                 over10=(e.abs()>10).sum(),over20=(e.abs()>20).sum(),under20=(e< -20).sum(),
                 cost=np.where(e<0,-3*e,e).mean(),
                 coverage=a.occupancy.between(a.lower,a.upper).mean() if name=='Adaptive' else None,
                 width=(a.upper-a.lower).mean() if name=='Adaptive' else None))
                byzone.append(a.assign(error=e.abs()).groupby('zone').error.mean().reset_index().assign(month=month,scope=scope,model=name))
            for left,right in [('Adaptive','Latest'),('Filtered','Boost')]:
                delta=(a[left]-a.occupancy).abs()-(a[right]-a.occupancy).abs()
                tests.append(dict(scope=scope,**inference(delta.groupby(a.time.dt.date).mean(),month,left+' minus '+right)))
        if month=='2023-02':
            explain(model,x.loc[q.index].sample(128,random_state=10),x[train].sample(24,random_state=11),
             dict(recent=['lag1','lag2','change','volatility'],seasonal=['lag24','lag168'],calendar=['hour','weekday'],capacity=['ports'],context=['e_price','s_price','temperature']),'forecast')
    write(metrics,'forecast_metrics')
    write(pd.concat(byzone),'zone_errors')
    write(impact,'anomaly_impact')
    write(tests,'inference')
if __name__=='__main__': run()

