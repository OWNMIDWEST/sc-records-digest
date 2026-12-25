{
const $=i=>document.getElementById(i),E=s=>String(s??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';'),ok=({data,error})=>{if(error)throw error;return data},
when=s=>new Date(s).toLocaleString('en-US',{weekday:'short',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}),day=s=>new Date(s+'T12:00').toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'});
const sb=supabase.createClient('https://dykidihgskrjzjzkesxq.supabase.co','sb_publishable_z4DQujLflidJqs9WN9UnsA_u8qfEHLo'); // public key: it opens nothing without a sign-in
const AUTO=[['Greenville','probate'],['Pickens','deeds'],['Spartanburg','deeds']],kind=k=>k==='probate'?'Probate':'Deeds',tag=(c,t)=>`<span class="t ${c}">${t}</span>`;
const et=d=>{const p=Object.fromEntries(new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(d).map(x=>[x.type,x.value]));return`${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}`},add=(s,n)=>new Date(Date.parse(s+'T12:00Z')+n*864e5).toISOString().slice(0,10);
// the latest Friday 5:07pm Eastern that has already passed
const lastDue=n=>{const[d,t]=et(n).split(' ');let b=(new Date(d+'T12:00Z').getUTCDay()+2)%7;if(!b&&t<'17:07')b=7;return add(d,-b)};
const stuck=r=>r.status==='running'&&Date.now()-new Date(r.started_at)>3.25*36e5,OUT={ok:['ok','Ran'],part:['part','Partly ran'],failed:['bad','Failed']};
function draw(R,cov){const n=new Date(),due=lastDue(n),first=R.length?et(new Date(R.at(-1).started_at)).slice(0,10):due,cur=R.find(r=>et(new Date(r.started_at))>=due+' 17:00'),hrs=(Date.parse(n)-Date.parse(due+'T22:07Z'))/36e5,
  // no run has come in since the last Friday it was due (Fridays before the site existed don't count)
  missing=!cur&&due>=first,late=missing&&hrs>3,shown=cur||(!missing?R[0]:null);
 const res=(c,k)=>{if(missing)return late?['bad','Didn’t run','No Friday run started.']:['off','Due now','GitHub can start up to a few hours late.'];
  if(!shown)return['off','No runs yet',''];const x=shown.results.find(r=>r.county===c&&r.kind===k);if(x)return[...OUT[x.status],x.note,x];
  return shown.status==='running'&&!stuck(shown)?['off','Running now','']:['bad','Didn’t run','The update stopped before reaching this county.']};
 const A=AUTO.map(([c,k])=>({c,k,r:res(c,k),good:R.find(r=>r.results.some(x=>x.county===c&&x.kind===k&&x.status==='ok'))})),g=A.filter(a=>a.r[0]==='ok').length,live=A.some(a=>a.r[0]==='off');
 $('head').textContent=live?(missing?'The Friday update is due':shown?'The update is running':'No runs yet'):g===A.length?`All ${g} automatic updates ran`:`${g} of ${A.length} automatic updates ran`;
 $('msg').textContent=`${shown?`Last run ${when(shown.started_at)}, for the week ending ${day(shown.week)}.`:`Nothing has run since it was due on ${day(due)}.`} Next one: ${day(add(due,7))}, about 5:07pm Eastern.`;
 if(A.some(a=>a.r[0]==='bad'||a.r[0]==='part'))$('msg').textContent+=' To avoid missing records, run it again before then: in GitHub, open Actions, Friday digest, Run workflow.';
 $('auto').innerHTML=A.map(({c,k,r,good})=>`<tr><td><b>${c}</b> ${kind(k).toLowerCase()}</td><td>${tag(r[0],r[1])}</td><td data-l="New records">${r[3]?Number(r[3].new||0).toLocaleString():'None'}</td><td data-l="Last success">${good?when(good.started_at):'Never'}</td><td>${r[3]?.listed!=null&&k==='deeds'?`${Number(r[3].listed).toLocaleString()} documents listed. `:''}${E(r[2])}</td></tr>`).join('')
  +(()=>{const b=shown?.results.find(x=>x.kind==='backup');return b?`<tr><td><b>Weekly backup</b></td><td>${b.status==='ok'?tag('ok','Saved'):tag('bad','Failed')}</td><td></td><td></td><td>${E(b.note)}</td></tr>`:''})();
 $('off').innerHTML=cov.flatMap(c=>[['deeds',c.deeds],['probate',c.probate]].filter(([k])=>!AUTO.some(a=>a[0]===c.county&&a[1]===k)).map(([k,v])=>{const oc=c.county==='Oconee'&&k==='deeds';return`<tr><td><b>${E(c.county)}</b> ${k}</td><td>${tag('off','Not run')}</td><td>${oc?'Needs Joe’s computer on Friday evening. It isn’t connected to this site yet, so its records stop at December 24.':`${E(v[0])}. ${E(v[1])}`}</td></tr>`})).join('');
 $('past').innerHTML=R.map(r=>{const s=stuck(r)?['bad','Stopped early']:{running:['off','Running'],ok:['ok','Ran'],problem:['part','Had problems'],failed:['bad','Failed']}[r.status];return`<tr><td>${/^https:\/\/github\.com\//.test(r.url)?`<a href="${E(r.url)}" target="_blank" rel="noopener">${when(r.started_at)}</a>`:when(r.started_at)}</td><td>${tag(...s)}</td><td data-l="Week ending">${day(r.week)}</td><td>${r.results.filter(x=>x.kind!=='backup').map(x=>`${E(x.county)} ${x.kind}: ${OUT[x.status][1].toLowerCase()}${x.new?`, ${x.new} new`:''}`).join('<br>')||'None finished'}</td></tr>`}).join('');
 $('body').hidden=false}
(async()=>{const{data:{session}}=await sb.auth.getSession();if(!session){location.replace('./');return}
 try{const[R,e]=await Promise.all([sb.from('runs').select('week,started_at,finished_at,status,results,url').order('started_at',{ascending:false}).limit(60).then(ok),sb.from('editions').select('coverage:data->coverage').order('week',{ascending:false}).limit(1).then(ok)]);if(!e.length){$('msg').textContent='This login can’t see the run status.';return}draw(R,e[0].coverage)}catch{$('msg').textContent='The run status didn’t load. Refresh to try again.'}})();
}
