// ---------- aparatajul din circuitul unui motor, redimensionat cand se schimba datele motorului ----------
const CONV=[1.5,2.3,3.1,4.1,5.5,7.5,9.5,12,16,23,31,38,45,61,75,91,112,150,180,216,260,325,400,480];
const eMotor3=c=>['M3','M6','MD','MRB'].includes(c.tip);
// pentru fiecare aparat de forta: motoarele alimentate prin el si fractia din curentul nominal
function aparatajMotoare(doc){const N=retele(doc),C=[...N.comp.values()].map(x=>x[0]),nod=(c,i)=>N.pin.get(c.id+':'+i);const leg=new Map(),add=(n,x)=>{if(!leg.has(n))leg.set(n,[]);leg.get(n).push(x)};
  const PT=C.filter(c=>DEF[c.tip].np>=3);for(const c of PT)for(let i=0;i<3;i++){const a=nod(c,i),b=nod(c,i+DEF[c.tip].np);add(a,[b,c]);add(b,[a,c])}
  // distanta de la sursa, in aparate: spre motor distanta creste
  const dist=new Map();let q=N.L.filter(n=>n.surse.size).map(n=>n.i);const areSursa=q.length>0;q.forEach(n=>dist.set(n,0));while(q.length){const u=[];for(const n of q)for(const[b]of leg.get(n)||[])if(!dist.has(b)){dist.set(b,dist.get(n)+1);u.push(b)}q=u}
  const sus=st=>{const A=new Set(),v=new Set(st),s=[...st];while(s.length){const n=s.pop();for(const[b,c]of leg.get(n)||[]){if(areSursa&&dist.has(n)&&!(dist.get(b)<dist.get(n)))continue;A.add(c);if(!v.has(b)){v.add(b);s.push(b)}}}return A};
  const R=new Map(),pune=(c,m,k)=>{if(!R.has(c))R.set(c,[]);R.get(c).push([m,k])};
  for(const m of C.filter(eMotor3)){const A=sus([0,1,2].map(i=>nod(m,i)));if(m.tip=='M3'){A.forEach(c=>pune(c,m,1));continue}
    // rotor bobinat: aparatele din circuitul rotoric duc curentul rotoric
    if(m.tip=='MRB'){A.forEach(c=>pune(c,m,1));const d=rbDate(m.par);sus([3,4,5].map(i=>nod(m,i))).forEach(c=>{if(!A.has(c))pune(c,m,d.I2/d.In)});continue}
    // Dahlander: pe 1U 1V 1W curentul turatiei mici, pe 2U 2V 2W al turatiei mari; puntea de stea duce jumatate din el
    if(m.tip=='MD'){const B=sus([3,4,5].map(i=>nod(m,i))),f1=InMD1(m.par)/InM(m.par),l=[0,1,2].map(i=>nod(m,i));new Set([...A,...B]).forEach(c=>pune(c,m,A.has(c)&&B.has(c)?Math.max(1,f1):B.has(c)?1:f1));
      for(const c of PT)if(c.tip=='KP3'&&!A.has(c)&&!B.has(c)&&[0,1,2,3,4,5].some(i=>l.includes(nod(c,i))))pune(c,m,.5);continue}
    const g=[3,4,5].map(i=>nod(m,i)),B=sus(g);new Set([...A,...B]).forEach(c=>pune(c,m,!B.size||A.has(c)&&B.has(c)?1:1/S3));
    for(const c of PT)if(c.tip=='KP3'&&!A.has(c)&&!B.has(c)&&[0,1,2,3,4,5].some(i=>g.includes(nod(c,i))))pune(c,m,1/3)}
  return R}
function dimens(c,I,comun){const p=c.par,minim=v=>v&&v>num(p.In)?{In:v}:{},x=f=>f?{In:f}:null;
  if(comun)return['KP3'].includes(c.tip)?minim(urm(CONT,I)):['SIG3','MCB3','MCB4','DISJ','SEP3','RCD'].includes(c.tip)?minim(urm(CAL,I*1.1)):{};
  switch(c.tip){case'KP3':return x(urm(CONT,I));case'SIG3':return x(urm(CAL,p.tip=='aM'?I:2*I));case'MCB3':case'MCB4':return x(urm(CAL,1.1*I));case'SEP3':case'RCD':return minim(urm(CAL,1.1*I));
    case'RT':case'DISJ':{const g=gamaT(I);return g&&{In:+I.toFixed(2),gama:g.join('-')}}case'VFD':case'SOFT':return x(urm(CONV,I))}return{}}
// intoarce lista modificarilor [eticheta, vechi, nou]; nou = null cand curentul depaseste gama
function actualizeazaMotor(doc,m){const R=[];for(const[c,L]of aparatajMotoare(doc)){if(!L.some(x=>x[0]==m))continue;const I=L.reduce((s,[k,f])=>s+InM(k.par)*f,0),n=dimens(c,I,L.length>1),v=valoare(c);if(!n){R.push([c.tag,v,null]);continue}Object.assign(c.par,n);if(valoare(c)!=v)R.push([c.tag,v,valoare(c)])}
  // bateriile automate de compensare: puterea reactiva a tuturor motoarelor pana la cos φ dorit
  const M=doc.foi.flatMap(F=>F.comps).filter(eMotor3);for(const F of doc.foi)for(const c of F.comps)if(c.tip=='BATA'){const ct=num(c.par.cos,.95),q=M.reduce((s,k)=>s+num(k.par.P)/num(k.par.eta,90)*100*Math.max(0,tgf(num(k.par.cos,.85))-tgf(ct)),0),Q=Math.max(5,Math.ceil(q/5)*5);if(Q!=num(c.par.Q)){R.push([c.tag,c.par.Q+' kvar',Q+' kvar']);c.par.Q=Q;c.par.n=trepteBaterie(Q).length}}
  return R}
// date tipice IE3 pentru puterea noua, pastrand numarul de poli
function dateTipice(p){const a=alegeMotor(num(p.P),num(p.U,400)),s=ns(num(p.n,1450));Object.assign(p,{cos:a.cos,eta:a.eta,n:Math.round(s*a.n/1500)})}
