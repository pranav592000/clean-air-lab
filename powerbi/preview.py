"""Draws an approximate HTML preview of each report page from the same page definitions and CSVs.
It is not a Power BI screenshot. The measures are re-computed here in pandas, which doubles as a check on the DAX."""
import html, os, sys, math, subprocess, base64
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_report as B
D = B.ROOT+"/data/"; X = {f[:-4]: pd.read_csv(D+f) for f in os.listdir(D) if f.endswith(".csv")}
X["Daily"] = X["Daily"].merge(X["Date"], on="Date"); C = list(X["City"].City); CUT = .3; ci = X["City"].set_index("City")
pct = lambda v: "" if v is None or pd.isna(v) else f"{v:+.0%}"
def M(m, city=None, day=None, reach="City only", **k):
    f = lambda t: X[t][X[t].City == city] if city else X[t]
    d = day if day is not None else f("Daily"); r = d[d.Recent == "Yes"] if len(d) else d
    yr = lambda col, y: d[d.Year == y][col].mean()
    if m == "AQI reported": return d.AQI.mean()
    if m == "AQI expected": return d.Expected.mean()
    if m == "AQI weather-adjusted": return d["Weather adjusted"].mean()
    h = r[r.AQI <= 100] if len(r) else r
    if m == "Monsoon share of healthy days": return (h.Season == "Monsoon").mean()
    if m == "Monsoon headline": n = int(h["Month No"].isin([11, 12, 1, 2]).sum()); return f"of {city}'s healthy days came in the four monsoon months. November to February had {n or 'none'} in two years."
    if m == "Recent AQI": return r.AQI.mean()
    if m == "Unhealthy days a year": return math.floor(365*(r.AQI > 100).mean()+.5+1e-9)  # half up, as DAX ROUND
    if m in ("Reported change", "Adjusted change"):
        col = "AQI" if m[0] == "R" else "Weather adjusted"; return None if city == "Coimbatore" else yr(col, 2025)/yr(col, 2019)-1
    if m.endswith("change label"): v = M(m[:-6], city); return "No data" if v is None else pct(v)
    if m == "Outside share": s = f("Sources"); return s[s.Source == "Outside the city"].Share.sum()
    if m == "Particle cut":
        s = f("Sources"); a = {"Vehicles", "Industry and kilns", "Dust", "Waste and crop burning", "Homes and generators"}; i = (s[s.Source.isin(a)].Share*CUT).sum(); o = M("Outside share", city)
        return i+(o*i/s[~s.Source.isin(["Outside the city", "Sea salt"])].Share.sum() if reach != "City only" else 0)
    if m == "Healthy days now": return 365*(r.Particles <= ci.Limit[city]).mean()
    if m == "Healthy days after": return 365*(r.Particles*(1-M("Particle cut", city, reach=reach)) <= ci.Limit[city]).mean()
    if m == "Gap in 2020": g = f("Lockdown"); return g[g.Year == 2020].Gap.mean()
    if m == "Sunday change": return f("Weekend")["Sunday effect"].mean()
    if m == "Typical Diwali change": return None if len(f("Diwali")) < 5 else np.exp(np.log1p(f("Diwali")["Extra change"]).mean())-1
    if m == "New episodes caught": w = f("Warning"); return w[w["Days ahead"] == 1]["New episodes caught"].mean()
    if m == "Overview headline":
        w = M("Adjusted change", city); return f"{city} has unhealthy air on about {M('Unhealthy days a year', city)} days a year. "+("Its record is too short to say whether the air has improved since 2019." if w is None else f"With the weather held steady, its AQI {'fell' if w < 0 else 'rose'} {abs(w):.0%} between 2019 and 2025."+(" Weather explains little of this city's AQI, so treat that as a rough guide." if ci["Weather model R2"][city] < .5 else ""))
    if m == "City headline": s = f("Stations").sort_values("Average AQI"); return f"Worst station in {city} since December 2024: {s.Station.iloc[-1]}, with an average AQI of {s['Average AQI'].iloc[-1]:.0f}. The cleanest averaged {s['Average AQI'].iloc[0]:.0f}."
    if m == "Lockdown headline":
        g = M("Gap in 2020", city); v = X["LockdownVerdict"].set_index("City").Verdict[city]
        return f"{city} reported too few valid days in spring 2020 to measure the lockdown." if pd.isna(g) else f"{city}'s AQI was {abs(g):.0%} below what the weather alone would give. "+{"Clear": "No other year fell as far, on either way of measuring it.", "Likely": "That stands out on one of two ways of measuring it, so the effect is likely but not certain.", "Not proven": "Other years show dips as large, so this could be chance."}[v]
    if m == "Solutions headline": return f"This plan cuts particles in {city} by about {M('Particle cut', city):.0%} and adds roughly {M('Healthy days after', city)-M('Healthy days now', city):.0f} healthy days a year. About {M('Outside share', city):.0%} of its PM2.5 comes from outside the city."
    if m == "Action headline": a = f("Actions").iloc[0]; return f"The largest part of {city}'s PM2.5, {a.Share:.0%}, comes from outside the city, but most of it is still within the city's reach." if a.Source == "Outside the city" and a.Share < .5 else f"{city} can't fix this alone: {a.Share:.0%} of its PM2.5 comes from outside the city, so a shared plan with its neighbours comes first." if a.Source == "Outside the city" else f"The largest source in {city} is {a.Source.lower()}, at {a.Share:.0%} of PM2.5."
    if m == "Warning headline": w = f("Warning"); w = w[w["Days ahead"] == 1].iloc[0]; return f"Tested on days it had never seen (July 2023 onwards), the next-day model caught {w['New episodes caught']:.0%} of new bad-air episodes in {city} before they began. {w['Alerts correct']:.0%} of its alerts were right."
    raise KeyError(m)
