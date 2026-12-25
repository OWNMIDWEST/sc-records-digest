// works out, for each county, how the latest Friday update went. Used by the Run status and Activity pages.
window.Runs=(()=>{
const kind=k=>k==='probate'?'Probate':'Deeds',AUTO=[['Greenville','probate'],['Anderson','probate'],['Pickens','deeds'],['Spartanburg','deeds']];
const et=d=>{const p=Object.fromEntries(new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(d).map(x=>[x.type,x.value]));return`${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}`},add=(s,n)=>new Date(Date.parse(s+'T12:00Z')+n*864e5).toISOString().slice(0,10);
// the latest Friday 5:07pm Eastern that has already passed
const lastDue=n=>{const[d,t]=et(n).split(' ');let b=(new Date(d+'T12:00Z').getUTCDay()+2)%7;if(!b&&t<'17:07')b=7;return add(d,-b)};
const stuck=r=>r.status==='running'&&(Date.now()-new Date(r.started_at)>3.25*36e5||(!r.url&&Date.now()-new Date(r.started_at)>9e5)),OUT={ok:['ok','Ran'],part:['part','Partly ran'],failed:['bad','Failed']};
function calc(all){const R=all.filter(r=>!r.targets?.some(t=>/ deeds$/.test(t))),n=new Date(),due=lastDue(n),first=R.length?et(new Date(R.at(-1).started_at)).slice(0,10):due,S=R.filter(r=>et(new Date(r.started_at))>=due+' 17:00'),hrs=(Date.parse(n)-Date.parse(due+'T22:07Z'))/36e5,
  // Fridays before the site existed don't count as missed
  owed=due>=first,late=hrs>3,use=S.length||owed?S:R,wants=(r,c)=>!r.targets?.length||r.targets.includes(c),
 one=(c,k)=>{const run=use.find(r=>wants(r,c)),x=run?.results.find(r=>r.county===c&&r.kind===k),good=R.find(r=>r.results.some(x=>x.county===c&&x.kind===k&&x.status==='ok')),o=(cls,text,note)=>({c,k,cls,text,note,x,good});
  if(x)return o(...OUT[x.status],x.note);if(run&&run.status==='running'&&!stuck(run))return o('off',run.url?'Running now':'Starting','');if(run)return o('bad','Didn’t run','The update stopped before reaching this county.');
  if(!owed)return o('off','No runs yet','');return late?o('bad','Didn’t run',S.length?'It wasn’t part of the runs since Friday.':'No Friday run started.'):o('off','Due now','GitHub can start up to a few hours late.')};
 return{due,next:add(due,7),last:use[0],busy:R.some(r=>r.status==='running'&&!stuck(r)),list:AUTO.map(a=>one(...a))}}
// every county office, with its own site. OFF lists the ones the run button can't do yet, and why
const SITE={'Anderson probate':'https://govcloud2.hostedbyspartan.com/AndersonPRO/PublicProbate/pages/CaseSearchPage.aspx','Greenville probate':'https://www.greenvillecounty.org/disclaimer/PublicRecords.aspx?DirURL=Probate','Pickens deeds':'https://www.pickensscrod.us/AcclaimWeb','Spartanburg deeds':'https://search.spartanburgdeeds.com/index.php'},
// collected by Claude in Joe's own signed-in Chrome, so the run button can't start them
HOME=[['Greenville','deeds','https://viewer.greenvillecounty.org/countyweb/loginDisplay.action?countyname=Greenville','Read in Joe’s Chrome, signed in. Ask Claude to run it.']],
OFF=[['Lexington','deeds','https://countyfusion14.govos.com/countyweb/loginDisplay.action?countyname=LexingtonSC','Needs your sign-in','You sign in to the deed site, in Chrome. Not set up yet.'],
['Oconee','deeds','https://oconee.sc.publicsearch.us/','Needs your computer','Read in the browser on Friday evenings. Goes to the old page for now, so records here stop at December 24.'],
['Anderson','deeds','https://sc.ingcountyapps.com/anderson_rod/','Not allowed','The county’s deed site bans automated tools. You can still look by hand.'],
['Lexington','probate','https://www.lex-co.com/ProbateSearch/estates','Name search only','The site can’t list new estates by date.'],
['Charleston','deeds','https://www.charlestoncounty.gov/departments/rod/ds-DMTypeAndDate.php','Blocked','The county’s site refused our automated search. You can still look by hand.'],
['Charleston','probate','https://www.southcarolinaprobate.net/charlestonprobatesearch/','Blocked','The state probate site refused our server. You can still look by hand.'],
['Oconee','probate','','Blocked','The state probate site refused our server.'],
['Pickens','probate','','Not online','No public estate search found.'],
['Spartanburg','probate','','Not online','No public estate search found.']],
home=R=>HOME.map(([c,k,u,w])=>{const g=R.find(r=>r.results.some(x=>x.county===c&&x.kind===k));return{c,k,u,w,run:g,x:g?.results.find(x=>x.county===c&&x.kind===k)}});
return{calc,home,stuck,OUT,AUTO,kind,SITE,OFF}})();
