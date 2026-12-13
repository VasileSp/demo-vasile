// ---------- fereastra analizorului de armonici: spectru, forma de unda, raport text ----------
const CUL_F=['#a16207','#111827','#6b7280','#2563eb'];
// marimi derivate pentru o faza: componente efective (h=1 + armonici), THD, valoare efectiva, factor de varf, factor K
function armFaza(s,mar,k){const f1=mar=='I'?s.I1[k]:s.U1[k],src=mar=='I'?s.o.I:s.o.U,L=[[1,f1||[0,0]]].concat(HARM.map(h=>[h,src[h]?.[k]||[0,0]])),b=mC(f1);
  const rms=Math.sqrt(L.reduce((a,[,q])=>a+mC(q)**2,0)),thd=b>1e-3?Math.sqrt(L.slice(1).reduce((a,[,q])=>a+mC(q)**2,0))/b*100:0;
  let vmax=0;const und=[];for(let i=0;i<=200;i++){const t=i/200,v=L.reduce((a,[h,q])=>a+Math.SQRT2*(q[0]*Math.cos(2*Math.PI*h*t)-q[1]*Math.sin(2*Math.PI*h*t)),0);und.push(v);vmax=Math.max(vmax,Math.abs(v))}
  const fund=und.map((_,i)=>Math.SQRT2*(L[0][1][0]*Math.cos(2*Math.PI*i/200)-L[0][1][1]*Math.sin(2*Math.PI*i/200)));
  const s2=L.slice(1).reduce((a,[,q])=>a+mC(q)**2,0)+b*b,K=s2?L.reduce((a,[h,q])=>a+h*h*mC(q)**2,0)/s2:1;
  return{L,b,rms,thd,cf:rms>1e-6?vmax/rms:0,K,und,fund}}
function evaluareArm(S,c,s){const R=[],Un=num(c.par.Un,230),tu=Math.max(...s.thdU),ti=Math.max(...s.thdI.slice(0,3));
  if(tu>8)R.push(`[!] THD tensiune ${fmt(tu,1)} % > 8 %: depaseste limita SR EN 50160. Echipamentele sensibile pot functiona defectuos.`);else if(tu>5)R.push(`[i] THD tensiune ${fmt(tu,1)} %: in limita SR EN 50160 (8 %), dar peste 5 % recomandat in instalatii industriale (IEEE 519).`);else R.push(`[ok] THD tensiune ${fmt(tu,1)} %: tensiune de calitate buna (sub 5 %).`);
  for(const h of HARM){const v=Math.max(...[0,1,2].map(k=>mC(s.o.U[h]?.[k])))/Un*100;if(v>LIM_U[h])R.push(`[!] Armonica ${h} de tensiune ${fmt(v,2)} % din Un > limita ${LIM_U[h]} %.`)}
  if(ti>40)R.push(`[!] THD curent ${fmt(ti,0)} %: consumatori puternic neliniari. Masuri: bobina de retea 3-4 % la convertizoare, redresor cu 12 pulsuri, filtru pasiv acordat pe 5 si 7, sau filtru activ.`);else if(ti>15)R.push(`[i] THD curent ${fmt(ti,0)} %: poluare armonica moderata. Verificati incalzirea cablurilor si a transformatorului.`);else R.push(`[ok] THD curent ${fmt(ti,0)} %: poluare armonica redusa.`);
  const I1=Math.max(...[0,1,2].map(k=>mC(s.I1[k])));if(I1>.1&&s.Irms[3]>.5*Math.max(...s.Irms.slice(0,3)))R.push(`[!] Curentul efectiv din nul (${fmt(s.Irms[3],1)} A) este ${fmt(s.Irms[3]/Math.max(...s.Irms.slice(0,3))*100,0)} % din curentul de faza: armonicile 3, 9, 15 se aduna pe nul. Nulul trebuie dimensionat cel putin cat faza (sau mai mare).`);
  // rezonanta cu condensatoarele din schema
  let Qc=0;for(const b of S.R)if(b.y[1]>0&&!b.det&&b.fel!='sursa'&&S.viu(b.a)){const u=mC(S.dv(b.a,b.b));Qc+=b.y[1]*u*u}
  if(Qc>100){const Ssc=3*Un*Un*S.gs,hr=Math.sqrt(Ssc/Qc);R.push(`[i] Condensatoare fara bobine de dezacord in schema: Q ≈ ${fmt(Qc/1000,1)} kvar. Rezonanta paralel cu reteaua (Scc ≈ ${fmt(Ssc/1e6,2)} MVA) la h ≈ √(Scc/Q) = ${fmt(hr,1)} (${fmt(hr*50,0)} Hz).`);
    const ap=HARM.filter(h=>Math.abs(hr-h)<1.6&&Math.max(...[0,1,2].map(k=>mC(s.o.U[h]?.[k])))/Un*100>.3);
    if(ap.length)R.push(`[!] Rezonanta cade langa armonica ${ap.join(', ')}: curentii acestor armonici sunt AMPLIFICATI intre retea si condensatoare (vezi spectrul), condensatoarele se supraincalzesc. Solutie: trepte cu bobine de dezacord p = 7 % (rezonanta serie la 189 Hz, sub armonica 5) sau schimbarea puterii bateriei.`)}
  return R}
