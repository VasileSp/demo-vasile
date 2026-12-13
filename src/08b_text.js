// ---------- text scris direct pe plansa ----------
let _txt=null;
function unealtaText(){const a=E.un=='text';inchideText();E.pune=E.fir=E.mag=null;E.un=a?'sel':'text';E.sel.clear();actualizeaza();redes()}
// deschide caseta de scriere peste plansa: c = text existent sau null pentru unul nou in punctul (x, y)
function scrieText(c,x,y){inchideText();const nou_=!c,t=c||compNou('TEXT',snap(x),snap(y)),o=offs(E.fi),r=cv.getBoundingClientRect(),h=num(t.par.h,3.5)*E.z,px=h*20/14.4;
  const a=el('textarea',{id:'scrie',value:nou_?'':String(t.par.txt),placeholder:'Scrieti textul',spellcheck:false});
  a.style.cssText=`left:${r.left+E.ox+(t.x+o[0])*E.z-5}px;top:${r.top+E.oy+(t.y+o[1])*E.z-.75*h-5}px;font:${t.par.b===true?'bold ':''}${px}px/${1.5*h}px SchemaFont;color:${t.par.cul}`;
  const masura=()=>{const l=a.value.split('\n');a.style.height=l.length*1.5*h+12+'px';a.style.width=Math.max(150,...l.map(s=>latText(s,num(t.par.h,3.5),t.par.b===true)*E.z+px+16))+'px'};
  _txt={a,t,nou:nou_,doc:E.doc,F:FO()};a.oninput=masura;a.onblur=()=>inchideText();
  a.onkeydown=e=>{e.stopPropagation();if(e.key=='Escape'){e.preventDefault();inchideText(1);cv.focus()}else if(e.key=='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();inchideText();cv.focus()}else if(e.key=='F5'||(e.ctrlKey&&e.key.toLowerCase()=='s')){e.preventDefault();inchideText();taste(e)}};
  document.body.append(a);masura();E.sel=new Set(nou_?[]:[t.id]);actualizeaza();redes();setTimeout(()=>{a.focus();a.setSelectionRange(a.value.length,a.value.length)},0)}
function inchideText(renunta){const T=_txt;if(!T)return;_txt=null;T.a.onblur=null;const v=T.a.value.replace(/\s+$/,'');T.a.remove();if(E.un=='text')E.un='sel';
  if(!renunta&&T.doc==E.doc){if(T.nou){if(v.trim())modif(()=>{T.t.par.txt=v;T.F.comps.push(T.t);E.sel=new Set([T.t.id])})}else if(v!=String(T.t.par.txt))modif(()=>{if(v.trim())T.t.par.txt=v;else{T.F.comps=T.F.comps.filter(k=>k!=T.t);E.sel.clear()}})}actualizeaza();redes()}
