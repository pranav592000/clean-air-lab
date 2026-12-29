"""Builds the Power BI semantic model (TMDL) from data/*.csv. The data is packed inside the model, so the file opens without any setup."""
import base64, csv, os, uuid, zlib, json, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = ROOT+"/data"; NAME = "Clean Air Lab"
M = f"{ROOT}/powerbi/{NAME}.SemanticModel"; shutil.rmtree(M, ignore_errors=True); os.makedirs(M+"/definition/tables")
gid = lambda s: str(uuid.uuid5(uuid.NAMESPACE_URL, "clean-air-lab/"+s))
PCT = {"Reported change","Adjusted change","Unhealthy share","Gap","Gap vs early year","Raw change","Extra change","Delhi vs neighbours","Change after 3 days","Look-alike change","Sunday effect","Low","High","Bad days caught","Alerts correct","New episodes caught","Share","Gain from a 30% cut","Vehicles cut","Industry cut","Dust cut","Burning cut","Homes cut","Gap in 2020","Lowest other year"}
SORT = {("Date","Month Name"):"Month No",("City","City"):"Order",("Sources","Source"):"Source order",("Reach","Reach"):"Reach order"}
TEXTY = {("Lockdown","Year"),("Diwali","Year"),("OddEven","Year")}
def typ(t, c, vals):
    v = [x for x in vals if x != ""]
    if (t, c) in TEXTY: return "string"
    if all(len(x) >= 10 and x[4:5] == "-" and x[7:8] == "-" for x in v): return "dateTime"
    try: [int(x) for x in v]; return "int64"
    except ValueError: pass
    try: [float(x) for x in v]; return "double"
    except ValueError: return "string"
MT = {"string":"type text","dateTime":"type date","int64":"Int64.Type","double":"type number"}
q = lambda n: "'"+n.replace("'", "''")+"'" if not n.isidentifier() or n in ("Date",) else n
names = sorted(f[:-4] for f in os.listdir(D) if f.endswith(".csv"))
for t in names:
    raw = open(f"{D}/{t}.csv", encoding="utf-8").read(); rows = list(csv.reader(raw.splitlines())); h, body = rows[0], rows[1:]
    z = zlib.compressobj(9, zlib.DEFLATED, -15); b = base64.b64encode(z.compress(raw.encode())+z.flush()).decode()
    parts = [b[i:i+16000] for i in range(0, len(b), 16000)]; ty = [typ(t, c, [r[i] for r in body]) for i, c in enumerate(h)]
    L = [f"table {q(t)}", f"\tlineageTag: {gid(t)}"]
    if t == "Date": L.append("\tdataCategory: Time")
    if t.startswith("Cut") or t == "Reach": L.append("")
    for c, y in zip(h, ty):
        hide = c.endswith("order") or c in ("Order", "Month No", "Limit")
        L += ["", f"\tcolumn {q(c)}", f"\t\tdataType: {y}"]
        if t == "Date" and c == "Date": L.append("\t\tisKey")
        if t == "City" and c == "City": L.append("\t\tisKey")
        if hide: L.append("\t\tisHidden")
        L.append("\t\tformatString: "+("0%" if c in PCT else "d mmm yyyy" if y == "dateTime" else "0" if y == "int64" else "#,0.0")) if y != "string" else None
        L += [f"\t\tlineageTag: {gid(t+'.'+c)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {c}"]
        if (t, c) in SORT: L.append(f"\t\tsortByColumn: {q(SORT[(t, c)])}")
        L += ["", "\t\tannotation SummarizationSetBy = User"]
    tl = ", ".join('{"%s", %s}' % (c, MT[y]) for c, y in zip(h, ty))
    L += ["", f"\tpartition {q(t)} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet", "\t\t\t\t\tPacked = Text.Combine({"]
    L += [f'\t\t\t\t\t\t"{p}"'+("," if i < len(parts)-1 else "") for i, p in enumerate(parts)]
    L += ["\t\t\t\t\t}),", "\t\t\t\t\tUnpacked = Binary.Decompress(Binary.FromText(Packed, BinaryEncoding.Base64), Compression.Deflate),",
          '\t\t\t\t\tRows = Csv.Document(Unpacked, [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),', "\t\t\t\t\tHeaders = Table.PromoteHeaders(Rows, [PromoteAllScalars = true]),",
          "\t\t\t\t\tBlanks = Table.ReplaceValue(Headers, \"\", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),", f'\t\t\t\t\tTyped = Table.TransformColumnTypes(Blanks, {{{tl}}}, "en-US")', "\t\t\t\tin", "\t\t\t\t\tTyped", "", "\tannotation PBI_ResultType = Table", ""]
    open(f"{M}/definition/tables/{t}.tmdl", "w", encoding="utf-8").write("\n".join(x for x in L if x is not None))
