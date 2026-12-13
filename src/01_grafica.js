'use strict';
// ---------- utilitare ----------
const $=(s,r=document)=>r.querySelector(s);
const el=(t,a={},...k)=>{const e=document.createElement(t);for(const i in a){const v=a[i];if(v==null||v===false)continue;
  if(i.startsWith('on'))e[i]=v;else if(i=='html')e.innerHTML=v;else if(['value','checked','textContent','disabled','selected','className','htmlFor'].includes(i))e[i]=v;else e.setAttribute(i,v)}
  for(const c of k.flat(3))if(c!=null&&c!==false)e.append(c);return e};
const PASI=5;                                   // pasul grilei, mm
const snap=v=>Math.round(v/PASI)*PASI;
const num=(v,d=0)=>{const x=parseFloat(String(v).replace(',','.'));return isFinite(x)?x:d};
const fmt=(v,z=2)=>{if(!isFinite(v))return '-';const a=Math.abs(v);const d=a>=1000?0:a>=100?Math.min(1,z):z;return String(+v.toFixed(d))};
const clona=o=>JSON.parse(JSON.stringify(o));
let _id=Date.now()%1e9;const idNou=()=>'e'+(++_id).toString(36);

// ---------- text (acelasi font pe ecran si in PDF) ----------
const latText=(s,h,b)=>{const F=FONTURI[b?'b':'n'];let w=0;for(const ch of String(s)){const g=F.map[ch.codePointAt(0)]||F.map[63];w+=g[1]}return w*h/1000};

// ---------- G: desenare abstracta in mm (ecran / PDF / DXF) ----------
class G{
  constructor(){this.c='#000';this.w=.35;this.d=null;this.mono=false;this.toff=false;this.loc(0,0,0,0)}
  loc(x,y,r,m){this.ox=x;this.oy=y;this.r=r||0;this.m=m?-1:1;return this}
  p(x,y){x*=this.m;let a=x,b=y;if(this.r==90){a=-y;b=x}else if(this.r==180){a=-x;b=-y}else if(this.r==270){a=y;b=-x}return[a+this.ox,b+this.oy]}
  line(x1,y1,x2,y2){this._poly([this.p(x1,y1),this.p(x2,y2)],false,null)}
  poly(pts,inchis,f){this._poly(pts.map(q=>this.p(q[0],q[1])),!!inchis,f||null)}
  rect(x,y,w,h,f){this.poly([[x,y],[x+w,y],[x+w,y+h],[x,y+h]],true,f)}
  circle(x,y,r,f){const q=this.p(x,y);this._circle(q[0],q[1],r,f||null)}
  arc(x,y,r,a0,a1){const n=Math.max(6,Math.ceil(Math.abs(a1-a0)/10)),p=[];for(let i=0;i<=n;i++){const a=(a0+(a1-a0)*i/n)*Math.PI/180;p.push([x+r*Math.cos(a),y+r*Math.sin(a)])}this.poly(p)}
  text(s,x,y,h=2.5,o={}){if(s==null||s==='')return;const q=this.p(x,y);this._text(String(s),q[0],q[1],h,o.al||'c',!!o.b,o.rot||0)}
  st(c,w,d){if(c)this.c=c;if(w)this.w=w;this.d=d||null;return this}
}
class GCanvas extends G{
  constructor(ctx){super();this.x=ctx;ctx.lineCap='round';ctx.lineJoin='round'}
  _s(){const x=this.x;x.strokeStyle=this.c;x.lineWidth=this.w;x.setLineDash(this.d||[])}
  _poly(p,inc,f){const x=this.x;x.beginPath();p.forEach((q,i)=>i?x.lineTo(q[0],q[1]):x.moveTo(q[0],q[1]));if(inc)x.closePath();if(f){x.fillStyle=f;x.fill()}if(this.w>0){this._s();x.stroke()}}
  _circle(a,b,r,f){const x=this.x;x.beginPath();x.arc(a,b,r,0,7);if(f){x.fillStyle=f;x.fill()}if(this.w>0){this._s();x.stroke()}}
  _text(s,a,b,h,al,bold,rot){const x=this.x;x.save();x.translate(a,b);if(rot)x.rotate(-rot*Math.PI/180);x.scale(h/20,h/20);
    x.font=(bold?'bold ':'')+'20px SchemaFont';x.fillStyle=this.c;x.textBaseline='alphabetic';x.textAlign=al=='c'?'center':al=='r'?'right':'left';x.fillText(s,0,7.2);x.restore()}
}
class GDxf extends G{
  constructor(H){super();this.H=H;this.o=[];this.strat='0'}
  _e(t,...k){this.o.push('0',t,'8',this.strat);for(const v of k)this.o.push(String(v))}
  _aci(){const c=this.c.toLowerCase();if(!/^#[0-9a-f]{6}/.test(c))return 7;const r=parseInt(c.slice(1,3),16),g=parseInt(c.slice(3,5),16),b=parseInt(c.slice(5,7),16);
    const T=[[1,255,0,0],[2,230,200,0],[3,0,160,60],[4,0,160,190],[5,30,80,210],[6,190,20,180],[7,0,0,0],[8,128,128,128],[30,245,130,40],[34,140,80,30]];
    return T.map(t=>[(t[1]-r)**2+(t[2]-g)**2+(t[3]-b)**2,t[0]]).sort((a,b)=>a[0]-b[0])[0][1]}
  _y(y){return (this.H-y).toFixed(3)}
  _poly(p,inc){if(inc)p=[...p,p[0]];for(let i=1;i<p.length;i++)this._e('LINE','62',this._aci(),'10',p[i-1][0].toFixed(3),'20',this._y(p[i-1][1]),'11',p[i][0].toFixed(3),'21',this._y(p[i][1]))}
  _circle(a,b,r){this._e('CIRCLE','62',this._aci(),'10',a.toFixed(3),'20',this._y(b),'40',r.toFixed(3))}
  _text(s,a,b,h,al,bold,rot){const w=latText(s,h,bold);const dx=al=='c'?-w/2:al=='r'?-w:0;let x=a,y=b;if(rot==90){y-=dx;x+=h*.36}else{x+=dx;y+=h*.36}
    this._e('TEXT','62',this._aci(),'10',x.toFixed(3),'20',this._y(y),'40',(h*.72).toFixed(3),'1',faraDiacritice(s),'50',rot)}
  rezultat(){return ['0','SECTION','2','ENTITIES',...this.o,'0','ENDSEC','0','EOF',''].join('\r\n')}
}
const faraDiacritice=s=>String(s).replace(/[ăâ]/g,'a').replace(/[ĂÂ]/g,'A').replace(/î/g,'i').replace(/Î/g,'I').replace(/[șş]/g,'s').replace(/[ȘŞ]/g,'S').replace(/[țţ]/g,'t').replace(/[ȚŢ]/g,'T')
  .replace(/Ω/g,'ohm').replace(/φ/g,'fi').replace(/µ/g,'u').replace(/[^\x20-\x7e]/g,c=>({'²':'2','°':'%%d','Δ':'D','η':'eta','·':'.','√':'rad','≥':'>=','≤':'<=','→':'->','θ':'t'})[c]||'?');
