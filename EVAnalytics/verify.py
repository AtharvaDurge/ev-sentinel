"""Independent SQL checks against the saved predictions and KPI tables."""
from pathlib import Path
import json,sqlite3,math
root=Path(__file__).resolve().parent
out=root/'build'
db=sqlite3.connect((out/'ev.db').as_uri()+'?mode=ro',uri=True)
def scalar(sql):
    return db.execute(sql).fetchone()[0]
audit=json.loads((out/'audit.json').read_text())
assert scalar('pragma quick_check')=='ok'
assert scalar('select sum(sessions) from post_daily')==audit['eligible_sessions']
assert scalar('select count(*) from zone_hourly')==audit['zone_rows']
assert math.isclose(scalar('select sum(kwh) from charging_sessions where hours>0'),scalar('select sum(estimated_kw) from network_load'))
for model in ['History','Logistic','Boost']:
    correct,n=db.execute(f"select sum(fault*{model}_alert),sum({model}_alert) from fault_predictions where split='test'").fetchone()
    hits,alerts=db.execute("select hits,alerts from metrics where model=? and task='fault' and split='test' and budget=1",(model,)).fetchone()
    assert (correct,n)==(hits,alerts)
for model in ['Latest','Weekly','Boost','Filtered','HistoryOnly']:
    error=scalar(f"select avg(abs(occupancy-{model})) from occupancy_predictions where split='test'")
    assert math.isclose(error,scalar(f"select mae from metrics where task='forecast' and model='{model}' and split='test'"))
assert scalar("select count(*) from occupancy_predictions where datetime(issued,'+1 hour')<>datetime(time)")==0
assert '@@' not in (out/'Results.tex').read_text(encoding='utf8')
for f in (root/'PowerBI').rglob('*'):
    if f.suffix in ['.pbip','.pbir','.pbism','.bim','.json'] and '.pbi' not in f.parts:
        json.loads(f.read_text(encoding='utf-8-sig'))
print('Verified database integrity, totals, alert counts, MAE, forecast timing and project JSON.')
