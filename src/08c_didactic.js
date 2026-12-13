// ---------- simulare didactica: valori pe plansa, calea curentului, de ce functioneaza / nu functioneaza ----------
E.did=localStorage.getItem('schr_did')!='0';
const comutator=d=>d.contact||d.iesiri||['cmd','aut','sig'].includes(d.master);
function perechiCom(c){const d=DEF[c.tip],n=d.pins.length;if(d.iesiri)return d.iesiri.map(j=>[d.iesiri.c,j]);if(d.np)return[...Array(d.np).keys()].map(i=>[i,i+d.np]);if(n==2)return[[0,1]];if(n==3)return[[0,1],[0,2]];if(n==4)return[[0,2],[1,3]];return[]}
// graful conductiei: muchii de cost 0 = cai inchise, de cost 1 = contacte / aparate de comutatie deschise
function caiSim(S){if(S._cai?.s==S.semn)return S._cai;const adj=new Map(),src=new Set(),inch=new Set(),add=(a,b,w,c,i,j)=>{if(a==null||b==null||a<0||b<0||a==b)return;if(!adj.has(a))adj.set(a,[]);if(!adj.has(b))adj.set(b,[]);adj.get(a).push([b,w,c,i,j]);adj.get(b).push([a,w,c,j,i])};
  for(const r of S.R){if(r.fel=='sursa'){if(r.a>=0)src.add(r.a);continue}if(r.j==null||r.j<0)continue;if(r.fel=='pol'||r.y[0]>=10&&!r.y[1]){add(r.a,r.b,0,r.c,r.i,r.j);inch.add(r.c.id+':'+r.i+':'+r.j);inch.add(r.c.id+':'+r.j+':'+r.i)}}
  for(const c of S.comps){if(!comutator(DEF[c.tip]))continue;for(const[i,j]of perechiCom(c))if(!inch.has(c.id+':'+i+':'+j))add(S.nod(c,i),S.nod(c,j),1,c,i,j)}
  return S._cai={s:S.semn,adj,src}}
// drumul cu cele mai putine contacte deschise de la o borna pana la retea
function drum(S,st){const G=caiSim(S),D=new Map([[st,0]]),pr=new Map(),q=[st];let end=-1;
  while(q.length){const u=q.shift();if(G.src.has(u)){end=u;break}for(const[v,w,c,i,j]of G.adj.get(u)||[]){const nd=D.get(u)+w;if(nd<(D.get(v)??1e9)){D.set(v,nd);pr.set(v,[u,c,i,j,w]);w?q.push(v):q.unshift(v)}}}
  if(end<0)return{cost:1e9,L:[]};const L=[];for(let v=end;v!=st;){const[u,c,i,j,w]=pr.get(v);L.push({c,i,j,w});v=u}return{cost:D.get(end),L}}
const numeC=(S,x)=>{const b=S.B.get(x.c.id)||[];return(x.c.tag||DEF[x.c.tip].n)+(DEF[x.c.tip].pins.length>2||DEF[x.c.tip].contact?' '+b[x.j]+'-'+b[x.i]:'')};
function motiv(S,c){const d=DEF[c.tip],t=c.tag;if(d.iesiri){const s=S.s(c);return'iesirea regulatorului este deschisa: '+(!s.act?'regulatorul nu are tensiune de masura':s.man?'regulatorul este oprit manual':s.urm||'cos φ este deja la tinta, treapta nu este necesara')}if(d.master=='sig')return'siguranta este arsa (clic pe ea = inlocuire)';if(d.master=='aut')return'intrerupatorul este deschis sau a declansat (clic = inchidere)';
  if(d.master=='cmd')return d.k=='nc'?'butonul este apasat':'butonul nu este apasat';const m=S.master[t];if(!m)return`nu exista bobina sau buton cu eticheta ${t}`;
  const a=S.actc(c),md=DEF[m.tip].master,st=md=='bobina'?(a?`bobina ${t} este alimentata`:`bobina ${t} nu este alimentata`):md=='cmd'?(a?`${t} este apasat`:`${t} nu este apasat`):md=='termic'?(a?`releul termic ${t} a declansat`:`${t} nu a declansat`):a?`${t} este actionat`:`${t} nu este actionat`;
  if(d.timp&&['TON','TOFF','TIMP','SCARA'].includes(m.tip)){const k=stareT(m.tip,m,S.s(m),S.dev[t]);if(k.faza=='numara')return`contact temporizat, releul ${t} numara: mai sunt ${fmt(k.rest,1)} s din ${fmt(k.t,1)} s pana comuta`;if(m.tip=='TON'&&!a)return`contact temporizat NO deschis: bobina ${t} nu este alimentata (temporizarea porneste abia cand bobina primeste tensiune)`}
  return(a?'contact NC deschis, ':'contact NO deschis, ')+st}
