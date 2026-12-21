"""UrbanEV Gate 2: descriptive audit, calendar and as-of feature checks."""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
from matplotlib.path import Path as PolygonPath
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import HistGradientBoostingRegressor

ROOT = Path(__file__).resolve().parents[2]
HOLIDAYS = {
    "Mid-autumn": ("2022-09-10", "2022-09-12"),
    "National Day": ("2022-10-01", "2022-10-07"),
    "New Year": ("2022-12-31", "2023-01-02"),
    "Spring Festival": ("2023-01-21", "2023-01-27"),
}
MAKEUP = pd.to_datetime(["2022-10-08", "2022-10-09", "2023-01-28", "2023-01-29"])
SOURCES = {
    "2022": "https://www.miit.gov.cn/xwdt/szyw/art/2021/art_7b1476be470e4822981e13042894096a.html",
    "2023": "https://app.www.gov.cn/govdata/gov/202212/08/495070/article.html",
    "schools": "https://szeb.sz.gov.cn/home/xxgk/zdlyxxgkzl/ywjy/content/post_9907296.html",
    "lantern": "https://english.www.gov.cn/news/photos/202302/05/content_WS63dfa8c7c6d0a757729e6633.html",
}


def calendar(index):
    date = index.normalize()
    result = pd.DataFrame(index=index)
    result["holiday"] = "none"
    for name, (start, end) in HOLIDAYS.items():
        result.loc[(date >= pd.Timestamp(start)) & (date <= pd.Timestamp(end)), "holiday"] = name
        result["before_" + name] = (date == pd.Timestamp(start) - pd.Timedelta(days=1)).astype(int)
        result["after_" + name] = (date == pd.Timestamp(end) + pd.Timedelta(days=1)).astype(int)
    result["makeup"] = date.isin(MAKEUP)
    result["weekend"] = index.dayofweek >= 5
    result["day_type"] = np.where(result.holiday.ne("none"), "holiday",
                         np.where(result.makeup, "workday", np.where(result.weekend, "weekend", "workday")))
    for name, day in {"singles_day": "2022-11-11", "christmas": "2022-12-25",
                      "new_year_eve": "2022-12-31", "lantern": "2023-02-05"}.items():
        result[name] = date == pd.Timestamp(day)
    result["school_break_planned"] = (date >= pd.Timestamp("2023-01-08")) & (date <= pd.Timestamp("2023-02-05"))
    result["high_school_break_planned"] = (date >= pd.Timestamp("2023-01-15")) & (date <= pd.Timestamp("2023-02-05"))
    return result


def flat_flags(frame, threshold=24):
    """Whole-run flags for retrospective evaluation; trailing duration for causal features."""
    values = frame.to_numpy()
    retrospective = np.zeros(values.shape, dtype=bool)
    streak = np.ones(values.shape, dtype=np.int32)
    for j in range(values.shape[1]):
        starts = np.r_[0, np.flatnonzero(values[1:, j] != values[:-1, j]) + 1]
        ends = np.r_[starts[1:], len(values)]
        for start, end in zip(starts, ends):
            streak[start:end, j] = np.arange(1, end-start+1)
            if end-start >= threshold:
                retrospective[start:end, j] = True
    return pd.DataFrame(retrospective, index=frame.index, columns=frame.columns), pd.DataFrame(
        streak, index=frame.index, columns=frame.columns)


def causal_regime(occ, cap):
    """At each midnight use only completed prior days. A signal, not a causal event label."""
    daily = (occ.sum(axis=1)/cap.sum()).resample("D").mean()
    recent = daily.shift(1).rolling(7).mean()
    older = daily.shift(8).rolling(28)
    median = older.median()
    scale = older.apply(lambda x: np.median(np.abs(x-np.median(x)))*1.4826, raw=True)
    delta = recent-median
    threshold = (3*scale).clip(lower=.015)
    state = pd.Series(np.where(delta>threshold,1,np.where(delta< -threshold,-1,0)),index=daily.index)
    state = state.where(delta.notna() & threshold.notna())
    return pd.DataFrame({"prior_7d_level":recent,"prior_reference_28d":median,
                         "regime_delta":delta,"regime_state":state})


