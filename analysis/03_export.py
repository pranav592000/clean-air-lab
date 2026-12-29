"""Step 3. Write the tidy tables that Power BI loads (data/*.csv)."""
import argparse
import numpy as np, pandas as pd
ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); ap.add_argument("--out", required=True); A = ap.parse_args(); W, O = A.work, A.out
rd = lambda k: pd.read_csv(f"{W}/r_{k}.csv"); T = pd.Timestamp
C = ["Delhi", "Mumbai", "Kolkata", "Chennai", "Bengaluru", "Coimbatore"]
save = lambda d, n: d.to_csv(f"{O}/{n}.csv", index=False)
# which particle size usually sets each city's AQI (checked on CPCB raw readings, 10-17 Dec 2026)
PM25 = {"Delhi", "Coimbatore"}; B = [0, 50, 100, 200, 300, 400, 500]
BP = {True: [0, 30, 60, 90, 120, 250, 500], False: [0, 50, 100, 250, 350, 430, 600]}
d = pd.read_parquet(f"{W}/city_day.parquet"); d = d[d.city.isin(C) & d.aqi.notna()]
d = d.merge(pd.read_parquet(f"{W}/expected.parquet")[["city", "date", "pred"]], how="left").merge(pd.read_parquet(f"{W}/normalised.parquet")[["city", "date", "norm"]], how="left")
d["conc"] = [np.interp(a, B, BP[c in PM25]) for a, c in zip(d.aqi, d.city)]
f = d[["date", "city"]].copy(); f["AQI"] = d.aqi.round(1); f["Expected"] = d.pred.round(1); f["Weather adjusted"] = d.norm.round(1); f["Particles"] = d.conc.round(1); f["Stations"] = d.stations.astype(int)
f.columns = ["Date", "City"] + list(f.columns[2:]); save(f.sort_values(["City", "Date"]), "Daily")
dt = pd.DataFrame({"Date": pd.date_range("2017-01-01", "2026-12-31")}); dt["Year"] = dt.Date.dt.year; dt["Month"] = dt.Date.dt.to_period("M").dt.start_time
dt["Month No"] = dt.Date.dt.month; dt["Month Name"] = dt.Date.dt.strftime("%b"); dt["Recent"] = np.where(dt.Date.between("2024-12-01", "2026-11-30"), "Yes", "No")
dt["Season"] = dt["Month No"].map({12:"Winter",1:"Winter",2:"Winter",3:"Summer",4:"Summer",5:"Summer",6:"Monsoon",7:"Monsoon",8:"Monsoon",9:"Monsoon",10:"Post-monsoon",11:"Post-monsoon"}); save(dt, "Date")
st = pd.read_parquet(f"{W}/station_day.parquet"); st = st[st.city.isin(C)]
yrs = {2019, 2025}; n = d[d.date.dt.year.isin(yrs)].assign(y=d.date.dt.year).groupby(["city", "y"])[["aqi", "norm"]].mean().unstack()
sk = rd("skill").set_index("city"); ds = d.groupby("city").agg(days=("aqi", "size"), first=("date", "min"), last=("date", "max"))
POP = dict(Delhi=16.79, Mumbai=12.44, Kolkata=4.50, Chennai=4.65, Bengaluru=8.44, Coimbatore=1.05)
AQ = dict(Delhi=("NCT of Delhi", 8.2), Mumbai=("Maharashtra", 2.8), Kolkata=("West Bengal", 4.1), Chennai=("Tamil Nadu", 1.7), Bengaluru=("Karnataka", 1.6), Coimbatore=("Tamil Nadu", 1.7))
rows = []
for i, c in enumerate(C):
    short = c == "Coimbatore"
    rows.append(dict(City=c, Order=i+1, **{"Population m": POP[c], "Life years state": AQ[c][0], "Life years lost": AQ[c][1], "Stations": st[st.city == c].station_id.nunique(), "Days measured": int(ds.days[c]),
        "First day": ds["first"][c].date(), "Last day": ds["last"][c].date(), "Weather model R2": round(sk.r2[c], 2), "Weather model error": round(sk.mae[c], 1),
        "Reported change": None if short else round(n.aqi[2025][c]/n.aqi[2019][c]-1, 4), "Adjusted change": None if short else round(n.norm[2025][c]/n.norm[2019][c]-1, 4),
        "Limit": 60 if c in PM25 else 100, "Main particle": "PM2.5" if c in PM25 else "PM10"}))
