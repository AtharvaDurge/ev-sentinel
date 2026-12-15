from pathlib import Path
import sqlite3,json
import pandas as pd

def render(out):
    con=sqlite3.connect(out/'ev.db')
    def query(s):
        return pd.read_sql_query(s,con)
    tables={
      'daily':query("select substr(day,1,7) month,sum(sessions) sessions,sum(kwh) energy,sum(faults) faults from post_daily group by month order by month"),
      'peak':query("select hour,estimated_kw from network_load order by estimated_kw desc limit 1"),
      'util':query("select 100*sum(duration)/sum(ports) utilization from zone_hourly"),
      'scores':query('select * from metrics'),
      'zones':query("""select zone,substr(time,12,2) hour,avg(occupancy) actual, avg(Boost) predicted,avg(Weekly) weekly
        from occupancy_predictions where split='test' group by zone,hour order by zone,hour"""),
      'posts':query("""select post,count(*) sessions,sum(fault) faults,sum(Boost_alert) alerts,sum(Boost_alert*fault) hits
        from fault_predictions where split='test' group by post order by faults desc"""),
      'alerts':query("""select session,start,post,Boost,cause from fault_predictions
        where split='test' and Boost_alert=1 order by Boost desc""")}
    con.close()
    template=(Path(__file__).resolve().parent/'templates'/'core.html').read_text(encoding='utf8')
    data={k:json.loads(v.to_json(orient='records',double_precision=6)) for k,v in tables.items()}
    (out/'core.html').write_text(template.replace('/*DATA*/',json.dumps(data).replace('</','<\\/')),encoding='utf8')
    from dashboard_entry import generate as generate_dashboard
    generate_dashboard(out)
    for key in ['peak','util','zones','posts','daily']:
        tables[key].to_csv(out/(key+'.csv'),index=False)
    from powerbi import generate
    generate(out)
    from paper import write
    write(out,tables)

if __name__=='__main__':
    render(Path(__file__).resolve().parent/'build')

