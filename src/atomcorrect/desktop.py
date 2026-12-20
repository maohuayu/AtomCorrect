"""Local AtomCorrect station interface. Run atomcorrect-desktop, Ctrl+C to stop."""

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
import pandas as pd
import yaml

from atomcorrect.demo import generate
from atomcorrect.pipeline import run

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
<label>模拟表附加特征（可选）<input id="features" placeholder="temperature,wind"></label>
<small>UTF-8，两表合计 ≤ 100 MiB。仅填写预测时可用的数值列。</small></div>
<label>污染物 · µg/m³<select id="poll"><option>PM₂.₅</option><option>PM₁₀</option><option>O₃</option><option>NO₂</option><option>SO₂</option></select></label>
<label>订正模型<select id="model"><option value="linear">线性回归</option><option value="ridge">岭回归</option>
<option value="mean_bias">平均偏差</option><option value="random_forest">随机森林</option></select></label>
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
<div id="result" hidden><p id="caption"></p><table><thead><tr><th>阶段</th><th>RMSE</th><th>MAE</th><th>MB</th><th>R</th></tr></thead><tbody id="scores"></tbody></table>
<small>误差单位为 µg/m³，MB 为预测值减观测值。</small><div><a id="zip" download="AtomCorrect.zip">下载完整结果 ZIP</a>
<a id="csv" download>测试集 CSV</a></div><img id="series" alt="浓度时间序列"><img id="scatter" alt="散点图">
<small>结果包包含输入数据，请妥善保存。停止本地服务后临时结果将清除。</small></div></section></article></main>
<script>
const el=id=>document.getElementById(id), val=id=>el(id).value;
el('source').onchange=()=>el('files').hidden=val('source')==='demo';
el('setup').onsubmit=async e=>{
 e.preventDefault();
 const demo=val('source')==='demo', a=el('sim').files[0], b=el('obs').files[0];
 el('go').disabled=true; el('status').textContent='正在匹配、训练并生成图表…';
 el('result').hidden=true; el('intro').hidden=false;
 try{
 if(!demo&&(!a||!b))throw Error('请选择模拟和观测两份 CSV。');
 const cfg={demo,model:val('model'),poll:val('poll'),threshold:+val('threshold'),st:val('st'),ot:val('ot'),
 features:val('features'),size:demo?0:a.size};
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
 el('caption').textContent=[demo?'合成示例':'导入数据',cfg.poll,cfg.model,'有效样本 '+rows[0].n].join(' · ');
 el('series').src=path+'timeseries.png';el('scatter').src=path+'scatter.png';
 el('zip').href=path+'results.zip';el('csv').href=path+'test_predictions.csv';
 el('intro').hidden=true;el('result').hidden=false;el('status').textContent='';
 }catch(err){el('status').textContent=err.message}
 finally{el('go').disabled=false}
};
</script></html>"""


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
        "features": ["temperature"] if demo else [
            x.strip() for x in settings["features"].split(",") if x.strip()
        ],
        "model": settings["model"],
        "daily_threshold": settings["threshold"],
        "split": {"train_fraction": 0.6, "calibration_fraction": 0.2},
        "unit": "ug/m3",
        "output": "results",
    }
    config = folder / "config.yaml"
    config.write_text(yaml.safe_dump(cfg), encoding="utf-8")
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

        if (self.path != self.server.prefix + "run"
                or self.headers.get("Origin") != self.server.origin):
            return self.send_error(403)
        try:
            length = int(self.headers["Content-Length"])
            if not 0 <= length <= 100 * 1024**2:
                raise ValueError("文件大小超限")
            settings = json.loads(unquote(self.headers["X-Settings"]))
            data = self.rfile.read(length)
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
        except (ValueError, TypeError, KeyError, OSError, RuntimeError, yaml.YAMLError) as exc:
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
