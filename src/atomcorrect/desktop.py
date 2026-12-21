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
*{box-sizing:border-box}body{margin:0;background:#f3f7f8;color:#203d49;font:15px/1.65 system-ui}
main,header{max-width:1120px;margin:auto;padding:22px}header{display:flex;justify-content:space-between;align-items:center}
strong{font-size:23px;letter-spacing:-1px}b,a{color:#007c71}small,p{color:#52717d}
article{display:grid;grid-template-columns:340px 1fr;gap:22px;align-items:start}
section{background:white;border:1px solid #dae6e7;border-radius:18px;padding:22px;min-width:0}
h1,h2,p{margin:0 0 14px}h2{font-size:18px}label{display:block;margin:12px 0}
input,select,button{display:block;width:100%;padding:10px;border:1px solid #ccdcdf;border-radius:9px;background:white;color:inherit;font:inherit}
button{cursor:pointer;background:#007c71;color:white;font-weight:600;margin-top:20px}button:disabled{opacity:.6}
svg,img{width:100%}table{width:100%;text-align:right;border-collapse:collapse;font-size:14px}
td,th{padding:9px 3px;border-bottom:1px solid #dfebea}td:first-child,th:first-child{text-align:left}
tr:last-child td{color:#007c71;font-weight:600}a{display:inline-block;margin:14px 16px 0 0}
input[type=checkbox]{display:inline;width:auto;accent-color:#007c71;margin-right:8px}
#choices{max-height:220px;overflow:auto;overflow-wrap:anywhere}#choices label{margin:4px 0}
#tune{background:#f3f8f8;padding:12px;border-radius:12px}
#reset{width:auto;display:inline;background:white;color:#007c71;font-size:13px;margin:0;padding:5px 9px}
#params label{margin:8px 0;font-size:14px}
#params input[type=number]{padding:6px 9px}
#used{overflow-wrap:anywhere}
#status{overflow-wrap:anywhere;margin-top:12px;color:#995114}
@media(max-width:780px){article{grid-template-columns:1fr}section,main{padding:14px}}
</style>
<header><strong><b>∿</b> AtomCorrect</strong><small>● 本机运行　数据留在本机</small></header>
<main><h1>站点浓度订正</h1><p>按站点和时间匹配模拟值与观测值，检验模型在后续时段的表现。</p>
<article><section><h2>实验设置</h2><form id="setup">
<label>数据来源<select id="source"><option value="demo">合成示例 · 4 站 × 30 天</option>
<option value="csv">导入站点 CSV</option></select></label>
<div id="files" hidden>
<label>模拟数据 · station_id,time,sim<input id="sim" type="file" accept=".csv"></label>
<label>模拟时区<select id="st"><option>UTC</option><option>Asia/Shanghai</option></select></label>
<label>观测数据 · station_id,time,obs<input id="obs" type="file" accept=".csv"></label>
<label>观测时区<select id="ot"><option>Asia/Shanghai</option><option>UTC</option></select></label>
<b>附加输入变量（可多选）</b>
<div><small id="hint" role="status">选择模拟 CSV 后显示数值列，例如降水量、风速、气压。</small></div>
<div id="choices"></div>
<small>模型默认使用 sim 和小时周期。只勾选预测时已知的变量，避免使用观测衍生量。两表均为 UTF-8，合计 ≤ 100 MiB。</small></div>
<label>污染物 · µg/m³<select id="poll"><option>PM₂.₅</option><option>PM₁₀</option><option>O₃</option><option>NO₂</option><option>SO₂</option></select></label>
<label>订正模型<select id="model"></select></label>
<div id="tune"><div style="display:flex;justify-content:space-between;align-items:center">
<b>模型参数</b><button type="button" id="reset">恢复默认值</button></div>
<div id="params"></div><small id="note"></small></div>
<small id="install" hidden>启用 XGBoost 请在当前环境安装 xgboost 后重启。</small>
<label>日均分组阈值 · µg/m³<input type="number" min="0" step="any" id="threshold" value="75" required></label>
<small>阈值仅用于日均分组，请按研究目的设置。污染物名称用于标记结果，不转换单位。</small>
<button id="go">运行订正</button><div id="status" role="status"></div></form></section>
<section><h2>独立测试集</h2><div id="intro"><p>运行后查看订正前后的误差、相关性和逐小时浓度变化。</p>
<svg viewBox="0 0 500 140" role="img" aria-label="时间划分比例">
<rect width="300" y="40" height="42" rx="6" fill="#13897e"/><rect x="304" y="40" width="96" height="42" rx="6" fill="#96d9cc"/>
<rect x="404" y="40" width="96" height="42" rx="6" fill="#ffd59b"/>
<text x="115" y="67" fill="white">训练 60%</text><text x="316" y="67">校准 20%</text><text x="416" y="67">测试 20%</text>
<text y="115" fill="#52717d">按时间先后划分 →</text></svg>
<p>示例使用合成数据和温度特征。可先下载结果包，参考其中两份 CSV 的列名与时间格式。</p></div>
<div id="result" hidden><p id="caption"></p><p id="used"></p><table><thead><tr><th>阶段</th><th>RMSE</th><th>MAE</th><th>MB</th><th>R</th></tr></thead><tbody id="scores"></tbody></table>
<small>误差单位为 µg/m³，MB 为预测值减观测值。</small><div><a id="zip" download="AtomCorrect.zip">下载完整结果 ZIP</a>
<a id="csv" download>测试集 CSV</a></div><img id="series" alt="浓度时间序列"><img id="scatter" alt="散点图">
<small>结果包包含输入数据，请妥善保存。停止本地服务后临时结果将清除。</small></div></section></article></main>
<script>
const el=id=>document.getElementById(id), val=id=>el(id).value;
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
 label.append(spec.label+' ('+spec.low+' – '+spec.high+')',input);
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
 for(const r of rows){
 const tr=el('scores').insertRow();
 tr.insertCell().textContent=r.method==='raw'?'原始':'订正';
 for(const k of ['rmse','mae','mb','r'])tr.insertCell().textContent=r[k]===null?'—':r[k].toFixed(3);
 }
 el('caption').textContent=[demo?'合成示例':'导入数据',cfg.poll,cfg.model,'附加变量 '+(cfg.features.join('、')||'无'),'有效样本 '+rows[0].n].join(' · ');
 el('used').textContent=Object.entries(cfg.model_params).map(([k,v])=>models[cfg.model][1][k].label+' '+(typeof v==='boolean'?(v?'是':'否'):v)).join(' · ');
 el('series').src=path+'timeseries.png';el('scatter').src=path+'scatter.png';
 el('zip').href=path+'results.zip';el('csv').href=path+'test_predictions.csv';
 el('intro').hidden=true;el('result').hidden=false;el('status').textContent='';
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
