"""Portable offline evaluator replay. Truth is intentionally labelled and optional."""
import json
from pathlib import Path


def write_report(path, scenario, actions, summary, *, problem=3, directions=None):
    if problem not in (3, 4):
        raise ValueError('problem must be 3 or 4')
    scenario_data = scenario.to_dict()
    if directions is not None:
        scenario_data['directions_rad'] = directions
    data = json.dumps(dict(scenario=scenario_data, actions=actions, summary=summary),
                      ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    html = '''<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__LABEL__自建模拟器 · 运行回放</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101b29;color:#eaf1f9;font:15px system-ui,-apple-system,sans-serif}
main{max-width:1240px;margin:auto;padding:30px}h1{font-size:26px;margin:8px 0 12px}p{color:#a9bfd0;line-height:1.65}
.tag{color:#60d9bb;font-size:13px;letter-spacing:1px}.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:24px 0}
.metric,.panel{border:1px solid #344353;border-radius:12px;background:#152334;padding:16px}.metric b{font-size:26px;display:block;margin-top:8px}
.layout{display:grid;grid-template-columns:minmax(400px,2fr) minmax(280px,1fr);gap:18px}canvas{width:100%;display:block;background:#111e2d;border-radius:10px}
input[type=range]{width:100%;accent-color:#60d9bb}button{border:0;border-radius:6px;padding:8px 16px;background:#60d9bb;color:#10212a;font-weight:650;cursor:pointer}
label{display:inline-block;margin:10px 14px 8px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;line-height:1.7;color:#c7dbea}
.legend{font-size:13px;color:#a9bfd0}table{width:100%;border-collapse:collapse}td{padding:8px 0;border-bottom:1px solid #344353}td:last-child{text-align:right}
@media(max-width:800px){main{padding:16px}.layout{grid-template-columns:1fr}.metrics{grid-template-columns:repeat(2,1fr)}}
</style><main><div class="tag">SYNTHETIC Q__NUMBER__ SIMULATOR / 离线评估</div>
<h1>__LABEL__自建模拟器 · 运行回放</h1>
<p>场景与误差由本地模型生成。真实坐标只用于评估，搜索策略只接收四个公开接口的响应。本页结果不是官方演练或正式测试结果。</p>
<div class="metrics" id="metrics"></div><div class="layout"><section class="panel">
<canvas id="map" width="1000" height="1000"></canvas>
<label><input type="checkbox" id="truth" checked>显示目标真值（仅评估）</label>
<label><input type="checkbox" id="signal">显示当前频道接收范围</label>
<input type="range" id="step" min="0" value="0"><button id="play">播放</button> <span id="stepLabel"></span>
<p class="legend">虚线圆：目标区域半径 1800 m · 青色：已走路径 · 白点：机器狗 · 橙色：未清除目标 · 绿色：已清除目标</p>
</section><aside class="panel"><h2>当前动作</h2><pre id="action"></pre><h2>完整任务耗时</h2><table id="costs"></table>
<h2>场景与核验</h2><pre id="details"></pre></aside></div></main>
<script id="data" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent),A=D.actions,S=D.summary;
const $=id=>document.getElementById(id),c=$('map'),ctx=c.getContext('2d');
const totals=S.evaluation||S, pub=S.public_metrics||{};
[['清除数量',`${totals.cleared_count} / ${totals.total_targets}`],['虚拟总耗时',`${totals.virtual_time_s.toFixed(2)} s`],
 ['平均定位清除',totals.average_clear_time_s==null?'未定义':`${totals.average_clear_time_s.toFixed(2)} s`],['失败清除次数',`${pub.failed_clear_count??'—'}`]]
.forEach(([label,value])=>{let div=document.createElement('div');div.className='metric';div.textContent=label;let b=document.createElement('b');b.textContent=value;div.append(b);$('metrics').append(div)});
const names={move:'移动',switch:'频道切换',measure:'检测',optical:'光学定位',laser:'激光清除'};
for(const [key,value] of Object.entries(totals.cost_seconds)){let tr=document.createElement('tr');for(const text of [names[key],value.toFixed(2)+' s']){let td=document.createElement('td');td.textContent=text;tr.append(td)}$('costs').append(tr)}
$('details').textContent=`种子：${D.scenario.seed}\n布局：${D.scenario.layout}\n误差模型：${D.scenario.error_model}\n结束原因：${totals.end_reason}\n公开记录核验：${pub.integrity_ok===true?'通过':'未核验或存在问题'}\n与真值计账一致：${S.verification?.matches_truth_accounting===true?'是':'未核验'}\n策略：${S.policy||'外部 HTTP 策略'}`;
$('step').max=Math.max(0,A.length-1);$('step').disabled=A.length===0;$('play').disabled=A.length===0;let timer=null;
const bound=Math.max(2100,...A.flatMap(a=>a.to_position.map(v=>Math.abs(v)+200)));
const scale=440/bound,P=(x,y)=>[500+x*scale,500-y*scale];
function circle(x,y,r,color,fill=false){const p=P(x,y);ctx.beginPath();ctx.arc(...p,r*scale,0,Math.PI*2);ctx.strokeStyle=color;ctx.fillStyle=color;fill?ctx.fill():ctx.stroke()}
function draw(){let i=Number($('step').value),a=A[i];ctx.clearRect(0,0,1000,1000);ctx.lineWidth=1;ctx.strokeStyle='#293b4e';
 for(let k=-1800;k<=1800;k+=600){ctx.beginPath();ctx.moveTo(...P(k,-1800));ctx.lineTo(...P(k,1800));ctx.stroke();ctx.beginPath();ctx.moveTo(...P(-1800,k));ctx.lineTo(...P(1800,k));ctx.stroke()}
 ctx.setLineDash([9,8]);ctx.lineWidth=2;circle(0,0,1800,'#7890a6');ctx.setLineDash([]);
 const cleared=new Set(A.slice(0,i+1).filter(e=>e.response.clear_result==='success').map(e=>e.request.channel));
 if($('truth').checked){for(const t of D.scenario.targets){const color=cleared.has(t.channel)?'#60d9bb':'#ffb46a';
 if($('signal').checked&&a&&a.request.channel===t.channel&&!cleared.has(t.channel)){ctx.globalAlpha=.12;
 const beam=D.scenario.directions_rad?.[t.channel];
 if(beam==null){circle(t.x,t.y,t.radius,color,true)}else{const p=P(t.x,t.y);ctx.beginPath();ctx.moveTo(...p);ctx.arc(...p,t.radius*scale,-beam-Math.PI/2,-beam+Math.PI/2);ctx.closePath();ctx.fillStyle=color;ctx.fill()}
 ctx.globalAlpha=1}
 circle(t.x,t.y,30,color,true);const p=P(t.x,t.y);ctx.fillStyle=color;ctx.font='20px system-ui';ctx.fillText(t.channel,p[0]+10,p[1]-10)}}
 ctx.strokeStyle='#60d9bb';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(...P(0,0));for(const e of A.slice(0,i+1)){ctx.lineTo(...P(...e.to_position))}ctx.stroke();
 if(a){circle(...a.to_position,28,'#ffffff',true);if(a.response.measure_result==='direction'){let t=a.response.svd_deg*Math.PI/180;ctx.strokeStyle='#92b6ff';ctx.setLineDash([8,5]);ctx.beginPath();ctx.moveTo(...P(...a.to_position));ctx.lineTo(...P(a.to_position[0]+1500*Math.cos(t),a.to_position[1]+1500*Math.sin(t)));ctx.stroke();ctx.setLineDash([])}
 const details={动作序号:a.action_index,接口:a.path,位置:a.to_position,频道:a.request.channel,反馈:a.response,本步耗时_秒:Object.fromEntries(Object.entries(a.cost_us).map(([k,v])=>[names[k],v/1e6]))};
 if($('truth').checked)details.评估真值=a.truth;$('action').textContent=JSON.stringify(details,null,2)}
 $('stepLabel').textContent=A.length?`${i+1} / ${A.length}`:'没有已执行动作';}
$('step').oninput=draw;$('truth').onchange=draw;$('signal').onchange=draw;
$('play').onclick=()=>{if(timer){clearInterval(timer);timer=null;$('play').textContent='播放'}else{if(+$('step').value>=A.length-1)$('step').value=0;timer=setInterval(()=>{if(+$('step').value>=A.length-1){clearInterval(timer);timer=null;$('play').textContent='播放';return}$('step').value=+$('step').value+1;draw()},100);$('play').textContent='暂停'}};
$('step').value=Math.max(0,A.length-1);draw();
</script></html>'''
    html = html.replace('__LABEL__', '第三问' if problem == 3 else '第四问').replace('__NUMBER__', str(problem))
    Path(path).write_text(html.replace("__DATA__", data), encoding="utf-8")
