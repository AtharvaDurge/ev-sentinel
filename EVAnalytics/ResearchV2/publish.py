from pathlib import Path
import pandas as pd
import json
from powerbi import generate

root=Path(__file__).resolve().parent
out=root/'results'
def run():
    data={f.stem:pd.read_csv(f) for f in out.glob('*.csv') if f.stem in
          ['forecast_metrics','fault_metrics','clean_history','coverage','explanations','selection','anomaly_impact','significance']}
    encoded=json.dumps({k:json.loads(v.to_json(orient='records',double_precision=9)) for k,v in data.items()})
    main=root.parent
    build=main/'build'
    build.mkdir(exist_ok=True)
    (build/'research.html').write_text((main/'templates'/'research.html').read_text(encoding='utf8').replace('/*JSON*/',encoded),encoding='utf8')
    from sys import path as sys_path
    if str(main) not in sys_path: sys_path.insert(0,str(main))
    from dashboard_entry import generate as generate_dashboard
    generate_dashboard(build)
    generate(out)
    print('Dashboard and Power BI files generated.')
if __name__=='__main__': run()

