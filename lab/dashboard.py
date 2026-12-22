"""Generate an offline, mobile-friendly search dashboard."""
from pathlib import Path
import json
import sys


def render(report):
    data = json.dumps(report, allow_nan=False).replace("<", r"\u003c")
    return TEMPLATE.replace("__REPORT__", data)


TEMPLATE = """<!doctype html><html lang="zh"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Genesis Lab · 参数搜索</title>
<style>
*{box-sizing:border-box}body{background:#f4f5f1;color:#192f2c;margin:0;font:15px/1.55 system-ui;font-variant-numeric:tabular-nums}
main{max-width:980px;margin:auto;padding:36px 5%}header,nav{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
b{letter-spacing:2px;color:#176e60}h1{font-size:clamp(25px,5vw,38px);margin:22px 0 0}p,small{color:#526562}
section{background:white;border:1px solid #dde4dd;border-radius:18px;padding:20px;margin:22px 0}
#top{background:#103d37;color:white}#top small{color:#bde3d8}strong{font-size:24px;display:block;margin:6px 0}
select{padding:8px;border-radius:8px;background:white;color:inherit;border:1px solid #cbd8d3}
article{display:grid;grid-template-columns:130px 1fr 65px;gap:12px;align-items:center;padding:12px 0;border-top:1px solid #edf0ed}
i,em{display:block;border-radius:5px;height:13px;background:#edf2ef}em{background:#128373}em.ctm{background:#5767b0}
article>span{text-align:right}nav{margin-bottom:16px}details{margin-top:14px}summary{cursor:pointer}
@media(max-width:500px){article{grid-template-columns:94px 1fr 52px;gap:6px;font-size:13px}section{padding:14px}}
</style><main>
<header><b>GENESIS / LAB</b><span id="count"></span></header>
<h1>参数搜索结果</h1><p>按验证损失均值与样本标准差之和升序排列。条形越短，得分越低。</p>
<section id="top"></section>
<section><nav><b>候选配置</b><select aria-label="模型筛选" id="family"><option value="">全部模型</option><option>gru</option><option>ctm</option></select></nav>
<div id="chart"></div></section>
<details><summary>实验配置与数据指纹</summary><pre style="white-space:pre-wrap;overflow-wrap:anywhere"></pre></details>
<p>固定训练步数，不保证计算量相等。候选仅供复核，未自动替换模型。耗时为本次记录的训练时间。</p>
</main><script>
const d=__REPORT__, $=s=>document.querySelector(s), fmt=x=>x.toFixed(4);
const label=r=>r.model.toUpperCase()+' · '+r.width+'  /  lr '+r.lr;
$('#count').textContent=d.runs.length+' / '+d.planned+' 次训练';
const winner=d.winner;
$('#top').innerHTML='<small>全局候选</small><strong></strong><small></small>';
$('#top strong').textContent=winner?label(winner):'等待全部实验完成';
if(winner) $('#top small:last-child').textContent='得分 '+fmt(winner.score)+'　参数 '+winner.params+'　种子数 '+d.manifest.plan.seeds.length;
$('pre').textContent=JSON.stringify(d.manifest,null,2);
function draw(){
 const max=Math.max(...d.ranking.map(r=>r.score),0.00001);
 $('#chart').replaceChildren();
 for(const r of d.ranking.filter(r=>!$('#family').value||r.model===$('#family').value)){
 const a=document.createElement('article');
 a.innerHTML='<div><div></div><small></small></div><div><i><em></em></i><small></small></div><span></span>';
 a.querySelector('div div').textContent=r.model.toUpperCase()+' · '+r.width;
 a.querySelector('small').textContent='lr '+r.lr;
 const bar=a.querySelector('em');bar.style.width=100*r.score/max+'%';bar.className=r.model;
 a.querySelectorAll('small')[1].textContent=fmt(r.mean)+' ± '+fmt(r.sd);
 a.querySelector('span').textContent=fmt(r.score);$('#chart').append(a);
 }}
$('#family').onchange=draw;draw();
</script></html>"""

if __name__ == "__main__":
    path = Path(sys.argv[1])
    path.with_suffix(".html").write_text(render(json.loads(path.read_text())), encoding="utf8")
