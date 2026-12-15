from common import *
from scipy.stats import false_discovery_control

def run():
    tests=pd.read_csv(OUT/'inference.csv').to_dict('records')
    df=pd.read_csv(OUT/'forecast_metrics.csv')
    alerts=pd.read_csv(OUT/'fault_metrics.csv')
    allocations=[]
    coverage=[]
    for month in df.month.unique():
        q=pd.read_csv(OUT/f'forecast_{month}.csv.gz')
        assert q[['time','zone']].duplicated().sum()==0
        assert np.allclose(q.Adaptive,np.where(q.choice=='Latest',q.Latest,np.where(q.choice=='Boost',q.Boost,q.Blend)))
        assert (q.lower<=q.upper).all()
        for scope,a in q.groupby('scope'):
            count=a.choice.value_counts(normalize=True)
            allocations.append(dict(month=month,scope=scope,**{m:count.get(m,0) for m in ['Latest','Blend','Boost']}))
            for busy,v in a.groupby('busy'):
                coverage.append(dict(month=month,scope=scope,busy=busy,n=len(v),coverage=v.occupancy.between(v.lower,v.upper).mean(),width=(v.upper-v.lower).mean()))
            for r in df[(df.month==month)&(df.scope==scope)].itertuples():
                assert np.isclose((a[r.model]-a.occupancy).abs().mean(),r.mae)
    for quarter in alerts.quarter.unique():
        q=pd.read_csv(OUT/f'fault_{quarter}.csv.gz')
        assert q.session.is_unique
        for scope,a in q.groupby('scope'):
            for r in alerts[(alerts.quarter==quarter)&(alerts.scope==scope)].itertuples():
                flag=a[r.method+'_'+str(r.budget)]
                assert flag.sum()==r.alerts and (flag*a.fault).sum()==r.hits
                assert (flag*a.fault*a.clean).sum()==r.clean_hits
            for left,right in [('Boost','History'),('Reserve20','Boost')]:
                delta=(a[left+'_1']-a[right+'_1'])*a.fault
                daily=delta.groupby(pd.to_datetime(a.start).dt.date).sum()
                tests.append(dict(scope=scope,**inference(daily,quarter,left+' minus '+right+' hits/day at 1%')))
    tests=pd.DataFrame(tests)
    tests['q_bh']=false_discovery_control(tests.p)
    write(tests,'significance')
    write(allocations,'selection')
    write(coverage,'coverage')
    summary=[]
    for task in ['forecast','fault']:
        data=pd.read_csv(OUT/(task+'_shap.csv'))
        phi=data.drop(columns=['row','baseline','prediction'])
        assert np.allclose(phi.sum(axis=1)+data.baseline,data.prediction)
        for key in phi:
            summary.append(dict(task=task,feature=key,mean_absolute=phi[key].abs().mean()))
    write(summary,'explanations')
    con=sqlite3.connect(OUT/'research.db')
    for f in OUT.glob('*.csv'):
        pd.read_csv(f).to_sql(f.stem,con,if_exists='replace',index=False)
    assert con.execute('pragma integrity_check').fetchone()[0]=='ok'
    con.close()
    print('Prediction checks and paired comparisons passed.')
if __name__=='__main__': run()

