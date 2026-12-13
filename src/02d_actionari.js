// ---------- actionari: convertizor de frecventa si softstarter ----------
// comanda pe 2 fire: contact intre COM si intrarea S (24 V interni, fara sursa exterioara)
const pinActionare=n=>[['L1',-10,-15],['L2',0,-15],['L3',10,-15],['U',-10,15],['V',0,15],['W',10,15],...n.map((x,i)=>[x,20,-10+5*i,'r'])];
const desenActionare=(g,c,s,n,sim)=>{P3.forEach(x=>{g.line(x,-15,x,-11);g.line(x,15,x,11)});n.forEach((x,i)=>{g.line(16,-10+5*i,20,-10+5*i);g.text(x,15.2,-10+5*i,1.9,{al:'r'})});caseta(g,s,-14,-11,16,11);
  if(!s){sim();return}const t=s.st,q=g.c;g.rect(-12.5,-9,20,8,'#1f2937');g.c=t.def?'#fca5a5':'#a7f3d0';g.text(t.v||'0',-2.5,-5,t.def?3.4:4.4,{b:1});g.c=q;g.text(t.l2||'',-2.5,2,2.3,{b:1});g.text(t.l3||'',-2.5,6,2.3)};
const liniiIn=(S,c)=>[[0,1],[1,2],[2,0]].map(([a,b])=>Math.hypot(...S.dv(S.nod(c,a),S.nod(c,b))));
const stampDI=(S,c,n)=>{if(S.s(c).ali)for(let i=1;i<n;i++)S.ram(c,6+i,6,[.01,0],null,24,'di'+i)};
const iIes=(S,c)=>Math.max(...[3,4,5].map(i=>{const q=S.ipin(c,i);return Math.hypot(q[0],q[1])}));
// alimentarea aparatului: tensiune prezenta, lipsa unei faze = defect
function alimentare(S,c,dt){const s=S.s(c),m=liniiIn(S,c),mx=Math.max(...m),mn=Math.min(...m),U=num(c.par.U,400);s.ali=mx>.7*U;if(s.ali&&mn<.7*mx){s.tl=(s.tl||0)+dt;if(s.tl>.2)defect(S,c,'LIPSA FAZA','lipseste o faza la intrare')}else s.tl=0;return(m[0]+m[1]+m[2])/3}
function defect(S,c,cod,t){const s=S.s(c);if(s.def)return;s.def=cod;S.ev('def',`${c.tag}: defect, ${t} (clic pe aparat = rearmare)`)}
function releuIesire(S,c,merge,atins){const s=S.s(c),d=S.d(c.tag),r=c.par.rel;s.on=merge;s.rau=!!s.def;d.on=d.q=r=='defect'?!!s.def:r=='regim atins'?atins:merge;if(merge!=!!s.m0)S.ev('rl',`${c.tag}: ${merge?'pornit':'oprit'}`);s.m0=merge}
const pRel=P('rel','Contactele cu aceeasi eticheta','functionare','sel',['functionare','regim atins','defect']);
const infoA=t=>(S,c)=>{const s=S.s(c);return`\nI iesire = ${fmt(s.I||0)} A${s.def?'\nDEFECT: '+s.def:''}\n${t}`};
const CV=['COM','S1','S2','S3'];
def('VFD','Convertizor de frecventa','Actionari','U',pinActionare(CV),[-14,-15,20,15],{np:3,optional:['S2','S3'],master:'bobina',click:'reset',val:c=>c.par.In+' A',
  par:[P('In','Curent nominal iesire [A]',10),P('U','Tensiune de linie [V]',400),P('f1','Frecventa de referinta [Hz]',50),P('f2','Frecventa treapta 2 (S3) [Hz]',20),P('fmax','Frecventa maxima [Hz]',50),P('acc','Timp accelerare 0-50 Hz [s]',5),P('dec','Timp franare 50-0 Hz [s]',5),pRel],
  draw(g,c,s){desenActionare(g,c,s,CV,()=>{g.line(-14,11,8,-11);g.text('~',-9,-6,6);g.text('~',4,5,6);g.text('f',8.2,5,4,{b:1})})},
  stamp(S,c){const s=S.s(c),n=S.nodInt(c),y=1e-5+(s.gin||0);for(let i=0;i<3;i++)S.ramn(c,i,n,[y,0]);stampDI(S,c,4);
    if(s.ies){const k=Math.abs(s.f)/50,U=num(c.par.U,400)/Math.sqrt(3)*Math.min(1,k+.015*Math.max(0,1-k)),d=s.f>0?1:-1;for(let i=0;i<3;i++){S.ram(c,3+i,-1,[Math.max(50,num(c.par.In,10)*.7),0],fazor(U,[0,-120*d,120*d][i]),0,'vfd');S.R[S.R.length-1].f=Math.abs(s.f)}}},
  upd(S,c,dt){const s=S.s(c),p=c.par,Ul=alimentare(S,c,dt),di=[1,2,3].map(i=>s.ali&&S.ir(c,'di'+i)>.1);s.f=s.f||0;s.I=s.ies?iIes(S,c):0;const In=num(p.In,10);
    if(s.I>2.2*In){s.to=(s.to||0)+dt;if(s.I>12*In||s.to>.1)defect(S,c,'SUPRACURENT',`supracurent la iesire (${fmt(s.I,1)} A, In = ${In} A)`)}else s.to=0;
    s.th=(s.th||0)+dt/60*((s.I/In)**2-(s.th||0));if(s.th>1.4)defect(S,c,'SUPRASARCINA','suprasarcina de durata');
    const fr=Math.min(num(p.fmax,50),di[2]?num(p.f2,20):s.ref??num(p.f1,50)),sens=di[0]==di[1]?0:di[0]?1:-1,tinta=s.def||!s.ali?0:sens*fr;
    if(s.def||!s.ali)s.f=0;else{const franeaza=Math.abs(tinta)<Math.abs(s.f)||tinta*s.f<0,pas=50*dt/Math.max(.05,num(franeaza?p.dec:p.acc,5)),e=tinta-s.f;s.f=Math.abs(e)<=pas?tinta:s.f+Math.sign(e)*pas}
    s.ies=Math.abs(s.f)>=1;let P=0;if(s.ies)for(const i of [3,4,5]){const q=S.ipin(c,i),n=S.nod(c,i);P-=S.Vr[n]*q[0]+S.Vi[n]*q[1]}s.P=P;s.gin=s.ali&&Ul>1?+(Math.max(0,P)/.96/Ul/Ul).toPrecision(3):0;
    s.v=s.def||(s.ali?fmt(Math.abs(s.f),1)+' Hz':'');s.l2=s.def?'DEFECT':!s.ali?'nealimentat':s.ies?(s.f>0?'inainte':'inapoi'):'gata, ref '+fmt(fr,0)+' Hz';s.l3=s.ies?fmt(s.I,1)+' A  '+fmt(P/1000)+' kW':'';s.txt=s.def?'defect':s.v;
    releuIesire(S,c,s.ies,s.ies&&Math.abs(s.f-tinta)<.01)},
  reset(S,c){const s=S.s(c);if(s.def){s.def='';s.th=0;s.f=0;S.ev('cm',c.tag+': defect rearmat')}else{const m=num(c.par.fmax,50),r=s.ref??num(c.par.f1,50);s.ref=r>=m-.01?Math.min(10,m):Math.min(m,r+10);S.ev('cm',`${c.tag}: referinta ${fmt(s.ref,0)} Hz`)}},
  info:infoA('Clic = referinta +10 Hz (in defect: rearmare).\nCOM-S1 inainte, COM-S2 inapoi, COM-S3 treapta 2.')});
