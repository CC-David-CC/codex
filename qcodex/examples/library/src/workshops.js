'use strict';

// Keep the historical guide checks separate from the newer desktop workflows.
const workshopById = new Map(PRACTICE.workshops.map(item => [item.id, item]));

function workshopList() {
 const search = $('query').value.trim().toLowerCase().split(/\s+/).filter(Boolean);
 const app = $('app').value;
 if (!['All', 'Workshops', '3D & CAD', 'Saved'].includes(filter)) return '';
 const items = PRACTICE.workshops.filter(item => {
  if (app && !item.apps.includes(app)) return false;
  if (filter === 'Saved' && !marks.has(item.id)) return false;
  const terms = [item.title, ...item.apps, item.summary, item.notes, item.file];
  for (const task of item.tasks) {
   terms.push(task.title, task.command, task.input, task.prompt, task.check, task.example);
  }
  return search.every(term => terms.join(' ').toLowerCase().includes(term));
 });
 if (!items.length) return '';
 const heading = page === 'prefills' ? 'Desktop workshop instructions' : 'Desktop workshops';
 const compact = layout === 'list' || page === 'prefills';
 const cards = items.map(item => {
  const fixed = P.get(item.tasks[0].guide);
  const picture = fixed ? '<img class="art work-image" loading="lazy" src="'+h(item.preview)+'" alt="">' : workshopDiagram(item.id);
  const titles = item.apps.join(' + ')+(fixed?' · '+fixed.release:'');
  return '<article class="work panel">'+(compact?'':picture)+saved(item)+
    '<div class="work-body"><span class="meta">'+h(titles)+'</span>'+
    '<button class="work-name" data-action="workshop" data-id="'+item.id+'">'+h(item.title)+'</button>'+
    '<p>'+h(item.summary)+'</p><div class="wrap">'+
    '<span class="small">'+item.tasks.length+(item.tasks.length===1?' task':' tasks')+'</span>'+
    download('Download ZIP',item.file)+'</div></div></article>';
 }).join('');
 return '<section class="workshops" aria-labelledby="work-heading"><div class="row"><h2 id="work-heading">'+
  heading+'</h2><span class="small">'+items.length+' of '+PRACTICE.workshops.length+'</span></div>'+
  '<div class="work-grid'+(compact?' compact':'')+'">'+cards+'</div></section>';
}

function copyBlock(id,text,label) {
 return '<div class="wrap">'+btn(label,'copy','copyPractice','',id)+'</div>'+
  '<pre id="'+id+'">'+h(text)+'</pre>';
}

function nativeText(name,guide) {
 const extra = PRACTICE.notes[name.toLowerCase()];
 return extra ? guide+'\n'+extra : guide;
}

function nativeExtra(x,p) {
 if (!PRACTICE.notes[x.name.toLowerCase()]) return '';
 return '<details class="extra"><summary>Full desktop instructions with this guide</summary>'+
  '<p>The compact desktop launcher adds app instructions to the guide above. The recorded reuse test covers the original guide.</p>'+
  copyBlock('native-guide',nativeText(x.name,p.guide),'Copy desktop text')+'</details>';
}

function pairedEnabled() {
 return !DATA.admin || ['CADCraft','SolidCraft'].every(name=>choice(name)!=='off');
}

function pairedStatus() {
 const enabled = pairedEnabled();
 return '<div class="panel pad pair-setting"><div class="row"><h3>CADCraft + SolidCraft</h3>'+
  tag(enabled?'Pair enabled':'Pair off',enabled?'':'dim')+'</div>'+
  '<p>With both guides enabled, <code>qcodex --apps cad,solid</code> uses a shared PDF workflow. '+
  'Turning either guide off disables the shared instructions. Your own instruction overrides take priority.</p>'+
  btn('View paired guide','layers','pairedGuide')+'</div>';
}

function instructionPreview(task) {
 const pair = task.profile === 'pair';
 const selected = task.guide || (pair ? 'pair' : DATA.admin ? choice(task.profile) : optionsFor(task.profile)[0].id);
 const profile = P.get(selected);
 const on = pair ? pairedEnabled() : selected!=='off';
 let info;
 if (pair) {
  info = on ? 'With both guides enabled the desktop launcher uses this shared workflow in place of the individual guides.' :
   'You have turned off at least one guide. The paired text below is available for reference.';
 } else if (task.guide) {
  info = 'The command selects '+selected+' for this session. Your saved default stays the same.';
 } else if (profile?.workshop) {
  info = 'Your default is '+selected+'. That guide is for another project. Choose the starter in Manage for this task.';
 } else {
  info = on ? 'This combines '+selected+' with the compact desktop instructions.' :
   'This app’s guide is off. No optional desktop instructions will be added.';
 }
 const text = pair ? PRACTICE.paired : !on ? '' : profile.workshop ? profile.guide : nativeText(task.profile,profile.guide);
 const label = pair ? 'Shared PDF instructions' : 'Desktop instructions';
 return '<details class="extra"><summary>'+label+'</summary><p>'+h(info)+'</p>'+
  (text?copyBlock('work-guide',text,'Copy instructions'):'')+
  (task.guide?download('Download guide','guides/'+task.guide+'.txt'):'')+
  '<p class="small">Preview for the Linux example profile. A signed installer can have a different menu. Custom instructions or --no-examples can disable this text.</p></details>'+
  (task.example?'<details class="extra"><summary>Worked example from the ZIP</summary>'+
   '<p>Optional practice text. Copy this before the request if you want the extra example.</p>'+
   copyBlock('work-example',task.example,'Copy worked example')+'</details>':'');
}

