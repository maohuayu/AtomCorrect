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
*{box-sizing:border-box}[hidden]{display:none!important}
:root{--ink:#212335;--muted:#686d81;--border:#e5e6ee;--violet:#6547e8}
body{margin:0;font:14px/1.55 "Segoe UI","Microsoft YaHei",system-ui,sans-serif;color:var(--ink);background:#f7f8fc}
header,article{width:min(1440px,100%);margin:auto;display:grid;grid-template-columns:325px minmax(0,1fr)}
nav,section{background:white}nav{border-bottom:1px solid var(--border)}
strong,.row,summary,#params label,.bar,.tabs,.legend{display:flex;align-items:center;gap:10px}
strong,section{border-right:1px solid var(--border);padding:0 24px}
strong{font:700 22px Arial;letter-spacing:-.85px}strong svg{width:32px}
.bar,.row,summary,#params label{justify-content:space-between}
.bar{height:64px;padding:0 32px;color:var(--muted);font-size:13px}
.bar span:before{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;background:#16b496;box-shadow:0 0 0 4px #e0f8f0;margin-right:10px}
section{padding-block:23px;min-height:calc(100vh - 65px)}
h1,h2,h3,p{margin:0}h1{font-size:25px;letter-spacing:-.6px}h2,h3{font-size:16px}
h2,.title{display:flex;align-items:center;gap:9px}
h2 svg,.title svg{width:19px;stroke:var(--violet);stroke-width:1.8;fill:none}
p,small,#hint{color:var(--muted)}small{font-size:12px}p{margin-top:6px;overflow-wrap:anywhere;font-size:13px}
label{display:block;margin:13px 0;font-size:13px;color:#464a61}
input,select,button,a{font:inherit;color:inherit;background:white;border:1px solid #dcdeea;border-radius:8px;padding:8px 10px;max-width:100%;transition:background .15s,border-color .15s}
input,select{display:block;width:100%;min-width:0;margin-top:5px;color:var(--ink)}
button,select,summary,input[type=checkbox],a{cursor:pointer}
button:hover,a:hover,select:hover,input:hover{border-color:#9983fc} :focus-visible{outline:3px solid #b4a5ff}
summary{color:#5941ca;font-size:13px;background:#f4f2ff;padding:9px 12px;border-radius:8px}
summary:after{content:"＋"}details[open] summary:after{content:"−"}
#choices{display:flex;gap:6px;flex-wrap:wrap;max-height:150px;overflow:auto;margin:8px 0}
#choices label{margin:0;padding:5px 8px;border:1px solid var(--border);border-radius:7px;cursor:pointer;overflow-wrap:anywhere}
#choices label:has(:checked){background:#f4f1ff;border-color:#d8cffd;color:#5b3ccf}
input[type=checkbox]{display:inline;width:auto;accent-color:var(--violet);margin:0 4px 0 0;vertical-align:-2px}
#files details{margin-bottom:16px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:10px}
#tune{border-top:1px solid var(--border);margin-top:20px;padding-top:16px}
#reset{color:#6547d8;font-size:12px;padding:0;border:none}
#params input[type=number]{width:90px;text-align:right;margin:0;padding:6px 8px;background:#fafafe}
#params label:has(input[type=checkbox]){justify-content:start}
#go{margin-top:20px;width:100%;background:linear-gradient(110deg,#7857fc,#5636da);color:white;border:0;font-weight:600;padding:12px;box-shadow:0 5px 13px #6547e82b}
#go:hover{filter:brightness(1.07)}#go:disabled{opacity:.58;cursor:wait}
#status{color:#a14b14;overflow-wrap:anywhere}
.right{min-width:0;padding:26px 32px}
.row,.legend{flex-wrap:wrap}
a{text-decoration:none;font-size:13px;font-weight:500;display:inline-block;padding:8px 14px}
#zip{background:var(--ink);color:white;border-color:var(--ink);margin-left:5px}
.panel,.metrics{border:1px solid var(--border);border-radius:15px;background:white;box-shadow:0 2px 4px #191b3503}
.panel{padding:22px 24px}
.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin:22px 0 18px;padding:20px 0}
.metric{padding:0 21px;font-variant-numeric:tabular-nums;overflow-wrap:anywhere;border-right:1px solid var(--border)}
.metric:last-child{border:none}
.metric b{font-size:13px;color:#66697f;letter-spacing:.4px}
.metric div{font:600 clamp(23px,2.45vw,36px)/1.55 Arial;letter-spacing:-1px}
.metric span{display:inline-block;border-radius:5px;font:600 12px/1.7 Arial;margin-left:8px;padding:0 5px}
.good{color:#007e60;background:#e0f8ee}.bad{color:#b43e30;background:#ffede9}
#used{font-size:12px}.foot{display:block;margin-top:14px}
.tabs{gap:2px;background:#f1f2f7;padding:3px;border-radius:9px}
.tabs button{font-size:13px;padding:6px 14px;border:0;background:transparent;color:#64677b}
.tabs .active{background:white;color:var(--ink);box-shadow:0 1px 4px #14153a18;border-radius:6px}
#scatter{display:block;margin:14px auto;width:min(100%,470px)}
.legend{margin:16px 0 8px;gap:14px;font-size:12px;color:#51556c}
.legend i{display:inline-block;width:9px;height:9px;border-radius:3px;margin-right:5px}
#station{width:auto;max-width:45%;margin:0 0 0 auto;padding:5px 10px}
#plot{position:relative}canvas{width:100%;height:clamp(265px,34vh,410px);display:block;cursor:crosshair}
#tip{position:absolute;pointer-events:none;white-space:pre;line-height:1.9;font-size:12px;background:#23243bef;color:white;border-radius:9px;padding:10px 14px;box-shadow:0 5px 18px #1112}
.split{display:grid;grid-template-columns:3fr 1fr 1fr;gap:5px;margin:28px 0 15px}
.split b{padding:14px 3px;text-align:center;border-radius:8px;background:#e8e3ff;color:#5137b9}
.split b:nth-child(2){background:#d6f7ef;color:#087663}.split b:last-child{background:#ffefd1;color:#935613}
#intro p{margin:12px 0}.eyebrow{font:600 11px Arial;letter-spacing:1.6px;color:var(--violet);margin-bottom:6px}
#intro{padding:32px;background:radial-gradient(ellipse at top right,#ede8ff,transparent 55%),white}
#intro h1{margin-top:12px}
@media(max-width:1100px){.right{padding:20px 16px}.metric{padding:0 12px}.metric span{margin:0 4px}.panel{padding:16px}}
@media(max-width:990px){.metrics{grid-template-columns:1fr 1fr;row-gap:18px}.metric:nth-child(2){border:none}}
@media(max-width:800px){header,article{grid-template-columns:100%}.bar{display:none}strong{height:56px;border:none}section{min-height:0;padding:16px;border:none}.right{padding:16px 10px}.split{grid-template-columns:1.5fr 1fr 1fr;font-size:12px}#intro{padding:18px}.legend{gap:8px}.metric{padding:0 9px}}
</style>
<nav><header><strong><svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="10" fill="#6747ec"/><path d="M5 20L10 12L15 21L21 9L27 19" fill="none" stroke="white" stroke-width="2.8" stroke-linejoin="round" stroke-linecap="round"/></svg>AtomCorrect</strong>
<div class="bar">实验工作台　 /　 站点浓度订正<span>本机运行</span></div></header></nav>
<main><article><section><h2><svg viewBox="0 0 24 24"><path d="M2 7H6M10 7H22M2 17H14M18 17H22"/><circle cx="8" cy="7" r="2.5"/><circle cx="16" cy="17" r="2.5"/></svg>实验设置</h2><form id="setup">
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
<div id="intro" class="panel"><div class="eyebrow">ATOMCORRECT　/　WORKSPACE</div><h1>站点浓度订正</h1>
<p>直接运行合成示例，或导入模拟与观测两份 CSV。污染物名称仅标记结果，不转换单位。日均阈值仅用于分组。</p>
<div class="split"><b>训练 60%</b><b>校准 20%</b><b>测试 20%</b></div>
<small>按时间顺序划分，测试时段位于序列末尾。</small>
<p>运行后可对比误差和相关性，查看逐小时浓度与散点图。示例结果包内含两份可参考的 CSV。</p></div>
<div id="result" hidden>
<div class="row"><div><div class="eyebrow">MODEL EVALUATION</div><h1>订正效果总览</h1></div>
<div><a id="csv" download>测试集 CSV</a><a id="zip" download="AtomCorrect.zip">↓　下载结果 ZIP</a></div></div>
<p id="caption"></p><div class="metrics" id="scores"></div>
<div class="panel"><div class="row"><h3 class="title"><svg viewBox="0 0 24 24"><path d="M2 13H7L10 4L14 20L17 11H22"/></svg>浓度对比 <small>µg/m³</small></h3>
<div class="tabs"><button id="lineTab" class="active">时间序列</button><button id="dotTab">散点图</button></div></div>
<div id="series"><div class="legend"><span><i style="background:#6946f5"></i>订正值</span><span><i style="background:#09aa94"></i>观测值</span><span><i style="background:#ec934a"></i>原始模拟</span><span><i style="background:#e3ddff"></i>预测区间</span><select id="station" aria-label="选择站点"></select></div>
<div id="plot"><canvas id="curve" aria-label="站点时间序列"></canvas><div id="tip" hidden></div></div>
<small id="period"></small></div><img hidden id="scatter" alt="全站散点图">
</div><p id="used"></p>
<small class="foot">指标基于全站独立测试集。误差单位为 µg/m³，MB 为预测值减观测值。关闭服务前请保存结果。</small></div></div></article></main>
<script>
const el=id=>document.getElementById(id), val=id=>el(id).value;
let seriesData=[];
const canvas=el('curve'),tip=el('tip');
function draw(event){
 tip.hidden=true;
 const data=seriesData[val('station')]?.[1],w=canvas.clientWidth,h=canvas.clientHeight;
 if(!data?.length||!w)return;
 const ctx=canvas.getContext('2d'),dpr=devicePixelRatio;
 canvas.width=w*dpr;canvas.height=h*dpr;ctx.scale(dpr,dpr);
 const left=40,right=w-16,bottom=h-32,top=16;
 const start=data[0][0],end=data[data.length-1][0];
 const date=t=>new Date(t).toISOString().slice(0,16).replace('T',' ');
 el('period').textContent=date(start)+' 至 '+date(end)+' UTC　·　'+data.length+' 条　·　预览前 200 站，每站最近 720 条';
 const max=Math.max(1,...data.flatMap(p=>p.slice(1))),min=Math.min(0,...data.flatMap(p=>p.slice(1)));
 const base=10**Math.floor(Math.log10((max-min)/5));
 const step=[1,2,2.5,4,5,10].map(n=>n*base).find(n=>n>=(max-min)/5);
 const hi=Math.ceil(max/step)*step,lo=Math.floor(min/step)*step;
 const X=t=>left+(right-left)*(end===start ? 0.5 : (t-start)/(end-start));
 const Y=v=>bottom-(bottom-top)*(v-lo)/(hi-lo);
 ctx.font='12px Arial';ctx.fillStyle='#74798e';ctx.textAlign='right';
 for(let i=0;i<=Math.round((hi-lo)/step);i++){
 const v=lo+i*step,y=Y(v);
 ctx.fillText(String(+v.toPrecision(5)),left-9,y+4);
 ctx.beginPath();ctx.strokeStyle='#eaebf2';ctx.moveTo(left,y);ctx.lineTo(right,y);ctx.stroke();
 }
 const span=end-start,days=Math.floor(span/86400000);
 const n=span===0?0:Math.min(data.length-1,Math.max(1,Math.floor(w/100)),days>=2?days:Infinity);
 for(let i=0;i<=n;i++){
 const t=start+(end-start)*i/(n||1);
 ctx.textAlign=i===0?'left':i===n?'right':'center';
 ctx.fillText(date(t).slice(span<86400000?11:5,days<2?16:10),X(t),h-8);
 }
 const valid=(p,k)=>Number.isFinite(p[k]);
 function segments(keys,paint){
 let group=[];
 for(const p of data){
 if((group.length&&p[0]-group.at(-1)[0]>3600000)||!keys.every(k=>valid(p,k))){
 if(group.length)paint(group);group=[];
 }
 if(keys.every(k=>valid(p,k)))group.push(p);
 }
 if(group.length)paint(group);
 }
 segments([4,5],g=>{
 ctx.beginPath();for(const p of g)ctx.lineTo(X(p[0]),Y(p[5]));
 for(const p of g.slice().reverse())ctx.lineTo(X(p[0]),Y(p[4]));
 ctx.fillStyle='#6845ff20';ctx.fill();
 });
 const colors=['','#ed954a','#05a58e','#6946f5'];
 ctx.lineJoin='round';
 for(const k of [1,2,3])segments([k],g=>{
 ctx.beginPath();ctx.strokeStyle=colors[k];ctx.lineWidth=k===3?2.5:1.7;
 if(g.length===1)ctx.arc(X(g[0][0]),Y(g[0][k]),1,0,Math.PI*2);
 else for(const p of g)ctx.lineTo(X(p[0]),Y(p[k]));
 ctx.stroke();
 });
 if(event?.type!=='pointermove')return;
 const dist=p=>Math.abs(X(p[0])-event.offsetX);
 const p=data.reduce((a,b)=>dist(a)<dist(b)?a:b),x=X(p[0]);
 ctx.beginPath();ctx.strokeStyle='#87819f';ctx.lineWidth=1;ctx.setLineDash([4,4]);ctx.moveTo(x,top);ctx.lineTo(x,bottom);ctx.stroke();
 ctx.setLineDash([]);
 for(const k of [1,2,3])if(valid(p,k)){
 ctx.beginPath();ctx.arc(x,Y(p[k]),4,0,Math.PI*2);ctx.fillStyle=colors[k];ctx.fill();ctx.strokeStyle='white';ctx.stroke();
 }
 const f=k=>valid(p,k)?p[k].toFixed(2):'缺测';
 tip.textContent=[date(p[0])+' UTC','订正值　'+f(3),'观测值　'+f(2),'原始模拟　'+f(1),'区间　'+f(4)+' – '+f(5)].join(String.fromCharCode(10));
 tip.hidden=false;tip.style.top='14px';tip.style.left=Math.max(0,x+tip.offsetWidth+16>w?x-tip.offsetWidth-12:x+12)+'px';
}
canvas.onpointermove=canvas.onpointerleave=el('station').onchange=draw;
new ResizeObserver(()=>draw()).observe(canvas);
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
 const {path,rows,stations}=await res.json();
 el('scores').replaceChildren();
 const raw=rows.find(r=>r.method==='raw'), corrected=rows.find(r=>r.method==='corrected');
 const fmt=v=>Number.isFinite(v)?v.toFixed(3):'—';
 for(const key of ['rmse','mae','mb','r']){
 const card=document.createElement('div');card.className='metric';
 const name=document.createElement('b');name.textContent=key.toUpperCase();card.append(name);
 const a=raw[key],b=corrected[key],corr=key==='r';
 if(Number.isFinite(a)&&Number.isFinite(b)&&(corr||a!==0)){
 const diff=corr?b-a:100*(Math.abs(b)/Math.abs(a)-1);
 const badge=document.createElement('span');
 badge.className=(corr?diff:-diff)>=0?'good':'bad';
 badge.textContent=(key==='mb'?'|MB| ':'')+(diff>0?'+':'')+diff.toFixed(corr?3:1)+(corr?'':'%');
 card.append(badge);
 }
 for(const [tag,value] of [['div',fmt(b)],['small','原始　'+fmt(a)]]){
 const item=document.createElement(tag);item.textContent=value;card.append(item);
 }
 el('scores').append(card);
 }
 seriesData=stations;
 el('station').replaceChildren(...stations.map(([id],i)=>new Option('站点 '+id,i)));
 chart(false);
 if(!demo&&a===el('sim').files[0]&&b===el('obs').files[0])el('uploads').open=false;
 el('caption').textContent=[demo?'合成示例':'导入数据',cfg.poll,models[cfg.model][0],'附加变量 '+(cfg.features.join('、')||'无'),'有效样本 '+rows[0].n].join(' · ');
 el('used').textContent='本次运行　'+models[cfg.model][0]+'　'+Object.entries(cfg.model_params).map(([k,v])=>models[cfg.model][1][k].label+' '+(typeof v==='boolean'?(v?'是':'否'):v)).join(' · ');
 el('scatter').src=path+'scatter.png';
 el('zip').href=path+'results.zip';el('csv').href=path+'test_predictions.csv';
 el('intro').hidden=true;el('result').hidden=false;draw();el('status').textContent='';
 if(innerWidth<=760)el('result').scrollIntoView();
 }catch(err){el('status').textContent=err.message}
 finally{running=false;refresh()}
};
</script></html>"""


PAGE = PAGE.replace("__MODELS__", json.dumps(MODELS)).replace("__HAS_XGB__", json.dumps(HAS_XGB))


def chart_data(file):
    """Bound the interactive preview without truncating the exported predictions."""
    cols = ["station_id", "time", "sim", "obs", "corrected", "lower", "upper"]
    frame = pd.read_csv(file, usecols=cols, dtype={"station_id": str})
    frame["time"] = pd.to_datetime(frame["time"], utc=True)
    result = []
    for station, group in frame.groupby("station_id", sort=True):
        points = group.sort_values("time")[cols[1:]].tail(720)
        result.append((station, json.loads(points.to_json(orient="values"))))
        if len(result) == 200:
            break
    return result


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
                stations = chart_data(folder / "results" / "test_predictions.csv")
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
        self.send(json.dumps({"path": path, "rows": json.loads(rows), "stations": stations}).encode(), "application/json")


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
