// ---------- PDF vectorial, cu font inclus (diacritice) si indicator cu campuri completabile ----------
const b64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
const enc=s=>{const r=new Uint8Array(s.length);for(let i=0;i<s.length;i++)r[i]=s.charCodeAt(i)&255;return r};
async function comprima(u){const s=new Blob([u]).stream().pipeThrough(new CompressionStream('deflate'));return new Uint8Array(await new Response(s).arrayBuffer())}
const hex4=n=>n.toString(16).padStart(4,'0');
const utf16=s=>'<FEFF'+[...String(s)].flatMap(c=>c.split('')).map(c=>hex4(c.charCodeAt(0))).join('')+'>';
class GPdf extends G{
  constructor(H){super();this.H=H;this.o=['1 J 1 j'];this.k=72/25.4;this.u=new Set()}
  n(v){return +(v*this.k).toFixed(2)}xy(x,y){return this.n(x)+' '+this.n(this.H-y)}
  cul(c,op){if(!c||c[0]!='#')c='#000000';if(c.length==4)c='#'+[...c.slice(1)].map(x=>x+x).join('');let v=[1,3,5].map(i=>parseInt(c.slice(i,i+2),16)/255);if(c.length==9){const a=parseInt(c.slice(7),16)/255;v=v.map(x=>x*a+1-a)}return v.map(x=>+x.toFixed(3)).join(' ')+' '+op}
  _s(){return this.cul(this.c,'RG')+' '+this.n(this.w)+' w ['+(this.d||[]).map(v=>this.n(v)).join(' ')+'] 0 d'}
  _op(f){return f?(this.w>0?'B':'f'):'S'}
  _poly(p,inc,f){this.o.push(this._s(),f?this.cul(f,'rg'):'',p.map((q,i)=>this.xy(q[0],q[1])+(i?' l':' m')).join(' ')+(inc?' h ':' ')+this._op(f))}
  _circle(a,b,r,f){const k=r*.5523;const c=(...q)=>{let s='';for(let i=0;i<6;i+=2)s+=this.xy(q[i],q[i+1])+' ';return s+'c'};
    this.o.push(this._s(),f?this.cul(f,'rg'):'',this.xy(a+r,b)+' m',c(a+r,b+k,a+k,b+r,a,b+r),c(a-k,b+r,a-r,b+k,a-r,b),c(a-r,b-k,a-k,b-r,a,b-r),c(a+k,b-r,a+r,b-k,a+r,b),'h '+this._op(f))}
  _text(s,a,b,h,al,bold,rot){const w=latText(s,h,bold),dx=al=='c'?-w/2:al=='r'?-w:0,F=FONTURI[bold?'b':'n'];let x=a,y=b,m='1 0 0 1';if(rot==90){y-=dx;x+=h*.36;m='0 1 -1 0'}else{x+=dx;y+=h*.36}
    this.o.push(`BT ${this.cul(this.c,'rg')} /${bold?'FB':'FN'} ${this.n(h)} Tf ${m} ${this.xy(x,y)} Tm <${[...s].map(c=>hex4((F.map[c.codePointAt(0)]||F.map[63])[0])).join('')}> Tj ET`)}
}
class PdfDoc{
  constructor(){this.ob=[null]}
  add(x){this.ob.push(x);return this.ob.length-1}
  async flux(u,d=''){const z=await comprima(typeof u=='string'?enc(u):u);return this.add({d:`<<${d}/Filter/FlateDecode/Length ${z.length}>>`,z})}
  async font(F,nume){const t=b64(F.b64),ff=await this.flux(t,`/Length1 ${t.length}`);
    const fd=this.add(`<</Type/FontDescriptor/FontName/${nume}/Flags 4/FontBBox[-1020 -460 1800 1240]/ItalicAngle 0/Ascent 928/Descent -236/CapHeight 729/StemV ${nume.includes('Bold')?140:80}/FontFile2 ${ff} 0 R>>`);
    const e=Object.entries(F.map).map(([u,g])=>[+u,g[0],g[1]]).sort((a,b)=>a[1]-b[1]);
    const cid=this.add(`<</Type/Font/Subtype/CIDFontType2/BaseFont/${nume}/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>/FontDescriptor ${fd} 0 R/DW 600/CIDToGIDMap/Identity/W[${e.map(x=>x[1]+'['+x[2]+']').join('')}]>>`);
    let cm='/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /U def /CMapType 2 def 1 begincodespacerange <0000> <ffff> endcodespacerange\n';for(let i=0;i<e.length;i+=100){const s=e.slice(i,i+100);cm+=s.length+' beginbfchar\n'+s.map(x=>`<${hex4(x[1])}> <${hex4(x[0])}>`).join('\n')+'\nendbfchar\n'}
    const tu=await this.flux(cm+'endcmap end end');
    return this.add(`<</Type/Font/Subtype/Type0/BaseFont/${nume}/Encoding/Identity-H/DescendantFonts[${cid} 0 R]/ToUnicode ${tu} 0 R>>`)}
  final(root,info){const B=[],of=[];let l=0;const w=s=>{const u=typeof s=='string'?enc(s):s;B.push(u);l+=u.length};w('%PDF-1.7\n%\xe2\xe3\xcf\xd3\n');
    for(let i=1;i<this.ob.length;i++){const o=this.ob[i];of[i]=l;w(i+' 0 obj\n');if(typeof o=='string')w(o);else{w(o.d+'\nstream\n');w(o.z);w('\nendstream')}w('\nendobj\n')}
    const x=l;w(`xref\n0 ${this.ob.length}\n0000000000 65535 f \n`+of.slice(1).map(v=>String(v).padStart(10,'0')+' 00000 n \n').join('')+`trailer\n<</Size ${this.ob.length}/Root ${root} 0 R/Info ${info} 0 R>>\nstartxref\n${x}\n%%EOF`);return new Blob(B,{type:'application/pdf'})}
}
// tabele (lista de aparate, conexiuni, breviar) pe coli A4 cu acelasi indicator
function paginiTabel(titlu,cap,lat,randuri){const H=297,sus=24,jos=H-50,pag=[];let y=1e9,p=null;
  const rupe=(t,w,h)=>{const r=[];for(const par of String(t).split('\n')){let l='';for(const c of par.split(' ')){const n=l?l+' '+c:c;if(l&&latText(n,h)>w){r.push(l);l=c}else l=n}r.push(l)}return r};
  const nou=()=>{p=[];pag.push(p);y=sus;if(cap){p.push({f:'#1e3a5f',y,h:6,c:cap.map(t=>[t]),cap:1});y+=6}};
  for(const r of randuri){const un=r.titlu||r.nota;const c=un?[[un]]:r.map((t,i)=>rupe(t,lat[i]-2.4,2.3));const n=un?rupe(un,178,r.titlu?3:2.2):null;const h=r.titlu?9:un?n.length*3.4+1.6:Math.max(...c.map(x=>x.length))*3.3+1.9;if(y+h>jos||!p)nou();p.push({y,h,c:un?[n]:c,tit:!!r.titlu,nota:!!r.nota,er:r.er,imp:!un&&randuri.indexOf(r)%2});y+=h}
  if(!p)nou();return pag.map((r,i)=>({titlu,r,lat,i,n:pag.length}))}
