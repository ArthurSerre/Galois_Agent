const $=id=>document.getElementById(id);
let selected='',data=null,index=0,polling=false,catalogKey='',renderKey='';
const labels={computed_evidence:'精确计算证据',finite_support:'有限范围支持',counterexample:'找到反例',rational_identity:'有理恒等式通过',identity_rejected:'恒等式未通过',induction_certificate:'归纳证书通过',certificate_rejected:'归纳证书未通过',tool_error:'工具失败',proof_draft:'证明与结论草稿'};
const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
async function request(url,options){const res=await fetch(url,options);const body=await res.json();if(!res.ok)throw new Error(body.error||res.status);return body}
function card(title,text){const div=node('section',undefined,'card');div.append(node('h4',title),node('p',text));return div}
function render(){if(!data)return;const events=data.events;index=Math.max(0,Math.min(index,events.length-1));$('scrubber').max=Math.max(0,events.length-1);$('scrubber').value=index;$('position').textContent=events.length?`${index+1} / ${events.length}`:'0 / 0';$('mode').textContent=`${data.session.mode} · ${data.outcome.status==='running'?'正在运行':'保存记录回放'}`;
 const view=$('event');view.replaceChildren();const row=events[index];if(!row){view.append(node('p','等待首个模型决策与工具结果...'));return}if(row.kind==='planner_error'){view.append(node('h3','模型调用中止'),node('p',row.error));return}
 const a=row.action;view.append(node('span',labels[row.review]||row.review,`badge ${row.review}`),node('h3',a.title),node('p',a.summary,'summary'));
 if(a.claim)view.append(card('当前命题 / 可审查草稿',a.claim));
 view.append(card('实际调用',`${a.tool}(${JSON.stringify(row.arguments)})`));const ev=node('section',undefined,'card');ev.append(node('h4','程序返回的证据'));const box=node('div',undefined,'evidence');box.append(node('pre',JSON.stringify(row.observation,null,2)));ev.append(box);view.append(ev,card('下一步与修订方向',a.next_step),card('引用的既有证据',a.evidence.length?a.evidence.map(v=>`事件 #${v}`).join(' / '):'本轮未引用既有事件'));
 const detail=node('details');detail.append(node('summary','查看事件指纹与关联'),node('pre',`事件 #${row.id}\n分支 ${a.branch}\n父分支 ${a.parent}\nSHA-256 ${row.hash}`));view.append(detail);
 const branches=new Map;for(const r of events){if(r.action&&!branches.has(r.action.branch))branches.set(r.action.branch,r)}const map=$('branches');map.replaceChildren();for(const [id,r]of branches){const b=node('button',undefined,`branch ${id===a.branch?'active':''}`);b.append(node('span',r.action.title),node('small',`${r.action.parent} → ${id}`));b.onclick=()=>{index=events.indexOf(r);$('follow').checked=false;render()};map.append(b)}
}
async function refresh(){
 if(polling)return;
 polling=true;
 try{
  const result=await request('/api/runs');
  const old=$('runs').value;
  const nextCatalog=JSON.stringify(result.runs.map(r=>[r.id,r.mode]));
  if(nextCatalog!==catalogKey){
   $('runs').replaceChildren();
   for(const r of result.runs){const option=node('option',`${r.id} · ${r.mode}`);option.value=r.id;$('runs').append(option)}
   catalogKey=nextCatalog;
  }
  selected=selected||old;
  if(!result.runs.some(r=>r.id===selected))selected=(result.runs.find(r=>r.id==='galois-advanced')||result.runs.find(r=>r.id==='galois-final')||result.runs.find(r=>r.id==='galois-initial'))?.id||result.runs[0]?.id||'';
  $('runs').value=selected;
  if(selected&&result.runs.some(r=>r.id===selected)){
   data=await request('/api/run/'+encodeURIComponent(selected));
   const nextRender=selected+':'+(data.events.at(-1)?.hash||'empty')+':'+data.outcome.status;
   if(nextRender!==renderKey){
    if($('follow').checked)index=data.events.length-1;
    render();renderKey=nextRender;
   }
  }
  $('start').disabled=result.job.running;
  if(result.job.error)$('notice').textContent=result.job.error;
  else if(result.job.running)$('notice').textContent='模型正在决定下一步。新事件会自动出现在时间轴中。';
  else $('notice').textContent='';
 }catch(e){$('notice').textContent=e.message}finally{polling=false}
}
$('runs').onchange=()=>{selected=$('runs').value;index=0;$('follow').checked=false;refresh()};$('prev').onclick=()=>{index--;$('follow').checked=false;render()};$('next').onclick=()=>{index++;$('follow').checked=false;render()};$('scrubber').oninput=()=>{index=Number($('scrubber').value);$('follow').checked=false;render()};$('follow').onchange=()=>{if($('follow').checked&&data){index=data.events.length-1;render()}};
$('start').onclick=async()=>{try{$('start').disabled=true;const result=await request('/api/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({problem:$('problem').value,steps:Number($('steps').value)})});selected=result.run;index=0;data=null;$('follow').checked=true;$('event').replaceChildren(node('p','正在启动模型...'));$('notice').textContent='已启动新研究，等待真实计算。';}catch(e){$('notice').textContent=e.message;$('start').disabled=false}await refresh()};refresh();setInterval(refresh,3000);