def read_inputs(archive):
    with ZipFile(archive) as z:
        prefix = "UrbanEV-main/data/"
        def read(name):
            return pd.read_csv(z.open(prefix + name + ".csv"))
        matrices = {}
        for key in ("occupancy", "duration", "volume", "volume-11kW", "e_price", "s_price"):
            frame = read(key)
            frame.index = pd.to_datetime(frame.pop("time"))
            matrices[key] = frame
        weather = read("weather_central")
        weather.index = pd.to_datetime(weather.pop("time"))
        info, poi = read("inf"), read("poi")
        adj, dist = read("adj"), read("distance")
        dbf = z.read(prefix + "SZ_districts/SZ_districts.dbf")
        shp = z.read(prefix + "SZ_districts/SZ_districts.shp")
    occ = matrices["occupancy"]
    for frame in matrices.values():
        assert frame.index.equals(occ.index) and frame.columns.equals(occ.columns)
    assert weather.index.equals(occ.index)
    assert adj.columns.equals(occ.columns) and dist.columns.equals(occ.columns)
    cap = info.groupby("TAZID").charge_count.sum()
    cap.index = cap.index.astype(str)
    return matrices, weather, cap.reindex(occ.columns), info, poi, adj, dist, dbf, shp


def polygons(dbf, shp):
    count, header, size = struct.unpack_from("<IHH", dbf, 4)
    offset = 1
    for pos in range(32, header-1, 32):
        descriptor = dbf[pos:pos+32]
        length = descriptor[16]
        if descriptor[:11].split(b"\0")[0] == b"TAZID":
            break
        offset += length
    ids = [str(int(float(dbf[header+i*size+offset:header+i*size+offset+length]))) for i in range(count)]
    position = 100
    for zone in ids:
        _, words = struct.unpack_from(">2i", shp, position)
        body = shp[position+8:position+8+words*2]
        position += 8+words*2
        shape_type, = struct.unpack_from("<i", body, 0)
        assert shape_type == 5, shape_type
        bbox = struct.unpack_from("<4d", body, 4)
        parts, points = struct.unpack_from("<2i", body, 36)
        begins = np.frombuffer(body, dtype="<i4", count=parts, offset=44)
        coords = np.frombuffer(body, dtype="<f8", count=2*points, offset=44+4*parts).reshape(-1,2)
        yield zone, bbox, [coords[a:b] for a,b in zip(begins,np.r_[begins[1:],points])]


def zone_types(poi, dbf, shp, capacity):
    """POI WGS84 => Web Mercator. Classify zones from December snapshot for descriptive audit."""
    radius = 6378137
    xy = np.column_stack([radius*np.deg2rad(poi.longitude),
        radius*np.log(np.tan(np.pi/4+np.deg2rad(poi.latitude)/2))])
    types = sorted(poi.primary_types.unique())
    codes = pd.Categorical(poi.primary_types, categories=types).codes
    assigned = np.zeros(len(poi), dtype=bool)
    counts = {}
    for zone, (xmin,ymin,xmax,ymax), rings in polygons(dbf, shp):
        candidate = np.flatnonzero((xy[:,0]>=xmin)&(xy[:,0]<=xmax)&(xy[:,1]>=ymin)&(xy[:,1]<=ymax))
        inside = np.zeros(len(candidate), dtype=bool)
        for ring in rings:
            inside ^= PolygonPath(ring).contains_points(xy[candidate])
        selected = candidate[inside & ~assigned[candidate]]
        assigned[selected] = True
        counts[zone] = np.bincount(codes[selected], minlength=len(types))
    counts = pd.DataFrame.from_dict(counts, orient="index", columns=types).reindex(capacity.index)
    shares = counts.div(counts.sum(axis=1).replace(0,np.nan), axis=0).fillna(0)
    valid = counts.sum(axis=1).gt(0)
    labels = pd.Series("no_POI", index=counts.index)
    cluster = KMeans(n_clusters=3, random_state=42, n_init=20)
    labels.loc[valid] = ["cluster_"+str(i) for i in cluster.fit_predict(shares[valid])]
    report = counts.join(shares.add_suffix("_share")).assign(zone_type=labels, capacity=capacity)
    return report, int(assigned.sum())