PCTM = {"Gap in 2020", "Sunday change", "Typical Diwali change", "Delhi vs neighbours, 2019", "x"}
def fmt(m, v):
    if v is None or (isinstance(v, float) and math.isnan(v)): return ""
    if isinstance(v, str): return v
    if any(k in m for k in ("Gap", "Sunday", "Diwali", "neighbours")): return pct(v)
    if any(k in m for k in ("share", "cut", "caught")): return f"{v:.0%}"
    return f"{v:.0f}"
def series(cat, ms, city, horiz, sort, name):
    t, c = cat.split(".", 1); sel = lambda k: X[k][X[k].City == city]
    if t == "City" or t == "Warning": cats = C; val = [[M(m, x) for x in cats] for m, _, _ in ms]
    elif t == "Stations": s = sel("Stations"); cats = list(s.Station); val = [list(s["Average AQI"])]
    elif t == "Sources": s = sel("Sources"); cats = list(s.Source); val = [list(s.Share)]
    elif c == "Month Name":
        s = sel("Daily"); s = s[s.Recent == "Yes"]; g = (s.AQI <= 100).groupby(s["Month No"]).mean(); cats = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]; val = [[g.get(i) if (6 <= i <= 9) == w else None for i in range(1, 13)] for w in (True, False)]
    elif c == "Season": g = sel("Daily").groupby("Season").AQI.mean(); cats = list(g.index); val = [list(g)]
    elif t == "Lockdown": s = sel("Lockdown"); cats = list(s.Year); val = [[g if k == n else None for g, k in zip(s.Gap, s.Kind)] for n in ("Lockdown 2020", "Other years")]
    elif t == "OddEven": s = X["OddEven"]; cats = list(s.Year); val = [[g if k == n else None for g, k in zip(s["Delhi vs neighbours"], s.Scheme)] for n in ("Odd-even 2019", "No scheme")]
    elif t == "Diwali": s = sel("Diwali"); cats = list(s.Year); val = [[g if k == n else None for g, k in zip(s["Extra change"], s.Ban)] for n in ("Ban year", "Other year")]
    if sort and sort[1] == "Descending":
        o = sorted(range(len(cats)), key=lambda i: -(val[0][i] or 0)); cats = [cats[i] for i in o]; val = [[v[i] for i in o] for v in val]
    return [str(x) for x in cats], val
