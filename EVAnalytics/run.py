"""Run the complete retrospective EV benchmark."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='2'
import sqlite3, zipfile, hashlib, json, sys
from pathlib import Path
import numpy as np
import pandas as pd
import sklearn, joblib
from sklearn.ensemble import HistGradientBoostingRegressor, HistGradientBoostingClassifier, IsolationForest
from sklearn.metrics import average_precision_score
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'build'
OUT.mkdir(exist_ok=True)
audit={'python':sys.version,'pandas':pd.__version__,'numpy':np.__version__,'sklearn':sklearn.__version__}
scores=[]
def source(key):
    paths=[ROOT.parent/'Research and stuff',ROOT.parent/'data',ROOT/'inputs']
    for folder in paths:
        for f in sorted(folder.rglob('*.zip')):
            with zipfile.ZipFile(f) as z:
                if any(n.endswith('/'+key+'.csv') for n in z.namelist()):
                    audit[key]=[f.name,hashlib.sha256(f.read_bytes()).hexdigest()]
                    return zipfile.ZipFile(f)
    raise FileNotFoundError('Missing archive containing '+key+'.csv. See README.md')
def read(z,name):
    path=next(n for n in z.namelist() if n.endswith('/'+name+'.csv'))
    return pd.read_csv(z.open(path),encoding='gb18030' if 'Dataset/' in path else 'utf-8')
def save(d,name,export=True):
    d.to_sql(name,db,index=False,if_exists='replace',chunksize=10000)
    if export:
        d.to_csv(OUT/(name+'.csv'),index=False,float_format='%.7f')
def sql(name):
    save(pd.read_sql_query((ROOT/(name+'.sql')).read_text(),db),name)
def fit(model,x,y,name):    
    model.fit(x,y)
    joblib.dump(model,OUT/(name+'.joblib'))
    return model

def faults():
    print('Jiaxing | auditing outcomes and reconstructing load',flush=True)
    with source('Charging_Data') as z:
        raw=read(z,'Charging_Data')
        tariff=read(z,'Time-of-use_Price')
        weather=read(z,'Weather_Data')
    audit['source_sessions']=len(raw)
    audit['exact_duplicates']=int(raw.duplicated().sum())
    d=raw.drop_duplicates().iloc[:,[0,1,2,3,5,10,11,16,23]].copy()
    d.columns=['driver','post','location','district','kwh','start','finish','cause','abnormal']
    for col in ['start','finish']:
        d[col]=pd.to_datetime(d[col].str.strip(),errors='coerce')
    d['kwh']=pd.to_numeric(d.kwh,errors='coerce')
    d=d.dropna().query('finish >= start and kwh >= 0').sort_values('start',kind='stable').reset_index(drop=True)
    audit['eligible_sessions']=len(d)
    d['session']=d.index+1
    causes=['DC Output Fault','Faulty charging connection','BMS failure',
      'Failure of non-system control loop components and assemblies','Power conversion unit failure',
      'DC switching device failure','AC Input Failure','AC switching device failure']
    audit['positive_labels']=causes
    d['fault']=d.cause.isin(causes).astype(int)
    d['hours']=(d.finish-d.start).dt.total_seconds()/3600
    audit['zero_duration']=int((d.hours==0).sum())
    audit['posts']=d.post.nunique()
    save(d,'charging_sessions',False)
    sql('post_daily')
    sql('end_causes')
    # Uniform within-session power integrated over the overlap with each clock hour.
    a=d[d.hours>0]
    t=a.start.dt.floor('h')
    frames=[]
    for offset in range(int(np.ceil(a.hours.max()))+1):
        h=t+pd.Timedelta(hours=offset)
        mask=h<a.finish
        if not mask.any(): break
        b=a[mask]
        h=h[mask]
        delta=np.minimum(b.finish,h+pd.Timedelta(hours=1))-np.maximum(b.start,h)
        energy=b.kwh*delta.dt.total_seconds()/3600/b.hours
        frames.append(energy.groupby(h).sum())
    load=pd.concat(frames).groupby(level=0).sum().rename('estimated_kw')
    assert np.isclose(load.sum(),a.kwh.sum())
    save(load.rename_axis('hour').reset_index(),'network_load')
    audit['excluded_load_kwh']=float(d.loc[d.hours==0,'kwh'].sum())
    x=pd.DataFrame({'hour':d.start.dt.hour,'weekday':d.start.dt.dayofweek,'month':d.start.dt.month})
    x['weekend']=(x.weekday>=5).astype(int)
    x['tariff']=np.interp(x.hour,range(24),[tariff.iloc[np.searchsorted(tariff.iloc[:,0].str[:2].astype(int),h,side='right')-1,1] for h in range(24)])
    weather.columns=['district','date','humidity','rain','temperature']
    weather['date']=pd.to_datetime(weather.date.astype(str),format='%Y%m%d')
    audit['duplicate_weather_keys']=int(weather.duplicated(['district','date']).sum())
    weather=weather.groupby(['district','date'],as_index=False).mean()
    met=d[['district']].assign(date=d.start.dt.normalize()-pd.Timedelta(days=1)).merge(weather,how='left',validate='m:1')
    x[['temperature','humidity','rain']]=met[['temperature','humidity','rain']].fillna(-999)
    # Strictly earlier completion timestamps only, including during rolling evaluation.
    for key in ['post','driver']:
        ordered=d.sort_values([key,'finish','session'])
        rolling=ordered.groupby(key).fault.rolling(20,min_periods=1).mean().to_numpy()
        right=ordered.assign(rate=rolling,n=ordered.groupby(key).cumcount()+1).sort_values(['finish','session'])
        prev=pd.merge_asof(d[['start',key]],right[['finish',key,'rate','n']],by=key,left_on='start',right_on='finish',allow_exact_matches=False)
        assert (prev.finish.isna() | (prev.finish<d.start)).all()
        x[key+'_rate']=prev.rate.fillna(-1)
        x[key+'_n']=prev.n.fillna(0)
    train=d.finish<'2021-07-01'
    y=d.fault
    models={'History':x.post_rate.mask(x.post_rate<0,y[train].mean())}
    for name,m in [('Logistic',make_pipeline(StandardScaler(),LogisticRegression(max_iter=500))),
                   ('Boost',HistGradientBoostingClassifier(max_iter=65,max_leaf_nodes=15,early_stopping=False,random_state=42))]:
        models[name]=fit(m,x[train],y[train],'fault_'+name).predict_proba(x)[:,1]
    parts=[]
    for split,mask in [('validation',(d.start>='2021-07-01')&(d.finish<'2021-10-01')),('test',d.start>='2021-10-01')]:
        q=d.loc[mask,['session','start','post','fault','cause']].copy()
        q['split']=split
        for name,v in models.items():
            q[name]=np.asarray(v)[mask]
            order=np.lexsort((q.session,-q[name]))
            for budget in [1,5,10]:
                k=max(1,len(q)*budget//100)
                hit=q.fault.iloc[order[:k]].sum()
                if budget==1:
                    q[name+'_alert']=0
                    q.loc[q.index[order[:k]],name+'_alert']=1
                scores.append(dict(task='fault',split=split,model=name,n=len(q),budget=budget,alerts=k,
                  hits=int(hit),precision=hit/k,recall=hit/q.fault.sum(),ap=average_precision_score(q.fault,q[name]),base=q.fault.mean()))
        parts.append(q)
    save(pd.concat(parts),'fault_predictions')
    print('Jiaxing complete',flush=True)

def forecast():
    print('Shenzhen | aligning hourly observations',flush=True)
    with source('occupancy') as z:
        def matrix(name):
            a=read(z,name).set_index('time')
            a.index=pd.to_datetime(a.index)
            return a
        o=matrix('occupancy')
        cap=read(z,'inf').groupby('TAZID').charge_count.sum()
        cap.index=cap.index.astype(str)
        cap=cap.loc[o.columns]
        assert o.index.is_unique and o.index.to_series().diff().dropna().eq(pd.Timedelta('1h')).all()
        pct=100*o/cap
        assert pct.ge(0).all().all() and pct.le(100).all().all()
        d=pct.melt(ignore_index=False,var_name='zone',value_name='occupancy').reset_index()
        d['ports']=d.zone.map(cap)
        for key in ['duration','volume','e_price','s_price']:
            d[key]=matrix(key).loc[o.index,o.columns].to_numpy().T.ravel()
        weather=matrix('weather_central')
        d['temperature']=d.time.map(weather['T'])
    audit.update(zones=len(cap),ports=int(cap.sum()),hours=len(o),zone_rows=len(d),
                 utilization_above_capacity=int((d.duration>d.ports+1e-6).sum()))
    save(d,'zone_hourly',False)
    sql('zone_daily')
    tr=d.time<'2023-01-01'
    cutoff=d[tr].groupby('zone').occupancy.quantile(.9)
    d['busy']=d.occupancy>=d.zone.map(cutoff)
    x=pd.DataFrame({'hour':d.time.dt.hour,'day':d.time.dt.dayofweek,'ports':d.ports})
    x['weekend']=(x.day>=5).astype(int)
    groups=d.groupby('zone',sort=False)
    for lag in [1,2,3,24,168]:
        x['lag'+str(lag)]=groups.occupancy.shift(lag)
    x['mean3']=x[['lag1','lag2','lag3']].mean(axis=1)
    x['typical']=groups.occupancy.transform(lambda v:v.shift().rolling(168).mean())
    for col in ['temperature','e_price','s_price']:
        x[col]=groups[col].shift()
    eligible=x.lag168.notna()
    train=tr & eligible
    test=eligible & ~tr
    q=d.loc[test,['time','zone','occupancy','busy']].copy()
    q['issued']=q.time-pd.Timedelta('1h')
    q['split']=np.where(q.time<'2023-02-01','validation','test')
    q['Latest']=x.lag1
    q['Weekly']=x.lag168
    print('Shenzhen | comparing models',flush=True)
    isolation=IsolationForest(n_estimators=35,contamination=0.01,random_state=42)
    cols=['lag1','mean3','lag24','lag168']
    sample=x.loc[train,cols].sample(min(60000,int(train.sum())),random_state=42)
    isolation.fit(sample)
    joblib.dump(isolation,OUT/'isolation.joblib')
    keep=train.copy()
    keep.loc[train]=isolation.predict(x.loc[train,cols])==1
    audit['filtered_training_rows']=int(train.sum()-keep.sum())
    for name,mask in [('Boost',train),('Filtered',keep),('HistoryOnly',train)]:
        features=x if name!='HistoryOnly' else x.drop(columns=['temperature','e_price','s_price'])
        m=HistGradientBoostingRegressor(max_iter=55,max_leaf_nodes=23,early_stopping=False,random_state=42)
        fit(m,features[mask],d.occupancy[mask],'forecast_'+name)
        q[name]=m.predict(features[test]).clip(0,100)
    detail=[]
    for split,a in q.groupby('split'):
        for name in ['Latest','Weekly','Boost','Filtered','HistoryOnly']:
            e=a[name]-a.occupancy
            scores.append(dict(task='forecast',split=split,model=name,n=len(a),mae=e.abs().mean(),
              rmse=np.sqrt((e**2).mean()),busy_mae=e[a.busy].abs().mean(),busy_n=int(a.busy.sum())))
            by=a.assign(error=e.abs(),peak=e.abs().where(a.busy)).groupby('zone').agg(mae=('error','mean'),busy_mae=('peak','mean'),n=('error','size'))
            detail.append(by.reset_index().assign(model=name,split=split))
    save(pd.concat(detail),'zone_scores')
    save(q,'occupancy_predictions')

def finish():
    save(pd.DataFrame(scores),'metrics')
    (OUT/'audit.json').write_text(json.dumps(audit,indent=2,default=float))
    db.close()
    from report import render
    render(OUT)
    print('Ready: build/dashboard.html')

if __name__=='__main__':
    db=sqlite3.connect(OUT/'ev.db')
    faults()
    forecast()
    finish()


