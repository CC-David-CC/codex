'use strict';
const $=id=>document.getElementById(id);
const E=DATA.examples, profiles=[...DATA.profiles,...PRACTICE.profiles];
const P=new Map(profiles.map(p=>[p.id,p]));
const workshopOptions=PRACTICE.profiles.map(p=>({name:p.app,id:p.id,title:p.title,version:p.release}));
const apps=[...new Set(E.map(x=>x.name))].sort(), samples=new Map(E.map(x=>[x.id,x]));
const h=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=x=>Number(x).toLocaleString('en-US');
const sum=(a,fn)=>a.reduce((s,v)=>s+fn(v),0);
const tabs={examples:['gallery','Examples'],prefills:['layers','Prefills'],results:['pulse','Test results'],...(DATA.admin?{manage:['gear','Manage']}:{})};
const titles={
 examples:['Examples & prefills','Explore a task, copy the prompt and check what the finished file should contain.'],
 prefills:['Instruction prefills','Read the exact guide for each task and see which instructions the model reused.'],
 results:['Test results','Compare editor tests, live KSU model checks and local GPU restores.'],
 manage:['Manage defaults','Choose which public guide to use for each app in your local profile.']
};
const key='ksu-examples-v1.'+(DATA.admin?'local':'public');
function read(){try{return JSON.parse(localStorage.getItem(key))||{}}catch{return {}}}
const state=read(),prefs=state.prefs||{},marks=new Set(Array.isArray(state.saved)?state.saved:[]);
let page=null,filter='All',layout=state.layout==='list'?'list':'grid',sortby='default',reverse=false;
let lastFocus=null,timer=null,current=null,activeTab='task';
function persist(){try{localStorage.setItem(key,JSON.stringify({prefs,saved:[...marks],layout}));return true}catch{toast('Storage is unavailable. Export choices to keep them.');return false}}
function toast(s){
 clearTimeout(timer);const n=$('notice');($('detail').open?$('detail'):document.body).append(n);
 n.textContent=s;timer=setTimeout(()=>{n.textContent='';document.body.append(n)},3200)
}
function btn(txt,key,action,sty='',id=''){return '<button class="btn '+sty+'" data-action="'+action+'" data-id="'+id+'">'+(key?icon(key,16):'')+h(txt)+'</button>'}
function control(title,key,action,id='',on){return '<button class="icon" title="'+h(title)+'" aria-label="'+h(title)+'" data-action="'+action+'" data-id="'+id+'" '+(on===undefined?'':'aria-pressed="'+on+'"')+'>'+icon(key,17)+'</button>'}
function download(txt,file,sty='',key='download'){return '<a href="'+h(file)+'" download class="btn '+sty+'">'+icon(key,16)+h(txt)+'</a>'}
const tag=(s,sty='')=>'<span class="tag '+sty+'">'+h(s)+'</span>';
const stat=(n,s)=>'<div class="metric"><strong>'+h(n)+'</strong><small>'+h(s)+'</small></div>';
const block=(s,t)=>'<div class="panel pad"><h3>'+h(s)+'</h3><p>'+h(t)+'</p></div>';
const dl=rows=>'<dl>'+rows.map(([a,b])=>'<dt>'+h(a)+'</dt><dd>'+h(b)+'</dd>').join('')+'</dl>';
const pct=(n,total)=>total?(100*n/total).toFixed(1)+'%':'—';
const meter=(n,total)=>'<div class="progress" aria-hidden="true"><i style="width:'+pct(n,total)+'"></i></div>';
const table=(headers,body)=>'<div class="panel scroller"><table><thead><tr>'+headers.map(t=>'<th scope="col">'+t+'</th>').join('')+'</tr></thead><tbody>'+body+'</tbody></table></div>';
const label=(x,name)=>'<button class="strong" data-action="show" data-id="'+x.id+'">'+h(name||x.title)+'</button>';
const badge=x=>'<span class="meta">'+h(x.name)+' <span class="version">'+h(x.version)+'</span></span>';
const passes=x=>x.linked?.passed===true&&x.background?.passed===true;
function profile(x){return P.get(x.profile)}
function recall(p){return p.live?.first.matched && p.live.next.matched}
const data=DATA.profiles.filter(p=>p.live);
const restored=DATA.profiles.filter(p=>p.local?.restart.every(x=>x.action==='restored'&&x.cached===x.restored));
function nav(){
 $('nav').innerHTML=Object.entries(tabs).map(([k,[s,t]])=>'<a href="#'+k+'" '+(k===page?'aria-current="page"':'')+'>'+icon(s,17)+t+'</a>').join('');
 const [t,b]=titles[page];document.title=t+' · KSU QCodex';
 $('head').innerHTML='<div><h1>'+t+'</h1><p>'+b+'</p></div>'+(page==='examples'?'<div class="counts">'+[[apps.length,'Apps'],[E.length,'Projects'],[PRACTICE.workshops.length,'Workshops']].map(([n,s])=>'<div class="count"><strong>'+n+'</strong>'+s+'</div>').join('')+'</div>':page==='prefills'?download('All guides','Guides.zip'):page==='results'?download('Test records','records.json'):btn('Export profile','download','export','dark'));
 $('filters').hidden=!['examples','prefills'].includes(page);
 $('layout').hidden=page!=='examples';
 $('layout').innerHTML=control('Grid layout','gallery','grid','',layout==='grid')+control('List layout','list','list','',layout==='list');
 chips()
}
function chips(){
 const names=page==='prefills'?['All','Workshops','Needs review','Reuse measured','Local restore']:['All','Workshops',...new Set(E.map(x=>x.group)),'Saved'];
 $('chips').innerHTML=names.map(s=>'<button class="chip" data-action="filter" data-id="'+h(s)+'" aria-pressed="'+(filter===s)+'">'+h(s)+(s==='Saved'?'<span>'+marks.size+'</span>':'')+'</button>').join('')
}
function filtered(){
 const q=$('query').value.trim().toLowerCase().split(/\s+/).filter(Boolean);
 const found=E.filter(x=>{
  let p=profile(x);
  if($('app').value && $('app').value!==x.name)return false;
  if(filter==='Needs review'?(recall(p)&&passes(x)):filter==='Reuse measured'?!p.live?.next.cached:filter==='Local restore'?!restored.includes(p):filter==='Saved'?!marks.has(x.id):filter!=='All'&&filter!==x.group)return false;
  const text=[x.name,x.title,x.group,x.version,x.level,x.prompt,x.expected,x.source,...x.outputs,p.title,p.id,p.guide].join(' ').toLowerCase();
  return q.every(a=>text.includes(a))
 });
 if(sortby!=='default'){
  const key=x=>({app:x.name,task:x.title,usage:profile(x).live?.next.cached||0,bytes:profile(x).bytes,version:x.version})[sortby];
  found.sort((a,b)=>String(key(a)).localeCompare(String(key(b)),undefined,{numeric:true})*(reverse?-1:1))
 }
 return found
}
function saved(x){let on=marks.has(x.id),t=(on?'Unsave ':'Save ')+x.title;return '<button class="icon quick" title="'+h(t)+'" aria-label="'+h(t)+'" data-action="mark" data-id="'+x.id+'" aria-pressed="'+on+'">'+icon('star',17)+'</button>'}
function card(x){
 const output=x.outputs.join(' · ');
 return '<article class="card">'+sample(x)+saved(x)+'<div class="copy">'+badge(x)+'<button class="tap" data-action="show" data-id="'+x.id+'">'+h(x.title)+'</button><p>'+h(x.expected)+'</p></div><div class="bottom"><div class="meta">'+tag(passes(x)?'Desktop tested':'Needs review',passes(x)?'':'warn')+'<span class="sub" title="'+h(output)+'">· '+h(x.level)+'</span></div>'+control('Copy prompt for '+x.title,'copy','copyPrompt',x.id)+'</div></article>'
}
function order(k,s){return '<button data-action="order" data-id="'+k+'">'+s+icon('swap',13)+(sortby===k?(reverse?' ↓':' ↑'):'')+'</button>'}
function listView(a){return table([order('task','Example'),order('app','App'),'Desktop','Browser tools','Output files',''],a.map(x=>'<tr><td>'+label(x)+'</td><td>'+badge(x)+'</td><td>'+tag(passes(x)?'Both modes':'Needs review',passes(x)?'':'warn')+'</td><td>'+h(x.browser.status)+'<div class="small">'+(x.browser.tools??'—')+'</div></td><td>'+x.outputs.map(h).join('<br/>')+'</td><td>'+control('Copy prompt for '+x.title,'copy','copyPrompt',x.id)+'</td></tr>').join(''))}
function guides(a){
 return '<div class="intro row"><div><h3>Public instructions, private work</h3><p>Guide text is ready to use. The KSU figures show reuse during a single conversation. Cross-account reuse has only been tested locally.</p></div>'+btn('How it works','help','help')+'</div>'+table([order('task','Workflow'),order('app','App'),order('bytes','Guide size'),order('usage','KSU cached input'),'Recall','Local GPU',''],a.map(x=>{
  const p=profile(x),q=p.live?.next;
  return '<tr><td>'+label(x,p.title==='Getting started'?x.title:p.title)+'<div class="small mono">'+h(p.id)+'</div></td><td>'+badge(x)+'</td><td>'+num(p.bytes)+' B<div class="small mono">'+p.sha256.slice(0,9)+'</div></td><td>'+(q?num(q.cached)+' / '+num(q.input)+meter(q.cached,q.input):'Unmeasured')+'</td><td>'+(p.live?recall(p)?tag('2 of 2'):tag(p.retry?'Passed retry':'Review','warn'):tag('No test','dim'))+'</td><td>'+(restored.includes(p)?tag('Restored'):tag('No test','dim'))+'</td><td>'+control('Copy guide for '+x.title,'copy','copyGuide',x.id)+'</td></tr>'
 }).join(''))
}
function draw(){
 let html;
 if(page==='results')html=results();
 else if(page==='manage')html=manage();
 else{
  const a=filtered(),extras=workshopList();
  html=!a.length?extras||'<div class="empty"><h2>'+(filter==='Saved'&&!marks.size?'No saved examples yet':'No matches')+'</h2><p>'+(filter==='Saved'&&!marks.size?'Use the star on an example to save it on this device.':'Try an app name, a file extension or a different filter.')+'</p>'+btn('Show all examples','','clear','dark')+'</div>':page==='prefills'?guides(a):layout==='list'?listView(a):'<div class="grid">'+a.map(card).join('')+'</div>';
  if(a.length)html=$('query').value.trim()?extras+html:html+extras;
 }
 $('area').innerHTML=html;
 for(const t of $('area').querySelectorAll('table')){
  const headers=Array.from(t.querySelectorAll('th'),th=>th.textContent.replace(/[↓↑]/g,'').trim());
  for(const r of t.querySelectorAll('tbody tr'))Array.from(r.children).forEach((cell,i)=>cell.dataset.label=headers[i])
 }
}
function results(){
 const next=data.map(p=>p.live.next),cas=DATA.scope;
 const hits=sum(next,q=>q.cached),input=sum(next,q=>q.input),prep=restored.length;
 const editCases=E.flatMap(x=>x.edits||[]);const passed=editCases.filter(v=>v.passAll).length;
 return '<section class="panel pad"><h2>Ubuntu editing</h2><p>Scripted QCodex calls created, saved and checked files. Each workflow ran with a linked editor and in the background.</p><div class="statline">'+stat(E.filter(passes).length+' / '+E.length,'Workflows in both modes')+stat(apps.length,'Applications')+stat(passed+' / '+editCases.length,'Live model edits on Studio projects')+'</div><p>Live model edits were tested separately. A guide recall test measures whether the model read instructions. It does not test an edit.</p></section>'+
 '<section class="panel pad"><h2>KSU model checks</h2><p>Qwen4 on llm-49 · GPU · separate conversation per guide · '+h(DATA.time.slice(0,10))+'</p><div class="statline">'+stat(data.filter(p=>p.live.first.matched).length+' / '+data.length,'First filename correct')+stat(next.filter(q=>q.matched).length+' / '+next.length,'Rename correct on first try')+stat(num(hits)+' / '+num(input),'Follow-up input tokens reused')+stat(pct(hits,input),'Reuse across follow-up input')+'</div><p>Each test asks for the first output filename and then asks for a new name with the same extension. Cached input includes shared conversation text. These figures come from the service’s usage receipts.</p><div class="wrap">'+data.filter(p=>!recall(p)).map(p=>btn(p.app+(p.retry?.next.matched?' passed on retry':' needs review'),'pulse','evidence','',p.id)).join('')+'</div></section>'+
 '<div class="row pad"><div><h2>When did KSU reuse input?</h2><p>One account, one model, the same four public examples. Each row is a separate request.</p></div></div>'+
 table(['Request','Input','Reused','Evaluated','Reused share'],cas.map(c=>'<tr><td>'+h(({initial:'First request',continuation:'Next turn',fork:'Immediate fork',new:'Unrelated thread',return:'Return after switching threads'})[c.case])+'</td><td>'+num(c.input)+'</td><td>'+num(c.reused)+'</td><td>'+num(c.receipt.evaluated)+'</td><td>'+pct(c.reused,c.input)+meter(c.reused,c.input)+'</td></tr>').join(''))+
 '<section class="panel pad"><h2>Local checkpoint test</h2><p>RTX 3070 · MiniCPM5 2B · private offline test server · two synthetic accounts</p><div class="statline">'+stat(prep,'Public guides saved')+stat(sum(restored,p=>p.local.restart.length),'Restores after restart')+stat(0,'Repeated prefills after restart')+'</div><p>Only the approved public text was saved. Each continuation ran in a cleared slot and used the same saved prefix. The test checked the token counts before and after a server restart. KSU cross-account reuse is unverified.</p></section>'+
 '<section class="pad panel"><h2>Instruction budgets</h2><p>Proposed ceilings reserve room for the actual task. Tool descriptions, files, requests and replies also use the context window. Use smaller guides when possible.</p></section>'+
 table(['Client','Maximum context','Automatic compaction','Proposed guide ceiling','Work before compaction'],Object.entries(DATA.limits).map(([k,[window,trigger,cap]])=>'<tr><td>'+h(k)+'</td><td>'+num(window)+'</td><td>'+num(trigger)+'</td><td>'+num(cap)+'</td><td>'+num(trigger-cap)+'</td></tr>').join(''))
}
const optionsFor=name=>[...E,...workshopOptions].filter(x=>x.name===name);
function choice(name){
 const k=prefs[name];return k==='off'||optionsFor(name).some(x=>x.id===k)?k:optionsFor(name)[0].id
}
function manage(){
 return '<div class="intro row"><div><h3>Local profile</h3><p>Save choices in this browser. Export them to use with the local launcher. Changing a choice here leaves the live KSU service unchanged.</p></div>'+btn('Reset choices','','reset')+'</div><div class="manager">'+apps.map(name=>{
  const sel=choice(name),opts=optionsFor(name);
  return '<article class="panel pad"><div class="row"><label for="pref-'+name+'">'+h(name)+'</label>'+tag(sel==='off'?'Off':'Guide selected',sel==='off'?'dim':'')+'</div><select id="pref-'+name+'" data-pref="'+name+'"><option value="off" '+(sel==='off'?'selected':'')+'>No guide</option>'+opts.map(x=>'<option value="'+x.id+'" '+(sel===x.id?'selected':'')+'>'+h(x.title)+' · '+h(x.version)+'</option>').join('')+'</select><div class="row" style="margin-top:14px"><span class="small">'+(sel==='off'?'Use only the task request':h(P.get(sel).id))+'</span>'+(sel==='off'?'':'<button class="minor" data-action="guide" data-id="'+sel+'">Read guide</button>')+'</div></article>'
 }).join('')+'</div>'+pairedStatus()
}
function saveText(name,text,type='text/plain'){
 const blob=new Blob([text],{type}), link=document.createElement('a');
 link.href=URL.createObjectURL(blob);link.download=name;
 link.click();setTimeout(()=>URL.revokeObjectURL(link.href),30000);
}
document.addEventListener('click',ev=>{
 const link=ev.target.closest('a[download]');if(!link)return;
 const path=link.getAttribute('href');
 if(path==='records.json'){ev.preventDefault();saveText('records.json',RECORDS,'application/json');return}
 const found=profiles.find(p=>path==='guides/'+p.id+'.txt');
 if(found){ev.preventDefault();saveText(found.id+'.txt',found.guide)}
});
function exportFile(name,obj){
 const blob=new Blob([JSON.stringify(obj,null,2)+'\n'],{type:'application/json'}),link=document.createElement('a');
 link.href=URL.createObjectURL(blob);link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),15000)
}
function profileExport(){
 const selection={};
 for(const name of apps){let id=choice(name);const p=P.get(id);selection[name]=p?{id,release:p.release,sha256:p.sha256}:null}
 exportFile('qcodex-guides.json',{schema:1,selection})
}
function toolResults(x){
 const p=profile(x);
 const editors=['linked','background'].map(mode=>{
  const r=x[mode];if(!r)return '';
  return '<div class="panel"><div class="row"><strong>'+(mode==='linked'?'Linked editor':'Background')+'</strong>'+tag(r.passed?'Passed':'Review',r.passed?'':'warn')+'</div>'+
   (r.names?dl([['Successful calls',r.accepted],['Expected refusals',r.expected],['Menu entries',r.tools],['Time',r.seconds+' s']]):dl([['Build steps',r.commands.length]]))+
   '<details><summary>Tools and commands</summary><div class="wrap">'+[...new Set(r.names||r.commands)].map(s=>'<span class="pill mono">'+h(s)+'</span>').join('')+'</div></details></div>'
 }).join('');
 return '<h3>Scripted desktop editing</h3><p>Ubuntu · '+h(x.name)+' '+h(x.version)+' · new workspace per run</p>'+editors+
 '<h3>Browser QCodex</h3><p>'+h(x.browser.status)+' · '+(x.browser.tools===undefined?'No verified tool count':h(x.browser.tools)+' browser tools')+'. Browser availability is tracked separately from the desktop tests.</p>'+
 (x.edits?.length?'<h3>Live model edits</h3><p>Qwen4 via KSU. Each saved design was opened again and measured independently.</p>'+x.edits.map(y=>'<div class="panel"><div class="row"><strong>'+h(y.mode==='linked'?'Linked':'Background')+'</strong>'+tag(y.passAll?'Verified':'Review',y.passAll?'':'warn')+'</div>'+dl([['Solid bodies',y.bodyCount],['Total volume',num(y.volumeMM3)+' mm³'],['Time',y.duration+' s']])+'</div>').join(''):'<div class="note">This guide has a scripted editing result. No live model editing result is attached to this example.</div>')+
 '<h3>Guide recall on KSU</h3>'+(!p.live?'<p>Not tested.</p>':[p.live,p.retry].filter(Boolean).map((v,j)=>'<div class="panel"><div class="row"><strong>'+(j?'Retry':'First run')+'</strong>'+tag(recall({live:v})?'2 of 2':'1 of 2',recall({live:v})?'':'warn')+'</div><p class="small">'+h(v.model)+'</p>'+[v.first,v.next].map((s,i)=>'<p>'+h(s.question)+'</p>'+dl([['Expected',s.expected],['Exact match',s.matched?'Yes':'No'],['Reused input',s.cached+' of '+s.input],['Usage reconciled',s.reconciled?'Yes':'Unverified']])).join('')+'</div>').join(''))+
 (p.local?'<h3>Saved prefix on the local GPU</h3><p>MiniCPM5 · two synthetic accounts after restart</p>'+dl(p.local.restart.map((q,i)=>['Continuation '+(i+1),q.cached+' reused · '+q.evaluated+' new'])):'')
}
function content(x,k){
 const p=profile(x);
 if(k==='evidence')return toolResults(x);
 if(k==='guide')return '<div class="row"><h3>'+h(p.title)+'</h3>'+tag('Desktop instructions')+'</div><p>Example tested with '+h(p.app)+' '+h(p.release)+' on '+h(p.platform)+'. Check the editor version before you start.</p><div class="wrap">'+btn('Copy desktop text','copy','copyGuide','dark',x.id)+download('Download original guide','guides/'+p.id+'.txt')+'</div>'+
 '<pre id="instructions">'+h(nativeText(p))+'</pre>'+nativeExtra(x,p)+'<p class="small">The guide is a public starting point. Your own files and questions belong in the private conversation that follows.</p>'+
 (p.live?'<div class="panel"><h3>Last KSU follow-up</h3>'+dl([['Model',p.live.model],['Input tokens',num(p.live.next.input)],['Reused tokens',num(p.live.next.cached)],['New tokens',num(p.live.next.evaluated)],['Test date',p.live.next.time.slice(0,10)]])+'<button class="under" data-action="tab" data-id="evidence">See both turns and retries</button></div>':'')+
 '<h3>Original guide identity</h3>'+dl([['Guide ID',p.id],['UTF-8 bytes',num(p.bytes)]])+'<p class="small">SHA-256</p><pre>'+h(p.sha256)+'</pre>'+
 (DATA.admin?btn(choice(x.name)===x.id?'Selected for this app':'Set as my default','gear','choose','',x.id):'');
 return sample(x)+'<div class="row" style="margin-top:18px"><h3 style="margin:0">Try in QCodex</h3>'+btn('Copy prompt','copy','copyPrompt','dark',x.id)+'</div>'+
 '<p class="prompt" id="request">'+h(x.prompt)+'</p><div class="note"><strong>Check the result</strong><div>'+h(x.expected)+'</div></div>'+
 '<h3>Start a fresh workspace</h3><p>Extract the project folder. Start QCodex there with '+h(x.name)+' selected. Use the prompt above. '+(x.source?'The starting file is included.':'This example starts from a blank project.')+'</p>'+
 '<div class="wrap">'+download('Download project',x.file)+(x.asset?'<a href="studio/index.html#'+x.asset+'" target="_blank" rel="noopener" class="btn">'+icon('cube',16)+'Explore in 3D</a>':'')+'</div>'+
 dl([['Starting file',x.source||'None'],['Save as',x.outputs.join(' and ')],['Package size',num(Math.max(1,Math.round(x.bytes/1024)))+' KB'],['Ubuntu app',x.version],['Browser',x.browser.status]])+
 '<details><summary>Download checksum</summary><pre>'+h(x.checksum)+'</pre></details><div class="wrap">'+btn('Read the guide','layers','tab','','guide')+btn('Test results','pulse','tab','','evidence')+'</div>'
}
function openPanel(html,focus){
 let el=$('detail');
 if(!$('detail').open)lastFocus=document.activeElement;
 document.body.append($('notice'));
 el.innerHTML=html;
 if(!el.open)el.showModal();
 el.scrollTop=0;
 if(focus)el.querySelector(focus)?.focus({preventScroll:true})
}
function detail(x,k,focus=false){
 current=x;activeTab=k;
 openPanel('<div class="top"><div class="row">'+badge(x)+control('Close','close','close')+'</div><h2>'+h(x.title)+'</h2><div class="tabs">'+[['task','Example'],['guide','Prefill'],['evidence','Test results']].map(([id,s])=>'<button data-action="tab" data-id="'+id+'" aria-pressed="'+(k===id)+'">'+s+'</button>').join('')+'</div></div><div class="pane">'+content(x,k)+'</div>',focus?'.tabs [aria-pressed=true]':'[data-action=close]')
}
function help(){
 current=null;
 openPanel('<div class="top"><div class="row"><h2>How it works</h2>'+control('Close','close','close')+'</div></div><div class="pane"><h3>Use an example</h3><p>Choose a card and download its project. Each contains an exercise and a plain-text guide. Work in a new folder to keep your own files separate. Copy the prompt to QCodex, then compare the file with the expected result.</p><h3>Try a workshop</h3><p>Choose Workshops for the PDF, assembly, drawing and multi-file exercises. Download a workshop ZIP and extract it. Each workshop has its own folder. Pick one task to see its exact request, desktop instructions and checks.</p><h3>What is a prefill?</h3><p>A model can read the shared instructions before your task starts. A compatible worker can reuse that computation on the next turn. A script calling the app directly does not need a model.</p><h3>What is being measured?</h3><p>The KSU numbers come from real responses to short filename questions. They describe those test turns, not current GPU residency. The local GPU experiment tested restoring shared instructions after a restart for two synthetic accounts.</p><h3>Privacy</h3><p>Each public guide contains a worked example. It contains no one’s private conversation. Stars and profile choices stay in this browser.</p><h3>What runs in a browser?</h3><p>Some apps support linked editing. Others can open but have no browser tools. See each project’s Test results for the browser count and the separate desktop checks.</p><div class="wrap">'+download('All guides','Guides.zip')+download('Records','records.json')+'</div></div>','[data-action=close]')
}
async function copy(value,note){
 let done=false;
 try{await navigator.clipboard.writeText(value);done=true}catch{}
 if(!done){
  const t=document.createElement('textarea');t.value=value;t.style.position='fixed';t.style.opacity='0';
  const prior=document.activeElement;
  ($('detail').open?$('detail'):document.body).append(t);
  try{t.focus();t.select();done=document.execCommand('copy')}catch{}
  t.remove();prior?.focus({preventScroll:true})
 }
 if(done)toast(note);else openPanel('<div class="pane"><div class="row"><h2>Copy the text</h2>'+control('Close','close','close')+'</div><p>Clipboard access is unavailable. Select the text below to copy it.</p><pre>'+h(value)+'</pre></div>')
}
function showPage(){
 const hash=location.hash.slice(1).split('/');
 if(hash[0]==='content')return;
 if($('detail').open)$('detail').close();
 if(page!==hash[0]){
  page=Object.hasOwn(tabs,hash[0])?hash[0]:'examples';filter='All';sortby='default';reverse=false;$('app').value='';$('query').value='';
 }
 if(hash[1]==='workshops'&&['examples','prefills'].includes(page))filter='Workshops';
 else if(!hash[1]&&filter==='Workshops')filter='All';
 nav();draw();window.scrollTo(0,0);
 if(workshopById.has(hash[1])){
  openWorkshop(hash[1]);
  if(page==='prefills')revealWorkflowGuide();
 }
 if(samples.has(hash[1]))detail(samples.get(hash[1]),page==='prefills'?'guide':page==='results'?'evidence':'task');
}
$('all').innerHTML=icon('download',17)+'All examples';$('all').title='Download all projects and workshops';$('all').ariaLabel='Download all projects and workshops';
$('help').innerHTML=icon('help',21);$('help').onclick=help;
$('magnify').innerHTML=icon('search',17);
$('date').textContent='Project tests · '+DATA.time.slice(0,10)+' · Ubuntu & WebOS';
$('app').innerHTML='<option value="">All apps</option>'+apps.map(x=>'<option>'+h(x)+'</option>').join('');
$('app').onchange=draw;$('query').oninput=draw;
$('detail').addEventListener('close',()=>{if($('detail').open)return;current=null;if(!document.body.contains($('notice'))||$('detail').contains($('notice')))document.body.append($('notice'));if(lastFocus?.isConnected)lastFocus.focus({preventScroll:true})});
$('detail').addEventListener('click',e=>{if(e.target===$('detail')&&e.clientX<$('detail').getBoundingClientRect().left)$('detail').close()});
document.addEventListener('keydown',e=>{
 if(e.key==='/'&&!e.ctrlKey&&!e.altKey&&!e.metaKey&&!$('detail').open&&!$('filters').hidden&&e.target!==$('query')){e.preventDefault();$('query').focus()}
});
document.addEventListener('change',e=>{
 const name=e.target.dataset.pref;
 if(DATA.admin&&apps.includes(name)){
  prefs[name]=e.target.value;draw();
  $('pref-'+name).focus({preventScroll:true});if(persist())toast('Choice saved on this device')
 }
});
document.addEventListener('click',e=>{
 const el=e.target.closest('[data-action]');if(!el)return;
 const action=el.dataset.action,id=el.dataset.id,x=samples.get(id);
 switch(action){
  case 'workshop':openWorkshop(id);break;
  case 'pairedGuide':openWorkshop('pdf-sketch');revealWorkflowGuide();break;
  case 'workTask':openWorkshop(current.id,Number(id),true);break;
  case 'copyPractice':copy($(id).textContent,el.dataset.note||'Copied');break;
  case 'filter':filter=id;chips();draw();$('chips').querySelector('[aria-pressed=true]')?.focus({preventScroll:true});break;
  case 'clear':filter='All';$('query').value='';$('app').value='';chips();draw();break;
  case 'grid':case 'list':layout=action;persist();nav();draw();break;
  case 'order':reverse=sortby===id?!reverse:false;sortby=id;draw();break;
  case 'show':detail(x,page==='prefills'?'guide':'task');break;
  case 'tab':if(current)detail(current,id,true);break;
  case 'guide':
   if(P.get(id)?.workshop){openWorkshop(P.get(id).workshop);revealWorkflowGuide();break}
   detail(x,'guide');break;
  case 'evidence':detail(x,action);break;
  case 'copyWorkshop':{
   const task=current.tasks[Number(id)];
   copy(P.get(task.guide).guide+'\n\n'+task.prompt,'Guide and request copied');
   break;
  }
  case 'close':$('detail').close();break;
  case 'help':help();break;
  case 'mark':
   if(marks.has(id))marks.delete(id);else marks.add(id);
   persist();chips();draw();
   document.querySelector('[data-action="mark"][data-id="'+id+'"]')?.focus({preventScroll:true});break;
  case 'copyPrompt':copy(x.prompt,'Prompt copied');break;
  case 'copyGuide':copy(nativeText(profile(x)),'Desktop instructions copied');break;
  case 'export':if(DATA.admin)profileExport();break;
  case 'choose':
   if(DATA.admin){prefs[x.name]=id;draw();detail(x,'guide',true);if(persist())toast('Selected for '+x.name)}break;
  case 'reset':
   if(DATA.admin)openPanel('<div class="pane"><h2>Restore starter guides?</h2><p>Reset this browser’s guide choices for all apps. Saved examples stay in place.</p><div class="wrap">'+btn('Cancel','','close')+btn('Restore starters','','resetNow','dark')+'</div></div>');break;
  case 'resetNow':
   if(DATA.admin){for(const k of apps)delete prefs[k];persist();$('detail').close();draw();toast('Starter guides restored')}break;
 }
});
function inputHint(){$('query').placeholder=window.innerWidth<590?'Search':'Find an app or task'}
inputHint();
window.addEventListener('resize',inputHint);
window.addEventListener('hashchange',showPage);
showPage();