city = pd.DataFrame(rows); save(city.drop(columns=["Reported change", "Adjusted change"]), "City")
s = st[st.date >= "2024-12-01"].groupby(["city", "station"]).aqi.agg(["mean", "count", lambda v: (v > 100).mean()]).reset_index(); s = s[s["count"] >= 250]
s.columns = ["City", "Station", "Average AQI", "Days", "Unhealthy share"]; s["Station"] = s.Station.str.split(",").str[0].str.replace("_", " ")+np.where(s.Station.duplicated(keep=False), "", "")
s["Station"] = np.where(s.duplicated(["City", "Station"], keep=False), s.Station+" ("+st.drop_duplicates("station").set_index("station").reindex(st[st.date >= "2024-12-01"].groupby(["city", "station"]).aqi.count().loc[lambda v: v >= 250].index.get_level_values(1)).index.str.split("-").str[-1].str.strip()+")", s.Station)
save(s.round(3), "Stations")
lk = rd("lockdown"); lk["Kind"] = np.where(lk.year == 2020, "Lockdown 2020", "Other years"); lk = lk[["city", "year", "Kind", "effect", "effect_did", "actual", "expected"]].round(4)
lk.columns = ["City", "Year", "Kind", "Gap", "Gap vs early year", "Actual", "Expected"]; lk["Year"] = lk.Year.astype(str); save(lk, "Lockdown")
RULE = {2017:"Sale banned",2018:"Limited hours, green crackers",2019:"Green crackers only",2020:"Complete ban",2021:"Complete ban",2022:"Complete ban",2023:"Complete ban",2024:"Complete ban",2025:"Green crackers, limited hours",2026:"Green crackers, limited hours"}
dw = rd("diwali").dropna(subset=["excess"]); dw["rule"] = np.where(dw.city == "Delhi", dw.year.map(RULE), "City rules vary"); dw["ban"] = np.where((dw.city == "Delhi") & dw.year.isin([2017, 2020, 2021, 2022, 2023, 2024]), "Ban year", "Other year")
dw = dw[["city", "year", "date", "before", "after", "change", "excess", "rule", "ban"]].round(4); dw.columns = ["City", "Year", "Diwali", "AQI before", "AQI after", "Raw change", "Extra change", "Delhi rule", "Ban"]; dw["Year"] = dw.Year.astype(str); save(dw, "Diwali")
oe = rd("oddeven")[["year", "delhi_pre", "delhi_in", "ctl_pre", "ctl_in", "effect"]].round(4); oe.columns = ["Year", "Delhi before", "Delhi during", "Neighbours before", "Neighbours during", "Delhi vs neighbours"]; oe["Scheme"] = np.where(oe.Year == 2019, "Odd-even 2019", "No scheme"); oe["Year"] = oe.Year.astype(str); save(oe, "OddEven")
g = rd("grap4_path").groupby("k")[["grap", "twin"]].mean().round(1).reset_index(); g.columns = ["Day", "Stage IV", "Look-alike days"]; save(g, "GrapPath")
g = rd("grap4")[["start", "end", "days", "aqi_day", "after3", "twins", "extra"]].round(4); g.columns = ["Started", "Ended", "Days", "AQI that day", "Change after 3 days", "Look-alike change", "Extra change"]; save(g, "GrapEvents")
w = rd("weekend").round(4); w.columns = ["City", "Sunday effect", "Low", "High"]; save(w, "Weekend")
fc = rd("forecast").round(4)[["city", "horizon", "threshold", "days", "mae_model", "mae_same", "events", "caught", "precision", "onsets", "onset_caught"]]
fc.columns = ["City", "Days ahead", "Alert level", "Test days", "Model error", "No-change error", "Bad days", "Bad days caught", "Alerts correct", "New episodes", "New episodes caught"]; save(fc, "Warning")
# ---- source shares. Five cities: APnA (doi 10.5281/zenodo.6919069). Delhi: TERI-ARAI 2018, mean of winter and summer; city share 36% winter / 26% summer.
AP = dict(Mumbai=[16.4,3.2,15.0,12.6,3.8,1.9,2.3,12.1,32.6], Bengaluru=[26.5,9.8,2.1,23.0,16.1,4.0,2.5,0,15.6], Chennai=[24.5,3.6,12.8,23.5,15.5,1.6,3.1,1.8,13.3], Coimbatore=[18.3,6.4,11.1,13.7,14.1,2.4,1.0,0,32.5], Kolkata=[13.5,8.6,17.6,12.5,12.8,9.4,6.7,0,19.0])
S = {}
for c, (tr, re, ind, du, wa, dg, br, sea, out) in AP.items(): S[c] = {"Vehicles": tr, "Industry and kilns": ind+br, "Dust": du, "Waste and crop burning": wa, "Homes and generators": re+dg, "Sea salt": sea, "Outside the city": out}
tw, ts = dict(V=28, I=30, B=10, A=4, D=17, O=11), dict(V=17, I=22, B=8, A=7, D=38, O=8); m = {k: (tw[k]+ts[k])/2 for k in tw}; loc = .31; adj = 100-m["O"]
S["Delhi"] = {"Vehicles": m["V"]*loc, "Industry and kilns": m["I"]*loc, "Dust": m["D"]*loc, "Waste and crop burning": m["A"]*loc, "Homes and generators": m["B"]*loc, "Sea salt": 0, "Outside the city": 69.0, "Other local": m["O"]*loc}
rows = [dict(City=c, Source=k, Share=round(v/sum(S[c].values()), 4)) for c in C for k, v in S[c].items() if v > 0]; so = pd.DataFrame(rows)
so["Source order"] = so.Source.map({k: i for i, k in enumerate(["Vehicles", "Industry and kilns", "Dust", "Waste and crop burning", "Homes and generators", "Sea salt", "Other local", "Outside the city"])}); save(so, "Sources")
ACT = {"Vehicles": ("Replace old diesel buses and trucks, starting with the fleets that run all day", "TERI model, Delhi-NCR, 2022: newer trucks and buses cut winter PM2.5 by about 7%", "E-bus list price about ₹1 to 2.2 crore each"),
 "Industry and kilns": ("Move industrial units to gas or electricity and convert brick kilns to zig-zag firing", "TERI rates zig-zag kilns as saving money overall and industrial fuel switching as highly cost-effective", "Mostly private spending, driven by regulation"),
 "Dust": ("Sweep main roads by machine, pave road edges and enforce covers at building sites", "Works mainly on coarse dust (PM10), with a limited effect on PM2.5 (CEEW)", "About ₹3 lakh per sweeping machine per month"),
 "Waste and crop burning": ("End open burning: daily collection, composting and fast response to fires", "Local and visible, so results can be checked within a season", "No reliable unit cost found"),
 "Homes and generators": ("Support cooking gas or induction refills and replace diesel generators with reliable power", "TERI estimates cooking gas and induction save more than they cost", "Net saving over time (TERI)"),
 "Outside the city": ("Agree one plan and one budget with neighbouring districts, covering kilns, power plants and burning", "This share can't be reached by any rule that stops at the city limit", "Coordination, not equipment")}
