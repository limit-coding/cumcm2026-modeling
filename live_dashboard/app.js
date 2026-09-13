"use strict";
const $ = id => document.getElementById(id);
const colors = ["#19725e", "#6c92b2", "#bc9460", "#9c80a5", "#c3655b", "#789746", "#5979bf", "#b17b99"];
const frozenSnapshot = globalThis.DASHBOARD_SNAPSHOT || null;
let data = null, question = 3, busy = false;
const num = (v, digits = 2) => typeof v === "number" && Number.isFinite(v) ? v.toLocaleString("zh-CN", {minimumFractionDigits: digits, maximumFractionDigits: digits}) : "—";
const esc = v => String(v ?? "—").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const short = name => name.replace(" guarded_all", "").replace(" compact_near", "").replace("（Combo35）", "").replace("07A（实际为07 AB）", "07 AB").replace("01 Baseline", "Baseline").replace("41 Policy B", "Policy B");
const time = value => value ? new Date(value).toLocaleTimeString("zh-CN", {hour12:false}) : "—";
const average = values => values.length ? values.reduce((a,b) => a+b, 0) / values.length : null;
const percentile = (values, p) => values.length ? [...values].sort((a,b)=>a-b)[Math.max(0,Math.ceil(p*values.length)-1)] : null;
const programMean = runs => average(runs.filter(r=>r.passed && Number.isFinite(r.program_seconds) && r.program_seconds>=0).map(r=>r.program_seconds));
function metrics(runs) {
  const good = runs.filter(r=>r.passed && typeof r.mean === "number"), values=good.map(r=>r.mean).sort((a,b)=>a-b), n=values.length;
  return {attempts:runs.length, passed:runs.filter(r=>r.passed).length, failed:runs.filter(r=>!r.passed).length,
    pass_rate:runs.length?runs.filter(r=>r.passed).length/runs.length:null, mean:average(values),
    median:n?(n%2?values[(n-1)/2]:(values[n/2-1]+values[n/2])/2):null, p90:percentile(values,.9)};
}
function selectedRuns(){return data.runs.filter(r=>r.question===question && ($("count").value==="all" || r.count===Number($("count").value)));}
function options(){
  const old=$("count").value, counts=[...new Set(data.runs.filter(r=>r.question===question && r.count!=null).map(r=>r.count))].sort((a,b)=>a-b);
  $("count").innerHTML='<option value="all">全部数量</option>'+counts.map(n=>`<option value="${n}">${n} 个</option>`).join("");
  if(counts.includes(Number(old)))$("count").value=old;
}
function render(){
  if(!data)return;
  const activeLabels=data.status?.active_labels||[], activeCount=activeLabels.length||data.overview.length;
  $("subtitle").textContent=`${data.overview.length} 策略成绩对比 · ${frozenSnapshot?'导出时':'当前'}运行 ${activeCount} 项 · 第三问与第四问`;
  $("subtitle").title=activeLabels.join('、');
  const total=data.runs.length, passed=data.runs.filter(r=>r.passed).length;
  $("total").textContent=num(total,0);$("passrate").textContent=total?num(passed/total*100,1)+"%":"—";
  $("failures").textContent=`通过 ${passed} 局 · 未通过 ${total-passed} 局${data.status?.archived_failed_runs?` · 另有 ${data.status.archived_failed_runs} 条异常已归档，不计入当前统计`:''}`;
  const q3=data.runs.filter(r=>r.question===3).length,q4=total-q3;
  $("breakdown").textContent=`第三问 ${q3} 局 · 第四问 ${q4} 局`;$("q3count").textContent=q3;$("q4count").textContent=q4;
  $("speed").textContent=data.short_hourly?num(data.short_hourly,0)+" 局/h":"—";
  $("rateNote").textContent=`最近 ${data.short_rate_sample??0} 局（含等待） · 近 ${data.rate_sample} 局 ${num(data.hourly,0)} 局/h`;
  $("projection").textContent=data.hourly?"≈ "+num(Math.round(data.hourly*24/10)*10,0)+" 局":"—";
  $("perPolicy").textContent=data.hourly?`按当前 ${activeCount} 项均分约 ${num(data.hourly*24/activeCount,0)} 局/策略（历史速度估计）`:"需要至少 8 局已完成记录";
  const live=data.status||{}, stale=!live.updated || Date.now()-Date.parse(live.updated)>180000;
  $("connection").textContent=stale?"成绩已连接 · 运行状态待确认":live.state==="running"?"成绩已连接 · 测试进行中":"成绩已连接 · 状态："+(live.state||"未知");
  $("checked").textContent="最近检查 "+time(data.checked_at)+" · 每 5 秒更新";
  $("liveStatus").textContent=`后台第 ${live.round??"—"} 轮 · ${live.index?"正在第 "+live.index+" 局":"最近记录 "+(live.last_index??"—")+" 局"}${stale?" · 状态较旧":""}`;
  $("source").textContent="数据源："+data.source+" · Excel 保存于 "+time(data.source_updated);
  $("sourceTime").textContent=(data.workbook_note||"")+" 网页每 5 秒检查；未导出的成绩不会提前计入榜单。";
  const excelOld=Date.now()-Date.parse(data.source_updated)>600000;
  $("notice").hidden=!data.warning&&!excelOld;
  $("notice").textContent=data.warning || (excelOld?"Excel 已超过 10 分钟未更新，以下为最后保存的成绩。采样速度及 24 小时数量按历史记录估算。":"");
  if(frozenSnapshot){
    $("connection").textContent="离线成绩快照";
    $("checked").textContent="快照生成于 "+new Date(data.checked_at).toLocaleString('zh-CN',{hour12:false,timeZone:'Asia/Shanghai'});
    $("liveStatus").textContent=`本快照收录 ${total} 局`;
    $("sourceTime").textContent="此页面包含导出时的完整成绩，可离线筛选对比；不会自动获取之后的新成绩。";
    $("notice").hidden=true;
    $("refresh").textContent="静态快照";$("refresh").disabled=true;
  }
  const filtered=$("count").value!=="all", selected=selectedRuns();
  const matchedOption=$("metric").querySelector('[value="matched_mean"]');matchedOption.disabled=filtered;
  if(filtered && $("metric").value==="matched_mean")$("metric").value="mean";
  const metric=$("metric").value;
  const rows=data.overview.filter(x=>x.question===question).map(x=>{
    const runs=selected.filter(r=>r.name===x.name);
    return {...x,...(filtered?metrics(runs):{}),program_mean:programMean(runs),program_samples:runs.filter(r=>r.passed && Number.isFinite(r.program_seconds)).length};
  });
  rows.sort((a,b)=>(b.pass_rate??-1)-(a.pass_rate??-1)||(a[metric]??Infinity)-(b[metric]??Infinity)||a.name.localeCompare(b.name));
  const baseline=rows.find(r=>r.name.includes("Baseline")), valid=rows.filter(r=>r[metric]!=null), max=Math.max(1,...valid.map(r=>r[metric]));
  const label=$("metric").selectedOptions[0].textContent;
  $("metricTitle").textContent=label;
  $("boardTitle").textContent=(question===3?"第三问":"第四问")+" · "+(filtered?$("count").value+" 个目标":"全部目标数量");
  const common=rows[0]?.common_counts, minimum=rows.length?Math.min(...rows.map(r=>r.min_group_runs||0)):0;
  $("comparison").textContent=metric==="matched_mean"?`全部 ${rows.length} 策略共有数量：${common||"暂无"} · 每策略每组最少 ${minimum} 局；各数量组等权。`:"先按全清率排序，再比较所选耗时；失败局不计入耗时。";
  $("ranking").innerHTML=rows.map((r,i)=>{
    const delta=r[metric]!=null && baseline?.[metric]>0?(r[metric]/baseline[metric]-1)*100:null;
    const deltaText=r===baseline?"基准":delta==null?"—":(delta<0?"快 ":"慢 ")+num(Math.abs(delta),1)+"%";
    return `<tr><td><span class="rank ${i===0&&r[metric]!=null?'first':''}">${r[metric]!=null?i+1:'—'}</span><span class="name">${esc(short(r.name))}</span></td><td><span class="metric">${num(r[metric])}</span><span class="bar"><i style="width:${r[metric]==null?0:r[metric]/max*100}%"></i></span></td><td class="program-time">${num(r.program_mean)}<small>${r.program_samples} 局有计时</small></td><td class="${r.failed?'bad':'good'}">${r.pass_rate==null?'—':num(r.pass_rate*100,1)+'%'}</td><td>${r.attempts}</td><td class="${r.failed?'bad':''}">${r.failed}</td><td>${num(r.p90)}</td><td class="${delta<0?'good':delta>0?'bad':''}">${deltaText}</td></tr>`;
  }).join("");
  const top=rows[0];
  $("reading").textContent=valid.length?`当前指标下 ${short(top.name)} 排在前面。${metric==='matched_mean'?`共同数量组最少 ${minimum} 局，`:`每策略样本为 ${Math.min(...rows.map(r=>r.attempts))}–${Math.max(...rows.map(r=>r.attempts))} 局，`}这是阶段性描述，尚未进行显著性检验。${question===4?'第四问还受定向目标比例影响。':''}`:"当前没有全部策略共同覆盖的数量组，可切换“总体平均耗时”查看原始成绩。";
  $("recent").innerHTML=selected.slice(-12).reverse().map(r=>`<tr><td>#${r.index}</td><td>${esc(short(r.name))}</td><td>${num(r.count,0)}</td><td>${num(r.directional,0)}</td><td><span class="badge ${r.passed?'':'bad'}">${r.passed?'通过':'未通过'}</span></td><td>${r.passed?num(r.mean):'—'}</td><td class="program-time">${num(r.program_seconds)}</td><td>${time(r.finished)}</td></tr>`).join("")||'<tr><td colspan="8" class="empty">暂无符合条件的记录</td></tr>';
  spreadBoard();singleBoard();rawValues();coverage();draw();
}
function spreadGroups(runs){
  const groups=new Map();
  for(const r of runs){
    if(!r.passed || !Number.isFinite(r.mean) || r.mean<0 || !Number.isFinite(r.count) || r.count<=0)continue;
    const key=JSON.stringify([r.count,r.name]);
    if(!groups.has(key))groups.set(key,{count:r.count,name:r.name,values:[]});
    groups.get(key).values.push(r.mean);
  }
  return [...groups.values()].sort((a,b)=>a.count-b.count||a.name.localeCompare(b.name)).map(g=>{
    const n=g.values.length, mean=average(g.values), min=Math.min(...g.values), max=Math.max(...g.values);
    const variance=n>=2?g.values.reduce((s,v)=>s+(v-mean)**2,0)/(n-1):null;
    return {count:g.count,name:g.name,n,mean,min,max,variance,sd:variance==null?null:Math.sqrt(variance),range:n>=2?max-min:null};
  });
}
function spreadBoard(){
  const runs=data.runs.filter(r=>r.question===question);
  const counts=[...new Set(runs.filter(r=>Number.isFinite(r.count)&&r.count>0).map(r=>r.count))].sort((a,b)=>a-b);
  const old=Number($("spreadCount").value);
  $("spreadCount").innerHTML=counts.map(n=>`<option value="${n}">${n} 个</option>`).join('');
  const count=counts.includes(old)?old:counts.includes(10)?10:counts[0];
  $("spreadCount").value=String(count??'');
  const selected=runs.filter(r=>r.count===count), groups=spreadGroups(selected);
  const names=groups.map(g=>g.name), previous=$("spreadStrategy").value;
  $("spreadStrategy").innerHTML='<option value="all">全部策略</option>'+names.map(n=>`<option value="${esc(n)}">${esc(short(n))}</option>`).join('');
  $("spreadStrategy").value=names.includes(previous)?previous:'all';
  const field=$("spreadSort").value;
  if(['sd','range','mean'].includes(field))groups.sort((a,b)=>(a[field]??Infinity)-(b[field]??Infinity)||a.name.localeCompare(b.name));
  $("spreadNote").textContent=`${question===3?'第三问':'第四问'} · ${count??'—'} 个干扰源 · ${groups.length} 种策略 · ${groups.reduce((n,g)=>n+g.n,0)} 局有效成绩`;
  $("spreadRows").innerHTML=groups.map(g=>`<tr><td>${g.count} 个</td><td class="spread-name">${esc(short(g.name))}</td><td>${g.n}${g.n<2?'<small class="sample-note">样本不足</small>':''}</td><td class="observed-range">${num(g.min)} – ${num(g.max)}</td><td class="spread-emphasis">${num(g.range)}</td><td>${num(g.mean)}</td><td class="spread-emphasis">${num(g.sd)}</td><td>${num(g.variance)}</td></tr>`).join('')||'<tr><td colspan="8" class="empty">暂无符合条件的全清成绩</td></tr>';
  const strategy=$("spreadStrategy").value;
  const series=scoreSeries(selected).map((s,i)=>({...s,color:colors[i%colors.length]})).filter(s=>strategy==='all'||s.name===strategy);
  $("spreadLegend").innerHTML=series.map(s=>`<span><i style="background:${s.color}"></i>${esc(short(s.name))}（${s.runs.length} 局）</span>`).join('');
  $("spreadChart").innerHTML=scoreChart(series);
}
function scoreSeries(runs){
  const groups=new Map();
  for(const r of runs){
    if(!r.passed || !Number.isFinite(r.mean) || r.mean<0)continue;
    if(!groups.has(r.name))groups.set(r.name,[]);
    groups.get(r.name).push(r);
  }
  return [...groups].sort((a,b)=>a[0].localeCompare(b[0])).map(([name,items])=>({name,runs:[...items].sort((a,b)=>a.index-b.index)}));
}
function scoreChart(series){
  const values=series.flatMap(s=>s.runs.map(r=>r.mean));
  if(!values.length)return '<p class="empty">暂无有效成绩可绘图</p>';
  const width=1000,height=310,left=74,right=970,top=30,bottom=260;
  const min=Math.min(...values),max=Math.max(...values),pad=Math.max(5,(max-min)*.08);
  const lo=Math.max(0,Math.floor((min-pad)/10)*10),hi=Math.ceil((max+pad)/10)*10;
  const n=Math.max(...series.map(s=>s.runs.length));
  const x=i=>left+(right-left)*i/Math.max(1,n-1), y=v=>bottom-(v-lo)/(hi-lo)*(bottom-top);
  let svg=`<svg viewBox="0 0 ${width} ${height}" role="img" aria-labelledby="scoreChartTitle scoreChartDesc"><title id="scoreChartTitle">同一干扰源数量下，各策略逐局虚拟耗时</title><desc id="scoreChartDesc">横轴为各策略自己的有效样本顺序，纵轴为虚拟秒每源。同序号不是同一随机场景。各策略成绩范围见下方表格。</desc>`;
  for(let i=0;i<=4;i++){
    const value=lo+(hi-lo)*i/4,yy=y(value);
    svg+=`<line class="score-grid" x1="${left}" x2="${right}" y1="${yy}" y2="${yy}"/><text x="${left-12}" y="${yy+4}" text-anchor="end">${num(value,0)}</text>`;
  }
  for(const sample of [...new Set([1,Math.ceil(n/4),Math.ceil(n/2),Math.ceil(n*3/4),n])])svg+=`<text x="${x(sample-1)}" y="${bottom+22}" text-anchor="middle">${sample}</text>`;
  svg+='<text x="74" y="16">虚拟秒 / 源 · 越低越快</text><text x="520" y="302" text-anchor="middle">各策略在该数量下的有效样本顺序（按原始局号）</text>';
  for(const s of series){
    svg+=`<polyline fill="none" stroke="${s.color}" stroke-width="2" stroke-opacity=".8" points="${s.runs.map((r,i)=>`${x(i)},${y(r.mean)}`).join('')}"/>`;
    s.runs.forEach((r,i)=>{svg+=`<circle cx="${x(i)}" cy="${y(r.mean)}" r="3.5" fill="${s.color}"><title>${esc(short(s.name))} · 第 ${i+1} 个有效样本 · 原始局号 #${r.index} · ${num(r.mean)} 虚拟秒/源</title></circle>`;});
  }
  return svg+'</svg>';
}
function singleGroups(runs, mode){
  const groups=new Map();
  for(const run of runs){
    if(!run.passed || !Number.isFinite(run.mean) || run.mean<0 || !Number.isFinite(run.count) || run.count<=0)continue;
    if(!groups.has(run.count))groups.set(run.count,[]);
    groups.get(run.count).push(run);
  }
  return [...groups].sort((a,b)=>a[0]-b[0]).map(([count,items])=>{
    let ordered=[...items].sort((a,b)=>a.mean-b.mean||a.index-b.index);
    if(mode==='best'){
      const seen=new Set();
      ordered=ordered.filter(r=>{if(seen.has(r.name))return false;seen.add(r.name);return true;});
    }
    let rank=0;
    return {count,total:items.length,entries:ordered.map((run,i)=>{
      if(i===0 || run.mean!==ordered[i-1].mean)rank=i+1;
      return {run,rank};
    })};
  });
}
function singleBoard(){
  if(!data)return;
  const mode=$("singleMode").value, limit=$("singleLimit").value;
  const groups=singleGroups(selectedRuns(),mode);
  $("singleNote").textContent=`${question===3?'第三问':'第四问'} · ${groups.length} 个数量组 · ${groups.reduce((n,g)=>n+g.total,0)} 局有效成绩 · ${mode==='best'?'每个 Policy 取最快一局':'所有 Policy 混合排名，同一 Policy 可多次出现'}`;
  $("singleBoards").innerHTML=groups.map(group=>{
    const entries=limit==='all'?group.entries:group.entries.slice(0,Number(limit));
    return `<article class="single-group"><div class="single-head"><h3>${num(group.count,0)} 个目标</h3><span>显示 ${entries.length} / ${group.entries.length} 条${mode==='best'?'最佳成绩':''}</span></div><ol class="single-list">${entries.map(({run:r,rank})=>`<li><span class="single-rank ${rank===1?'winner':''}">${rank}</span><span class="single-times"><strong>${num(r.mean)}</strong><small>秒 / 源</small><span>执行 ${num(r.program_seconds)} 秒</span></span><span class="single-policy" title="${esc(r.name)}">${esc(short(r.name))}</span><small title="完成于 ${esc(r.finished?new Date(r.finished).toLocaleString('zh-CN',{hour12:false}):'未记录')} · 定向 ${num(r.directional,0)} 个 · 整局虚拟总秒 ${num(r.total_seconds)}">#${esc(r.index)}</small></li>`).join('')}</ol></article>`;
  }).join('')||'<p class="empty">当前筛选下没有可上榜的全清成绩</p>';
}
function rawGroups(runs, names, strategy){
  const groups=new Map();
  for(const run of runs){
    if(strategy!=="all" && run.name!==strategy)continue;
    const key=JSON.stringify([run.count,run.name]);
    if(!groups.has(key))groups.set(key,{count:run.count,name:run.name,runs:[]});
    groups.get(key).runs.push(run);
  }
  return [...groups.values()].sort((a,b)=>(a.count??Infinity)-(b.count??Infinity)||names.indexOf(a.name)-names.indexOf(b.name))
    .map(group=>({...group,runs:group.runs.sort((a,b)=>a.index-b.index)}));
}
function rawValues(){
  const names=data.overview.filter(o=>o.question===question).map(o=>o.name);
  const old=$("rawStrategy").value;
  $("rawStrategy").innerHTML='<option value="all">全部策略</option>'+names.map(name=>`<option value="${esc(name)}">${esc(short(name))}</option>`).join('');
  $("rawStrategy").value=names.includes(old)?old:'all';
  const groups=rawGroups(selectedRuns(),names,$("rawStrategy").value);
  const field=$("rawUnit").value, unit=field==='mean'?'秒 / 个目标':'整局虚拟总秒';
  $("rawValuesTitle").textContent=`每局成绩（${unit}）与程序执行秒`;
  $("rawNote").textContent=`${question===3?'第三问':'第四问'} · ${groups.length} 个策略数量组 · ${groups.reduce((n,g)=>n+g.runs.length,0)} 局完整记录 · ${frozenSnapshot?'离线成绩快照':'自动同步 Excel'}`;
  $("rawValues").innerHTML=groups.map(group=>`<tr><td><strong>${group.count==null?'数量未知':num(group.count,0)+' 个'}</strong></td><td class="raw-name">${esc(short(group.name))}</td><td>${group.runs.filter(r=>r.passed).length} / ${group.runs.length}</td><td><div class="raw-chips">${group.runs.map(r=>{
    const value=r[field], available=typeof value==='number'&&Number.isFinite(value);
    const detail=`第 ${r.index} 局 · ${r.finished?new Date(r.finished).toLocaleString('zh-CN',{hour12:false}):'未记录完成时间'} · 全向 ${num(r.omni,0)} / 定向 ${num(r.directional,0)} · 整局虚拟总秒 ${num(r.total_seconds)} · 秒/个 ${num(r.mean)}${r.passed?'':' · 未通过：'+(r.error||r.status||'原因未记录')}`;
    const other=`执行 ${num(r.program_seconds)} 秒`;
    return `<span class="raw-chip ${r.passed?'':'raw-failed'}" title="${esc(detail)}"><small>#${esc(r.index)}</small><b>${available?num(value):'缺失'} <span class="raw-unit">${field==='mean'?'秒/源':'秒/局'}</span></b><span class="raw-secondary">${other}</span>${r.passed?'':'<em>未通过</em>'}</span>`;
  }).join('')}</div></td></tr>`).join('')||'<tr><td colspan="4" class="empty">当前筛选下暂无记录</td></tr>';
}
function coverage(){
  const overview=data.overview.filter(x=>x.question===question), rs=data.runs.filter(r=>r.question===question);
  const counts=[...new Set(rs.filter(r=>r.count!=null).map(r=>r.count))].sort((a,b)=>a-b);
  $("coverage").innerHTML='<table><thead><tr><th>策略 / 目标数</th>'+counts.map(n=>`<th>${n}</th>`).join('')+'</tr></thead><tbody>'+overview.map(o=>'<tr><td>'+esc(short(o.name))+'</td>'+counts.map(n=>{const k=rs.filter(r=>r.name===o.name&&r.count===n&&r.passed).length;return `<td><span class="heat ${k?'':'zero'}">${k}</span></td>`;}).join('')+'</tr>').join('')+'</tbody></table>';
}
function draw(){
  if(!data)return;
  const canvas=$("trend"),w=canvas.clientWidth,h=225,dpr=window.devicePixelRatio||1;
  canvas.width=w*dpr;canvas.height=h*dpr;const ctx=canvas.getContext('2d');ctx.scale(dpr,dpr);
  const names=data.overview.filter(o=>o.question===question).map(o=>o.name), rs=selectedRuns();
  const series=names.map(name=>{let sum=0;return rs.filter(r=>r.name===name&&r.passed&&typeof r.mean==='number').map((r,i)=>{sum+=r.mean;return sum/(i+1);});});
  $("legend").innerHTML=names.map((n,i)=>`<span><i style="background:${colors[i%colors.length]}"></i>${esc(short(n))}</span>`).join('');
  const values=series.flat();if(!values.length){ctx.fillStyle='#6c7976';ctx.fillText('暂无通过记录',30,100);return;}
  let lo=Math.floor(Math.min(...values)/50)*50,hi=Math.ceil(Math.max(...values)/50)*50;if(hi===lo)hi=lo+50;
  const left=51,right=w-24,top=15,bottom=h-30,maxN=Math.max(2,...series.map(s=>s.length));
  ctx.font='10px Segoe UI';ctx.lineWidth=1;
  for(let i=0;i<=4;i++){const y=top+(bottom-top)*i/4;ctx.strokeStyle='#eaf0e7';ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(right,y);ctx.stroke();ctx.fillStyle='#89978e';ctx.textAlign='right';ctx.fillText(Math.round(hi-(hi-lo)*i/4),left-10,y+3);}
  ctx.fillStyle='#89978e';for(const n of [...new Set([1,Math.ceil(maxN/2),maxN])]){ctx.textAlign='center';ctx.fillText(n+' 局',left+(right-left)*(n-1)/(maxN-1),h-9);}
  series.forEach((s,i)=>{ctx.strokeStyle=colors[i%colors.length];ctx.lineWidth=2;ctx.beginPath();s.forEach((v,j)=>{const x=left+(right-left)*j/(maxN-1),y=bottom-(v-lo)/(hi-lo)*(bottom-top);j?ctx.lineTo(x,y):ctx.moveTo(x,y);});ctx.stroke();if(s.length){ctx.fillStyle=colors[i%colors.length];ctx.beginPath();ctx.arc(left+(right-left)*(s.length-1)/(maxN-1),bottom-(s.at(-1)-lo)/(hi-lo)*(bottom-top),3,0,Math.PI*2);ctx.fill();}});
}
async function refresh(){
  if(frozenSnapshot){data=frozenSnapshot;options();render();return;}
  if(busy)return;busy=true;$("refresh").disabled=true;
  try{const response=await fetch('/api/data',{cache:'no-store',signal:AbortSignal.timeout(10000)});const next=await response.json();if(!response.ok)throw new Error(next.error||'暂时无法读取 Excel');data=next;options();render();}
  catch(error){$("connection").textContent="同步暂时中断";$("notice").hidden=false;$("notice").textContent=(data?'保留上次成功读取的成绩。':'')+error.message+'；5 秒后自动重试。';}
  finally{busy=false;$("refresh").disabled=false;}
}
document.querySelectorAll('[data-question]').forEach(b=>b.addEventListener('click',()=>{question=Number(b.dataset.question);document.querySelectorAll('[data-question]').forEach(x=>x.setAttribute('aria-selected',String(x===b)));$("count").value='all';options();render();}));
$("count").addEventListener('change',()=>{$("spreadCount").value=$("count").value==='all'?'10':$("count").value;render();});$("metric").addEventListener('change',render);$("refresh").addEventListener('click',refresh);window.addEventListener('resize',draw);
$("spreadCount").addEventListener('change',spreadBoard);$("spreadSort").addEventListener('change',spreadBoard);$("spreadStrategy").addEventListener('change',spreadBoard);
$("rawStrategy").addEventListener('change',rawValues);$("rawUnit").addEventListener('change',rawValues);
$("singleMode").addEventListener('change',singleBoard);$("singleLimit").addEventListener('change',singleBoard);
refresh();if(!frozenSnapshot)setInterval(refresh,5000);