def features(matrices, weather, cap, adj, scenario=False):
    """Only known source times < target timestamp; weather oracle is isolated."""
    occ = matrices["occupancy"].div(cap, axis=1)
    fields = {f"lag{h}": occ.shift(h) for h in (1,2,3,24,168)}
    for h in (6,24,168):
        history = occ.shift(1).rolling(h)
        for name in ("mean","std","max"):
            fields[f"rolling_{name}_{h}"] = getattr(history,name)()
    _, streak = flat_flags(occ)
    fields["prior_flat_streak"] = streak.shift()
    fields["prior_full"] = occ.shift().eq(1).astype(float)
    for name in ("duration","volume","e_price","s_price"):
        fields["prior_"+name] = matrices[name].shift()
    fields["prior_total_price"] = fields["prior_e_price"]+fields["prior_s_price"]
    fields["prior_price_delta_168"] = fields["prior_total_price"]-fields["prior_total_price"].rolling(168).mean()
    graph = (adj.to_numpy().astype(bool) | adj.to_numpy().T.astype(bool))
    np.fill_diagonal(graph,False)
    graph2 = (graph.astype(int)@graph.astype(int)>0)&~graph
    np.fill_diagonal(graph2,False)
    for name, g in (("neighbor_1",graph),("neighbor_2",graph2)):
        g = g.astype(float)
        denom = g.sum(axis=1)
        g = np.divide(g,denom[:,None],out=np.zeros_like(g),where=denom[:,None]>0)
        for v, series in (("occ",occ.shift()),("price",fields["prior_total_price"])):
            vals = series.to_numpy()@g.T
            vals[:,denom==0] = np.nan
            fields[name+"_"+v] = pd.DataFrame(vals,index=occ.index,columns=occ.columns)
    weather = weather if scenario else weather.shift(1)
    for name in weather.columns:
        fields["weather_"+name] = pd.DataFrame(np.broadcast_to(weather[name].to_numpy()[:,None],occ.shape),
                                                index=occ.index,columns=occ.columns)
    fields["rain_last3_max"] = pd.DataFrame(np.broadcast_to(weather.nRAIN.rolling(3).max().to_numpy()[:,None],occ.shape),
                                          index=occ.index,columns=occ.columns)
    cal = calendar(occ.index)
    common = pd.DataFrame({"hour":occ.index.hour,"weekday":occ.index.dayofweek,
              "month":occ.index.month,"week":((occ.index-occ.index[0]).days//7),
              "trend_hour":np.arange(len(occ)),"month_end":occ.index.is_month_end},index=occ.index)
    common = common.join(pd.get_dummies(cal, dtype=int))
    regime = causal_regime(matrices["occupancy"],cap)
    for name in regime:
        common[name] = regime[name].reindex(occ.index.normalize()).to_numpy()
    return fields, common


def daily_metrics(occ, duration, volume, cap, mask):
    result = pd.DataFrame(index=occ.index)
    valid = ~mask
    result["occupancy_raw"] = occ.sum(axis=1)/cap.sum()
    result["occupancy_clean"] = occ.where(valid).sum(axis=1,min_count=1)/valid.mul(cap).sum(axis=1).replace(0,np.nan)
    result["utilization_raw"] = duration.sum(axis=1)/cap.sum()
    result["utilization_clean"] = duration.where(valid).sum(axis=1,min_count=1)/valid.mul(cap).sum(axis=1).replace(0,np.nan)
    result["energy_raw_kwh"] = volume.sum(axis=1)
    result["energy_clean_observed_kwh"] = volume.where(valid).sum(axis=1,min_count=1)
    result["flagged_zone_share"] = mask.mean(axis=1)
    result["flagged_capacity_share"] = mask.mul(cap).sum(axis=1)/cap.sum()
    result["zero_zones"] = occ.eq(0).sum(axis=1)
    result["full_zones"] = occ.eq(cap,axis=1).sum(axis=1)
    result["full_zones_clean"] = (occ.eq(cap,axis=1)&valid).sum(axis=1)
    return result


def change_points(daily, penalty_multiplier=1, min_days=7):
    """Exact penalised least squares segmentation of daily weekday-adjusted levels."""
    y = daily.to_numpy(dtype=float)
    assert np.isfinite(y).all()
    n=len(y)
    diff=np.diff(y)
    sigma=np.median(np.abs(diff-np.median(diff)))/.67448975/np.sqrt(2)
    penalty = penalty_multiplier*max(sigma,1e-6)**2*np.log(n)
    s=np.r_[0,np.cumsum(y)]
    q=np.r_[0,np.cumsum(y*y)]
    scores=np.full(n+1,np.inf); prev=np.full(n+1,-1); scores[0]=-penalty
    for end in range(min_days,n+1):
        starts=np.arange(0,end-min_days+1)
        cost=q[end]-q[starts]-(s[end]-s[starts])**2/(end-starts)
        loss=scores[starts]+cost+penalty
        best=loss.argmin(); scores[end]=loss[best];prev[end]=starts[best]
    ends=[n]
    while prev[ends[-1]]>0:
        ends.append(int(prev[ends[-1]]))
    starts=[0]+sorted(ends[1:])
    return [(daily.index[a].date().isoformat(),daily.index[b-1].date().isoformat(),float(y[a:b].mean()))
            for a,b in zip(starts,sorted(ends))]


def holiday_effects(hourly, types, cap, masks, cal):
    rows=[]
    for scope, zones in [("network",types.index),*[(g,x.index) for g,x in types.groupby("zone_type")]]:
        for sample in ("all","clean"):
            m=masks[zones] if sample=="clean" else pd.DataFrame(False,index=hourly.index,columns=zones)
            d=hourly[zones].where(~m).sum(axis=1,min_count=1)/(~m).mul(cap[zones]).sum(axis=1).replace(0,np.nan)
            for event,(a,b) in HOLIDAYS.items():
                inside=(d.index>=pd.Timestamp(a))&(d.index<pd.Timestamp(b)+pd.Timedelta(days=1))
                # Descriptive contemporaneous reference: nearest non-holiday days +/- 28 days; match weekday/hour.
                nearby=(d.index>=pd.Timestamp(a)-pd.Timedelta(days=28))&(d.index<pd.Timestamp(b)+pd.Timedelta(days=29))
                normal=nearby & cal.holiday.eq("none") & ~cal.makeup
                lookup=d[normal].groupby([d.index[normal].dayofweek,d.index[normal].hour]).median()
                keys=pd.MultiIndex.from_arrays([d.index[inside].dayofweek,d.index[inside].hour])
                matched=lookup.reindex(keys).to_numpy()
                observed=d[inside].to_numpy()
                rows.append(dict(scope=scope,sample=sample,event=event,hours=int(np.isfinite(matched*observed).sum()),
                                 observed=float(np.nanmean(observed)),reference=float(np.nanmean(matched)),
                                 delta_pp=float(np.nanmean(observed-matched)*100)))
    return pd.DataFrame(rows)


def metric_rows(actual,pred,flags,full,experiment):
    rows=[]
    for name,mask in [("all",np.ones(len(actual),dtype=bool)),("clean",~flags),
                      ("clean_uncensored",~flags&~full),("clean_saturated",~flags&full)]:
        y,p=actual[mask],pred[mask]
        if not len(y): continue
        rows.append(dict(model=experiment,sample=name,n=len(y),mae_pp=np.mean(abs(y-p))*100,
            rmse_pp=np.sqrt(np.mean((y-p)**2))*100))
    return rows


def weather_pilot(matrices,weather,cap,adj,flags):
    """Fixed November pilot; December-February reserved for later gates."""
    occ=matrices["occupancy"].div(cap,axis=1)
    train=(occ.index<pd.Timestamp("2022-11-01"))&(occ.index>=pd.Timestamp("2022-09-08"))
    test=(occ.index>=pd.Timestamp("2022-11-01"))&(occ.index<pd.Timestamp("2022-12-01"))
    rows=[]
    for scenario in (False,True):
        fields,cal=features(matrices,weather,cap,adj,scenario)
        names=["lag1","lag24","rolling_mean_24"]+[k for k in fields if k.startswith("weather_")]
        def matrix(mask):
            return np.column_stack([fields[n].to_numpy()[mask].ravel() for n in names]+[
                np.repeat(cal[n].to_numpy()[mask],len(cap)) for n in ("hour","weekday")]+[
                np.tile(cap.to_numpy(),int(mask.sum()))])
        x=matrix(train); y=occ.to_numpy()[train].ravel()
        model=HistGradientBoostingRegressor(max_iter=40,max_leaf_nodes=15,early_stopping=False,random_state=42)
        model.fit(x,y)
        prediction=np.clip(model.predict(matrix(test)),0,1)
        rows.extend(metric_rows(occ.to_numpy()[test].ravel(),prediction,flags.to_numpy()[test].ravel(),
                                occ.to_numpy()[test].ravel()==1,"target_weather_oracle" if scenario else "lagged_weather"))
    return pd.DataFrame(rows)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--archive",type=Path,required=True)
    parser.add_argument("--skip-pilot",action="store_true")
    args=parser.parse_args()
    report=ROOT/"analytics/reports"/"gate2";report.mkdir(parents=True,exist_ok=True)
    m,w,c,info,poi,adj,dist,dbf,shp=read_inputs(args.archive)
    occ=m["occupancy"]
    flags,streak=flat_flags(occ)
    duration_flags,_=flat_flags(m["duration"])
    full=occ.eq(c,axis=1)
    cal=calendar(occ.index)
    cal.to_csv(report/"calendar.csv")
    print("Assigning POIs to zone polygons",flush=True)
    types,assigned=zone_types(poi,dbf,shp,c)
    types.to_csv(report/"zone_types.csv")
    audit=types[["zone_type","capacity"]].copy()
    audit["flat_hours"]=flags.sum()
    audit["longest_flat"]=streak.max()
    audit["duration_flat_hours"]=duration_flags.sum()
    audit["full_hours"]=full.sum()
    audit.to_csv(report/"zone_quality.csv")
    flags.astype("uint8").to_csv(report/"flatline_mask.csv.gz",compression="gzip")
    full.astype("uint8").to_csv(report/"capacity_mask.csv.gz",compression="gzip")
    network=daily_metrics(occ,m["duration"],m["volume"],c,flags)
    daily=network.resample("D").mean()
    daily.to_csv(report/"daily_network.csv")
    windows=network.loc["2023-01-30":"2023-02-06"]
    pd.concat([network.loc["2022-12-07":"2022-12-11"],windows]).to_csv(report/"event_hourly.csv")
    changes=[]
    for start,end in [("2023-01-31","2023-02-01"),("2022-12-08","2022-12-09")]:
        delta=occ.loc[end].mean()-occ.loc[start].mean()
        deltap=delta/c
        row=dict(start=start,end=end,zones_down=int(delta.lt(0).sum()),zones_up=int(delta.gt(0).sum()),
                 zones_flat=int(delta.eq(0).sum()),largest_changes=deltap.abs().nlargest(10).index.tolist())
        changes.append(row)
    transitions=[]
    for start,end in [("2023-01-31 23:00","2023-02-01 00:00"),
                      ("2023-02-04 12:00","2023-02-04 13:00"),
                      ("2022-12-09 09:00","2022-12-09 10:00"),
                      ("2022-12-09 10:00","2022-12-09 11:00"),
                      ("2022-12-09 13:00","2022-12-09 14:00")]:
        a,b=occ.loc[start],occ.loc[end]
        zeros=a.gt(0)&b.eq(0)
        transitions.append(dict(start=start,end=end,occupancy_before=a.sum()/c.sum(),occupancy_after=b.sum()/c.sum(),
            newly_zero=int(zeros.sum()),newly_full=int((a.lt(c)&b.eq(c)).sum()),
            zones_down=int(b.lt(a).sum()),zones_up=int(b.gt(a).sum()),
            new_zero_with_active_duration=int((zeros&m["duration"].loc[end].gt(0)).sum()),
            new_zero_capacity=int(c[zeros].sum()),
            zero_through_feb3=int(occ.loc["2023-02-01":"2023-02-03",zeros].eq(0).all().sum()) if end=="2023-02-01 00:00" else None,
            utilization_before=m["duration"].loc[start].sum()/c.sum(),utilization_after=m["duration"].loc[end].sum()/c.sum(),
            energy_before=m["volume"].loc[start].sum(),energy_after=m["volume"].loc[end].sum(),
            price_change_zones=int(((m["e_price"]+m["s_price"]).loc[start]!=(m["e_price"]+m["s_price"]).loc[end]).sum()),
            temperature=w.loc[end,"T"],rain_category=w.loc[end,"nRAIN"]))
    pd.DataFrame(transitions).to_csv(report/"incident_transitions.csv",index=False)
    causal_regime(occ,c).to_csv(report/"causal_regime.csv")
    holiday_effects(occ,types,c,flags,cal).to_csv(report/"holiday_effects.csv",index=False)
    seg=[]
    for scope,zones in [("network",c.index),*[(g,x.index) for g,x in types.groupby("zone_type")]]:
        for sample in ("all","clean"):
            mask=flags[zones] if sample=="clean" else pd.DataFrame(False,index=occ.index,columns=zones)
            v=occ[zones].where(~mask).sum(axis=1,min_count=1)/(~mask).mul(c[zones]).sum(axis=1).replace(0,np.nan)
            day=v.resample("D").mean()
            # Full-period weekday normalisation is descriptive only, never a model feature.
            adjusted=day-day.groupby(day.index.dayofweek).transform("median")+day.median()
            for penalty in (3,6):
                for a,b,mean in change_points(adjusted,penalty):
                    seg.append(dict(scope=scope,sample=sample,penalty=penalty,start=a,end=b,adjusted_mean=mean))
    pd.DataFrame(seg).to_csv(report/"change_points.csv",index=False)
    summary={"archive_sha256":hashlib.sha256(args.archive.read_bytes()).hexdigest(),"flat_cells":int(flags.to_numpy().sum()),
             "duration_flat_cells":int(duration_flags.to_numpy().sum()),"total_cells":int(occ.size),
             "full_cells":int(full.to_numpy().sum()),"full_clean_cells":int((full&~flags).to_numpy().sum()),
             "poi_assigned_city":assigned,"poi_total":len(poi),"poi_in_model_zones":int(types.iloc[:,:3].sum().sum()),
             "event_zone_changes":changes,"official_sources":SOURCES}
    (report/"summary.json").write_text(json.dumps(summary,indent=2))
    if not args.skip_pilot:
        print("Running November weather feasibility pilot",flush=True)
        weather_pilot(m,w,c,adj,flags).to_csv(report/"weather_pilot.csv",index=False)
    print("Gate 2 reports generated.",flush=True)


if __name__=="__main__":
    main()

