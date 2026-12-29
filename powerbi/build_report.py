"""Builds the Power BI report (PBIR) for Clean Air Lab. Edit in Power BI Desktop afterwards if you like; this script is the reproducible source."""
import json, os, shutil, uuid, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); NAME = "Clean Air Lab"; R = f"{ROOT}/powerbi/{NAME}.Report"
gid = lambda s: str(uuid.uuid5(uuid.NAMESPACE_URL, "clean-air-lab/"+s)); hid = lambda s: gid(s).replace("-", "")[:20]
S = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
INK, MUTE, OBS, ADJ, GRID, RAIL, PALE = "#12262B", "#55696F", "#E4572E", "#1B8A8F", "#DDE5E6", "#0B3C49", "#F1F5F5"
SB, SG = "'''Segoe UI Semibold'', wf_segoe-ui_semibold, helvetica, arial, sans-serif'", "'''Segoe UI'', wf_segoe-ui_normal, helvetica, arial, sans-serif'"
lit = lambda v: {"expr": {"Literal": {"Value": v}}}; T = lambda b: lit("true" if b else "false"); N = lambda n: lit(f"{n}D"); TX = lambda s: lit("'"+s.replace("'", "''")+"'"); COL = lambda c: {"solid": {"color": TX(c)}}
O = lambda sel=None, **p: {"properties": p, **({"selector": sel} if sel else {})}
def field(ref):
    t, c = ref.split(".", 1); k = "Measure" if t == "_Measures" else "Column"
    return {k: {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}
def proj(ref, name=None):
    d = {"field": field(ref), "queryRef": ref, "nativeQueryRef": ref.split(".", 1)[1]}
    if name: d["displayName"] = name
    return d
def flt(t, c, vals, ver=2):
    return {"Version": ver, "From": [{"Name": "x", "Entity": t, "Type": 0}], "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "x"}}, "Property": c}}], "Values": [[{"Literal": {"Value": v}}] for v in vals]}}}]}
PAGES = []; 
def page(key, nav, title, sub): PAGES.append(dict(key=key, nav=nav, title=title, sub=sub, v=[], no=[])); return PAGES[-1]
def frame(title=None, sub=None, panel=False):
    o = {"title": [O(show=T(bool(title)), **({"text": TX(title), "fontSize": N(12), "fontColor": COL(INK), "fontFamily": lit(SB), "titleWrap": T(True)} if title else {}))],
         "background": [O(show=T(panel), **({"color": COL("#FFFFFF"), "transparency": N(0)} if panel else {}))], "border": [O(show=T(False))], "visualHeader": [O(show=T(False))], "dropShadow": [O(show=T(False))]}
    if sub: o["subTitle"] = [O(show=T(True), text=TX(sub), fontSize=N(9), fontColor=COL(MUTE), titleWrap=T(True))]
    return o
def add(p, name, x, y, w, h, vt, q=None, obj=None, vco=None, sync=None, filters=None, alt=None, preview=None):
    v = {"visualType": vt}
    if q: v["query"] = {"queryState": {k: {"projections": [proj(*(r if isinstance(r, tuple) else (r,))) for r in rs]} for k, rs in q["roles"].items()}}
    if q and q.get("sort"): v["query"]["sortDefinition"] = {"sort": [{"field": field(q["sort"][0]), "direction": q["sort"][1]}], "isDefaultSort": False}
    if obj: v["objects"] = obj
    vco = vco or frame()
    if alt: vco["general"] = [O(altText=TX(alt))]
    v["visualContainerObjects"] = vco
    if sync: v["syncGroup"] = {"groupName": sync, "fieldChanges": True, "filterChanges": True}
    v["drillFilterOtherVisuals"] = True
    d = {"$schema": S+"visualContainer/2.0.0/schema.json", "name": hid(p["key"]+name), "position": {"x": x, "y": y, "z": len(p["v"])*100, "width": w, "height": h, "tabOrder": len(p["v"])*100}, "visual": v}
    if filters: d["filterConfig"] = {"filters": [{"name": hid(p["key"]+name+f[1]), "field": field(f[0]+"."+f[1]), "type": "Categorical", "filter": flt(*f)} for f in filters]}
    p["v"].append((name, d, preview)); return d["name"]
def text(p, name, x, y, w, h, runs):
    """runs: list of paragraphs; each paragraph is a list of (text, size, bold, colour)."""
    para = [{"textRuns": [{"value": t, "textStyle": {"fontFamily": "Segoe UI Semibold" if b else "Segoe UI", "fontSize": f"{s}pt", "color": c}} for t, s, b, c in P]} for P in runs]
    add(p, name, x, y, w, h, "textbox", obj={"general": [O(paragraphs=para)]}, preview=("text", runs))
def card(p, name, m, x, y, w, h, size, color=INK, label=None, semibold=True):
    add(p, name, x, y, w, h, "card", {"roles": {"Values": ["_Measures."+m]}}, {"labels": [O(fontSize=N(size), color=COL(color), fontFamily=lit(SB if semibold else SG), labelDisplayUnits=N(1))], "categoryLabels": [O(show=T(False))], "wordWrap": [O(show=T(True))]},
        frame(label) if not label else {**frame(label), "title": [O(show=T(True), text=TX(label), fontSize=N(10), fontColor=COL(MUTE), fontFamily=lit(SG), alignment=TX("center"), titleWrap=T(True))]}, preview=("card", m, size, color, label))
def sentence(p, name, m, x, y, w, h, size, color=MUTE):
    sel = {"id": "default"}
    add(p, name, x, y, w, h, "actionButton", obj={"icon": [O(show=T(False)), O(sel, shapeType=TX("blank"))], "outline": [O(show=T(False))], "fill": [O(show=T(False))],
        "text": [O(show=T(True)), O(sel, text={"expr": field("_Measures."+m)}, fontColor=COL(color), fontSize=N(size), fontFamily=lit(SG), horizontalAlignment=TX("left"), verticalAlignment=TX("top"), leftMargin=lit("4L"))]}, alt=m, preview=("sent", m, size, color))
AX = lambda **k: [O(show=T(True), showAxisTitle=T(False), fontSize=N(9), labelColor=COL(MUTE), **k)]
def legend(show=True): return [O(show=T(show), position=TX("Top"), showTitle=T(False), fontSize=N(9), labelColor=COL(MUTE))]
fillm = lambda m, c: O({"metadata": "_Measures."+m}, fill=COL(c))
def line(p, name, x, y, w, h, cat, ms, title, sub, filters=None, start=None):
    o = {"categoryAxis": AX(gridlineShow=T(False)), "valueAxis": AX(gridlineShow=T(True), gridlineColor=COL(GRID), **({"start": N(start)} if start is not None else {})), "legend": legend(), "dataPoint": [fillm(m, c) for m, n, c in ms], "lineStyles": [O(strokeWidth=N(2), showMarker=T(False))]}
    return add(p, name, x, y, w, h, "lineChart", {"roles": {"Category": [cat], "Y": [("_Measures."+m, n) for m, n, c in ms]}, "sort": (cat, "Ascending")}, o, frame(title, sub), filters=filters, alt=title+". "+sub, preview=("line", cat, ms, title, sub))
def bars(p, name, x, y, w, h, cat, ms, title, sub, horiz=True, labels=True, sort=None, filters=None, overlap=False):
    o = {"categoryAxis": AX(**({"maxMarginFactor": lit("40L")} if horiz else {})), "valueAxis": [O(show=T(not labels), showAxisTitle=T(False), gridlineShow=T(not labels), gridlineColor=COL(GRID), fontSize=N(9), labelColor=COL(MUTE))], "legend": legend(len(ms) > 1),
         "dataPoint": [fillm(m, c) for m, n, c in ms], "labels": [O(show=T(labels), fontSize=N(9), color=COL(INK), labelDisplayUnits=N(1))]}
    vt = ("barChart" if overlap else "clusteredBarChart") if horiz else ("columnChart" if overlap else "clusteredColumnChart")
    return add(p, name, x, y, w, h, vt, {"roles": {"Category": [cat], "Y": [("_Measures."+m, n) for m, n, c in ms]}, **({"sort": sort} if sort else {})}, o, frame(title, sub), filters=filters, alt=title+". "+sub, preview=("bars", cat, ms, title, sub, horiz, sort))
def table(p, name, x, y, w, h, cols, title, sub, sort=None, widths=None, size=9, filters=None, hl=None, bars_=None):
    o = {"columnHeaders": [O(fontSize=N(size), bold=T(True), fontColor=COL(MUTE), backColor=COL("#FFFFFF"), wordWrap=T(True), autoSizeColumnWidth=T(not widths))], "grid": [O(gridVertical=T(False), gridHorizontal=T(True), gridHorizontalColor=COL(GRID), rowPadding=N(5), outlineColor=COL(GRID))],
         "values": [O(fontSize=N(size), wordWrap=T(True), fontColorPrimary=COL(INK), fontColorSecondary=COL(INK), backColorPrimary=COL("#FFFFFF"), backColorSecondary=COL("#FFFFFF"))], "total": [O(totals=T(False))]}
    if widths: o["columnWidth"] = [O({"metadata": c[0]}, value=N(wd)) for c, wd in zip(cols, widths)]
    return add(p, name, x, y, w, h, "tableEx", {"roles": {"Values": cols}, **({"sort": sort} if sort else {})}, o, frame(title, sub), filters=filters, alt=title, preview=("table", cols, title, sub, sort, widths, size))
def slicer(p, name, x, y, w, h, ref, default, title=None, horiz=True, sync=None, dark=False):
    t, c = ref.split(".", 1)
    return add(p, name, x, y, w, h, "slicer", {"roles": {"Values": [ref]}}, {"data": [O(mode=TX("Basic"))], "general": [O(orientation=N(1 if horiz else 0), filter={"filter": flt(t, c, [default])}, outlineWeight=N(0))], "selection": [O(singleSelect=T(True), strictSingleSelect=T(True), selectAllCheckboxEnabled=T(False))],
        "header": [O(show=T(False))], "items": [O(fontColor=COL("#FFFFFF" if dark else INK), background=COL(RAIL if dark else "#FFFFFF"), textSize=N(11 if dark else 10), fontFamily=lit(SG), padding=N(4))]}, frame(title), sync=sync, alt="Choose "+c, preview=("slicer", ref, default, title, horiz, dark))
CITY = "City.City"
# ================= pages
P1 = page("overview", "Overview", "Did policy clean the air, or did the wind?", "Six Indian cities, 2017 to 2026")
card(P1, "k1", "Recent AQI", 224, 116, 250, 88, 28, label="Average AQI, last two years"); card(P1, "k2", "Unhealthy days a year", 487, 116, 250, 88, 28, OBS, "Unhealthy days a year")
card(P1, "k3", "Reported change label", 750, 116, 250, 88, 28, label="AQI change, 2019 to 2025"); card(P1, "k4", "Adjusted change label", 1013, 116, 250, 88, 28, ADJ, "Change, weather held steady")
line(P1, "trend", 224, 212, 640, 276, "Date.Month", [("AQI reported", "Reported", OBS), ("AQI weather-adjusted", "Weather-adjusted", ADJ)], "What people breathed, and what remains once weather is evened out", "Monthly average AQI. Weather-adjusted: the same days under average weather for the season")
b = bars(P1, "rank", 880, 212, 384, 188, CITY, [("Unhealthy days a year", "Days", OBS)], "Unhealthy days a year", "AQI above 100, Dec 2024 to Nov 2026. All six cities", sort=("_Measures.Unhealthy days a year", "Descending"))
card(P1, "rain", "Monsoon share of healthy days", 880, 406, 104, 80, 26, ADJ); sentence(P1, "rainline", "Monsoon headline", 984, 406, 280, 80, 10.5, INK)
c = table(P1, "six", 224, 492, 1040, 224, [("City.City", "City"), ("_Measures.Recent AQI", "Average AQI"), ("_Measures.Reported change label", "Reported change"), ("_Measures.Adjusted change label", "Weather-adjusted change"), ("_Measures.Outside share", "PM2.5 from outside the city"), ("City.Life years lost", "Life years lost (state)"), ("City.Weather model R2", "Model fit (0 to 1)")], "Six cities side by side", None, ("City.City", "Ascending"), [140, 120, 140, 160, 170, 160, 150])
P1["no"] = [b, c]
P2 = page("city", "City detail", "Good air has a season, and bad air has an address", "Every month since 2017, and every station")
add(P2, "cal", 224, 116, 640, 344, "pivotTable", {"roles": {"Rows": ["Date.Year"], "Columns": ["Date.Month Name"], "Values": ["_Measures.AQI reported"]}, "sort": ("Date.Year", "Ascending")},
    {"values": [O(fontSize=N(10), wordWrap=T(False)), O({"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": "_Measures.AQI reported"}, backColor={"solid": {"color": {"expr": field("_Measures.AQI colour")}}}, fontColor={"solid": {"color": {"expr": field("_Measures.AQI text colour")}}})],
     "columnHeaders": [O(fontSize=N(9), fontColor=COL(MUTE), backColor=COL("#FFFFFF"), alignment=TX("Center"), autoSizeColumnWidth=T(False))], "rowHeaders": [O(fontSize=N(9), fontColor=COL(MUTE))], "subTotals": [O(rowSubtotals=T(False), columnSubtotals=T(False))],
     "columnWidth": [O({"metadata": "_Measures.AQI reported"}, value=N(46))], "grid": [O(gridVertical=T(True), gridVerticalColor=COL("#FFFFFF"), gridHorizontal=T(True), gridHorizontalColor=COL("#FFFFFF"), rowPadding=N(4))]},
    frame("Average AQI by month", "Colours follow the CPCB bands: green to 100, yellow to 200, orange to 300, red to 400, dark red above"), alt="Average AQI for every month and year", preview=("cal",))
bars(P2, "stations", 880, 116, 384, 596, "Stations.Station", [("Station AQI", "Average AQI", OBS)], "Average AQI by station", "Dec 2024 to Nov 2026, stations with at least 250 days", sort=("_Measures.Station AQI", "Descending"))
sb = bars(P2, "sunday", 224, 472, 264, 240, CITY, [("Sunday change", "Sunday", ADJ)], "What a quieter Sunday does", "AQI on Sunday against Tuesday to Friday, after weather", sort=("City.City", "Ascending"))
bars(P2, "season", 500, 472, 364, 240, "Date.Month Name", [("Healthy share, monsoon", "Monsoon", ADJ), ("Healthy share, other months", "Rest of the year", "#A9B8BB")], "How often the air is healthy", "Share of days with AQI of 100 or less, Dec 2024 to Nov 2026", horiz=False, overlap=True, sort=("Date.Month Name", "Ascending")); P2["no"] = [sb]
P3 = page("lockdown", "Lockdown", "The 2020 lockdown: what happens when a whole city stops", "25 March to 31 May 2020")
line(P3, "l20", 224, 116, 640, 300, "Date.Week", [("AQI reported", "Actual", OBS), ("AQI expected", "Expected from the weather", ADJ)], "Actual AQI against what the weather alone would give, 2020", "Weekly average, January to July. The model never saw 2020", filters=[("Date", "Lockdown window", ["'Yes'"])])
bars(P3, "yrs", 880, 116, 384, 300, "Lockdown.Year", [("Gap in 2020", "Lockdown year", OBS), ("Gap in other years", "Other years", "#A9B8BB")], "The same ten weeks in every year", "AQI against the weather model, 25 March to 31 May", horiz=False, overlap=True, sort=("Lockdown.Year", "Ascending"))
a = table(P3, "ver", 224, 432, 640, 280, [("LockdownVerdict.City", "City"), ("LockdownVerdict.Gap in 2020", "Below expected in 2020"), ("LockdownVerdict.Lowest other year", "Lowest other year"), ("LockdownVerdict.Verdict", "Verdict")], "How sure can we be?", "Clear: lowest year on both measures. Likely: on one. Not proven: on neither", ("LockdownVerdict.Gap in 2020", "Ascending"), [150, 170, 150, 140], 10); P3["no"] = [a]
text(P3, "note", 880, 432, 384, 280, [[("What this teaches", 12, 1, INK)], [("With traffic, building work and much of industry stopped at once, Delhi's AQI still averaged about 115, above the healthy line of 100. Single measures aimed at one source can't be expected to do more.", 10.5, 0, INK)], [(" ", 5, 0, INK)], [("How the test works", 12, 1, INK)], [("The model learns each city's AQI from wind, temperature, humidity, pressure and season, using other years only. We then ask how far 2020 fell below it, and whether any normal year fell as far.", 10.5, 0, INK)]])
P4 = page("policy", "Policy tests", "Three famous fixes, and what the data says", "GRAP Stage IV, odd-even and firecracker rules")
line(P4, "grap", 224, 116, 512, 284, "GrapPath.Day", [("AQI under Stage IV", "Stage IV imposed on day 0", OBS), ("AQI on look-alike days", "Look-alike days, no Stage IV", ADJ)], "GRAP Stage IV: AQI falls, but it falls just as much without it", "Delhi, average of all 7 Stage IV spells since 2022. Days from the order", start=250)
bars(P4, "odd", 752, 116, 512, 284, "OddEven.Year", [("Delhi vs neighbours, 2019", "Odd-even year", OBS), ("Delhi vs neighbours, other years", "No scheme", "#A9B8BB")], "Odd-even 2019: no change that stands out", "Delhi's AQI against four neighbouring cities, 4 to 15 November compared with the three weeks before", horiz=False, overlap=True, sort=("OddEven.Year", "Ascending"))
bars(P4, "diw", 224, 416, 512, 296, "Diwali.Year", [("Extra Diwali change, ban year", "Delhi ban year", OBS), ("Extra Diwali change, other year", "Other year", "#A9B8BB")], "Diwali, year by year in the chosen city", "Extra AQI the day after, once weather is removed. In Delhi, ban years were not cleaner", horiz=False, overlap=True, sort=("Diwali.Year", "Ascending"))
d = bars(P4, "diwc", 752, 416, 250, 296, CITY, [("Typical Diwali change", "Typical change", OBS)], "Typical Diwali effect", "Average of all years, after weather", sort=("City.City", "Ascending")); P4["no"] = [d]
text(P4, "read", 1018, 416, 246, 296, [[("How to read this", 12, 1, INK)], [("No visible effect does not prove zero effect. With seven Stage IV spells, only a change of about 10% or more would show, and lower GRAP stages may have applied on look-alike days.", 10.5, 0, INK)], [(" ", 7, 0, INK)], [("Diwali stands out in Chennai, Bengaluru, Mumbai and Kolkata. Delhi's November air is already so bad that the festival barely registers. Coimbatore has two usable years, too few to judge.", 10, 0, INK)]])
P5 = page("lab", "Solutions lab", "Build a plan and see how many healthy days it buys", "Pick a cut for each source, and how far it reaches")
y = 116
for key, t, col in [("cv", "Vehicles", "CutVehicles.Vehicles cut"), ("ci", "Industry and kilns", "CutIndustry.Industry cut"), ("cd", "Dust", "CutDust.Dust cut"), ("cb", "Waste and crop burning", "CutBurning.Burning cut"), ("ch", "Homes and generators", "CutHomes.Homes cut")]:
    slicer(P5, key, 224, y, 372, 84, col, "0.3D", "Cut from "+t.lower() if t != "Dust" else "Cut from dust"); y += 92
slicer(P5, "reach", 224, y, 372, 84, "Reach.Reach", "'City only'", "Who takes part")
card(P5, "p1", "Particle cut", 612, 116, 208, 96, 28, label="Fewer particles in the air"); card(P5, "p2", "Healthy days now", 834, 116, 208, 96, 28, label="Healthy days a year now"); card(P5, "p3", "Healthy days after", 1056, 116, 208, 96, 28, ADJ, "Healthy days with this plan")
e = bars(P5, "all", 612, 224, 320, 440, CITY, [("Healthy days now", "Now", "#A9B8BB"), ("Healthy days after", "With this plan", ADJ)], "Healthy days a year in all six cities", "AQI of 100 or less, same plan everywhere", sort=("City.City", "Ascending")); P5["no"] = [e]
bars(P5, "src", 948, 224, 316, 440, "Sources.Source", [("Source share", "Share", OBS)], "Sources of the city's PM2.5", "Published source studies, 2015 to 2019", sort=("_Measures.Source share", "Descending"))
text(P5, "cav", 612, 670, 652, 44, [[("An estimate, not a forecast. It assumes particles fall in step with each source, and applies PM2.5 source shares to every city.", 9, 0, MUTE)]])
P6 = page("plan", "Action plan", "Where each city should start", "Ranked by how much of the pollution each action can reach")
table(P6, "acts", 224, 96, 1040, 398, [("Actions.Rank", "Rank"), ("Actions.Source", "Source"), ("Actions.Share", "Share of PM2.5"), ("Actions.Gain from a 30% cut", "Gain from a 30% cut"), ("Actions.Action", "What to do"), ("Actions.Why", "Evidence"), ("Actions.Cost guide", "Cost guide")], "Actions for the chosen city, largest first", None, ("Actions.Rank", "Ascending"), [44, 120, 76, 86, 270, 270, 160], 9)
w = bars(P6, "warn", 224, 500, 420, 212, "Warning.City", [("New episodes caught", "New episodes caught", ADJ)], "Warn people the day before", "New bad-air episodes flagged a day ahead by the model (alert above AQI 300 in Delhi, 100 elsewhere)", sort=("Warning.City", "Ascending"), filters=[("Warning", "Days ahead", ["1L"])]); P6["no"] = [w]
sentence(P6, "wh", "Warning headline", 660, 506, 290, 206, 11, INK)
text(P6, "ncap", 966, 500, 298, 212, [[("68%", 26, 1, OBS)], [("of clean-air programme money went on road dust (CREA, 2026). Dust is 9% to 24% of PM2.5 in these cities. The programme is scored on PM10, where dust counts for more, but PM2.5 does more harm to health.", 10, 0, INK)]])
P7 = page("method", "Method", "How it was done, and what it can't tell you", "Data, checks and limits")
text(P7, "m1", 224, 100, 510, 340, [[("Data", 12, 1, INK)], [("Hourly AQI from 108 CPCB stations, 1 January 2017 to 30 November 2026, through the open india-cpcb-aqi dataset (ODbL). Weather from NOAA airport records. Off-scale readings and 1,726 stuck-sensor days were removed (the count includes five neighbouring cities).", 10.5, 0, INK)], [(" ", 7, 0, INK)], [("Like-for-like cities", 12, 1, INK)], [("Mumbai went from 1 station to 28, so a plain average shifts whenever a monitor opens. Each city's figure is corrected for which stations were reporting that day.", 10.5, 0, INK)], [(" ", 7, 0, INK)], [("Weather model", 12, 1, INK)], [("Gradient-boosted trees on 18 weather measures and the season. Every year is predicted by a model that never saw it.", 10, 0, INK)]])
text(P7, "m2", 750, 100, 514, 340, [[("Limits", 12, 1, INK)], [("Weather explains AQI well in Delhi, Mumbai and Kolkata, and poorly in Chennai, Bengaluru and Coimbatore. Weather-adjusted figures for those three are rough.", 10.5, 0, INK)], [(" ", 7, 0, INK)], [("Coimbatore has two stations with long gaps, and its weather record ends in August 2025.", 10.5, 0, INK)], [(" ", 7, 0, INK)], [("AQI is a rolling 24-hour figure, so short spikes such as Diwali night look smaller here than on the street.", 10.5, 0, INK)], [(" ", 7, 0, INK)], [("Source shares: APnA by UrbanEmissions for five cities; TERI-ARAI 2018 for Delhi, where 31% is taken as local all year. CPCB changed its data portal in 2026, so treat that year with care.", 10, 0, INK)]])
f = table(P7, "fit", 224, 452, 1040, 260, [("City.City", "City"), ("City.Stations", "Stations"), ("City.Days measured", "Days measured"), ("City.First day", "First day"), ("City.Last day", "Last day"), ("City.Weather model R2", "Weather model fit (0 to 1)"), ("City.Weather model error", "Typical error (AQI points)"), ("City.Main particle", "Particle that usually sets AQI")], "Coverage and model fit by city", "Fit is measured only on years the model had not seen", ("City.City", "Ascending"), [130, 90, 120, 120, 120, 150, 150, 150], 10); P7["no"] = [f]
HEAD = {"overview": "Overview headline", "city": "City headline", "lockdown": "Lockdown headline", "lab": "Solutions headline", "plan": "Action headline"}
STATIC = {"policy": "None of the three shows a drop in Delhi's AQI that can be told apart from ordinary ups and downs.", "method": "Every number in this report can be rebuilt from the scripts in the project folder."}
def finish():
    for p in PAGES:
        body = p["v"]; p["v"] = []
        text(p, "brand", 12, 18, 180, 66, [[("Clean Air Lab", 17, 1, "#FFFFFF")], [("Six cities, one question", 9.5, 0, "#B9D3D6")]])
        s = slicer(p, "city", 8, 96, 184, 190, CITY, "'Delhi'", horiz=False, sync="city", dark=True)
        for i, q in enumerate(PAGES):
            on = q is p; sel = {"id": "default"}
            add(p, "nav"+q["key"], 12, 300+i*32, 176, 28, "actionButton", obj={"icon": [O(show=T(False)), O(sel, shapeType=TX("blank"))], "outline": [O(show=T(False))], "fill": [O(show=T(on)), O(sel, fillColor=COL("#FFFFFF"), transparency=N(0))], "text": [O(show=T(True)), O(sel, text=TX(q["nav"]), fontColor=COL(RAIL if on else "#FFFFFF"), fontSize=N(10.5), fontFamily=lit(SB if on else SG), horizontalAlignment=TX("left"), leftMargin=lit("10L"))]},
                vco={**frame(), "visualLink": [O(show=T(True), type=TX("PageNavigation"), navigationSection=TX(hid(q["key"])))]}, alt="Go to "+q["nav"], preview=("nav", q["nav"], on))
        text(p, "title", 220, 10, 1044, 44, [[(p["title"], 20, 1, INK)]])
        if p["key"] in HEAD: sentence(p, "headline", HEAD[p["key"]], 220, 54, 1044, 54, 12)
        else: text(p, "headline", 220, 54, 1044, 40, [[(STATIC[p["key"]], 12, 0, MUTE)]])
        p["v"] += body
        for z, (_, d, _x) in enumerate(p["v"]): d["position"]["z"] = d["position"]["tabOrder"] = z*100
        p["city"] = s
finish()
def write():
    keep = f"{ROOT}/powerbi/assets"; shutil.rmtree(R, ignore_errors=True); D = R+"/definition"; os.makedirs(D+"/pages"); os.makedirs(R+"/StaticResources/RegisteredResources"); os.makedirs(R+"/StaticResources/SharedResources/BaseThemes")
    J = lambda o, f: json.dump(o, open(f, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    shutil.copy(keep+"/canvas.png", R+"/StaticResources/RegisteredResources/canvas.png"); shutil.copy(keep+"/CY24SU10.json", R+"/StaticResources/SharedResources/BaseThemes/CY24SU10.json")
    theme = {"name": "Clean Air Lab", "dataColors": [OBS, ADJ, "#A9B8BB", "#F2B134", "#0B3C49", "#7FB7BE", "#8E1B1B", "#A3CF62"], "background": "#FFFFFF", "foreground": INK, "tableAccent": ADJ, "good": "#3BA55D", "neutral": "#F2B134", "bad": OBS,
        "textClasses": {"label": {"fontFace": "Segoe UI", "fontSize": 9, "color": INK}, "title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": INK}, "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 28, "color": INK}}}
    J(theme, R+"/StaticResources/RegisteredResources/CleanAirLab.json")
    imp = "5.59"
    J({"$schema": S+"report/2.0.0/schema.json", "themeCollection": {"baseTheme": {"name": "CY24SU10", "reportVersionAtImport": imp, "type": "SharedResources"}, "customTheme": {"name": "CleanAirLab.json", "reportVersionAtImport": imp, "type": "RegisteredResources"}},
       "resourcePackages": [{"name": "SharedResources", "type": "SharedResources", "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]}, {"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "CleanAirLab.json", "path": "CleanAirLab.json", "type": "CustomTheme"}, {"name": "canvas.png", "path": "canvas.png", "type": "Image"}]}],
       "objects": {"outspacePane": [O(expanded=T(False), visible=T(True))]},
       "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True, "useEnhancedTooltips": True, "useDefaultAggregateDisplayName": True}}, D+"/report.json")
    J({"$schema": S+"versionMetadata/1.0.0/schema.json", "version": "2.0.0"}, D+"/version.json")
    J({"$schema": S+"pagesMetadata/1.0.0/schema.json", "pageOrder": [hid(p["key"]) for p in PAGES], "activePageName": hid("overview")}, D+"/pages/pages.json")
    for p in PAGES:
        F = f"{D}/pages/{hid(p['key'])}"; os.makedirs(F+"/visuals")
        img = {"image": {"name": TX("canvas.png"), "url": {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources", "PackageType": 1, "ItemName": "canvas.png"}}}, "scaling": TX("Fit")}}
        J({"$schema": S+"page/2.0.0/schema.json", "name": hid(p["key"]), "displayName": p["nav"], "displayOption": "FitToPage", "height": 720, "width": 1280, "objects": {"background": [O(image=img, transparency=N(0), color=COL("#FFFFFF"))]},
           "visualInteractions": [{"source": p["city"], "target": t, "type": "NoFilter"} for t in p["no"]]}, F+"/page.json")
        for _, d, _x in p["v"]: os.makedirs(f"{F}/visuals/{d['name']}"); J(d, f"{F}/visuals/{d['name']}/visual.json")
    J({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json", "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}}, R+"/definition.pbir")
    J({"$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json", "metadata": {"type": "Report", "displayName": NAME}, "config": {"version": "2.0", "logicalId": gid("rp")}}, R+"/.platform")
    J({"$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}}, f"{ROOT}/powerbi/{NAME}.pbip")
    open(f"{ROOT}/powerbi/.gitignore", "w").write("**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")
if __name__ == "__main__": write(); print(len(PAGES), "pages", sum(len(p["v"]) for p in PAGES), "visuals")
