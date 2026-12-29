"""Step 1. Clean station AQI, build a like-for-like city series, and make daily weather.

Inputs
  --aqi      cpcb-aqi.parquet (hourly station AQI, one row per station-day; github.com/Vonter/india-cpcb-aqi)
  --weather  folder of NOAA GHCNh extracts (<station>_<year>.gz) and isd_<year>.gz for Coimbatore
  --out      working folder
CPCB's hourly AQI is a trailing 24-hour figure, so the reading at the end of the day
describes that calendar day. We use the median of the 20:00-23:00 readings.
"""
import argparse, glob, gzip, os
import numpy as np, pandas as pd

ap = argparse.ArgumentParser()
for a in ("aqi", "weather", "out"): ap.add_argument("--" + a, required=True)
A = ap.parse_args()
CITIES = ["Delhi", "Mumbai", "Kolkata", "Chennai", "Bengaluru", "Coimbatore"]
NCR = ["Gurugram", "Faridabad", "Ghaziabad", "Noida", "Greater Noida"]   # neighbours, used as odd-even control

d = pd.read_parquet(A.aqi)
d = d[d.City.isin(CITIES + NCR)].copy()
hrs = [c for c in d.columns if c.endswith(":00")]
v = d[hrs].to_numpy(float).copy()
log = {"station_days_in": len(d)}
v[(v <= 5) | (v > 500)] = np.nan                       # impossible / off-scale readings
stuck = (np.isfinite(v).sum(1) >= 20) & (np.nanstd(np.where(np.isfinite(v).any(1)[:, None], v, 0), axis=1) == 0)
log["stuck_sensor_days_removed"] = int(stuck.sum()); v[stuck] = np.nan
with np.errstate(all="ignore"):
    import warnings; warnings.simplefilter("ignore")
    d["aqi"] = np.nanmedian(v[:, 20:], axis=1)
    d["noon"] = np.nanmedian(v[:, 11:14], axis=1)
s = d.loc[d.aqi.notna() | d.noon.notna(), ["Station ID", "Station Name", "City", "Date", "aqi", "noon"]].copy()
s.columns = ["station_id", "station", "city", "date", "aqi", "noon"]
n = s.groupby("station_id").aqi.transform("count"); s = s[n >= 100]
log["station_days_kept"] = int(s.aqi.notna().sum())

def like_for_like(g, col):
    """Two-way fixed effects on log AQI: city-day level after removing which stations reported."""
    x = g[["station_id", "date", col]].dropna().copy(); x["y"] = np.log(x[col])
    a = pd.Series(0.0, index=x.station_id.unique())
    for _ in range(200):
        day = (x.y - x.station_id.map(a)).groupby(x.date).mean()
        new = (x.y - x.date.map(day)).groupby(x.station_id).mean(); new -= new.mean()
        if (new - a).abs().max() < 1e-7: a = new; break
        a = new
    lvl = np.exp(day); raw = x.groupby("date")[col].mean()
    return lvl * raw.mean() / lvl.reindex(raw.index).mean(), a

out, fx = [], []
for c, g in s.groupby("city"):
    lfl, a = like_for_like(g, "aqi"); noon, _ = like_for_like(g, "noon")
    r = g.groupby("date").agg(raw=("aqi", "mean"), stations=("aqi", "count"))
    r["aqi"] = lfl; r["noon"] = noon; r["city"] = c
    out.append(r.reset_index()); fx.append(a.rename("effect").reset_index().assign(city=c))
city = pd.concat(out); city.to_parquet(f"{A.out}/city_day.parquet")
s.to_parquet(f"{A.out}/station_day.parquet"); pd.concat(fx).to_parquet(f"{A.out}/station_fx.parquet")

# ---- weather, converted to Indian days (UTC+5:30)
WX = {"Delhi": "INI0000VIDP", "Mumbai": "INI0000VABB", "Kolkata": "INU042809-1",
      "Chennai": "INI0000VOMM", "Bengaluru": "INI0000VOBL"}
