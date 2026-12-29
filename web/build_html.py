"""Builds web/index.html: an HTML copy of the Power BI report, drawn from the same page definitions and CSVs.
It only reads the Power BI project; it never writes to it. The city, page and Solutions lab choices all work."""
import base64, json, os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE+"/../powerbi")
import preview as P
B = P.B; b64 = lambda f: base64.b64encode(open(f, "rb").read()).decode()
views = {}
for p in B.PAGES:
    for c in P.C:
        views[f"{p['key']}|{c}"] = "".join(P.draw(n, d, pv, c).replace('<div class="v', f'<div data-n="{n}" class="v', 1) for n, d, pv in p["v"])
X = P.X; rec = X["Daily"][X["Daily"].Recent == "Yes"]
lab = {c: {"limit": int(P.ci.Limit[c]), "days": rec[rec.City == c].Particles.round(1).tolist(), "src": dict(zip(X["Sources"][X["Sources"].City == c].Source, X["Sources"][X["Sources"].City == c].Share))} for c in P.C}
fonts = "".join(f"@font-face{{font-family:'Open Sans';font-weight:{w};src:url(data:font/woff2;base64,{b64(f'{HERE}/fonts/open-sans-latin-{w}-normal.woff2')}) format('woff2')}}" for w in (400, 600))
css = P.CSS.replace("body{margin:0;width:1280px;height:720px;position:relative;overflow:hidden;font-family:'Segoe UI','Open Sans','Selawik',Carlito,sans-serif;color:#12262B}", "")
data = json.dumps({"pages": [p["key"] for p in B.PAGES], "titles": {p["key"]: p["title"] for p in B.PAGES}, "cities": P.C, "views": views, "lab": lab}, ensure_ascii=False).replace("</", "<\\/")
JS = r"""{
const D=JSON.parse(document.getElementById('data').textContent),stage=document.getElementById('stage'),fit=document.getElementById('fit');
const S={page:'overview',city:'Delhi',cut:{cv:.3,ci:.3,cd:.3,cb:.3,ch:.3},reach:'City only'};
const KEY={cv:'Vehicles',ci:'Industry and kilns',cd:'Dust',cb:'Waste and crop burning',ch:'Homes and generators'};
const plan=c=>{const s=D.lab[c].src;let i=0,l=0;for(const k in KEY)i+=(s[KEY[k]]||0)*S.cut[k];for(const k in s)if(k!='Outside the city'&&k!='Sea salt')l+=s[k];
 const r=i+(S.reach=='City and region'?s['Outside the city']*i/l:0),d=D.lab[c].days,n=x=>365*d.filter(v=>v*(1-x)<=D.lab[c].limit).length/d.length;return{r,now:n(0),after:n(r),out:s['Outside the city']}};
const pc=v=>Math.round(v*100+1e-9)+'%',q=n=>stage.querySelector(`[data-n="${n}"]`);
function lab(){const p=plan(S.city);q('p1').lastElementChild.textContent=pc(p.r);q('p2').lastElementChild.textContent=Math.round(p.now);q('p3').lastElementChild.textContent=Math.round(p.after);
 q('headline').textContent=`This plan cuts particles in ${S.city} by about ${pc(p.r)} and adds roughly ${Math.round(p.after-p.now)} healthy days a year. About ${pc(p.out)} of its PM2.5 comes from outside the city.`;
 const svg=q('all').querySelector('svg'),W=+svg.getAttribute('width'),H=+svg.getAttribute('height'),bh=H/6,x0=78,sc=(W-x0-44)/365;
 svg.innerHTML=D.cities.map((c,i)=>{const v=plan(c),y=i*bh+bh/2,t=21,b=(n,yy,f)=>`<rect x="${x0}" y="${yy}" width="${n*sc}" height="${t-1}" fill="${f}"/><text x="${x0+n*sc+4}" y="${yy+14}" font-size="12" fill="#12262B">${Math.round(n)}</text>`;
  return `<text x="${x0-5}" y="${y+4}" text-anchor="end" font-size="11.5" fill="#12262B">${c}</text>`+b(v.now,y-t,'#A9B8BB')+b(v.after,y,'#1B8A8F')}).join('')}
function show(focus){stage.innerHTML=D.views[S.page+'|'+S.city];
 const tap=(el,on,f,id)=>{el.setAttribute('role','button');el.tabIndex=0;el.dataset.f=id;el.setAttribute('aria-pressed',on);el.onclick=()=>{f();show(id)};el.onkeydown=e=>{if(e.key=='Enter'||e.key==' '){e.preventDefault();el.click()}}};
 D.pages.forEach(k=>tap(q('nav'+k),k==S.page,()=>{S.page=k;history.replaceState(null,'','#'+k)},'nav'+k));
 q('city').querySelectorAll('span').forEach((s,i)=>tap(s,D.cities[i]==S.city,()=>{S.city=D.cities[i]},'c'+i));
 if(S.page=='lab'){for(const k in KEY)q(k).querySelectorAll('span').forEach((s,i)=>{const v=i/10,on=Math.abs(S.cut[k]-v)<.01;s.firstElementChild.className=on?'x':'';tap(s,on,()=>{S.cut[k]=v},k+i)});
  q('reach').querySelectorAll('span').forEach((s,i)=>{const v=['City only','City and region'][i];s.firstElementChild.className=v==S.reach?'x':'';tap(s,v==S.reach,()=>{S.reach=v},'r'+i)});lab()}
 if(focus)stage.querySelector(`[data-f="${focus}"]`)?.focus({preventScroll:true})}
function size(){const z=Math.max(.62,Math.min(innerWidth/1280,Math.max(innerHeight/720,.62),1.6));stage.style.transform=`scale(${z})`;fit.style.width=1280*z+'px';fit.style.height=720*z+'px'}
const route=()=>{const h=location.hash.slice(1);if(D.pages.includes(h))S.page=h;show()};
addEventListener('resize',size);addEventListener('hashchange',route);size();route()}"""
html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Clean Air Lab</title>
<meta name="description" content="An interactive air quality dashboard for six Indian cities: Delhi, Mumbai, Kolkata, Chennai, Bengaluru and Coimbatore. Readers pick a city and move through seven pages on AQI trends, the 2020 lockdown, policy tests, a pollution-cut planner and an action plan. White pages with a deep teal side rail, orange and teal charts. An HTML copy of a Power BI report.">
<meta name="viewport" content="width=device-width,initial-scale=1"><style>{fonts}{css}
:root{{color-scheme:light}}body{{margin:0;background:#fff;color:#12262B;font-family:'Open Sans','Segoe UI',sans-serif}}#wrap{{overflow-x:auto}}#fit{{margin:0 auto;overflow:hidden;position:relative}}
#stage{{width:1280px;height:720px;position:absolute;left:0;top:0;transform-origin:0 0;background:url(data:image/png;base64,{b64(B.ROOT+'/powerbi/assets/canvas.png')}) 0 0/1280px 720px}}
[role=button]{{cursor:pointer}}[role=button]:focus-visible{{outline:2px solid #F2B134;outline-offset:-2px}}.n:not(.on):hover{{background:#ffffff22}}#tag{{position:absolute;left:12px;bottom:8px;font-size:11px;line-height:1.35;color:#fff;width:180px;transform-origin:0 100%}}</style></head>
<body><div id="wrap"><div id="fit"><main id="stage"></main></div></div>
<script type="application/json" id="data">{data}</script><script>{JS}</script></body></html>"""
# label carried on every page, so a screenshot can't be mistaken for Power BI
# the planner note is one line taller in this font, so lift it clear of the page edge
html = html.replace("</style>", "[data-n=cav]{top:668px!important;height:48px!important}[data-n=cav] *{line-height:1.35!important}</style>", 1)
html = html.replace("stage.innerHTML=D.views[S.page+'|'+S.city];", "stage.innerHTML=D.views[S.page+'|'+S.city]+'<div id=\"tag\">HTML copy of the Power BI report</div>';")
open(HERE+"/index.html", "w", encoding="utf-8").write(html); print(round(len(html)/1e6, 2), "MB")
