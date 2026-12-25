"""Compile hourly UrbanEV energy + service tariff into offline JS (no dependencies)."""
import argparse, array, base64, csv, io, json, math, sys, zipfile
from contextlib import ExitStack
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def compile_prices(archive=None,e_price=None,s_price=None,output=None,root=ROOT):
    data=root/'app/data'
    zone_ids=[str(z['id']) for z in json.loads((data/'zones.json').read_text())]
    manifest=json.loads((data/'manifest.json').read_text())
    dates=sorted({s['date'] for s in manifest['shards']})
    hours=[f'{d} {h:02d}:00:00' for d in dates for h in range(24)]
    wanted=set(hours); records={}; missing=0
    with ExitStack() as stack:
        if archive:
            z=stack.enter_context(zipfile.ZipFile(archive))
            def open_csv(filename):
                names=[n for n in z.namelist() if n.rsplit('/',1)[-1]==filename]
                if len(names)!=1:raise ValueError(f'Expected exactly one {filename} in archive')
                return stack.enter_context(io.TextIOWrapper(z.open(names[0]),encoding='utf-8-sig',newline=''))
            a,b=open_csv('e_price.csv'),open_csv('s_price.csv')
        else:
            a=stack.enter_context(open(e_price,encoding='utf-8-sig',newline=''))
            b=stack.enter_context(open(s_price,encoding='utf-8-sig',newline=''))
        def read(f):
            reader=csv.reader(f); head=next(reader)
            if head[0].strip().lower()!='time' or len(set(head))!=len(head) or not set(zone_ids)<=set(head):
                raise ValueError('Unexpected time or zone-ID columns')
            indexes=[head.index(i) for i in zone_ids]; rows={}
            for row in reader:
                if len(row)!=len(head):raise ValueError('CSV row length mismatch')
                t=row[0].strip()
                if t not in wanted:continue
                if t in rows:raise ValueError(f'Duplicate hour {t}')
                rows[t]=[row[i] for i in indexes]
            return rows
        e,s=read(a),read(b)
        if set(e)!=wanted or set(s)!=wanted:raise ValueError('Tariff files do not cover all replay hours')
        values=array.array('d')
        for t in hours:
            for x,y in zip(e[t],s[t]):
                try:
                    x,y=float(x),float(y);v=x+y
                    if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(v) and x>=0 and y>=0):raise ValueError()
                except (ValueError,TypeError):v=float('nan');missing+=1
                values.append(v)
    if sys.byteorder!='little':values.byteswap()
    obj={'version':1,'unit':'CNY/kWh','source':'UrbanEV e_price.csv + s_price.csv','zone_ids':zone_ids,'dates':dates,'encoding':'float64-le-base64','missing':missing,'values':base64.b64encode(values.tobytes()).decode('ascii')}
    output=Path(output or data/'generated/prices.js');output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text('window.EV_TARIFF_DATA='+json.dumps(obj,separators=(',',':'))+';\n',encoding='utf8')
    print(f'{len(values):,} zone-hour tariffs, {missing:,} missing; {output}')
    return obj
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',type=Path);p.add_argument('--e-price',type=Path);p.add_argument('--s-price',type=Path);p.add_argument('--output',type=Path);p.add_argument('--root',type=Path,default=ROOT)
    a=p.parse_args()
    if not (bool(a.archive)!=bool(a.e_price and a.s_price)) or (a.archive and (a.e_price or a.s_price)):p.error('Use --archive OR both --e-price and --s-price')
    compile_prices(a.archive,a.e_price,a.s_price,a.output,a.root)