rows = []
for c in C:
    z = so[(so.City == c) & so.Source.isin(ACT)].sort_values("Share", ascending=False)
    for r, (_, q) in enumerate(z.iterrows(), 1): a = ACT[q.Source]; rows.append(dict(City=c, Rank=r, Source=q.Source, Share=q.Share, **{"Gain from a 30% cut": round(q.Share*.3, 4), "Action": a[0], "Why": a[1], "Cost guide": a[2]}))
save(pd.DataFrame(rows), "Actions")
for k in ["Vehicles", "Industry", "Dust", "Burning", "Homes"]: save(pd.DataFrame({k+" cut": [0, .1, .2, .3, .4, .5]}), "Cut"+k)
save(pd.DataFrame({"Reach": ["City only", "City and region"], "Reach order": [1, 2]}), "Reach")
print(city.T.to_string()); print(s.groupby("City").size()); print(s[s.Station.str.contains(r"\(")].Station.tolist()); print(so.pivot(index="Source", columns="City", values="Share").to_string())
r = f[(f.Date >= "2024-12-01")]; print(r.groupby("City").AQI.agg(["mean", "size", lambda v: (v > 100).mean()]))
# ---- lockdown verdicts: was 2020 the lowest year, on both ways of measuring it?
v = []
for c in C:
    g = lk[lk.City == c]; a = g[g.Year == "2020"]; o = g[g.Year != "2020"]
    if not len(a): v.append(dict(City=c, **{"Gap in 2020": None, "Lowest other year": None, "Verdict": "Not enough data"})); continue
    n = int(a.Gap.iloc[0] < o.Gap.min())+int(a["Gap vs early year"].iloc[0] < o["Gap vs early year"].min())
    v.append(dict(City=c, **{"Gap in 2020": a.Gap.iloc[0], "Lowest other year": o.Gap.min(), "Verdict": ["Not proven", "Likely", "Clear"][n]}))
v = pd.DataFrame(v); save(v, "LockdownVerdict"); print(v)
dt["Week"] = dt.Date-pd.to_timedelta(dt.Date.dt.dayofweek, unit="D"); dt["Lockdown window"] = np.where(dt.Date.between("2020-01-06", "2020-08-02"), "Yes", "No"); save(dt, "Date")