function explica(S,c){const d=DEF[c.tip];if(d.contact||d.np||d.pins.length!=2||!(d.master=='bobina'||['Semnalizare','Sarcini'].includes(d.cat)))return null;
  const a=drum(S,S.nod(c,0)),b=drum(S,S.nod(c,1)),on=d.master=='bobina'?!!S.s(c).ali:!!S.s(c).act,br=S.B.get(c.id)||['1','2'],sw=x=>comutator(DEF[x.c.tip])&&DEF[x.c.tip].cat!='Masura';
  const lista=x=>x.L.filter(sw).map(y=>numeC(S,y)).join(' → ')||'legatura directa';let t,ids=new Set(),ok=new Set();
  if(on){t=`\n\nDE CE FUNCTIONEAZA\nborna ${br[0]}: retea → ${lista(a)}\nborna ${br[1]}: retea → ${lista(b)}`;[...a.L,...b.L].forEach(x=>ok.add(x.c.id))}
  else{const bl=[a,b].filter(x=>x.cost>0&&x.cost<1e9).flatMap(x=>x.L.filter(y=>y.w));if(a.cost>=1e9||b.cost>=1e9)t=`\n\nDE CE NU FUNCTIONEAZA\nborna ${a.cost>=1e9?br[0]:br[1]} nu are nicio legatura cu reteaua`;
    else if(bl.length){t='\n\nDE CE NU FUNCTIONEAZA\nCalea curentului este intrerupta de:\n'+bl.map(x=>'• '+numeC(S,x)+': '+motiv(S,x.c)).join('\n');bl.forEach(x=>ids.add(x.c.id))}
    else{const u=S.u(c,0,1).t;t=`\n\nDE CE NU FUNCTIONEAZA\nAmbele borne sunt legate la retea, dar tensiunea pe aparat este ${fmt(u,0)} V`+(u<5?': capetele sunt pe acelasi potential (de ex. faza-faza aceeasi sau N-N).':' (prea mica pentru tensiunea lui nominala).')}}
  return{t,ids,ok}}
// etichete cu tensiunea si curentul langa consumatori, marcarea contactelor care blocheaza
function didactic(i){const S=E.sim,F=E.doc.foi[i],tm=performance.now()/1000;cx.setLineDash([]);cx.textBaseline='middle';cx.textAlign='left';
  for(const c of F.comps){const d=DEF[c.tip],s=S.s(c);let L=null,on=0,tim=0;
    if(d.motor){if(s.act||(s.I||0)>.05){L=[fmt(s.I||0,1)+' A',Math.round(Math.abs(s.w||0)*ns(num(c.par.n,1450)))+' rot/min'];on=1}}
    else if(c.tip=='BCAP3'||c.tip=='RL3'){const u=S.u(c,0,1).ac;if(u>1){const I=S.imax(c);L=[fmt(u,0)+' V',fmt(I,1)+' A',c.tip=='BCAP3'?fmt((s.Qr||0)/1000,1)+' kvar':fmt(I*u*S3*num(c.par.cos,.75)/1000,1)+' kW'];on=1}}
    else if(!d.contact&&!d.np&&d.pins.length==2&&(d.master=='bobina'||['Semnalizare','Sarcini'].includes(d.cat))){const u=S.u(c,0,1).t;if(u>1){const I=S.imax(c);L=[fmt(u,0)+' V',I<1?fmt(I*1000,0)+' mA':fmt(I,1)+' A'];on=d.master=='bobina'?s.ali:s.act}
      if(['TON','TOFF','TIMP','SCARA'].includes(c.tip)){const k=stareT(c.tip,c,s,S.dev[c.tag]);(L??=[]).push(k.faza=='numara'?`numara: ${fmt(k.t*k.f,1)} / ${fmt(k.t,1)} s`:k.faza=='gata'?'timp scurs: contacte comutate':k.faza=='excitat'?'contacte comutate':`repaus (t = ${fmt(k.t,1)} s)`);tim=1}}
    if(L){cx.font='bold 2.3px SchemaFont';const b=cutie(c),w=Math.max(...L.map(x=>cx.measureText(x).width))+1.6,h=L.length*2.8+.8,jos=d.pins.length>2,x=jos?(b[0]+b[2]-w)/2:b[2]+1.4+(tim?3:0),y=jos?b[3]+1.2:(b[1]+b[3])/2-h/2;
      cx.fillStyle='#ffffffee';cx.strokeStyle=on?'#16a34a':'#94a3b8';cx.lineWidth=.22;cx.beginPath();cx.roundRect(x,y,w,h,.8);cx.fill();cx.stroke();cx.fillStyle=on?'#14532d':'#64748b';L.forEach((t,k)=>cx.fillText(t,x+.8,y+.4+1.4+k*2.8))}
    if(E.expl&&E.expl.fi==i){const b=cutie(c);if(E.expl.ids.has(c.id)){cx.strokeStyle=`rgba(220,38,38,${.55+.45*Math.sin(tm*7)})`;cx.lineWidth=.7;cx.beginPath();cx.roundRect(b[0]-2.2,b[1]-2.2,b[2]-b[0]+4.4,b[3]-b[1]+4.4,2);cx.stroke()}
      else if(E.expl.ok.has(c.id)){cx.strokeStyle='#16a34a';cx.lineWidth=.45;cx.setLineDash([1.2,.8]);cx.beginPath();cx.roundRect(b[0]-1.8,b[1]-1.8,b[2]-b[0]+3.6,b[3]-b[1]+3.6,1.6);cx.stroke();cx.setLineDash([])}}}}
function didacticOn(v){E.did=v;localStorage.setItem('schr_did',v?'1':'0');if(E.sim)E.sim.did=v;const l=$('#legenda');if(l)l.hidden=!(E.sim&&v);redes()}
// ecran complet: planșa ocupa tot ecranul; panoul din dreapta apare doar cand e nevoie de el
function ecranComplet(){const on=!document.body.classList.contains('mare');document.body.classList.toggle('mare',on);try{if(on&&!document.fullscreenElement)document.documentElement.requestFullscreen?.()?.catch(()=>{});if(!on&&document.fullscreenElement)document.exitFullscreen?.()?.catch(()=>{})}catch(e){}$('#bfull')?.classList.toggle('act',on);setTimeout(incadreaza,120)}
document.addEventListener('fullscreenchange',()=>{if(!document.fullscreenElement&&document.body.classList.contains('mare')){document.body.classList.remove('mare');$('#bfull')?.classList.remove('act');setTimeout(incadreaza,120)}});
