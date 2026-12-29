"""Step 2. Weather model, natural experiments, policy tests and next-day warning model."""
import argparse, json, warnings
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor as GB
warnings.simplefilter("ignore")
ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); W = ap.parse_args().work
CITIES = ["Delhi", "Mumbai", "Kolkata", "Chennai", "Bengaluru", "Coimbatore"]
MET = ["temp", "tmin", "tmax", "range", "dew", "rh", "ws", "ws_night", "calm", "u", "v", "slp", "ws_1", "u_1", "v_1", "rh_1", "temp_1", "ws_3"]
city = pd.read_parquet(f"{W}/city_day.parquet"); wx = pd.read_parquet(f"{W}/weather_day.parquet")
rng = np.random.default_rng(7); T = pd.Timestamp; R = {}
def gb(seed=0): return GB(max_iter=300, learning_rate=.05, max_leaf_nodes=16, min_samples_leaf=25, l2_regularization=1.0, random_state=seed)
D = {}
for c in CITIES:
    x = city[city.city == c].merge(wx.drop(columns="city")[wx.city == c], on="date", how="left").sort_values("date").reset_index(drop=True)
    x["doy"] = x.date.dt.dayofyear; x["s1"] = np.sin(2*np.pi*x.doy/365.25); x["c1"] = np.cos(2*np.pi*x.doy/365.25)
    x["dow"] = x.date.dt.dayofweek; x["t"] = (x.date - T("2017-01-01")).dt.days; x["y"] = x.date.dt.year; x["ly"] = np.log(x.aqi)
    D[c] = x
F = MET + ["s1", "c1", "dow"]; ok = lambda x: x.temp.notna() & x.aqi.notna()
LOCK = (T("2020-03-25"), T("2020-05-31"))
odd = lambda x: x.date.between("2020-03-22", "2020-12-31")          # never used to train "normal"

# ---- A. how good is the weather model? (each year predicted by a model that never saw it)
skill = []; cv = {}
for c, x in D.items():
    g = x[ok(x)].copy(); g["pred"] = np.nan
    for y in sorted(g.y.unique()):
        tr = g[(g.y != y) & ~odd(g)]; te = g.y == y
        g.loc[te, "pred"] = np.exp(np.mean([gb(s).fit(tr[F], tr.ly).predict(g.loc[te, F]) for s in range(3)], axis=0))
    cv[c] = g; h = g[~odd(g)]
    skill.append(dict(city=c, days=len(h), r2=1-((h.ly-np.log(h.pred))**2).sum()/((h.ly-h.ly.mean())**2).sum(), mae=(h.aqi-h.pred).abs().mean(), mean=h.aqi.mean()))
R["skill"] = pd.DataFrame(skill)
exp = pd.concat([g[["city", "date", "aqi", "pred"]] for g in cv.values()])

# ---- B. lockdown: gap to expected, relative to the ten weeks before, vs the same dates in every other year
rows = []; lk = []
for c, g in cv.items():
    g = g.assign(gap=g.ly-np.log(g.pred))
    for y in sorted(g.y.unique()):
        a, b = T(f"{y}-03-25"), T(f"{y}-05-31")
        win = g[g.date.between(a, b)]; pre = g[g.date.between(f"{y}-01-01", f"{y}-03-15")]
        if len(win) < 40: continue
        rows.append(dict(city=c, year=y, effect=np.exp(win.gap.mean())-1, effect_did=np.exp(win.gap.mean()-pre.gap.mean())-1 if len(pre) >= 40 else np.nan,
                         actual=win.aqi.mean(), expected=win.pred.mean(), days=len(win)))
R["lockdown"] = pd.DataFrame(rows)

# ---- C. weather-normalised trend: same emissions period, average weather
tr_rows = []
for c, x in D.items():
    g = x[ok(x)].reset_index(drop=True); FT = MET + ["s1", "c1", "dow", "t"]
    ms = [gb(s).fit(g[FT], g.ly) for s in range(3)]
    pools = {d: np.where(np.minimum((g.doy-d).abs(), 365-(g.doy-d).abs()) <= 15)[0] for d in range(1, 367)}
    acc = np.zeros(len(g)); N = 40
    for _ in range(N):
        pick = np.array([rng.choice(pools[d]) for d in g.doy]); z = g[FT].copy(); z[MET] = g[MET].to_numpy()[pick]
        acc += np.exp(np.mean([m.predict(z) for m in ms], axis=0))
    g["norm"] = acc/N; tr_rows.append(g[["city", "date", "aqi", "norm"]])
norm = pd.concat(tr_rows)