def isd(path):
    rows = []
    for L in gzip.open(path, "rt", errors="ignore"):
        f = lambda a, b, miss, k: np.nan if L[a:b].lstrip("+-") == miss else int(L[a:b]) / k
        rows.append((L[15:27], f(87, 92, "9999", 10), f(93, 98, "9999", 10), f(60, 63, "999", 1),
                     f(65, 69, "9999", 10), f(99, 104, "99999", 10)))
    x = pd.DataFrame(rows, columns=["t", "temp", "dew", "wd", "ws", "slp"])
    x["t"] = pd.to_datetime(x.t, format="%Y%m%d%H%M"); x["rain"] = np.nan; return x
def ghcnh(path):
    x = pd.read_csv(path, sep="|", low_memory=False)
    q = lambda c: pd.to_numeric(x[c], errors="coerce")
    return pd.DataFrame({"t": pd.to_datetime(x.DATE), "temp": q("temperature"), "dew": q("dew_point_temperature"),
        "wd": q("wind_direction"), "ws": q("wind_speed"), "slp": q("sea_level_pressure").fillna(q("altimeter")),
        "rain": q("precipitation")})
W = []
for c in CITIES:
    fs = sorted(glob.glob(f"{A.weather}/isd_*.gz")) if c == "Coimbatore" else sorted(glob.glob(f"{A.weather}/{WX[c]}_*.gz"))
    x = pd.concat([(isd if c == "Coimbatore" else ghcnh)(f) for f in fs])
    x.loc[~x.temp.between(-5, 50), "temp"] = np.nan; x.loc[~x.dew.between(-30, 35), "dew"] = np.nan
    x.loc[~x.ws.between(0, 40), "ws"] = np.nan; x.loc[~x.slp.between(970, 1050), "slp"] = np.nan
    x["t"] += pd.Timedelta("5h30min"); x["date"] = x.t.dt.normalize()
    r = np.deg2rad(x.wd.where(x.wd <= 360)); x["u"] = -x.ws * np.sin(r); x["v"] = -x.ws * np.cos(r)
    x["calm"] = (x.ws < 1.5).where(x.ws.notna()).astype(float); x["night"] = x.ws.where(x.t.dt.hour < 8)
    x["rh"] = 100 * np.exp(17.625 * x.dew / (243.04 + x.dew)) / np.exp(17.625 * x.temp / (243.04 + x.temp))
    g = x.groupby("date"); k = g.agg(temp=("temp", "mean"), tmin=("temp", "min"), tmax=("temp", "max"), dew=("dew", "mean"),
        rh=("rh", "mean"), ws=("ws", "mean"), ws_night=("night", "mean"), calm=("calm", "mean"), u=("u", "mean"), v=("v", "mean"),
        slp=("slp", "mean"), obs=("temp", "count"))
    k = k[k.obs >= 6].asfreq("D"); 
    for col in ("ws", "u", "v", "rh", "temp"): k[col + "_1"] = k[col].shift(1)
    k["ws_3"] = k.ws.rolling(3, min_periods=2).mean(); k["range"] = k.tmax - k.tmin
    W.append(k.assign(city=c).reset_index())
w = pd.concat(W); w.to_parquet(f"{A.out}/weather_day.parquet")
log["cities"] = {c: {"stations": int(s[s.city == c].station_id.nunique()), "days": int(city[(city.city == c) & city.aqi.notna()].shape[0]),
    "first": str(city[city.city == c].date.min().date()), "last": str(city[city.city == c].date.max().date()),
    "weather_days": int(w[(w.city == c) & w.temp.notna()].shape[0]), "weather_last": str(w[(w.city == c) & w.temp.notna()].date.max().date())} for c in CITIES}
import json; json.dump(log, open(f"{A.out}/log.json", "w"), indent=1); print(json.dumps(log, indent=1))
