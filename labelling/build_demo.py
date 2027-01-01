"""Build www/demo.html, the demo without a password, from www/index.html.

  python build_demo.py

The demo has the same drawing code and controls as the tool. Everything to do with accounts, queues, review and export is
left out, and `api` is replaced by a small function that reads www/demo/demo.json, so the page never calls the service.
What a visitor draws stays in the page until it is closed. Run this again after every change to index.html.
"""
import json
import re
from pathlib import Path

W = Path(__file__).parent / "www"
html = (W / "index.html").read_text(encoding="utf-8")
css = re.search(r"<style>.*?</style>", html, re.S).group(0)
app = re.search(r'<div id="app">.*?(?=\n<script>)', html, re.S).group(0)
js = re.search(r"<script>\n(.*?)</script>", html, re.S).group(1).split("\n")

DROP = ("const $=", "let REV=", "function showLogin", "$('#lf')", "$('#out')", "async function start", " Q=await api(", "async function loadProgress", "$('#aref')",
        "$('#others')", "$('#toDash')", "$('#pwb')", "$('#pcancel')", "$('#pf')", "$('#dashbtn')", "$('#pbtn')", "api('api/me')")
keep, review = [], False
for line in js:
    review = review or line.startswith("let RL=")  # the review lists, up to the change of password
    if line.startswith("$('#pwb')"):
        review = False
    if not review and not line.startswith(DROP):
        keep.append(line)
js = "\n".join(keep)


def swap(text, old, new):
    assert text.count(old) == 1, f"index.html has changed, look for: {old}"
    return text.replace(old, new)


js = swap(js, "img.src='api/image/'+encodeURIComponent(it.id)", "img.src='demo/'+it.id+'.webp';OTH=[];$('#cmp').textContent=''")
js = swap(js, "o.username.slice(0,5)", "''")
js = swap(js, "$('#msg').textContent='Saved.'", "$('#msg').textContent='Kept on this page only.'")
js = swap(js, "' · saved'", "' · done'")
js = swap(js, "${REV?'reviewed':'saved'}", "done")
js = swap(js, "${Q.length-d} still to save.", "${Q.length-d} still to do.")
app = re.sub(r' <div id="revpane".*?</button></div>\n', "", app)
app = re.sub(r' <div id="adm".*?</div></div>\n', "", app)
app = swap(app, "<h3>My batch</h3>", """<h3>Compare</h3><div class="row"><button id="pub">Compare with the published labels</button><button id="again">Start again</button></div><p id="cmp" style="font-size:14px"></p>""")
app = swap(app, '<div id="side">', """<div id="side">
 <p style="margin:0 0 10px;font-size:14px">Each image is a still from a dashcam. <b>1.</b> Draw a tight box around every pothole. <b>2.</b> Choose the road class. <b>3.</b> Press Compare with the published labels, then Next. Some images have no pothole.</p>""")
app = swap(app, "Save &amp; next (Enter)", "Next (Enter)")
own = """
const $=s=>document.querySelector(s);let REV=false,ME={username:'demo'},OTH=[],Q=[],pos=0,it=null,boxes=[],sel=-1,img=new Image(),scale=1,zoom=1,t0=0,drag=null,DATA=[],MINE={};
const api=async(p,o={})=>{const d=DATA.find(x=>x.id===decodeURIComponent(p.split('/').pop()));if(o.method){MINE[d.id]=JSON.parse(o.body);return{}}return{...d,kind:'frame',meta:{light:d.light},annotation:MINE[d.id]||null}};
"""
end = """
const ROAD={trunk:'tarred, out of town',urban:'tarred, in town',gravel:'gravel/earth',unsure:'unsure'};
function overlap(a,b){const w=Math.min(a[2],b[2])-Math.max(a[0],b[0]),h=Math.min(a[3],b[3])-Math.max(a[1],b[1]);if(w<=0||h<=0)return 0;const i=w*h;return i/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-i)}
$('#pub').onclick=()=>{if(OTH.length){OTH=[];$('#cmp').textContent='';draw();return}const d=DATA[pos],mine=boxes.filter(b=>b.cls==='pothole'),free=d.published.slice();let n=0;
 mine.forEach(b=>{let k=-1,m=.5;free.forEach((p,i)=>{const v=overlap(b.xyxy,p.xyxy);if(v>=m){m=v;k=i}});if(k>=0){n++;free.splice(k,1)}});
 OTH=[{username:'published',boxes:d.published}];$('#cmp').textContent=(d.published.length?`The published labels have ${d.published.length} pothole${d.published.length>1?'s':''} here (light blue, dotted). You have ${mine.length}, and ${n} of yours match${n===1?'es':''}: the two boxes share at least half of their joint area.`:`The published labels have no pothole here. You have ${mine.length}.`)+` Road class: ${ROAD[d.road_class]}. Press the button again to hide them.`;draw()};
$('#again').onclick=()=>{MINE={};Q.forEach(q=>q.done=0);pos=0;zoom=1;load()};
fetch('demo/demo.json').then(r=>r.json()).then(d=>{DATA=d;Q=d.map(x=>({item_id:x.id,done:0}));$('#app').style.display='block';load()});
"""
out = f"""<!DOCTYPE html>
<html lang="en-GB">
<!-- Made by build_demo.py from index.html: change that file, then run the script again. -->
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pothole labelling: demo | DataLab Research Group</title>
{css}
<style>#demo{{background:#fff3cd;border-bottom:1px solid var(--line);padding:6px 14px;font-size:14px}}#app{{height:calc(100vh - 92px)}}@media (max-width:800px){{#app{{height:auto}}#main{{display:block}}#stage{{height:57vw;min-height:0;position:sticky;top:0;z-index:2}}#side{{max-height:none}}}}</style>
</head>
<body>
<header><b>Pothole labelling: demo</b><span class="muted">DataLab Research Group</span><span class="sp"></span><span id="count" class="muted"></span>
<a href="guide.html" target="_blank">Labelling guide</a><a href="https://github.com/DataLab-UNZA/code-unza25-pothole_detector/tree/main/labelling">Source code</a></header>
<div id="demo"><b>Demo: nothing is saved.</b> Images and labels: <a href="https://doi.org/10.34740/kaggle/ds/14428335">Zambian Dashcam Pothole Evaluation Set</a> (CC BY 4.0), used in <a href="https://arxiv.org/abs/2612.43206">this paper</a>.</div>
{app}
<script>{own}{js}{end}</script>
</body>
</html>
"""
(W / "demo.html").write_text(out, encoding="utf-8")
print("Wrote", W / "demo.html", len(json.loads((W / "demo" / "demo.json").read_text())), "images")