# ---- D. Diwali. Main day differs in the south in some years.
DIW = {2017:"10-19",2018:"11-07",2019:"10-27",2020:"11-14",2021:"11-04",2022:"10-24",2023:"11-12",2024:"10-31",2025:"10-20",2026:"11-08"}
SOUTH = {2017:"10-18",2018:"11-06"}
rows = []
for c, g in cv.items():
    k = g.set_index("date"); full = D[c].set_index("date")
    for y, md in DIW.items():
        d = T(f"{y}-{SOUTH.get(y, md) if c in ('Chennai','Coimbatore','Bengaluru') else md}")
        n1, b = d+pd.Timedelta("1D"), [d-pd.Timedelta("1D"), d]
        if not (n1 in full.index and all(i in full.index for i in b)): continue
        after, before = full.noon.get(n1), full.noon.reindex(b).mean()
        # weather's own predicted change between the same days
        wx_ok = n1 in k.index and all(i-pd.Timedelta("1D") in k.index for i in b)
        w = np.log(k.pred[n1]) - np.log(k.pred.reindex([i-pd.Timedelta("1D") for i in b])).mean() if wx_ok else np.nan
        rows.append(dict(city=c, year=y, date=d, before=before, after=after, change=after/before-1, weather=np.exp(w)-1, excess=after/before/np.exp(w)-1))
dw = pd.DataFrame(rows).dropna(subset=["before", "after"])
# placebo: same calculation on every ordinary Oct 1 - Nov 30 day
pl = []
for c, g in cv.items():
    k = g.set_index("date").pred; n = D[c].set_index("date").noon; o = pd.Timedelta("1D")
    for d in n.index[(n.index.month.isin([10, 11]))]:
        if any(abs((d-T(f"{y}-{m}")).days) <= 3 for y, m in DIW.items()): continue
        try: v = np.log(n[d+o]) - np.log(n[[d-o, d]].mean()) - np.log(k[d+o]) + np.log(k[[d-2*o, d-o]]).mean()
        except KeyError: continue
        pl.append(dict(city=c, date=d, excess=np.exp(v)-1))
R["diwali"] = dw; R["diwali_placebo"] = pd.DataFrame(pl).dropna()

# ---- E. odd-even, 4-15 Nov 2019: Delhi against four neighbours that had no scheme
nb = city.pivot(index="date", columns="city", values="aqi"); lg = np.log(nb); rows = []
ctl = ["Gurugram", "Faridabad", "Ghaziabad", "Noida"]
for y in range(2018, 2027):
    in_ = pd.date_range(f"{y}-11-04", f"{y}-11-15"); pre = pd.date_range(f"{y}-10-14", f"{y}-11-03")
    gap = lg["Delhi"] - lg[ctl].mean(axis=1)
    rows.append(dict(year=y, delhi_in=nb.Delhi.reindex(in_).mean(), ctl_in=nb[ctl].reindex(in_).mean(axis=1).mean(), delhi_pre=nb.Delhi.reindex(pre).mean(),
        ctl_pre=nb[ctl].reindex(pre).mean(axis=1).mean(), effect=np.exp(gap.reindex(in_).mean()-gap.reindex(pre).mean())-1))
R["oddeven"] = pd.DataFrame(rows)

# ---- F. GRAP stage IV: what happens next, against look-alike days with no stage IV
G4 = [("2022-11-03","2022-11-06"),("2023-11-05","2023-11-18"),("2024-11-17","2024-12-05"),("2024-12-16","2024-12-24"),("2025-01-15","2025-01-16"),("2025-12-13","2025-12-24"),("2026-01-17","2026-01-20")]
x = D["Delhi"].set_index("date").asfreq("D"); o = pd.Timedelta("1D"); in4 = pd.Series(False, index=x.index)
for a, b in G4: in4[a:b] = True
def feats(d):
    nx = x.loc[d+o:d+3*o]
    if len(nx) < 3 or d-3*o not in x.index: return None
    f = [x.ly.get(d), x.ly.get(d)-x.ly.get(d-3*o), nx.ws.mean(), nx.u.mean(), nx.v.mean(), nx.rh.mean(), nx.temp.mean()]
    return None if np.any(pd.isna(f)) else np.array(f, float)
pool = [d for d in x.index if d.month in (11, 12, 1) and not in4.loc[d-o:d+4*o].any()]
pf = {d: feats(d) for d in pool}; pf = {d: f for d, f in pf.items() if f is not None and x.aqi[d] >= 300 and x.aqi.reindex(pd.date_range(d+o, d+3*o)).notna().all()}
M = np.array(list(pf.values())); sd = M.std(0); wt = np.array([3, 1.5, 1.5, 1, 1, .7, .7]); keys = list(pf)
after = lambda d: x.aqi.reindex(pd.date_range(d+o, d+3*o)).mean()/x.aqi[d]-1
rows = []; paths = []
for a, b in G4:
    d = T(a); f = feats(d); dist = np.sqrt((((M-f)/sd*wt)**2).sum(1)); pick = [keys[i] for i in np.argsort(dist)[:10]]
    rows.append(dict(start=a, end=b, days=(T(b)-T(a)).days, aqi_day=x.aqi[d], after3=after(d), twins=np.mean([after(p) for p in pick]), twin_aqi=np.mean([x.aqi[p] for p in pick]), twin_dates=", ".join(str(p.date()) for p in pick)))
    for k in range(-3, 6): paths.append(dict(start=a, k=k, grap=x.aqi.get(d+k*o), twin=np.nanmean([x.aqi.get(p+k*o, np.nan) for p in pick])))
