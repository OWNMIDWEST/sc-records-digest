// Run in the signed-in Greenville deed site, on page 1 of a date search showing 100 per page.
// Reads the list, opens each deed, mortgage and lien for price, all parties, legal text and its first page, and pauses between requests. GV.status() reports; GV.save(name) downloads.
(()=>{const W=window,wk=new Worker(URL.createObjectURL(new Blob(['onmessage=e=>setTimeout(()=>postMessage(0),e.data)'],{type:'text/javascript'})));let q=[];wk.onmessage=()=>{const f=q.shift();f&&f()};
const zz=ms=>new Promise(r=>{q.push(r);wk.postMessage(ms)}),until=async(f,ms)=>{const t=Date.now();while(Date.now()-t<ms){try{const v=f();if(v)return v}catch(e){}await zz(300)}return null};
const B=()=>W.frames[0],R=()=>B().frames[3],info=()=>B().frames[4].frames[3],txt=()=>info().document.body.innerText.replace(/\u00a0/g,' ');
const cell=c=>{const e=c.cloneNode(true);e.querySelectorAll('br').forEach(b=>b.replaceWith('~'));return e.textContent.replace(/\u00a0/g,' ').split('~').map(s=>s.replace(/\s+/g,' ').trim()).filter(Boolean).join('~').replace(/\|/g,'/')};
const range=()=>{const m=R().document.body.textContent.match(/Displaying\s+(\d+)-(\d+)\s+of\s+(\d+)/);return m&&m.slice(1).map(Number)},id=r=>r.cells[2].textContent.match(/\d{10}/)?.[0];
const rows=()=>{const s=new Set;return[...R().frames[1].document.querySelectorAll('tr')].filter(r=>!r.querySelector('tr')&&r.cells.length>=14&&id(r)&&!s.has(id(r))&&s.add(id(r)))};
const DEED=/^(DEED|QUIT-CLAIM DEED|DEED OF DISTRIBUTION|MISCELLANEOUS DEED|BOND FOR TITLE|LAND CONTRACT|ORDER\/DEED|MORTGAGE|MODIFICATION AGREEMENT|MECHANICS LIEN|NOTICE OF LIEN|LIS PENDENS)$/;
const G=W.GV={list:{},det:{},err:[],state:'idle',stop:false};
const open=async(n,a)=>{a.click();const g=await until(()=>{const t=txt();return t.includes('Recorded Date')&&t.includes(n)?t:null},25000);if(!g){G.err.push(n+' details');return false}
 const d={g,l:''};await zz(500);const tab=await until(()=>[...info().frames[0].document.querySelectorAll('.tabs-title')].find(x=>/Legal/.test(x.textContent)),6000);
 if(tab){tab.click();d.l=await until(()=>{const t=txt();return/Free Form Legal|Tax Map/.test(t)?t:null},12000)||''}
 const im=await until(()=>{const f=B().frames[4].frames[4];if(!f.location.search.includes(n))return null;const i=f.document.getElementById('mainCropperImage');return i&&i.complete&&i.naturalWidth>500?i:null},15000);
 if(im)try{d.i=await(await B().frames[4].frames[4].fetch(im.src)).blob()}catch(e){G.err.push(n+' scan')}else G.err.push(n+' scan');G.det[n]=d;return true};
G.start=async(limit=1e9)=>{G.state='running';let k=0;for(let p=0;p<40&&!G.stop;p++){
 const g=await until(()=>{const g=range(),r=rows();return g&&r.length===g[1]-g[0]+1&&parseInt(r[0].cells[0].textContent)===g[0]?g:null},60000);if(!g){G.state='stopped: a list page did not finish loading';return}
 G.page=g;const todo=[];for(const r of rows()){const c=[...r.cells].map(cell),n=id(r);G.list[n]=[n,c[3],c[4],c[5],c[6].replace(/~/g,' '),c[8],c[10],c[11],c[12]].join('|');if(DEED.test(c[6].replace(/~/g,' ')))todo.push([n,r.cells[2].querySelector('a')])}
 let bad=0;for(const[n,a]of todo){if(G.stop||k>=limit)break;if(G.det[n]?.i)continue;bad=await open(n,a)?0:bad+1;k++;if(bad>=5){G.state='stopped: 5 deeds in a row did not open';return}await zz(2000+Math.random()*1500)}
 if(g[1]>=g[2])break;await zz(4000);const nx=[...R().frames[0].document.images].find(i=>/next result page/i.test(i.title||i.alt||''));(nx.closest('a')||nx).click();await zz(4000)}
 G.state=G.stop?'stopped':'done'};
G.status=()=>`${G.state} | at ${G.page} | listed ${Object.keys(G.list).length} | deeds ${Object.keys(G.det).length} | scans ${Object.values(G.det).filter(d=>d.i).length} | problems ${G.err.length} ${G.err.slice(0,5).join(', ')}`;
G.save=name=>{const im=[],parts=[],det={};for(const k in G.det){det[k]={g:G.det[k].g,l:G.det[k].l};if(G.det[k].i){im.push([k,G.det[k].i.size]);parts.push(G.det[k].i)}}const h=new TextEncoder().encode(JSON.stringify({list:Object.values(G.list),det,images:im,errors:G.err})),n=new Uint8Array(4);new DataView(n.buffer).setUint32(0,h.length,true);const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([n,h,...parts]));a.download=name;document.body.append(a);a.click();a.remove();return'saved'};
return 'ready'})()
