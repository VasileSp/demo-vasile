// ---------- armonici: rezolvarea retelei la fiecare frecventa h·50 Hz ----------
// ---- calculul armonicilor: cate o rezolvare a retelei pentru fiecare ordin h ----
// impedanta ramurii la frecventa h·50 Hz: partea inductiva creste de h ori, cea capacitiva scade de h ori
function yH(r,h){if(r.fel=='sursa'){const z=1/Math.max(1e-6,r.y[0]),R=z/Math.sqrt(17),X=4*R*h,m=R*R+X*X;return[R/m,-X/m]}// reteaua: X/R = 4
  if(r.det)return[r.y[0],r.y[1]*h/(1-r.det*h*h)];// treapta cu bobina de dezacord: rezonanta serie la h = 1/√p
  const[g,b]=r.y;if(!b)return r.y;const m=g*g+b*b,R=g/m,X=-b/m,Xh=X>0?X*h:X/h,q=R*R+Xh*Xh;return[R/q,-Xh/q]}
// rezolvare complexa Y·V = J (eliminare Gauss pe matrice rara)
function rezC(n,R,TR,J){const A=Array.from({length:n},()=>new Float64Array(n)),B=Array.from({length:n},()=>new Float64Array(n)),x=new Float64Array(n),z=new Float64Array(n);
  for(let i=0;i<n;i++)A[i][i]=1e-7;
  for(const[p,q,g,b]of R){A[p][p]+=g;B[p][p]+=b;if(q>=0){A[q][q]+=g;A[p][q]-=g;A[q][p]-=g;B[q][q]+=b;B[p][q]-=b;B[q][p]-=b}}
  for(const t of TR)for(let i=0;i<4;i++)for(let j=0;j<4;j++)A[t.k[i]][t.k[j]]+=t.g*t.v[i]*t.v[j];
  for(const[k,a,b]of J){x[k]+=a;z[k]+=b}
  for(let k=0;k<n;k++){const K=A[k],L=B[k],pr=K[k],pi=L[k],m=pr*pr+pi*pi,nz=[];for(let j=k+1;j<n;j++)if(K[j]||L[j])nz.push(j);
    for(const i of nz){const Rw=A[i],Q=B[i],ar=Rw[k],ai=Q[k],fr=(ar*pr+ai*pi)/m,fi=(ai*pr-ar*pi)/m;if(!fr&&!fi)continue;for(const j of nz){Rw[j]-=fr*K[j]-fi*L[j];Q[j]-=fr*L[j]+fi*K[j]}x[i]-=fr*x[k]-fi*z[k];z[i]-=fr*z[k]+fi*x[k]}}
  for(let k=n-1;k>=0;k--){let a=x[k],b=z[k];for(let j=k+1;j<n;j++){const g=A[k][j],h=B[k][j];if(g||h){a-=g*x[j]-h*z[j];b-=g*z[j]+h*x[j]}}const pr=A[k][k],pi=B[k][k],m=pr*pr+pi*pi;x[k]=(a*pr+b*pi)/m;z[k]=(b*pr-a*pi)/m}
  return[x,z]}
Sim.prototype.armonici=function(){const S=this,an=S.comps.filter(c=>DEF[c.tip].arm),nl=S.comps.filter(c=>DEF[c.tip].armInj);S.armRes=new Map();if(!an.length)return;
  const n=S.nn+S.int.size,surse=new Set(nl.map(c=>c.id)),Rb=S.R.filter(r=>!surse.has(r.c.id)&&r.a>=0&&r.a!=null&&r.b!=null);
  for(const c of an)S.armRes.set(c.id,{U:{},I:{}});
  for(const h of HARM){const J=[];for(const c of nl)for(const[i,a,b]of DEF[c.tip].armInj(S,c,h)){const k=S.nod(c,i);if(k!=null&&S.viu(k))J.push([k,-a,-b])}if(!J.length)continue;
    const Y=Rb.map(r=>[r.a,r.b,...yH(r,h)]),[x,z]=rezC(n,Y.map(([a,b,g,q])=>[a,b,g,q]),S.TR,J),V=k=>k>=0&&k!=null?[x[k],z[k]]:[0,0];
    for(const c of an){const o=S.armRes.get(c.id),I=[[0,0],[0,0],[0,0],[0,0]];Rb.forEach((r,j)=>{if(r.c!=c||r.fel!='pol'||r.i>3)return;const a=V(r.a),b=V(r.b),[g,q]=Y[j].slice(2),u=a[0]-b[0],w=a[1]-b[1];I[r.i]=[g*u-q*w,g*w+q*u]});
      const vn=V(S.nod(c,3));o.I[h]=I;o.U[h]=[0,1,2].map(k=>{const v=V(S.nod(c,k));return[v[0]-vn[0],v[1]-vn[1]]})}}};