e = html.escape; txt = lambda x, y, s, a="start", c=B.MUTE, z=12, w=400: f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{a}" fill="{c}" font-size="{z}" font-weight="{w}">{e(str(s))}</text>'
def head(t, s): return f'<div class="h">{e(t)}</div>'+(f'<div class="s">{e(s)}</div>' if s else "")
def leg(ms): return '<div class="l">'+"".join(f'<i style="background:{c}"></i>{e(n)}' for _, n, c in ms)+"</div>" if len(ms) > 1 else ""
def draw(name, d, pv, city):
    p = d["position"]; W, H = p["width"], p["height"]; k = pv[0]; st = f'left:{p["x"]}px;top:{p["y"]}px;width:{W}px;height:{H}px'
    if k == "text": b = "".join("<p>"+"".join(f'<span style="font-size:{s}pt;color:{c};font-weight:{600 if bo else 400}">{e(t)}</span>' for t, s, bo, c in P)+"</p>" for P in pv[1]); return f'<div class="v t" style="{st}">{b}</div>'
    if k == "sent": return f'<div class="v" style="{st};padding-left:9px;font-size:{pv[2]}pt;color:{pv[3]};line-height:1.35">{e(M(pv[1], city))}</div>'
    if k == "nav": return f'<div class="v n{" on" if pv[2] else ""}" style="{st}">{e(pv[1])}</div>'
    if k == "slicer":
        t, c = pv[1].split(".", 1); it = list(X[t][c]) if t != "City" else C; df = city if t == "City" else (.3 if pv[2] == "0.3D" else "City only")
        return f'<div class="v sl {"dk" if pv[5] else ""} {"hz" if pv[4] else ""}" style="{st}">'+(f'<div class="h">{e(pv[3])}</div>' if pv[3] else "")+"<div class='it'>"+"".join(f'<span><b class="{"x" if i == df else ""}"></b>{e(i if isinstance(i, str) else f"{i:.0%}")}</span>' for i in it)+"</div></div>"
    if k == "card": v = M(pv[1], city); return f'<div class="v c" style="{st}">'+(f'<div class="cl">{e(pv[4])}</div>' if pv[4] else "")+f'<div style="font-size:{pv[2]}pt;color:{pv[3]};font-weight:{600 if pv[4] else 400}">{e(fmt(pv[1], v))}</div></div>'
    if k == "cal":
        g = X["Daily"][X["Daily"].City == city].groupby(["Year", "Month No"]).AQI.mean(); mn = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
        def col(a): return "#3BA55D" if a <= 50 else "#A3CF62" if a <= 100 else "#F7D64A" if a <= 200 else "#F29B38" if a <= 300 else "#E0483E" if a <= 400 else "#8E1B1B"
        r = "".join(f"<tr><th>{y}</th>"+"".join((lambda a: f'<td style="background:{col(a)};color:{"#fff" if a > 300 or a <= 50 else B.INK}">{a:.0f}</td>' if a is not None else "<td></td>")(g.get((y, m))) for m in range(1, 13))+"</tr>" for y in sorted(set(i[0] for i in g.index)))
        return f'<div class="v" style="{st}">{head("Average AQI by month", "Colours follow the CPCB bands: green to 100, yellow to 200, orange to 300, red to 400, dark red above")}<table class="cal"><tr><th></th>{"".join(f"<th>{m}</th>" for m in mn)}</tr>{r}</table></div>'
    if k == "table":
        _, cols, t, s, srt, wd, sz = pv; t0 = cols[0][0].split(".")[0]; df = X[t0]; df = df[df.City == city] if t0 == "Actions" else df
        if srt and srt[0].split(".", 1)[1] in df and t0 != "City": df = df.sort_values(srt[0].split(".", 1)[1])
        def cell(r, ref):
            tt, cc = ref.split(".", 1)
            if tt == "_Measures": return fmt(cc, M(cc, r.City))
            v = r[cc]
            if isinstance(v, float) and pd.isna(v): return ""
            if cc in ("Share", "Gain from a 30% cut") or "2020" in cc or "Lowest" in cc: return f"{v:.0%}"
            return f"{v:g}" if isinstance(v, float) else v
        return f'<div class="v" style="{st}">{head(t, s)}<table class="tb" style="font-size:{sz}pt"><tr>{"".join(f"<th style=width:{w}px>{e(c[1])}</th>" for c, w in zip(cols, wd))}</tr>'+"".join("<tr>"+"".join(f"<td>{e(str(cell(r, c[0])))}</td>" for c in cols)+"</tr>" for _, r in df.iterrows())+"</table></div>"
    title, sub = pv[3], pv[4]; top = 66+(20 if len(pv[2]) > 1 else 0); h = H-top-4; g = ""
    if k == "line":
        cat, ms = pv[1], pv[2]
        if cat.startswith("Grap"): q = X["GrapPath"]; xs = list(q.Day); ys = [list(q["Stage IV"]), list(q["Look-alike days"])]; lab = [(i, f"{v:+d}" if v else "0") for i, v in enumerate(xs)]
        else:
            q = X["Daily"][X["Daily"].City == city]; q = q[q["Lockdown window"] == "Yes"] if "Week" in cat else q; key = cat.split(".")[1]
            q = q.groupby(key)[[{"AQI reported": "AQI", "AQI weather-adjusted": "Weather adjusted", "AQI expected": "Expected"}[m[0]] for m in ms]].mean(); xs = list(q.index); ys = [list(q[c]) for c in q]
            lab = [(i, x[:4]) for i, x in enumerate(xs) if x[5:7] == "01"] if key == "Month" else [(i, pd.Timestamp(x).strftime("%-d %b")) for i, x in enumerate(xs) if i % 5 == 0]
        al = [v for y in ys for v in y if not pd.isna(v)]; 
        if not al: return f'<div class="v" style="{st}">{head(title, sub)}</div>'
        lo = 250 if cat.startswith("Grap") else 0; hi = math.ceil(max(al)/50)*50; px = lambda i: 34+i*(W-50)/max(len(xs)-1, 1); py = lambda v: 6+(h-28)*(1-(v-lo)/(hi-lo))
        for v in range(lo, hi+1, 100 if hi-lo > 250 else 50): g += f'<line x1="34" x2="{W-16}" y1="{py(v):.1f}" y2="{py(v):.1f}" stroke="{B.GRID}"/>'+txt(28, py(v)+4, v, "end")
        for i, l in lab: g += txt(px(i), h-6, l, "middle")
        for y, (_, _, c) in zip(ys, ms):
            pts = " ".join(("M" if (i == 0 or pd.isna(y[i-1])) else "L")+f"{px(i):.1f} {py(v):.1f}" for i, v in enumerate(y) if not pd.isna(v)); g += f'<path d="{pts}" fill="none" stroke="{c}" stroke-width="2" stroke-linejoin="round"/>'
    else:
        _, cat, ms, _, _, horiz, srt = pv; cats, val = series(cat, ms, city, horiz, srt, name); fl = [v for r in val for v in r if v is not None and not pd.isna(v)]; mn, mx = min(fl+[0]), max(fl+[0]); n = len(cats); over = ms[0][0].startswith(("Gap", "Delhi", "Extra", "Healthy share")); m = 1 if over else len(ms)
        if horiz:
            lw = min(150, 14+max(map(len, cats))*6.4); x0 = lw+(46 if mn < 0 else 0); sc = (W-x0-52)/(mx-mn); z = x0-mn*sc; bh = h/n
            for i, ca in enumerate(cats):
                g += txt(lw-4, i*bh+bh/2+4, ca if len(ca) < 25 else ca[:23]+"…", "end", B.INK, 11.5 if bh > 14 else min(11, bh-1))
                for j, (mm, _, c) in enumerate(ms):
                    v = val[j][i]
                    if v is None or pd.isna(v): continue
                    t = min(22, bh*.72/m); yy = i*bh+bh/2-t*m/2+j*t; g += f'<rect x="{min(z, z+v*sc):.1f}" y="{yy:.1f}" width="{abs(v)*sc:.1f}" height="{max(t-1, 2):.1f}" fill="{c}"/>'+txt(z+v*sc+(4 if v >= 0 else -4), yy+t/2+4, fmt(mm, v), "start" if v >= 0 else "end", B.INK, min(12, max(t+1, 9)))
        else:
            bw = (W-20)/n; sc = (h-56)/(mx-mn); z = 18+mx*sc
            for i, ca in enumerate(cats):
                g += txt(10+i*bw+bw/2, h-4, ca, "middle")
                for j, (mm, _, c) in enumerate(ms):
                    v = val[j][i]
                    if v is None or pd.isna(v): continue
                    g += f'<rect x="{10+i*bw+bw*.2:.1f}" width="{bw*.6:.1f}" y="{min(z, z-v*sc):.1f}" height="{abs(v)*sc:.1f}" fill="{c}"/>'+txt(10+i*bw+bw/2, z-v*sc+(-4 if v >= 0 else 13), fmt(mm, v), "middle", B.INK, 11.5)
            g += f'<line x1="10" x2="{W-10}" y1="{z:.1f}" y2="{z:.1f}" stroke="#9DB0B4"/>'
    return f'<div class="v" style="{st}">{head(title, sub)}{leg(pv[2])}<svg width="{W}" height="{h:.0f}" style="position:absolute;left:0;bottom:0">{g}</svg></div>'
