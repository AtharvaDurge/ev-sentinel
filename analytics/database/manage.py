"""MySQL-backed EV Sentinel. No retraining; SQL is a data and export layer.

Run from the project root: python analytics/database/manage.py sync [--archive PATH]
The original app files remain usable without MySQL. Passwords are prompted,
never logged or stored. Optional environment variable EV_SQL_PASSWORD is supported.
"""
from __future__ import annotations
import argparse,csv,datetime as dt,getpass,gzip,hashlib,io,json,math,os,sys,zipfile
from itertools import zip_longest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'app/data'
FIELDS=('actual','prediction','lower','upper','method','flags','adaptive_prediction','adaptive_lower','adaptive_upper','adaptive_method','low_confidence','low_confidence_asof')
RAW_NAMES=('occupancy','duration','volume','volume-11kW','e_price','s_price')
PREFIX='UrbanEV-main/data/'
WEATHER=('T','P0','P','U','nRAIN','Td')
BATCH=1500

def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf8')
def digest(obj):return hashlib.sha256(canonical(obj)).hexdigest()
def filehash(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def load_json(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def source_shard(s):
    with gzip.open(DATA/s['file'],'rt',encoding='utf8') as f:return json.load(f)
def source_zones():return load_json(DATA/'zones.json')
def manifest():return load_json(DATA/'manifest.json')
def connect(args,select_db=False):
    import mysql.connector
    pw=os.environ.get('EV_SQL_PASSWORD')
    if pw is None:pw=getpass.getpass(f'MySQL password for {args.user}@{args.host}: ')
    return mysql.connector.connect(host=args.host,port=args.port,user=args.user,password=pw,connection_timeout=15,charset='utf8mb4',database='ev_sentinel' if select_db else None,autocommit=False)

def schema(conn):
    sql=(ROOT/'analytics/database/schema.sql').read_text(encoding='utf-8-sig');cur=conn.cursor()
    # No stored procedures or semicolons in quoted literals. Strip line comments.
    sql='\n'.join(line for line in sql.splitlines() if not line.lstrip().startswith('--'))
    for stmt in sql.split(';'):
        if stmt.strip():cur.execute(stmt.strip())
    conn.commit();cur.close()

def upsert(conn,table,columns,rows,keys):
    fields=','.join('`'+x+'`' for x in columns);marks=','.join(['%s']*len(columns))
    update=','.join(f'`{x}`=VALUES(`{x}`)' for x in columns if x not in keys)
    sql=f'INSERT INTO `{table}` ({fields}) VALUES ({marks}) ON DUPLICATE KEY UPDATE {update}'
    cur=conn.cursor();batch=[];n=0
    for r in rows:
        batch.append(tuple(r))
        if len(batch)>=BATCH:cur.executemany(sql,batch);n+=len(batch);batch=[]
    if batch:cur.executemany(sql,batch);n+=len(batch)
    cur.close();return n

def scalar(conn,sql,params=()):
    cur=conn.cursor();cur.execute(sql,params);v=cur.fetchone()[0];cur.close();return v

def fetch(conn,sql,params=()):
    cur=conn.cursor();cur.execute(sql,params);v=cur.fetchall();cur.close();return v

def csv_rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:yield from csv.DictReader(f)
def num(s):
    if s is None or str(s).strip()=='':return None
    v=float(s);return v if math.isfinite(v) else None
def register(conn,key,value):upsert(conn,'import_metadata',['meta_key','meta_value'],[(key,json.dumps(value,ensure_ascii=False))],['meta_key'])

def import_tables(conn):
    zones=source_zones();assert len(zones)==len({z['id'] for z in zones})==275
    upsert(conn,'zones',['zone_id','zone_index','ports','longitude','latitude','poi_type'],((z['id'],i,z['ports'],z['longitude'],z['latitude'],z['poi_type']) for i,z in enumerate(zones)),['zone_id'])
    c=['date','hours','occupancy','utilisation','occupancy_clean','utilisation_clean','flagged_zone_hours','incident_zone_hours','flatline_zone_hours','anomaly','incident','holiday','is_holiday','pre_holiday','day_type']
    def days():
        for r in csv_rows(DATA/'daily_network.csv'):
            yield [r[k] if k in ('date','holiday','day_type') else num(r[k]) for k in c]
    upsert(conn,'calendar_days',['target_date']+c[1:],days(),['target_date'])
    for table,path,keys in [('model_metrics','pooled_metrics.csv',['horizon','model','sample','segment','train_mode']),('factor_scorecard','factor_scorecard.csv',['horizon','sample','segment','train_mode','group']),('interval_coverage','pooled_coverage.csv',['horizon','model','sample','segment'])]:
        rows=list(csv_rows(ROOT/'analytics/reports/gate4'/path));cols=list(rows[0]);outcols=['factor_group' if k=='group' else k for k in cols];keycols=['factor_group' if k=='group' else k for k in keys]
        vals=([r[k] if k in keys and k!='horizon' else num(r[k]) for k in cols] for r in rows)
        n=upsert(conn,table,outcols,vals,keycols);print(f'{table}: {n:,}',flush=True)


def import_replay(conn):
    import_tables(conn);zones=source_zones();m=manifest();n=len(zones)
    assert m['prediction_model']=='ML' and m['occupancy_scale']==10000
    for j,s in enumerate(m['shards']):
        d=source_shard(s);assert d['date']==s['date'] and d['horizon']==s['horizon'] and s['rows']==24*n
        assert all(len(d[k])==s['rows'] for k in FIELDS)
        meta={k:v for k,v in d.items() if k not in FIELDS}
        times=[f"{s['date']} {i:02d}:00:00" for i in range(24)]
        upsert(conn,'replay_shards',['horizon','target_date','metadata_json','content_sha256'],[(s['horizon'],s['date'],json.dumps(meta,ensure_ascii=False),digest(d))],['horizon','target_date'])
        # Actual observations stored once, shared by both forecast horizons. Verify both exports later.
        if s['horizon']==1:
            upsert(conn,'replay_observations',['target_at','zone_id','actual_bp'],((times[i//n],zones[i%n]['id'],d['actual'][i]) for i in range(s['rows'])),['target_at','zone_id'])
        cols=['horizon','target_at','zone_id','prediction_bp','lower_bp','upper_bp','method','flags','adaptive_prediction_bp','adaptive_lower_bp','adaptive_upper_bp','adaptive_method','low_confidence','low_confidence_asof']
        upsert(conn,'predictions',cols,((s['horizon'],times[i//n],zones[i%n]['id'],*(d[k][i] for k in FIELDS[1:])) for i in range(s['rows'])),['horizon','target_at','zone_id'])
        if (j+1)%20==0 or j+1==len(m['shards']):print(f'Replay import {j+1}/{len(m["shards"])} shards',flush=True)
    register(conn,'replay_manifest',m)


def db_shard(conn,s,check_source=True):
    md=fetch(conn,'SELECT metadata_json,content_sha256 FROM replay_shards WHERE horizon=%s AND target_date=%s',(s['horizon'],s['date']))
    if len(md)!=1:raise ValueError('Missing SQL shard '+str(s))
    d=json.loads(md[0][0]);t=s['date'];next_day=(dt.date.fromisoformat(t)+dt.timedelta(days=1)).isoformat()
    rows=fetch(conn,'''SELECT o.actual_bp,p.prediction_bp,p.lower_bp,p.upper_bp,p.method,p.flags,p.adaptive_prediction_bp,p.adaptive_lower_bp,p.adaptive_upper_bp,p.adaptive_method,p.low_confidence,p.low_confidence_asof
       FROM predictions p JOIN replay_observations o USING(target_at,zone_id) JOIN zones z USING(zone_id)
       WHERE p.horizon=%s AND p.target_at>=%s AND p.target_at<%s ORDER BY p.target_at,z.zone_index''',(s['horizon'],t,next_day))
    if len(rows)!=s['rows']:raise ValueError(f'SQL shard rows {len(rows)} != {s["rows"]}: {s["date"]}')
    d.update({k:[int(r[i]) for r in rows] for i,k in enumerate(FIELDS)})
    original=source_shard(s) if check_source else None
    if digest(d)!=md[0][1] or (original is not None and d!=original):raise ValueError(f'SQL/source mismatch {s["date"]} h{s["horizon"]}')
    # Keep the original key order for byte-stable offline compilation; values came from SQL.
    return {k:d[k] for k in original} if original is not None else d

def verify_replay(conn):
    m=manifest();expected=sum(s['rows'] for s in m['shards']);n=0
    assert scalar(conn,'SELECT COUNT(*) FROM zones')==m['zone_count']
    zr=fetch(conn,'SELECT zone_id,ports,longitude,latitude,poi_type FROM zones ORDER BY zone_index')
    assert zr==[(z['id'],z['ports'],z['longitude'],z['latitude'],z['poi_type']) for z in source_zones()]
    assert scalar(conn,'SELECT COUNT(*) FROM calendar_days')==sum(1 for _ in csv_rows(DATA/'daily_network.csv'))
    for table,fn in [('model_metrics','pooled_metrics.csv'),('factor_scorecard','factor_scorecard.csv'),('interval_coverage','pooled_coverage.csv')]:
        assert scalar(conn,f'SELECT COUNT(*) FROM `{table}`')==sum(1 for _ in csv_rows(ROOT/'analytics/reports/gate4'/fn))
    assert scalar(conn,'SELECT COUNT(*) FROM replay_shards')==len(m['shards'])
    assert scalar(conn,'SELECT COUNT(*) FROM predictions')==expected
    assert scalar(conn,'SELECT COUNT(*) FROM replay_observations')==expected//2
    for i,s in enumerate(m['shards'],1):
        db_shard(conn,s);n+=s['rows']
        if i%40==0:print(f'SQL verification {i}/{len(m["shards"])} shards',flush=True)
    print(f'Verified {n:,} SQL prediction rows against every frozen source field. No numerical changes.',flush=True)
    return n


def export_replay(conn,already_verified=False):
    if not already_verified:verify_replay(conn)
    sys.path.insert(0,str(ROOT/'tools/build'));import make_data_js
    # The original compiler receives SQL-reconstructed shards, with equality checked before writing each one.
    count=0
    def read(s):
        nonlocal count
        d=db_shard(conn,s);count+=1
        if count%40==0:print(f'SQL offline export {count}/{len(manifest()["shards"])} shards',flush=True)
        return d
    make_data_js.run(shard_reader=read);print('Offline JavaScript files compiled directly from MySQL.',flush=True)


def raw_import(conn,archive):
    zones=source_zones();ids=[z['id'] for z in zones];archive=archive.resolve()
    with zipfile.ZipFile(archive) as z:
        streams=[io.TextIOWrapper(z.open(PREFIX+k+'.csv'),encoding='utf-8-sig',newline='') for k in RAW_NAMES]
        readers=[csv.reader(f) for f in streams];headers=[next(r) for r in readers]
        assert all(h==headers[0] for h in headers) and headers[0][0]=='time'
        raw_ids=headers[0][1:];assert set(raw_ids)==set(ids) and len(raw_ids)==len(ids)
        def observations():
            for k,rs in enumerate(zip_longest(*readers)):
                if any(r is None or len(r)!=len(raw_ids)+1 for r in rs):raise ValueError('Raw matrix row mismatch')
                t=rs[0][0];assert all(r[0]==t for r in rs)
                for i,zone in enumerate(raw_ids):
                    vals=[r[i+1] for r in rs];yield (t,zone,*(num(v) for v in vals),json.dumps(vals,separators=(',',':')))
                if (k+1)%720==0:print(f'Raw hours imported: {k+1}',flush=True)
        cols=['target_at','zone_id','occupied_ports','duration','volume','volume_11kw','e_price','s_price','source_values']
        count=upsert(conn,'raw_observations',cols,observations(),['target_at','zone_id'])
        for f in streams:f.close()
        with io.TextIOWrapper(z.open(PREFIX+'weather_central.csv'),encoding='utf-8-sig',newline='') as f:
            r=csv.reader(f);assert next(r)==['time',*WEATHER]
            weather_count=upsert(conn,'weather_hourly',['target_at','temperature','sea_level_pressure','pressure','humidity','rain','dew_point','source_values'],((dt.datetime.strptime(row[0],'%Y/%m/%d %H:%M'),*(num(v) for v in row[1:]),json.dumps(row)) for row in r),['target_at'])
    register(conn,'raw_archive',{'sha256':filehash(archive),'zone_order':raw_ids,'rows':count,'hours':weather_count})
    print(f'Raw observations: {count:,}; weather rows: {weather_count:,}',flush=True)


def training_archive(conn,archive,output):
    """Reconstruct numeric source CSVs from relational SQL rows, keep original static geometry members."""
    meta=json.loads(scalar(conn,"SELECT meta_value FROM import_metadata WHERE meta_key='raw_archive'"))
    if filehash(archive)!=meta['sha256']:raise ValueError('Original source archive does not match imported archive')
    if output.resolve()==archive.resolve():raise ValueError('Refusing to overwrite original archive')
    ids=meta['zone_order'];output.parent.mkdir(parents=True,exist_ok=True);tmp=output.with_suffix('.tmp')
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        folder=Path(folder);paths=[folder/(k+'.csv') for k in RAW_NAMES];files=[p.open('w',encoding='utf8',newline='') for p in paths];writers=[csv.writer(f,lineterminator='\n') for f in files]
        for w in writers:w.writerow(['time',*ids])
        cur=conn.cursor();cur.execute('SELECT target_at,zone_id,source_values FROM raw_observations ORDER BY target_at,zone_id');t=None;rows={};count=0
        def flush():
            if set(rows)!=set(ids):raise ValueError('Incomplete SQL source hour')
            for k,w in enumerate(writers):w.writerow([str(t),*(rows[i][k] for i in ids)])
        for at,zone,values in cur:
            if t is not None and t!=at:flush();rows={}
            t=at;rows[zone]=json.loads(values);count+=1
        if rows:flush()
        cur.close()
        for f in files:f.close()
        assert count==meta['rows']
        weather=folder/'weather_central.csv'
        with weather.open('w',encoding='utf8',newline='') as f:
            w=csv.writer(f,lineterminator='\n');w.writerow(['time',*WEATHER]);wx=fetch(conn,'SELECT target_at,source_values FROM weather_hourly ORDER BY target_at');assert len(wx)==meta['hours']
            for at,v in wx:w.writerow(json.loads(v))  # Preserve source weather timestamp spelling, too.
        replacements={PREFIX+p.name:p for p in [*paths,weather]}
        with zipfile.ZipFile(archive) as src,zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED) as dst:
            for item in src.infolist():
                if item.filename in replacements:
                    # Validate the complete CSV token stream, not just apparent float equality.
                    with io.TextIOWrapper(src.open(item),encoding='utf-8-sig',newline='') as a,replacements[item.filename].open(encoding='utf8',newline='') as b:
                        for x,y in zip_longest(csv.reader(a),csv.reader(b)):
                            if x!=y:raise ValueError('SQL raw reconstruction mismatch: '+item.filename)
                    dst.write(replacements[item.filename],item.filename)
                else:dst.writestr(item,src.read(item))
    tmp.replace(output);print(f'SQL-backed training archive verified and written to {output}',flush=True)


def report(conn):
    for r in fetch(conn,'SELECT horizon,model,ROUND(mae_pp,3),ROUND(rmse_pp,3) FROM v_clean_model_metrics ORDER BY horizon,mae_pp'):print(*r,sep=' | ')
    for h in (1,24):
        row=fetch(conn,'''SELECT COUNT(*),ROUND(AVG(ABS(CAST(p.prediction_bp AS SIGNED)-CAST(o.actual_bp AS SIGNED))/100.0),6)
          FROM predictions p STRAIGHT_JOIN replay_observations o ON o.target_at=p.target_at AND o.zone_id=p.zone_id
          WHERE p.horizon=%s AND (p.flags & 3)=0''',(h,))[0]
        print('Rounded app-row SQL MAE:',h,*row,flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['sync','import','verify','export','report','export-training']);p.add_argument('--host',default=os.getenv('EV_SQL_HOST','127.0.0.1'));p.add_argument('--port',type=int,default=int(os.getenv('EV_SQL_PORT','3306')));p.add_argument('--user',default=os.getenv('EV_SQL_USER','root'));p.add_argument('--archive',type=Path);p.add_argument('--output',type=Path,default=ROOT/'data/raw/UrbanEV-from-mysql.zip');args=p.parse_args()
    conn=connect(args)
    try:
        if args.command in ('sync','import'):
            schema(conn);import_replay(conn)
            if args.archive:raw_import(conn,args.archive)
            verify_replay(conn);conn.commit();print('MySQL import committed.',flush=True)
            if args.command=='sync':export_replay(conn,already_verified=True)
        else:
            conn.database='ev_sentinel'
            if args.command=='verify':verify_replay(conn)
            elif args.command=='export':export_replay(conn)
            elif args.command=='report':report(conn)
            else:
                if not args.archive:p.error('--archive required for export-training (static source geometry)')
                training_archive(conn,args.archive,args.output)
    except BaseException:conn.rollback();raise
    finally:conn.close()
if __name__=='__main__':main()
