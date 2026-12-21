"""Local AtomCorrect station interface. Run atomcorrect-desktop, Ctrl+C to stop."""

import csv
import io
import json
import secrets
import shutil
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import numpy as np
import pandas as pd
import yaml

from atomcorrect.demo import generate
from atomcorrect.desktop_models import HAS_XGB, MODELS, validated_params
from atomcorrect.pipeline import RESERVED_COLUMNS, run

LOCK = threading.Lock()
PAGE = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AtomCorrect · 站点订正</title>
<style>
*{box-sizing:border-box} [hidden]{display:none!important}
body{margin:0;background:#f2f6f8;color:#193348;font:14px/1.55 "Segoe UI","Microsoft YaHei",system-ui,sans-serif}
main,header{width:min(1200px,94%);margin:auto}
header,.row,summary,#params label{display:flex;align-items:center;justify-content:space-between;gap:8px}
header{height:68px}strong{display:flex;align-items:center;gap:10px;font:700 23px Arial;letter-spacing:-.8px}
header small{color:#176855;background:#def5eb;padding:5px 12px;border-radius:22px}
.hero{position:relative;overflow:hidden;background:linear-gradient(105deg,#e0f9f3,#e6efff);border-radius:20px;padding:20px 28px;margin-bottom:20px}
.hero svg{position:absolute;right:0;top:0;height:100%;width:52%}
h1,h2,h3,p{margin:0}h1{font-size:26px;letter-spacing:1px}h2{font-size:18px}h3{font-size:16px}
p,small,#hint{color:#5b7182}small{font-size:12px}p{margin-top:5px;overflow-wrap:anywhere}
article{display:grid;grid-template-columns:350px minmax(0,1fr);gap:20px;align-items:start;padding-bottom:32px}
section,.panel,.metric{background:white;border:1px solid #e1e9ef;border-radius:18px;padding:21px;min-width:0;box-shadow:0 5px 18px #21445705}
section h2:before,h3:before{content:"";display:inline-block;height:1em;width:4px;border-radius:4px;background:#0ca591;vertical-align:-2px;margin-right:9px}
label{display:block;margin:12px 0;color:#40586b;font-size:13px}
input,select,button,a{font:inherit;color:inherit;border:1px solid #d8e3eb;background:white;border-radius:9px;padding:8px 10px;max-width:100%}
input,select{display:block;width:100%;min-width:0;margin-top:4px;color:#16394c}
button,select,summary,input[type=checkbox],a{cursor:pointer}
button:hover,a:hover,select:hover,input:hover{border-color:#0aa491} :focus-visible{outline:3px solid #6cd6cb}
summary{color:#08786f;font-size:13px;background:#eff9f7;padding:9px 12px;border-radius:9px}
summary:after{content:"＋"}details[open] summary:after{content:"−"}
#choices{display:flex;gap:6px;flex-wrap:wrap;max-height:170px;overflow:auto;margin:8px 0}
#choices label{margin:0;padding:5px 9px;border:1px solid #dfe7ee;border-radius:8px;cursor:pointer;overflow-wrap:anywhere}
#choices label:has(:checked){background:#e2f8f2;border-color:#8edbcc;color:#006b5e}
input[type=checkbox]{display:inline;width:auto;accent-color:#008e7f;margin:0 5px 0 0;vertical-align:-2px}
#files details{margin-bottom:12px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:10px}
#tune{background:#f5f8fb;padding:13px;border-radius:12px}
#reset{color:#00796f;font-size:12px;padding:4px 8px}
#params input[type=number]{width:95px;text-align:right;margin:0;padding:6px}
#params label:has(input[type=checkbox]){justify-content:start}
#go{margin-top:16px;width:100%;background:linear-gradient(110deg,#007f77,#079d84);color:white;border:0;font-weight:600;padding:12px;box-shadow:0 5px 14px #06857522}
#go:hover{filter:brightness(1.07)}#go:disabled{opacity:.58;cursor:wait}
#status{color:#a14b14;overflow-wrap:anywhere}
#result,.right{min-width:0}
.row{flex-wrap:wrap}a{text-decoration:none;color:#007669;font-size:13px;font-weight:600;display:inline-block}
#zip,.active{background:#077e76;color:white;border-color:#077e76}
.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:18px 0}
.metric{padding:16px;border-top:3px solid var(--c);font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.metric b{font-size:13px;color:#496175}.metric div{font:600 clamp(22px,2.1vw,32px)/1.6 Arial;letter-spacing:-.6px}
.metric span{color:var(--c);float:right;font-size:12px}
#used,#caption{font-size:13px}.panel+.panel{margin-top:16px}
img{width:100%;display:block;margin:15px auto 0}#scatter{max-width:500px}
.tabs{display:flex;gap:4px;background:#eef3f6;padding:4px;border-radius:10px}
.tabs button{font-size:13px;padding:6px 13px;border:0}
.tabs button:not(.active){background:transparent}
#intro svg{width:100%}.split{display:grid;grid-template-columns:3fr 1fr 1fr;gap:5px;margin:25px 0 15px}
.split b{padding:16px 4px;text-align:center;color:#194354;border-radius:9px;background:#a1ebdb}
.split b:nth-child(2){background:#c5defd}.split b:last-child{background:#ffe4b1}
#intro p{margin:12px 0}.foot{display:block;margin-top:14px}
@media(max-width:980px){.metrics{grid-template-columns:1fr 1fr}.hero svg{opacity:.3}article{grid-template-columns:320px minmax(0,1fr)}}
@media(max-width:760px){article{grid-template-columns:100%}.hero svg{display:none}.hero,section,.panel{padding:16px}header small{font-size:11px}strong{font-size:19px}.split{grid-template-columns:1.5fr 1fr 1fr;font-size:12px}}
</style>
<header><strong><svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true"><rect width="34" height="34" rx="10" fill="#008d7e"/><path d="M5 19Q10 19 13 10T19 18T25 19L29 15" stroke="white" stroke-width="3" fill="none" stroke-linecap="round"/></svg>AtomCorrect</strong><small>●　本机运行 · 数据留在本机</small></header>
<main><div class="hero"><svg viewBox="0 0 600 112" preserveAspectRatio="none" aria-hidden="true" id="waves"></svg>
<h1>站点浓度订正</h1><p>按站点与时间匹配数据，在独立测试集上评估订正效果。</p></div>
<article><section><h2>实验设置</h2><form id="setup">
<label>数据来源<select id="source"><option value="demo">合成示例 · 4 站 × 30 天</option>
<option value="csv">导入站点 CSV</option></select></label>
<div id="files" hidden><details id="uploads" open><summary>站点文件与时区</summary><small>UTF-8，两表合计 ≤ 100 MiB。</small>
<label>模拟数据 · station_id,time,sim<input id="sim" type="file" accept=".csv"></label>
<label>模拟时区<select id="st"><option>UTC</option><option>Asia/Shanghai</option></select></label>
<label>观测数据 · station_id,time,obs<input id="obs" type="file" accept=".csv"></label>
<label>观测时区<select id="ot"><option>Asia/Shanghai</option><option>UTC</option></select></label>
</details><div class="row"><b>附加输入变量</b><small id="hint" role="status"></small></div>

<div id="choices"></div>
<small>仅选预测时已知的变量。默认含模拟值与小时周期。</small></div>
<div class="pair"><label>污染物 · µg/m³<select id="poll"><option>PM₂.₅</option><option>PM₁₀</option><option>O₃</option><option>NO₂</option><option>SO₂</option></select></label>
<label>日均阈值 · µg/m³<input type="number" min="0" step="any" id="threshold" value="75" required></label></div>
<label style="margin-top:0">订正模型<select id="model"></select></label>
<div id="tune"><div style="display:flex;justify-content:space-between;align-items:center">
<b>模型参数</b><button type="button" id="reset">恢复默认值</button></div>
<div id="params"></div><small id="note"></small></div>
<small id="install" hidden>启用 XGBoost 请在当前环境安装 xgboost 后重启。</small>
<button id="go">▷　运行订正</button><div id="status" role="status"></div></form></section>
<div class="right">
<div id="intro" class="panel"><h3>实验流程</h3>
<p>直接运行合成示例，或导入模拟与观测两份 CSV。污染物名称仅标记结果，不转换单位。日均阈值仅用于分组。</p>
<div class="split"><b>训练 60%</b><b>校准 20%</b><b>测试 20%</b></div>
<small>按时间顺序划分，测试时段位于序列末尾。</small>
<p>运行后可对比误差和相关性，查看逐小时浓度与散点图。示例结果包内含两份可参考的 CSV。</p></div>
<div id="result" hidden>
<div class="panel"><div class="row"><h3>独立测试集</h3><div><a id="csv" download>测试集 CSV</a> <a id="zip" download="AtomCorrect.zip">↓　下载结果 ZIP</a></div></div>
<p id="caption"></p><p id="used"></p></div>
<div class="metrics" id="scores"></div>
<div class="panel"><div class="row"><h3>订正效果</h3><div class="tabs"><button id="lineTab" class="active">时间序列</button><button id="dotTab">散点图</button></div></div>
<img id="series" alt="浓度时间序列"><img hidden id="scatter" alt="散点图">
<small>误差单位为 µg/m³，MB 为预测值减观测值。R 为皮尔逊相关系数。</small></div>
<small class="foot">结果包包含输入数据，请在关闭本地服务前保存。</small></div></div></article></main>
<script>
const el=id=>document.getElementById(id), val=id=>el(id).value;
for(let i=0;i<24;i++){
 const path=document.createElementNS('http://www.w3.org/2000/svg','path');
 path.setAttribute('d', 'M0 '+(115+i*2)+' C170 '+(110-i*5)+' 240 '+(155-i*2)+' 345 '+(65+i*2)+' S520 '+(90-i*5)+' 640 '+(26+i*3));
 path.setAttribute('fill','none');path.setAttribute('stroke',i<12?'#09bca7':'#6299ed');path.setAttribute('opacity','.36');
 el('waves').append(path);
}
function chart(dots){
 el('series').hidden=dots;el('scatter').hidden=!dots;
 for(const [id,on] of [['lineTab',!dots],['dotTab',dots]]){
 el(id).classList.toggle('active',on);el(id).setAttribute('aria-pressed',String(on));
 }
}
el('lineTab').onclick=()=>chart(false);el('dotTab').onclick=()=>chart(true);
const models=__MODELS__, hasXGB=__HAS_XGB__;
for(const [id,[name]] of Object.entries(models)){
 const opt=new Option(name,id);
 if(id==='xgboost'&&!hasXGB){opt.disabled=true;opt.text+='（未安装）'}
 el('model').add(opt);
}
el('install').hidden=hasXGB;
function renderParams(){
 const id=val('model'), fields=models[id][1];
 el('params').replaceChildren();
 el('tune').hidden=!Object.keys(fields).length;
 el('note').textContent=({svr:'样本较多时训练可能很慢。',median:'0.5 对应中位数回归，大样本求解较慢。',
 mlp:'使用单隐层网络，输入在训练集上标准化。',elastic_net:'L1 比例越高，越多系数可能降为零。'})[id]||'可直接使用默认值，参数随结果保存。';
 for(const [key,spec] of Object.entries(fields)){
 const label=document.createElement('label'), input=document.createElement('input');
 input.id='param-'+key;input.dataset.key=key;
 if(typeof spec.default==='boolean'){
 input.type='checkbox';input.checked=spec.default;label.append(input,spec.label);
 }else{
 Object.assign(input,{type:'number',min:spec.low,max:spec.high,required:true,
 step:spec.integer?'1':'any',value:spec.default});
 input.title=spec.low+' – '+spec.high;label.append(spec.label,input);
 }
 el('params').append(label);
 }
}
function readParams(){
 return Object.fromEntries(Array.from(el('params').querySelectorAll('input'),
 x=>[x.dataset.key,x.type==='checkbox'?x.checked:x.valueAsNumber]));
}
el('reset').onclick=renderParams;
el('model').addEventListener('change',renderParams);
renderParams();
let ready=null, running=false;
const boxes=()=>Array.from(el('choices').querySelectorAll('input'));
function refresh(){
 const demo=val('source')==='demo', bias=val('model')==='mean_bias';
 el('files').hidden=demo;
 el('choices').hidden=bias;
 el('hint').textContent=bias?'平均偏差模型不使用附加变量。':
 ready? (boxes().length?'已选 '+boxes().filter(x=>x.checked).length+' / '+boxes().length+' 个数值变量':'没有可选数值列，可直接运行。'):
 (el('sim').files.length?'正在读取模拟表…':'选择模拟 CSV 后显示数值列，例如降水量、风速、气压。');
 el('go').textContent=running?'正在订正…':'▷　运行订正';
 el('go').disabled=running||(!demo&&!!el('sim').files.length&&!ready);
}
for(const id of ['source','model','choices'])el(id).onchange=refresh;
el('sim').onchange=async()=>{
 const file=el('sim').files[0];
 ready=null;el('choices').replaceChildren();el('status').textContent='';refresh();
 if(!file)return;
 try{
 if(file.size>104857600)throw Error('文件超过 100 MiB。');
 const res=await fetch('columns',{method:'POST',body:file});
 if(!res.ok)throw Error(await res.text());
 const names=await res.json();
 if(file!==el('sim').files[0])return;
 for(const name of names){
 const label=document.createElement('label'), box=document.createElement('input');
 box.type='checkbox';box.value=name;label.append(box,name);el('choices').append(label);
 }
 ready=file;refresh();
 }catch(err){if(file===el('sim').files[0]){
 el('sim').value='';refresh();el('status').textContent=err.message;
 }}
};
el('setup').onsubmit=async e=>{
 e.preventDefault();
 const demo=val('source')==='demo', a=el('sim').files[0], b=el('obs').files[0];
 running=true;refresh(); el('status').textContent='正在匹配、训练并生成图表…';
 el('result').hidden=true; el('intro').hidden=false;
 try{
 if(!demo&&(!a||!b))throw Error('请选择模拟和观测两份 CSV。');
 const cfg={demo,model:val('model'),model_params:readParams(),poll:val('poll'),threshold:+val('threshold'),st:val('st'),ot:val('ot'),
 features:val('model')==='mean_bias'?[]:demo?['temperature']:boxes().filter(x=>x.checked).map(x=>x.value),size:demo?0:a.size};
 const body=new Blob(demo?[]:[a,b]);
 if(body.size>104857600)throw Error('文件合计超过 100 MiB。');
 const res=await fetch('run',{method:'POST',headers:{'X-Settings':encodeURIComponent(JSON.stringify(cfg))},body});
 if(!res.ok)throw Error(await res.text());
 const {path,rows}=await res.json();
 el('scores').replaceChildren();
 const raw=rows.find(r=>r.method==='raw'), corrected=rows.find(r=>r.method==='corrected');
 const fmt=v=>Number.isFinite(v)?v.toFixed(3):'—';
 for(const [key,color] of [['rmse','#008977'],['mae','#3473ce'],['mb','#bb6818'],['r','#805aca']]){
 const card=document.createElement('div');card.className='metric';card.style.setProperty('--c',color);
 for(const [tag,value] of [['span','订正后'],['b',key.toUpperCase()],['div',fmt(corrected[key])],['small','原始　'+fmt(raw[key])]]){
 const item=document.createElement(tag);item.textContent=value;card.append(item);
 }
 el('scores').append(card);
 }
 chart(false);
 if(!demo&&a===el('sim').files[0]&&b===el('obs').files[0])el('uploads').open=false;
 el('caption').textContent=[demo?'合成示例':'导入数据',cfg.poll,models[cfg.model][0],'附加变量 '+(cfg.features.join('、')||'无'),'有效样本 '+rows[0].n].join(' · ');
 el('used').textContent=Object.entries(cfg.model_params).map(([k,v])=>models[cfg.model][1][k].label+' '+(typeof v==='boolean'?(v?'是':'否'):v)).join(' · ');
 el('series').src=path+'timeseries.png';el('scatter').src=path+'scatter.png';
 el('zip').href=path+'results.zip';el('csv').href=path+'test_predictions.csv';
 el('intro').hidden=true;el('result').hidden=false;el('status').textContent='';
 if(innerWidth<=760)el('result').scrollIntoView();
 }catch(err){el('status').textContent=err.message}
 finally{running=false;refresh()}
};
</script></html>"""


PAGE = PAGE.replace("__MODELS__", json.dumps(MODELS)).replace("__HAS_XGB__", json.dumps(HAS_XGB))


def numeric_columns(data):
    """Offer only usable simulation predictors, retaining original header spelling."""
    stream = io.BytesIO(data)
    with io.TextIOWrapper(stream, encoding="utf-8-sig", newline="") as text:
        names = next((row for row in csv.reader(text) if row), [])
    if not {"station_id", "time", "sim"}.issubset(names):
        raise ValueError("模拟 CSV 需要 station_id、time、sim 三列")
    if len(set(names)) != len(names) or any(not name.strip() for name in names):
        raise ValueError("请修正重复或空白列名")
    frame = pd.read_csv(io.BytesIO(data))
    result = []
    for name in names:
        if name.casefold() in RESERVED_COLUMNS:
            continue
        values = frame[name].dropna()
        numbers = pd.to_numeric(values, errors="coerce")
        if len(values) and np.isfinite(numbers).all():
            result.append(name)
    return result


def experiment(folder, settings, data):
    demo = settings["demo"]
    if demo:
        generate(folder)
    else:
        cut = settings["size"]
        if not 0 < cut < len(data):
            raise ValueError("两份 CSV 均不能为空")
        (folder / "simulation.csv").write_bytes(data[:cut])
        (folder / "observations.csv").write_bytes(data[cut:])
    cfg = {
        "simulation": {"path": "simulation.csv", "timezone": "UTC" if demo else settings["st"]},
        "observation": {
            "path": "observations.csv",
            "timezone": "Asia/Shanghai" if demo else settings["ot"],
        },
        "features": [] if settings["model"] == "mean_bias" else (
            ["temperature"] if demo else settings.get("features", [])
        ),
        "model": settings["model"],
        "model_params": validated_params(settings["model"], settings.get("model_params", {})),
        "daily_threshold": settings["threshold"],
        "split": {"train_fraction": 0.6, "calibration_fraction": 0.2},
        "unit": "ug/m3",
        "output": "results",
    }
    config = folder / "config.yaml"
    config.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    (folder / "pollutant.txt").write_text(settings["poll"], encoding="utf-8")
    out = run(config)
    scores = pd.read_csv(out / "metrics.csv")
    return scores[scores.group == "overall"].to_json(orient="records")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Keep the session token out of access logs.

    def send(self, data, mime="text/plain; charset=utf-8", status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == self.server.prefix:
            return self.send(PAGE.encode(), "text/html; charset=utf-8")
        item = self.server.downloads.get(self.path)
        if not item:
            return self.send_error(404)
        file, mime = item
        self.send(file.read_bytes(), mime)

    def do_POST(self):
        from urllib.parse import unquote

        if (self.path not in (self.server.prefix + "run", self.server.prefix + "columns")
                or self.headers.get("Origin") != self.server.origin):
            return self.send_error(403)
        try:
            length = int(self.headers["Content-Length"])
            if not 0 <= length <= 100 * 1024**2:
                raise ValueError("文件大小超限")
            data = self.rfile.read(length)
            if self.path.endswith("/columns"):
                return self.send(json.dumps(numeric_columns(data)).encode(), "application/json")
            settings = json.loads(unquote(self.headers["X-Settings"]))
            with LOCK:
                key = secrets.token_hex(8)
                root = self.server.root / key
                folder = root / "experiment"
                folder.mkdir(parents=True)
                rows = experiment(folder, settings, data)
                shutil.make_archive(str(root / "results"), "zip", folder)
                path = self.server.prefix + key + "/"
                for name, mime in [
                    ("timeseries.png", "image/png"),
                    ("scatter.png", "image/png"),
                    ("test_predictions.csv", "text/csv"),
                    ("results.zip", "application/zip"),
                ]:
                    base = root if name.endswith(".zip") else folder / "results"
                    self.server.downloads[path + name] = (base / name, mime)
        except (ImportError, csv.Error, ValueError, TypeError, KeyError, OSError, RuntimeError, yaml.YAMLError) as exc:
            return self.send(str(exc).encode(), status=400)
        self.send(json.dumps({"path": path, "rows": json.loads(rows)}).encode(), "application/json")


def main():
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.root = Path(tmp)
        server.downloads = {}
        server.prefix = "/" + secrets.token_hex(24) + "/"
        server.origin = f"http://127.0.0.1:{server.server_port}"
        url = server.origin + server.prefix
        print(url, flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