CSS = "*{box-sizing:border-box}body{margin:0;width:1280px;height:720px;position:relative;overflow:hidden;font-family:'Segoe UI','Open Sans','Selawik',Carlito,sans-serif;color:#12262B}.v{position:absolute;padding:5px;overflow:hidden}.h{font-size:12pt;font-weight:600;line-height:1.25}.s{font-size:9pt;color:#55696F;line-height:1.3}.l{font-size:9pt;color:#55696F;margin-top:3px}.l i{display:inline-block;width:9px;height:9px;border-radius:5px;margin:0 5px 0 0}.l i+i,.l i:not(:first-child){margin-left:14px}p{margin:0;line-height:1.35}.n{color:#fff;font-size:10.5pt;padding:4px 10px}.on{background:#fff;color:#0B3C49;font-weight:600}.c{text-align:center;display:flex;flex-direction:column;justify-content:center}.cl{font-size:10pt;color:#55696F}.sl.dk{color:#fff;font-size:11pt}.sl .it span{display:block;padding:4px 6px}.sl.hz .it span{display:inline-block;font-size:10pt;padding:6px 8px 4px 0}.sl b{display:inline-block;width:12px;height:12px;border:1px solid currentColor;border-radius:7px;margin-right:6px;vertical-align:-1px}.sl b.x{background:#E4572E;box-shadow:inset 0 0 0 2px #fff}table{border-collapse:collapse}.cal{margin-top:6px;font-size:10pt}.cal td{width:46px;height:24px;text-align:center;border:1px solid #fff}.cal th{font-weight:400;font-size:9pt;color:#55696F}.tb{margin-top:4px;table-layout:fixed}.tb th{text-align:left;color:#55696F;font-weight:600}.tb td,.tb th{padding:4px 5px;border-bottom:1px solid #DDE5E6;vertical-align:top;line-height:1.3}"
def run(out, city, only=None):
    os.makedirs(out, exist_ok=True); bg = base64.b64encode(open(B.ROOT+"/powerbi/assets/canvas.png", "rb").read()).decode(); js = []
    for i, p in enumerate(B.PAGES, 1):
        if only and p["key"] not in only: continue
        f = f"{out}/{i}-{p['key']}-{city.lower()}"; open(f+".html", "w").write(f"<meta charset=utf8><style>{CSS}</style><body style=\"background:url(data:image/png;base64,{bg}) 0 0/1280px 720px\">"+"".join(draw(n, d, pv, city) for n, d, pv in p["v"]))
        js.append(subprocess.Popen(["google-chrome", "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir=/tmp/cp{i}{city}", "--force-device-scale-factor=1.5", "--window-size=1280,720", f"--screenshot={f}.png", f+".html"], stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL))
    [j.wait(60) for j in js]
if __name__ == "__main__": run(sys.argv[1], sys.argv[2], sys.argv[3:] or None)
