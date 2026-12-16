"""Build one presentation-ready entry page from saved result tables."""
import csv
import json
from pathlib import Path


def read(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def generate(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    results = out.parent / "ResearchV2" / "results"
    daily, peak, util = [read(out / f"{n}.csv") for n in ("daily", "peak", "util")]
    forecasts, faults = [read(results / f"{n}.csv") for n in ("forecast_metrics", "fault_metrics")]

    def weighted(model, field):
        selected = [r for r in forecasts if r["scope"] == "seen" and r["model"] == model]
        weight = "busy_n" if field == "busy_mae" else "n"
        count = sum(int(r[weight]) for r in selected)
        return sum(int(r[weight]) * float(r[field]) for r in selected) / count if count else None

    def hits(method, field):
        return sum(int(r[field]) for r in faults if r["scope"] == "seen" and r["budget"] == "1" and r["method"] == method)

    n = sum(int(r["sessions"]) for r in daily)
    stats = dict(sessions=n, energy=sum(float(r["energy"]) for r in daily)/1000,
        fault_rate=100*sum(int(r["faults"]) for r in daily)/n if n else None,
        peak=float(peak[0]["estimated_kw"]) if peak else None,
        utilization=float(util[0]["utilization"]) if util else None,
        baseline=weighted("Latest", "mae"), adaptive=weighted("Adaptive", "mae"),
        busy_baseline=weighted("Latest", "busy_mae"), busy_adaptive=weighted("Adaptive", "busy_mae"),
        boost_hits=hits("Boost", "hits"), reserve_hits=hits("Reserve10", "hits"),
        clean_hits=hits("Reserve10", "clean_hits"),
        research=(out / "research.html").exists(),
        forecasts=[dict(month=r["month"],scope=r["scope"],model=r["model"],mae=float(r["mae"]),
                        busy=float(r["busy_mae"]),over20=int(r["over20"])) for r in forecasts
                   if r["model"] in ("Latest", "Adaptive", "Boost")],
        alerts=[dict(quarter=r["quarter"],scope=r["scope"],method=r["method"],
                     budget=int(r["budget"]),alerts=int(r["alerts"]),hits=int(r["hits"]),
                     clean=int(r["clean_hits"])) for r in faults
                if r["method"] in ("Boost", "Reserve10")])
    template = out.parent / "templates" / "home.html"
    (out / "dashboard.html").write_text(
        template.read_text(encoding="utf-8").replace("__STATS__", json.dumps(stats)),
        encoding="utf-8",
    )


if __name__ == "__main__":
    generate(Path(__file__).resolve().parent / "build")