# ---------- measures
REC = "'Date'[Recent] = \"Yes\""; CN = 'SELECTEDVALUE ( City[City], "The average city" )'
MS = [
("AQI reported", "AVERAGE ( Daily[AQI] )", "0", "Air quality", "Average daily AQI, corrected for which stations were reporting."),
("AQI expected", "AVERAGE ( Daily[Expected] )", "0", "Air quality", "What the weather model expected, having never seen that year."),
("AQI weather-adjusted", "AVERAGE ( Daily[Weather adjusted] )", "0", "Air quality", "AQI if every year had average weather."),
("Unhealthy share", "DIVIDE ( CALCULATE ( COUNTROWS ( Daily ), Daily[AQI] > 100 ), COUNTROWS ( Daily ) )", "0%", "Air quality", "Share of measured days with AQI above 100."),
("Recent AQI", f"CALCULATE ( [AQI reported], {REC} )", "0", "Air quality", "Dec 2024 to Nov 2026."),
("Unhealthy days a year", f"ROUND ( 365 * CALCULATE ( [Unhealthy share], {REC} ), 0 )", "0", "Air quality", "Days a year with AQI above 100, Dec 2024 to Nov 2026."),
("Reported change", "VAR a = CALCULATE ( [AQI reported], 'Date'[Year] = 2019 )\nVAR b = CALCULATE ( [AQI reported], 'Date'[Year] = 2025 )\nRETURN IF ( SELECTEDVALUE ( City[City] ) = \"Coimbatore\", BLANK (), DIVIDE ( b, a ) - 1 )", "+0%;-0%;0%", "Trend", "2019 to 2025. Blank for Coimbatore, where 2019 starts in June."),
("Adjusted change", "VAR a = CALCULATE ( [AQI weather-adjusted], 'Date'[Year] = 2019 )\nVAR b = CALCULATE ( [AQI weather-adjusted], 'Date'[Year] = 2025 )\nRETURN IF ( SELECTEDVALUE ( City[City] ) = \"Coimbatore\", BLANK (), DIVIDE ( b, a ) - 1 )", "+0%;-0%;0%", "Trend", "2019 to 2025 with weather held at average."),
("Reported change label", 'IF ( ISBLANK ( [Reported change] ), "No data", FORMAT ( [Reported change], "+0%;-0%;0%" ) )', None, "Labels", ""),
("Adjusted change label", 'IF ( ISBLANK ( [Adjusted change] ), "No data", FORMAT ( [Adjusted change], "+0%;-0%;0%" ) )', None, "Labels", ""),
("Healthy share", f"CALCULATE (\n\tVAR n = COUNTROWS ( Daily )\n\tRETURN IF ( n > 0, DIVIDE ( COUNTROWS ( FILTER ( Daily, Daily[AQI] <= 100 ) ) + 0, n ) ),\n\t{REC}\n)", "0%", "Air quality", "Share of measured days with AQI of 100 or less, Dec 2024 to Nov 2026."),
("Healthy share, monsoon", "CALCULATE ( [Healthy share], KEEPFILTERS ( 'Date'[Season] = \"Monsoon\" ) )", "0%", "Air quality", "June to September."),
("Healthy share, other months", "CALCULATE ( [Healthy share], KEEPFILTERS ( 'Date'[Season] <> \"Monsoon\" ) )", "0%", "Air quality", "October to May."),
("Monsoon share of healthy days", f"CALCULATE (\n\tDIVIDE ( CALCULATE ( COUNTROWS ( Daily ), Daily[AQI] <= 100, 'Date'[Season] = \"Monsoon\" ), CALCULATE ( COUNTROWS ( Daily ), Daily[AQI] <= 100 ) ),\n\t{REC}\n)", "0%", "Air quality", "How many of the healthy days fell in June to September, Dec 2024 to Nov 2026."),
("Monsoon headline", f'VAR c = {CN}\nVAR w = CALCULATE ( COUNTROWS ( Daily ), Daily[AQI] <= 100, \'Date\'[Month No] IN {{ 11, 12, 1, 2 }}, {REC} ) + 0\nRETURN "of " & c & "\'s healthy days came in the four monsoon months. November to February had " & IF ( w = 0, "none", FORMAT ( w, "0" ) ) & " in two years."', None, "Labels", ""),
("AQI colour", 'VAR a = [AQI reported]\nRETURN SWITCH ( TRUE (), ISBLANK ( a ), "#FFFFFF", a <= 50, "#3BA55D", a <= 100, "#A3CF62", a <= 200, "#F7D64A", a <= 300, "#F29B38", a <= 400, "#E0483E", "#8E1B1B" )', None, "Labels", "CPCB category colour."),
("AQI text colour", 'IF ( [AQI reported] > 300 || [AQI reported] <= 50, "#FFFFFF", "#12262B" )', None, "Labels", ""),
("Overview headline", f'VAR c = {CN}\nVAR w = [Adjusted change]\nRETURN c & " has unhealthy air on about " & FORMAT ( [Unhealthy days a year], "0" ) & " days a year. " & IF ( ISBLANK ( w ), "Its record is too short to say whether the air has improved since 2019.", "With the weather held steady, its AQI " & IF ( w < 0, "fell ", "rose " ) & FORMAT ( ABS ( w ), "0%" ) & " between 2019 and 2025." & IF ( SELECTEDVALUE ( City[Weather model R2] ) < 0.5, " Weather explains little of this city\'s AQI, so treat that as a rough guide.", "" ) )', None, "Labels", ""),
("City headline", f'VAR c = {CN}\nVAR worst = TOPN ( 1, VALUES ( Stations[Station] ), CALCULATE ( AVERAGE ( Stations[Average AQI] ) ), DESC )\nRETURN "Worst station in " & c & " since December 2024: " & CONCATENATEX ( worst, Stations[Station] ) & ", with an average AQI of " & FORMAT ( MAX ( Stations[Average AQI] ), "0" ) & ". The cleanest averaged " & FORMAT ( MIN ( Stations[Average AQI] ), "0" ) & "."', None, "Labels", ""),
("Gap in 2020", 'CALCULATE ( AVERAGE ( Lockdown[Gap] ), Lockdown[Kind] = "Lockdown 2020" )', "+0%;-0%;0%", "Lockdown", "AQI against the weather model, 25 March to 31 May 2020."),
("Gap in other years", 'CALCULATE ( AVERAGE ( Lockdown[Gap] ), Lockdown[Kind] = "Other years" )', "+0%;-0%;0%", "Lockdown", "Same dates in years with no national lockdown."),
("Lockdown headline", f'VAR c = {CN}\nVAR g = [Gap in 2020]\nVAR v = SELECTEDVALUE ( LockdownVerdict[Verdict] )\nRETURN IF ( ISBLANK ( g ), c & " reported too few valid days in spring 2020 to measure the lockdown.", c & "\'s AQI was " & FORMAT ( ABS ( g ), "0%" ) & " below what the weather alone would give. " & SWITCH ( v, "Clear", "No other year fell as far, on either way of measuring it.", "Likely", "That stands out on one of two ways of measuring it, so the effect is likely but not certain.", "Other years show dips as large, so this could be chance." ) )', None, "Lockdown", ""),
("Extra Diwali change, ban year", 'CALCULATE ( AVERAGE ( Diwali[Extra change] ), Diwali[Ban] = "Ban year" )', "+0%;-0%;0%", "Policy", "Delhi years with a sale or full ban."),
("Extra Diwali change, other year", 'CALCULATE ( AVERAGE ( Diwali[Extra change] ), Diwali[Ban] = "Other year" )', "+0%;-0%;0%", "Policy", ""),
("Typical Diwali change", "IF ( COUNTROWS ( Diwali ) >= 5, EXP ( AVERAGEX ( Diwali, LN ( 1 + Diwali[Extra change] ) ) ) - 1 )", "+0%;-0%;0%", "Policy", "Geometric mean of the yearly changes left after weather. Needs five years."),
("AQI under Stage IV", "AVERAGE ( GrapPath[Stage IV] )", "0", "Policy", ""),
("AQI on look-alike days", "AVERAGE ( GrapPath[Look-alike days] )", "0", "Policy", "Ten past days per event with similar AQI, trend and following weather, with no Stage IV."),
("Delhi vs neighbours, 2019", 'CALCULATE ( AVERAGE ( OddEven[Delhi vs neighbours] ), OddEven[Scheme] = "Odd-even 2019" )', "+0%;-0%;0%", "Policy", ""),
("Delhi vs neighbours, other years", 'CALCULATE ( AVERAGE ( OddEven[Delhi vs neighbours] ), OddEven[Scheme] = "No scheme" )', "+0%;-0%;0%", "Policy", ""),
("Station AQI", "AVERAGE ( Stations[Average AQI] )", "0", "Air quality", ""),
("New episodes caught", "AVERAGE ( Warning[New episodes caught] )", "0%", "Solutions", "Share of days that crossed into bad air and were flagged the day before."),
("Sunday change", "AVERAGE ( Weekend[Sunday effect] )", "+0%;-0%;0%", "Air quality", "Sunday against Tuesday to Friday, after weather."),
("Source share", "SUM ( Sources[Share] )", "0%", "Solutions", "Share of PM2.5."),
("Outside share", 'CALCULATE ( SUM ( Sources[Share] ), Sources[Source] = "Outside the city" )', "0%", "Solutions", ""),
("Local cut", 'SUMX ( Sources, Sources[Share] * SWITCH ( Sources[Source],\n\t"Vehicles", SELECTEDVALUE ( CutVehicles[Vehicles cut], 0 ),\n\t"Industry and kilns", SELECTEDVALUE ( CutIndustry[Industry cut], 0 ),\n\t"Dust", SELECTEDVALUE ( CutDust[Dust cut], 0 ),\n\t"Waste and crop burning", SELECTEDVALUE ( CutBurning[Burning cut], 0 ),\n\t"Homes and generators", SELECTEDVALUE ( CutHomes[Homes cut], 0 ),\n\t0 ) )', "0%", "Solutions", "Particle cut from action inside the city."),
("Particle cut", 'VAR inside = [Local cut]\nVAR outside = [Outside share]\nVAR localShare = CALCULATE ( SUM ( Sources[Share] ), NOT Sources[Source] IN { "Outside the city", "Sea salt" } )\nRETURN inside + IF ( SELECTEDVALUE ( Reach[Reach], "City only" ) = "City and region", outside * DIVIDE ( inside, localShare ), 0 )', "0%", "Solutions", "City and region assumes neighbours make the same average cut."),
("Healthy days now", f"SUMX ( VALUES ( City[City] ),\n\tVAR lim = CALCULATE ( MAX ( City[Limit] ) )\n\tVAR d = CALCULATETABLE ( Daily, {REC} )\n\tRETURN 365 * DIVIDE ( COUNTROWS ( FILTER ( d, Daily[Particles] <= lim ) ), COUNTROWS ( d ) )\n)", "0", "Solutions", "Days a year with AQI of 100 or less."),
("Healthy days after", f"SUMX ( VALUES ( City[City] ),\n\tVAR lim = CALCULATE ( MAX ( City[Limit] ) )\n\tVAR cut = [Particle cut]\n\tVAR d = CALCULATETABLE ( Daily, {REC} )\n\tRETURN 365 * DIVIDE ( COUNTROWS ( FILTER ( d, Daily[Particles] * ( 1 - cut ) <= lim ) ), COUNTROWS ( d ) )\n)", "0", "Solutions", "Same days with particles cut by the chosen amount."),
("Healthy days gained", "[Healthy days after] - [Healthy days now]", "+0;-0;0", "Solutions", ""),
("Solutions headline", f'VAR c = {CN}\nRETURN "This plan cuts particles in " & c & " by about " & FORMAT ( [Particle cut], "0%" ) & " and adds roughly " & FORMAT ( [Healthy days gained], "0" ) & " healthy days a year. About " & FORMAT ( [Outside share], "0%" ) & " of its PM2.5 comes from outside the city."', None, "Solutions", ""),
("Action headline", f'VAR c = {CN}\nVAR a = CALCULATETABLE ( Actions, Actions[Rank] = 1 )\nRETURN IF ( MAXX ( a, Actions[Source] ) = "Outside the city", IF ( MAXX ( a, Actions[Share] ) < 0.5, "The largest part of " & c & "\'s PM2.5, " & FORMAT ( MAXX ( a, Actions[Share] ), "0%" ) & ", comes from outside the city, but most of it is still within the city\'s reach.", c & " can\'t fix this alone: " & FORMAT ( MAXX ( a, Actions[Share] ), "0%" ) & " of its PM2.5 comes from outside the city, so a shared plan with its neighbours comes first." ), "The largest source in " & c & " is " & MAXX ( a, LOWER ( Actions[Source] ) ) & ", at " & FORMAT ( MAXX ( a, Actions[Share] ), "0%" ) & " of PM2.5." )', None, "Solutions", ""),
("Warning headline", f'VAR c = {CN}\nVAR w = CALCULATETABLE ( Warning, Warning[Days ahead] = 1 )\nRETURN "Tested on days it had never seen (July 2023 onwards), the next-day model caught " & FORMAT ( MAXX ( w, Warning[New episodes caught] ), "0%" ) & " of new bad-air episodes in " & c & " before they began. " & FORMAT ( MAXX ( w, Warning[Alerts correct] ), "0%" ) & " of its alerts were right."', None, "Solutions", ""),
]
L = ["table _Measures", f"\tlineageTag: {gid('_Measures')}"]
for n, e, f, fol, desc in MS:
    L.append("")
    if desc: L.append("\t/// "+desc)
    if "\n" in e: L += [f"\tmeasure {q(n)} ="]+["\t\t\t"+x.replace("\t", "    ") for x in e.split("\n")]
    else: L.append(f"\tmeasure {q(n)} = {e}")
    if f: L.append(f"\t\tformatString: {f}")
    L += [f"\t\tdisplayFolder: {fol}", f"\t\tlineageTag: {gid('m.'+n)}"]