function fullDesktopRequest(task) {
 if (!task.full) return '';
 return '<details class="extra" id="full-menu"><summary>Full desktop menu</summary>'+
  '<p>Use this request when SolidCraft has <code>run_script</code> and <code>execute</code> but lacks <code>import_dxf</code>. Connect both native servers in your desktop client. When they start in another directory, supply absolute paths for all three files.</p>'+
  '<p>To try this menu with the Linux example launcher, run this in the project folder.</p>'+
  '<div class="run-line"><code id="full-command">qcodex --apps cad,solid --full-tools --headless</code>'+control('Copy full command','copy','copyPractice','full-command')+'</div>'+
  '<p>The full request includes its own instructions. If the editor reuses a tab, verify the saved file in a new session.</p>'+
  copyBlock('full-request',task.full,'Copy full request')+'</details>';
}

function revealWorkflowGuide() {
 const guide=$('detail').querySelector('details');
 if(!guide)return;
 guide.open=true;
 guide.querySelector('summary').focus({preventScroll:true});
 guide.scrollIntoView({block:'start'});
}

function openWorkshop(id,index=0,focusTask=false) {
 const item = workshopById.get(id);
 const task = item?.tasks[index];
 if (!task) return;
 current=item;
 const tabs = item.tasks.map((entry,i)=>
  '<button class="chip" data-action="workTask" data-id="'+i+'" aria-pressed="'+(index===i)+'">'+h(entry.title)+'</button>').join('');
 const start = task.input ? 'Copy only <strong>'+h(task.input)+'</strong> into a fresh project folder. ' :
  'Start in an empty project folder. ';
 const html = '<div class="top"><div class="row"><span class="meta">'+h(item.apps.join(' + '))+'</span>'+
  control('Close','close','close')+'</div><h2>'+h(item.title)+'</h2>'+
  '<div class="wrap work-steps" role="group" aria-label="Choose a task">'+tabs+'</div></div>'+
  '<div class="pane"><div class="wrap">'+download('Download workshop',item.file,'dark')+
  '<span class="small">'+h(item.file.split('/').at(-1))+' · '+num(Math.ceil(item.size/1024))+' KiB</span></div>'+
  '<p>'+h(item.notes)+'</p><h3>Start QCodex on Linux</h3><p>'+start+
  (task.full ? 'Check SolidCraft in the MCP menu. If it includes <code>import_dxf</code>, use the compact steps below. Otherwise, choose Full desktop menu below.' :
   'Run the command below in a terminal in that folder.')+'</p>'+
  (task.full ? '<h3>Compact Linux profile</h3>' : '')+
  (task.guide?'<p>Use the SolidCraft '+h(P.get(task.guide).release)+' example profile for this one session. If your launcher has no guide selector, copy the guide and request together into a new SolidCraft chat.</p>':'')+
  '<div class="run-line"><code id="work-command">'+h(task.command)+'</code>'+control('Copy command','copy','copyPractice','work-command')+'</div>'+
  '<h3>Ask QCodex</h3><pre id="work-request">'+h(task.prompt)+'</pre>'+
  '<div class="wrap">'+btn('Copy request','copy','copyPractice','dark','work-request')+
  (task.guide?btn('Copy guide and request','copy','copyWorkshop','',index):'')+'</div>'+
  '<h3>What to check</h3><p>'+h(task.check)+'</p>'+instructionPreview(task)+fullDesktopRequest(task)+
  (item.preview?'<details class="extra"><summary>Preview the offline workshop</summary><img class="work-preview" loading="lazy" alt="'+h(item.title)+' workshop" src="'+h(item.preview)+'"></details>':'')+
  '<details class="extra"><summary>Download checksum</summary><p>SHA-256</p><pre>'+h(item.sha256)+'</pre></details></div>';
 openPanel(html,focusTask?'.work-steps [aria-pressed=true]':'[data-action=close]');
}