g4 = pd.DataFrame(rows); g4["extra"] = g4.after3-g4.twins; R["grap4"] = g4; R["grap4_path"] = pd.DataFrame(paths)
# placebo: run the same twin comparison on look-alike days themselves
pb = []
for i, d in enumerate(keys):
    dist = np.sqrt((((M-M[i])/sd*wt)**2).sum(1)); dist[[abs((q-d).days) <= 10 for q in keys]] = 9e9
    pb.append(after(d)-np.mean([after(keys[j]) for j in np.argsort(dist)[:10]]))
bs = [np.mean(rng.choice(pb, len(g4))) for _ in range(20000)]
R["grap4_test"] = pd.DataFrame([dict(mean_after=g4.after3.mean(), mean_twin=g4.twins.mean(), extra=g4.extra.mean(), p_two_sided=np.mean(np.abs(np.array(bs)-np.mean(bs)) >= abs(g4.extra.mean()-np.mean(bs))), noise_lo=np.quantile(bs, .025), noise_hi=np.quantile(bs, .975), pool=len(keys))])

# ---- G. weekends: a traffic experiment every week
rows = []
for c, x0 in D.items():
    g = x0[ok(x0) & ~odd(x0)].copy(); FN = MET+["s1", "c1"]; g["r"] = np.nan
    for y in g.y.unique(): g.loc[g.y == y, "r"] = g.ly[g.y == y]-gb().fit(g.loc[g.y != y, FN], g.ly[g.y != y]).predict(g.loc[g.y == y, FN])
    wk = g.r.groupby(g.date.dt.to_period("W")).transform("mean"); g["r2"] = g.r-wk
    sun = g[g.dow == 6].r2; mid = g[g.dow.isin([1, 2, 3, 4])].r2; dif = sun.mean()-mid.mean(); se = np.sqrt(sun.var()/len(sun)+mid.var()/len(mid))
    rows.append(dict(city=c, sunday_effect=np.exp(dif)-1, lo=np.exp(dif-1.96*se)-1, hi=np.exp(dif+1.96*se)-1))
    for k in range(7): R.setdefault("dow", []).append(dict(city=c, dow=k, effect=np.exp(g[g.dow == k].r2.mean())-1))
R["weekend"] = pd.DataFrame(rows); R["dow"] = pd.DataFrame(R["dow"])

# ---- H. early warning: can today's data flag tomorrow's / 3-days-ahead bad air? Trained only on the past.
rows = []; fc = []
for c, x0 in D.items():
    x1 = x0.set_index("date").asfreq("D").copy()
    for L in (1, 2, 3, 7): x1[f"l{L}"] = x1.ly.shift(L)
    x1["m7"] = x1.ly.rolling(7, min_periods=4).mean(); FF = ["ly", "l1", "l2", "l3", "l7", "m7", "s1", "c1", "dow"]+MET
    thr = {"Delhi": 300}.get(c, 100)
    for hz in (1, 3):
        x1["tgt"] = x1.ly.shift(-hz); tr = x1[(x1.index < "2023-07-01") & x1.tgt.notna() & x1.ly.notna()]; te = x1[(x1.index >= "2023-07-01") & x1.tgt.notna() & x1.ly.notna() & x1.temp.notna()].copy()
        te["p"] = np.mean([gb(s).fit(tr[FF], tr.tgt).predict(te[FF]) for s in range(3)], axis=0)
        A, P, N = np.exp(te.tgt), np.exp(te.p), te.aqi; ev, wn, nv = A > thr, P > thr, N > thr
        onset = ev & ~nv
        rows.append(dict(city=c, horizon=hz, threshold=thr, days=len(te), mae_model=(A-P).abs().mean(), mae_same=(A-N).abs().mean(), events=int(ev.sum()),
            caught=(ev & wn).sum()/max(ev.sum(), 1), precision=(ev & wn).sum()/max(wn.sum(), 1), onsets=int(onset.sum()), onset_caught=(onset & wn).sum()/max(onset.sum(), 1),
            caught_same=(ev & nv).sum()/max(ev.sum(), 1), precision_same=(ev & nv).sum()/max(nv.sum(), 1)))
R["forecast"] = pd.DataFrame(rows)

exp.to_parquet(f"{W}/expected.parquet"); norm.to_parquet(f"{W}/normalised.parquet")
for k, v in R.items(): v.to_csv(f"{W}/r_{k}.csv", index=False)
pd.set_option("display.width", 230, "display.max_columns", 30, "display.max_rows", 300)
for k in ("skill", "lockdown", "diwali", "oddeven", "grap4", "grap4_test", "weekend", "forecast"): print("\n==", k); print(R[k].drop(columns=["twin_dates"], errors="ignore").round(3).to_string())
p = R["diwali_placebo"]; print(p.groupby("city").excess.describe(percentiles=[.025, .5, .975]).round(2))
n = norm.assign(y=norm.date.dt.year); print(n.groupby(["city", "y"])[["aqi", "norm"]].mean().round(1).unstack(0).to_string())
