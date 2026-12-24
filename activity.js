{
const $=i=>document.getElementById(i),E=s=>String(s??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';'),ok=({data,error})=>{if(error)throw error;return data},
when=s=>new Date(s).toLocaleString('en-US',{month:'short',day:'numeric',year:'numeric',hour:'numeric',minute:'2-digit'});
const sb=supabase.createClient('https://dykidihgskrjzjzkesxq.supabase.co','sb_publishable_z4DQujLflidJqs9WN9UnsA_u8qfEHLo'); // public key: it opens nothing without a sign-in
const G={signin:['Signed in','Opened site','Signed out','Viewed week','Changed password'],search:['Searched','Filtered','Opened link'],copy:['Copied map ID','Copied note','Copied people','Copied list','Picked','Unpicked'],admin:['Downloaded backup','Added to watch list','Removed from watch list','Added person','Reset password for','Removed person']};
let P=[],R=[],cap=200,run=0;const nm=e=>P.find(p=>p.email===e)?.name||e;
async function load(){const me=++run,d=+$('days').value,since=d?new Date(Date.now()-d*864e5).toISOString():null,o=[];$('msg').textContent='Loading';
 try{for(;;){let q=sb.from('activity').select('id,at,email,action,detail').order('id',{ascending:false}).range(0,999);if(since)q=q.gte('at',since);if(o.length)q=q.lt('id',o.at(-1).id);const r=ok(await q);if(me!==run)return;o.push(...r);if(r.length<1000||o.length>=20000)break}
  R=o;const v=$('who').value,W=[...new Set([...P.map(p=>p.email),...R.map(r=>r.email)])];$('who').innerHTML='<option value="">Everyone</option>'+W.map(e=>`<option value="${E(e)}">${E(nm(e))}</option>`).join('');if(W.includes(v))$('who').value=v;
  $('msg').textContent=o.length>=20000?'Showing the newest 20,000 entries. Pick a shorter period to see it all.':'Times are in your own time zone. Refresh for the latest.';$('body').hidden=false;cap=200;draw()}
 catch{if(me===run)$('msg').textContent='The activity didn’t load. Refresh to try again.'}}
function draw(){const who=$('who').value,a=$('act').value,q=$('q').value.toLowerCase().trim(),V=R.filter(r=>(!who||r.email===who)&&(!a||G[a].includes(r.action))&&(!q||(r.detail+' '+r.action).toLowerCase().includes(q)));
 const n=(e,f)=>R.filter(r=>r.email===e&&f(r.action)).length,W=[...new Set([...P.map(p=>p.email),...R.map(r=>r.email)])].filter(e=>!who||e===who);
 $('sum').innerHTML=W.map(e=>{const l=R.find(r=>r.email===e&&r.action==='Signed in');return`<tr><td><b>${E(nm(e))}</b><br><small>${E(e)}${P.some(p=>p.email===e)?'':', removed'}</small></td><td data-l="Last signed in">${l?when(l.at):'Not in this period'}</td><td class="n" data-l="Sign-ins">${n(e,x=>x==='Signed in')}</td><td class="n" data-l="Searches">${n(e,x=>x==='Searched')}</td><td class="n" data-l="Copies">${n(e,x=>x.startsWith('Copied'))}</td></tr>`}).join('');
 $('cnt').textContent=`${V.length.toLocaleString()} ${V.length===1?'entry':'entries'}`;$('rows').innerHTML=V.slice(0,cap).map(r=>`<tr><td>${when(r.at)}</td><td>${E(nm(r.email))}</td><td><b>${E(r.action)}</b></td><td>${E(r.detail)}</td></tr>`).join('')||'<tr><td colspan="4">Nothing recorded for this choice.</td></tr>';$('more').hidden=V.length<=cap}
['who','act','q'].forEach(i=>$(i).addEventListener('input',()=>{cap=200;draw()}));$('days').addEventListener('change',load);$('more').addEventListener('click',()=>{cap+=200;draw()});
(async()=>{const{data:{session}}=await sb.auth.getSession();if(!session){location.replace('./');return}
 try{const m=ok(await sb.from('members').select('email,name,role').order('added_at'));if(m.find(x=>x.email===session.user.email.toLowerCase())?.role!=='admin'){$('msg').textContent='Only the site owner can see this page.';return}P=m;await load()}catch{$('msg').textContent='The activity didn’t load. Refresh to try again.'}})();
}