function textArm(S,c){const s=S.s(c),T=[],r=(x,w=9)=>String(x).padStart(w);
  T.push(`RAPORT ANALIZOR DE ARMONICI ${c.tag}   t = ${fmt(S.t,1)} s`,'='.repeat(64),'');
  T.push('Faza   U1[V]  THDu[%]   I1[A]  Irms[A]  THDi[%]  Fvarf   K');
  for(let k=0;k<4;k++){const u=k<3?armFaza(s,'U',k):null,i=armFaza(s,'I',k);T.push(`${['L1','L2','L3','N '][k]}  ${r(u?fmt(u.b,1):'-',7)}  ${r(u?fmt(u.thd,2):'-',7)}  ${r(fmt(i.b,2),7)}  ${r(fmt(i.rms,2),7)}  ${r(k<3?fmt(i.thd,1):'-',7)}  ${r(fmt(i.cf,2),5)}  ${r(fmt(i.K,2),5)}`)}
  T.push('','Spectru pe faze (valori efective):','  h   f[Hz]   U L1[V]  %Un   lim%    I L1[A]  I L2[A]  I L3[A]   I N[A]');
  const Un=num(c.par.Un,230);for(const h of HARM){const u=mC(s.o.U[h]?.[0]),I=[0,1,2,3].map(k=>mC(s.o.I[h]?.[k]));if(Math.max(u,...I)<1e-4)continue;
    T.push(`${r(h,3)} ${r(h*50,7)} ${r(fmt(u,2),9)} ${r(fmt(u/Un*100,2),5)} ${r(LIM_U[h],5)}${u/Un*100>LIM_U[h]?'!':' '} ${I.map(x=>r(fmt(x,2),8)).join(' ')}`)}
  T.push('','EVALUARE:',...evaluareArm(S,c,s),'','Fvarf = factor de varf (sinusoida = 1,41); K = factor K al transformatorului (sinusoida = 1).');return T.join('\n')}
function deseneazaSpectru(cv,s,mar,k,Un){const g=cv.getContext('2d'),W=cv.width,H=cv.height;g.clearRect(0,0,W,H);const f=armFaza(s,mar,k),x0=44,y0=H-26,w=(W-x0-10)/HARM.length;
  const v=HARM.map((h,i)=>mar=='U'?mC(f.L[i+1][1])/Un*100:f.b>1e-3?mC(f.L[i+1][1])/f.b*100:0),top=Math.max(mar=='U'?7:10,...v)*1.15;
  g.font='11px Segoe UI';g.fillStyle='#64748b';g.strokeStyle='#e2e8f0';g.textAlign='right';for(let i=0;i<=4;i++){const y=y0-(y0-12)*i/4;g.beginPath();g.moveTo(x0,y);g.lineTo(W-6,y);g.stroke();g.fillText(fmt(top*i/4,1)+'%',x0-4,y+4)}
  g.textAlign='center';HARM.forEach((h,i)=>{const hh=(y0-12)*v[i]/top,x=x0+i*w+w*.18,lim=mar=='U'?LIM_U[h]:null;g.fillStyle=lim!=null&&v[i]>lim?'#dc2626':mar=='U'?'#f97316':'#0284c7';g.fillRect(x,y0-hh,w*.64,hh);
    if(lim!=null){const y=y0-(y0-12)*Math.min(lim,top)/top;g.strokeStyle='#16a34a';g.setLineDash([3,2]);g.beginPath();g.moveTo(x-2,y);g.lineTo(x+w*.64+2,y);g.stroke();g.setLineDash([])}
    g.fillStyle='#334155';g.fillText(h,x+w*.32,y0+13);if(v[i]>=.5){g.fillStyle='#0f172a';g.fillText(fmt(v[i],v[i]<10?1:0),x+w*.32,y0-hh-3)}});
  g.textAlign='left';g.fillStyle='#0f172a';g.font='bold 12px Segoe UI';g.fillText(`${mar=='U'?'Tensiune':'Curent'} ${['L1','L2','L3','N'][k]}: armonici in % din ${mar=='U'?'Un':'fundamentala'}   THD = ${fmt(f.thd,mar=='U'?2:1)} %`,x0,12);
  g.font='10px Segoe UI';g.fillStyle='#64748b';g.fillText('ordin h',W-50,H-2);if(mar=='U'){g.fillStyle='#16a34a';g.fillText('- - limita SR EN 50160',x0+250,H-2)}}