const CS=['COM','S1'];
def('SOFT','Softstarter','Actionari','U',pinActionare(CS),[-14,-15,20,15],{np:3,master:'bobina',click:'reset',val:c=>c.par.In+' A',
  par:[P('In','Curent nominal [A]',10),P('U','Tensiune de linie [V]',400),P('us','Tensiune initiala [%]',40),P('acc','Rampa de pornire [s]',5),P('dec','Rampa de oprire [s]',2),P('lim','Limitare curent [x In]',4),pRel],
  draw(g,c,s){desenActionare(g,c,s,CS,()=>{g.poly([[-12,-1],[-5,-8],[6,-8]]);g.poly([[-7,3],[-3,3],[-3,7]]);g.poly([[-7,1],[-7,9],[-1,5]],true);g.line(-1,1,-1,9);g.line(-12,5,-7,5);g.line(-1,5,5,5)})},
  // in rampa: iesirea are tensiunea redusa, iar intrarea da acelasi curent; la capatul rampei se inchide by-pass-ul
  stamp(S,c){const s=S.s(c);for(const[a,b]of [[0,1],[1,2],[2,0]])S.ram(c,a,b,[1e-5,0]);stampDI(S,c,2);if(s.byp)return stampPoli(S,c,3,true);if(!(s.a>0)||!S.Vr)return;
    for(let i=0;i<3;i++){const n=S.nod(c,i),e=[S.Vr[n]||0,S.Vi[n]||0],q=S.ipin(c,i+3);S.ram(c,i+3,-1,[Math.max(50,num(c.par.In,10)*.7),0],[e[0]*s.a,e[1]*s.a],0,'vfd');S.ram(c,i,-1,[1e-3,0],[e[0]+q[0]/1e-3,e[1]+q[1]/1e-3],0,'inj')}},
  upd(S,c,dt){const s=S.s(c),p=c.par,In=num(p.In,10),u0=Math.min(1,Math.max(.1,num(p.us,40)/100));alimentare(S,c,dt);const cmd=s.ali&&S.ir(c,'di1')>.1;s.I=s.a>0||s.byp?iIes(S,c):0;
    if(s.I>12*In)defect(S,c,'SCURTCIRCUIT',`scurtcircuit la iesire (${fmt(s.I,0)} A)`);s.th=(s.th||0)+dt/60*((s.I/In)**2-(s.th||0));if(s.th>2.5)defect(S,c,'SUPRASARCINA','suprasarcina de durata');
    if(s.def||!s.ali){s.a=0;s.byp=false}else if(cmd){if(!s.byp){if(!s.a)s.a=u0;else if(s.I<num(p.lim,4)*In)s.a=Math.min(1,s.a+(1-u0)*dt/Math.max(.05,num(p.acc,5)));if(s.a>=1)s.byp=true}}
    else if(s.a>0){s.byp=false;s.a-=(1-u0)*dt/Math.max(.05,num(p.dec,2));if(s.a<u0)s.a=0}
    const on=s.a>0;s.v=s.def||(s.ali?fmt((s.a||0)*100,0)+' %':'');s.l2=s.def?'DEFECT':!s.ali?'nealimentat':s.byp?'BY-PASS':on?(cmd?'rampa pornire':'rampa oprire'):'gata';s.l3=on?fmt(s.I,1)+' A':'';s.txt=s.def?'defect':s.v;releuIesire(S,c,on,!!s.byp)},
  reset(S,c){const s=S.s(c);if(s.def){s.def='';s.th=0;S.ev('cm',c.tag+': defect rearmat')}},info:infoA('Contact inchis intre COM si S1 = pornire. Clic = rearmare dupa defect.')});