L += ["", "\tcolumn Note", "\t\tdataType: string", "\t\tisHidden", f"\t\tlineageTag: {gid('_Measures.Note')}", "\t\tsummarizeBy: none", "\t\tsourceColumn: Note", "", "\t\tannotation SummarizationSetBy = User", "", "\tpartition _Measures = m", "\t\tmode: import", "\t\tsource =", '\t\t\t\t#table(type table [Note = text], {{"Holds the measures"}})', "", "\tannotation PBI_ResultType = Table", ""]
open(M+"/definition/tables/_Measures.tmdl", "w", encoding="utf-8").write("\n".join(L))
rel = [("Daily.Date", "'Date'.Date")]+[(f"{t}.City", "City.City") for t in ("Daily", "Stations", "Lockdown", "Diwali", "Weekend", "Warning", "Sources", "Actions", "LockdownVerdict")]
open(M+"/definition/relationships.tmdl", "w").write("\n".join(f"relationship {gid('r.'+a)}\n\tfromColumn: {a}\n\ttoColumn: {b}\n" for a, b in rel))
al = ["_Measures"]+names
open(M+"/definition/model.tmdl", "w").write("model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\nannotation __PBI_TimeIntelligenceEnabled = 0\n\nannotation PBI_QueryOrder = "+json.dumps(al)+"\n\n"+"\n".join("ref table "+q(t) for t in al)+"\n")
open(M+"/definition/database.tmdl", "w").write("database\n\tcompatibilityLevel: 1567\n")
json.dump({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json", "version": "4.2", "settings": {}}, open(M+"/definition.pbism", "w"), indent=2)
plat = lambda ty, k: {"$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json", "metadata": {"type": ty, "displayName": NAME}, "config": {"version": "2.0", "logicalId": gid(k)}}
json.dump(plat("SemanticModel", "sm"), open(M+"/.platform", "w"), indent=2)
json.dump([m[0] for m in MS], open("/tmp/measures.json", "w"))
print(len(MS), "measures", len(al), "tables"); os.system(f'du -sh "{M}"')