function deseneazaUnda(cv,s,mar,k){const g=cv.getContext('2d'),W=cv.width,H=cv.height;g.clearRect(0,0,W,H);const f=armFaza(s,mar,k),m=Math.max(1e-9,...f.und.map(Math.abs),...f.fund.map(Math.abs))*1.1,x0=44,y=v=>H/2-v/m*(H/2-14),x=i=>x0+(W-x0-8)*i/200;
  g.font='11px Segoe UI';g.strokeStyle='#e2e8f0';g.beginPath();g.moveTo(x0,H/2);g.lineTo(W-6,H/2);g.stroke();g.fillStyle='#64748b';g.textAlign='right';g.fillText(fmt(m,m<10?1:0),x0-4,18);g.fillText('-'+fmt(m,m<10?1:0),x0-4,H-10);g.textAlign='center';[0,5,10,15,20].forEach(t=>g.fillText(t+' ms',x(t*10),H-1));
  g.strokeStyle='#94a3b8';g.setLineDash([4,3]);g.beginPath();f.fund.forEach((v,i)=>i?g.lineTo(x(i),y(v)):g.moveTo(x(i),y(v)));g.stroke();g.setLineDash([]);
  g.strokeStyle=CUL_F[k]=='#111827'?'#0f172a':mar=='U'?'#ea580c':CUL_F[k];g.lineWidth=2;g.beginPath();f.und.forEach((v,i)=>i?g.lineTo(x(i),y(v)):g.moveTo(x(i),y(v)));g.stroke();g.lineWidth=1;
  g.textAlign='left';g.fillStyle='#0f172a';g.font='bold 12px Segoe UI';g.fillText(`Forma de unda ${mar=='U'?'u':'i'} ${['L1','L2','L3','N'][k]} (o perioada) - linie plina: reala, punctat: fundamentala.  Efectiv ${fmt(f.rms,2)} ${mar=='U'?'V':'A'}, factor de varf ${fmt(f.cf,2)}`,x0,12)}
function dlgArmonici(c){if(!E.sim)return;let mar='I',k=0;const sel=(o,v,f)=>el('select',{onchange:e=>{f(e.target.value);arata()}},o.map(([a,b])=>el('option',{value:a,textContent:b,selected:a==v})));
  const c1=el('canvas',{width:960,height:210,style:'width:100%;border:1px solid #e2e8f0;border-radius:6px'}),c2=el('canvas',{width:960,height:180,style:'width:100%;border:1px solid #e2e8f0;border-radius:6px;margin-top:6px'}),
    pre=el('pre',{style:'font:12px Consolas,monospace;background:#f8fafc;border:1px solid #e2e8f0;border-radius:6px;padding:8px;max-height:260px;overflow:auto;white-space:pre;margin-top:6px'});
  const bara=el('div',{style:'display:flex;gap:10px;align-items:center'},el('span',{textContent:'Marime:'}),sel([['I','Curent'],['U','Tensiune']],mar,v=>mar=v),el('span',{textContent:'Faza:'}),sel([['0','L1'],['1','L2'],['2','L3'],['3','N (doar curent)']],'0',v=>k=+v),
    el('span',{className:'nota',textContent:'Valorile se actualizeaza in timp real cat timp simularea ruleaza.'}));
  const arata=()=>{const S=E.sim;if(!S)return;const s=S.s(c);if(!s.o){pre.textContent='Analizorul nu are inca masuratori.';return}const kk=mar=='U'&&k==3?0:k;deseneazaSpectru(c1,s,mar,kk,num(c.par.Un,230));deseneazaUnda(c2,s,mar,kk);pre.textContent=s.act?textArm(S,c):'Analizorul nu este sub tensiune.'};
  const D=dialog(`Analizor de armonici ${c.tag}`,[bara,c1,c2,pre],[['Copiaza raportul',()=>{navigator.clipboard?.writeText(pre.textContent);toast('Raportul a fost copiat.','ok');return false}],['Pune raportul pe plansa',()=>{const F=E.doc.foi[E.fi];modif(()=>F.comps.push(compNou('TEXT',c.x+30,c.y,{txt:pre.textContent,h:1.8,b:false,cul:'#111827'})));toast('Raportul a fost pus pe plansa, langa analizor.','ok');return false}],['Inchide',()=>{}]],'xl');
  arata();const t=setInterval(()=>{if(!document.body.contains(D.d)||!E.sim)return clearInterval(t);arata()},500)}
// demonstratii pentru manual: SchemaRelee.html#demo-armonici (fereastra analizorului) sau #demo-armonici-schema / #demo-armonici-u
addEventListener('load',()=>setTimeout(()=>{const h=location.hash;if(!h.startsWith('#demo-armonici'))return;incarca(genereaza('armonici',30));pornesteSim();for(let i=0;i<25;i++)E.sim.step(.02);redes();
  setTimeout(()=>{const c=E.doc.foi[0].comps.find(x=>x.tip=='ARM');if(h=='#demo-armonici-schema')return;dlgArmonici(c);if(h=='#demo-armonici-u'){const s=document.querySelector('dialog select');s.value='U';s.dispatchEvent(new Event('change'))}},900)},300));