function deseneazaTabel(g,t){g.loc(0,0).st('#000',.2);g.text(t.titlu+(t.n>1?` (${t.i+1}/${t.n})`:''),110,17,4.2,{b:1});for(const r of t.r){let x=20;g.w=.15;
    if(r.tit){g.c='#1e3a5f';g.text(r.c[0][0],21,r.y+5.6,3,{al:'l',b:1});g.line(20,r.y+8.6,200,r.y+8.6);g.c='#000';continue}
    if(r.nota){g.c=r.er?'#b45309':'#15803d';r.c[0].forEach((s,i)=>g.text(s,21,r.y+2.4+i*3.4,2.2,{al:'l'}));g.c='#000';continue}
    r.c.forEach((c,i)=>{g.c='#9aa5b1';g.rect(x,r.y,t.lat[i],r.h,r.cap?r.f:r.imp?'#f2f6fa':null);g.c=r.cap?'#ffffff':'#000';c.forEach((s,j)=>g.text(s,x+1.2,r.y+(r.cap?3:2.5)+j*3.3,2.3,{al:'l',b:!!r.cap}));x+=t.lat[i]});g.c='#000'}}
function randuriBreviar(doc){const R=[];for(const k of doc.calc){const c=CALC.find(x=>x.id==k.id);if(!c)continue;R.push({titlu:c.n});c.i.forEach(i=>R.push([i.l,String(k.v[i.k]),'data']));for(const r of calculeaza(c,k.v))R.push(Array.isArray(r)?[r[0],val3(r[1])+' '+(r[2]||''),'rezultat']:{nota:r.ok||r.avert,er:!!r.avert})}return R}
// o: {foi:[indici], cul, completabil, aparate, conexiuni, breviar, nr, ref, sim}
async function exportaPdf(doc,o){const D=new PdfDoc(),fn=await D.font(FONTURI.n,'ABCDEF+DejaVuSans'),fb=await D.font(FONTURI.b,'ABCDEF+DejaVuSans-Bold');
  const hv=D.add('<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>');const pag=[];
  const N=retele(doc),T=aparate(doc),B=borne(doc,T);for(const fi of o.foi)pag.push({fi,fmt:doc.foi[fi].fmt,titlu:doc.foi[fi].nume});
  const tab=(t,c,l,r)=>paginiTabel(t,c,l,r).forEach(x=>pag.push({tab:x,fmt:'A4P',titlu:t}));
  if(o.aparate)tab('Lista de aparate',['Simbol','Denumire','Caracteristici','Contacte aux.','Functie','Pozitie'],[18,50,48,22,26,16],listaAparate(doc));
  if(o.conexiuni)tab('Lista de conexiuni',['Nr. fir','Borne legate','Plansa'],[18,146,16],listaConexiuni(doc));
  if(o.breviar&&doc.calc.length)tab('Breviar de calcul',['Marime','Valoare',''],[110,50,20],randuriBreviar(doc));
  const tot=pag.length,res=`/Font<</FN ${fn} 0 R/FB ${fb} 0 R>>`,parinte=D.add(''),kids=[],camp=[];
  for(let i=0;i<tot;i++){const p=pag[i],[,W,H]=FORMATE[p.fmt],g=new GPdf(H);const d2={...doc,foi:[...doc.foi],_tot:tot};
    if(p.tab){d2.foi=Array.from({length:i+1},()=>({nume:p.titlu,fmt:'A4P',comps:[],fire:[]}));deseneazaCadru(g,d2,i,W,H,o.completabil);deseneazaTabel(g,p.tab)}
    else deseneazaPlansa(g,doc._tot===tot?doc:Object.assign(Object.create(doc),{_tot:tot}),p.fi,{cul:o.cul,nr:o.nr,ref:o.ref,sim:o.sim,N,T,B,faraInd:o.completabil});
    const ct=await D.flux(g.o.join('\n'));const pid=D.add('');const an=[];
    if(o.completabil){const[x0,y0]=indPoz(W,H),k=72/25.4;for(const[c,x,y,w,h,e,m]of INDIC){const st=x==22;let v=c=='titlu'?p.titlu:c=='fmt'?p.fmt.slice(0,2):c=='pag'?(i+1)+' / '+tot:doc.ind[c]||'';const multi=!['titlu','fmt','pag'].includes(c);const dy=e&&!st?2.2:.4;
        const X=x0+x+.4,Y=y0+y+dy,w2=w-.8,h2=h-dy-.4,b=['firma','titlu','nrdesen','proiect'].includes(c),hh=incape(v,Math.min(m,h2*.8),w2-2,b);
        const a=new GPdf(h2);a.c='#000';a.text(v,st?1:w2/2,h2/2,hh,{al:st?'l':'c',b});const ap=await D.flux('/Tx BMC q '+a.o.slice(1).join('\n')+' Q EMC',`/Type/XObject/Subtype/Form/BBox[0 0 ${(w2*k).toFixed(2)} ${(h2*k).toFixed(2)}]/Resources<<${res}>>`);
        const rect=[X*k,(H-Y-h2)*k,(X+w2)*k,(H-Y)*k].map(z=>z.toFixed(2)).join(' ');
        const wid=(par,nume)=>D.add(`<</Type/Annot/Subtype/Widget/F 4/P ${pid} 0 R/Rect[${rect}]/AP<</N ${ap} 0 R>>/MK<<>>${par?`/Parent ${par} 0 R`:`/FT/Tx/T(${nume})/TU ${utf16(e||'Firma')}/V ${utf16(v)}/DA(/Helv ${(hh*k).toFixed(1)} Tf 0 g)/Q ${st?0:1}`}>>`);
        if(multi){let f=camp.find(z=>z.c==c);if(!f)camp.push(f={c,id:D.add(''),k:[],v,e,q:st?0:1,da:(hh*k).toFixed(1)});const id=wid(f.id);f.k.push(id);an.push(id)}else{const id=wid(0,c+'_'+(i+1));camp.push({id});an.push(id)}}}
    D.ob[pid]=`<</Type/Page/Parent ${parinte} 0 R/MediaBox[0 0 ${(W*72/25.4).toFixed(2)} ${(H*72/25.4).toFixed(2)}]/Resources<<${res}>>/Contents ${ct} 0 R${an.length?`/Annots[${an.map(a=>a+' 0 R').join(' ')}]`:''}>>`;kids.push(pid)}
  for(const f of camp)if(f.c)D.ob[f.id]=`<</FT/Tx/T(${f.c})/TU ${utf16(f.e||'Firma')}/V ${utf16(f.v)}/DA(/Helv ${f.da} Tf 0 g)/Q ${f.q}/Kids[${f.k.map(a=>a+' 0 R').join(' ')}]>>`;
  D.ob[parinte]=`<</Type/Pages/Count ${tot}/Kids[${kids.map(a=>a+' 0 R').join(' ')}]>>`;
  let ol='';if(tot>1){const r=D.add(''),it=pag.map(()=>D.add(''));pag.forEach((p,i)=>D.ob[it[i]]=`<</Title ${utf16((i+1)+'. '+p.titlu)}/Parent ${r} 0 R/Dest[${kids[i]} 0 R/Fit]${i?`/Prev ${it[i-1]} 0 R`:''}${i<tot-1?`/Next ${it[i+1]} 0 R`:''}>>`);D.ob[r]=`<</Type/Outlines/First ${it[0]} 0 R/Last ${it[tot-1]} 0 R/Count ${tot}>>`;ol=`/Outlines ${r} 0 R`}
  const af=camp.length?`/AcroForm<</Fields[${camp.map(f=>f.id+' 0 R').join(' ')}]/DR<</Font<</Helv ${hv} 0 R>>>>/DA(/Helv 9 Tf 0 g)>>`:'';
  const root=D.add(`<</Type/Catalog/Pages ${parinte} 0 R${ol}${af}>>`),info=D.add(`<</Title ${utf16(doc.ind.proiect)}/Author ${utf16(doc.ind.firma)}/Creator(Schema Relee)>>`);
  return D.final(root,info)}