// The same two openings appear on the sheet and on the optional extruded plate.
function workshopDiagram(id) {
 const tile = (x,y,color,edge) => '<g transform="translate('+x+' '+y+')">'+
  '<path fill="'+color+'" d="M0 26 56 0 96 18 40 44 0 26v11l40 18 56-26V18L40 44Z"/>'+
  '<path fill="'+edge+'" d="M40 44v11l56-26V18z"/>'+
  '<path fill="#fff" d="M0 26 56 0 96 18 40 44Z"/></g>';
 const pictures = {
  'pdf-to-cad':['#dfeaf9',
   '<rect x="62" y="22" width="132" height="115" rx="5" fill="#83aadd"/>'+
   '<rect x="55" y="16" width="132" height="115" rx="4" fill="#fff"/>'+
   '<g stroke="#1c5481" stroke-width="1.8" fill="#ebf5ff"><rect x="71" y="47" width="100" height="50"/>'+
   '<circle cx="89" cy="72" r="5" fill="white"/><circle cx="153" cy="72" r="5" fill="white"/></g>'+
   '<path stroke="#488acc" d="M71 33v9m100-9v9M71 37h35m30 0h35M65 72h112M89 62v20M153 62v20"/>'+
   '<text x="121" y="40" text-anchor="middle" fill="#204f7f" font-size="10">120</text>'+
   '<path stroke="#b6cae1" stroke-width="3" d="M71 109h33m-33 7h51"/>'+
   '<rect x="134" y="103" width="37" height="16" rx="3" fill="#204f7f"/>'+
   '<text x="152.5" y="114" text-anchor="middle" fill="white" font-size="9" font-weight="bold">REV B</text>'],
  'pdf-sketch':['#d7eee6',
   '<path fill="#73ad99" d="M40 84l98-45 71 32v14l-98 45-71-32z"/>'+
   '<path fill="#225b51" d="M111 116v14l98-45V71Z"/>'+
   '<path fill="white" d="M40 84l98-45 71 32-98 45Z"/>'+
   '<g transform="matrix(.83 -.38 .82 .38 40 84)"><g fill="#397769" stroke="#24534a" stroke-width="1.2">'+
   '<circle cx="20" cy="43" r="7"/><circle cx="98" cy="43" r="7"/></g>'+
   '<g transform="translate(32 -32)" fill="none" stroke="#337761" stroke-width="1.5" stroke-dasharray="7 4">'+
   '<rect width="118" height="86"/><circle cx="20" cy="43" r="7"/><circle cx="98" cy="43" r="7"/></g></g>'+
   '<path stroke="#519781" stroke-dasharray="4 3" d="M40 84V60m169 11V47m-98 69V92"/>'],
  'more-pdfs':['#fae6dc',
   '<g fill="#cb7554"><rect x="93" y="17" rx="5" width="96" height="96" transform="rotate(10 141 65)"/></g>'+
   '<rect x="74" y="22" rx="5" width="100" height="104" fill="#edab86"/>'+
   '<rect x="55" y="30" rx="5" width="100" height="104" fill="#fff"/>'+
   '<path stroke="#c47050" stroke-width="3" d="M69 47h57m-57 9h34m-34 58h50"/>'+
   '<g stroke="#9d472f" fill="#fae6dc" stroke-width="1.6"><rect x="69" y="70" width="66" height="31"/><circle cx="81" cy="85.5" r="4"/><circle cx="123" cy="85.5" r="4"/></g>'+
   '<rect x="115" y="103" rx="4" width="59" height="21" fill="#983d26"/><text x="144" y="117" fill="#fff" font-size="11" text-anchor="middle" font-weight="bold">Ø 12</text>'],
  'shuttle-span':['#dfe7f1',
   '<rect x="36" y="44" width="176" height="78" rx="8" fill="#173f55"/>'+
   '<rect x="36" y="36" width="176" height="78" rx="8" fill="#266578"/>'+
   '<rect x="126" y="59" width="73" height="31" rx="4" fill="#193f54"/>'+
   '<circle cx="77" cy="75" r="30" fill="#f17c3f"/><circle cx="77" cy="75" r="7" fill="#a53c28"/>'+
   '<rect x="149" y="60" width="32" height="29" rx="3" fill="#85c8b9"/>'+
   '<path stroke="#f9d568" stroke-linecap="round" stroke-width="11" d="M77 55l88 20"/>'+
   '<g fill="#143c52"><circle cx="77" cy="55" r="3.5"/><circle cx="165" cy="75" r="3.5"/></g>'+
   '<path stroke="#fff" fill="none" d="M134 100h56m-51-4-5 4 5 4m46-8 5 4-5 4"/>'],
  'two-tiles':['#ece3f8',tile(39,30,'#967bcb','#593488')+tile(113,67,'#6287c9','#32478d')]
 };
 const [background,picture]=pictures[id];
 return '<div class="art" style="background:'+background+'"><svg aria-hidden="true" viewBox="0 0 248 150">'+picture+'</svg></div>';
}
