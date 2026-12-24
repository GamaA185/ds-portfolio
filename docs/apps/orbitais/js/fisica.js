/* ---------- Física: solução exata, unidades atômicas (a0, hartree) ---------- */
const fact=n=>n<2?1:n*fact(n-1), LET='spdfg', NMAX=5;
// harmônicos reais: m>0 -> cos(mφ), m<0 -> sin(|m|φ)
const SUBS={0:{0:''},1:{0:'z',1:'x','-1':'y'},2:{0:'z²',1:'xz','-1':'yz',2:'x²−y²','-2':'xy'},
3:{0:'z³',1:'xz²','-1':'yz²',2:'z(x²−y²)','-2':'xyz',3:'x(x²−3y²)','-3':'y(3x²−y²)'},
4:{0:'z⁴',1:'xz³','-1':'yz³',2:'z²(x²−y²)','-2':'xyz²',3:'xz(x²−3y²)','-3':'yz(3x²−y²)',4:'x⁴−6x²y²+y⁴','-4':'xy(x²−y²)'}};
// coeficientes de R(r)/r^l = e^{-r/n} Σ a_k r^k
function radial(n,l){const N=Math.sqrt((2/n)**3*fact(n-l-1)/(2*n*fact(n+l))),p=n-l-1,al=2*l+1,a=[];
  for(let k=0;k<=p;k++)a.push(N*(2/n)**(l+k)*(k%2?-1:1)*fact(p+al)/(fact(p-k)*fact(al+k)*fact(k)));return a}
// r^l Y = [Σ_j b_j z^{k-2j} r^{2j}] · Re/Im (x+iy)^|m| ,  k=l-|m|
function angular(l,m){const M=Math.abs(m),k=l-M,N=Math.sqrt((2*l+1)/(4*Math.PI)*fact(l-M)/fact(l+M))*(m?Math.SQRT2:1),b=[];
  for(let j=0;2*j<=k;j++)b.push(N*(j%2?-1:1)*fact(2*l-2*j)/(2**l*fact(j)*fact(l-j)*fact(k-2*j)));return b}
const poly=(a,x)=>a.reduceRight((s,c)=>s*x+c,0);
const Rnl=(o,r)=>Math.exp(-r/o.n)*poly(o.a,r)*r**o.l;
function psi(o,x,y,z){const r2=x*x+y*y+z*z,r=Math.sqrt(r2),k=o.l-Math.abs(o.m);let q=0;o.b.forEach((c,j)=>q+=c*z**(k-2*j)*r2**j);
  let c=1,s=0;for(let i=0;i<Math.abs(o.m);i++)[c,s]=[c*x-s*y,c*y+s*x];return Math.exp(-r/o.n)*poly(o.a,r)*q*(o.m<0?s:c)}
const cache={};
function orbital(n,l,m){const id=[n,l,m].join();if(cache[id])return cache[id];
  const o={id,n,l,m,a:radial(n,l),b:angular(l,m)},M=Math.abs(m);
  // tabelas acumuladas para sortear posições e achar extremos
  const rmax=n*(2.6*n+14),K=6000,h=rmax/K;o.rmax=rmax;o.cr=new Float64Array(K+1);let mean=0,best=0;
  for(let i=1;i<=K;i++){const r=(i-.5)*h,P=(r*Rnl(o,r))**2;o.cr[i]=o.cr[i-1]+P*h;mean+=r*P*h;if(P>best){best=P;o.rmp=r}}
  {const f=r=>(r*Rnl(o,r))**2,d=1e-3,r=o.rmp,A=f(r-d),B=f(r),C=f(r+d);o.rmp=r+d*.5*(A-C)/(A-2*B+C)}
  o.norm=o.cr[K];o.mean=mean/o.norm;o.pmax=best;
  o.nodes=[];for(let i=1,p=Math.sign(poly(o.a,1e-6));i<=K;i++){const s=Math.sign(poly(o.a,i*h));if(s&&s!==p){let u=(i-1)*h,v=i*h;for(let q=0;q<40;q++){const w=(u+v)/2;Math.sign(poly(o.a,w))===p?u=w:v=w}o.nodes.push(u);p=s}}
  const T=1200;o.ct=new Float64Array(T+1);const th=c=>{let q=0;o.b.forEach((B,j)=>q+=B*c**(l-M-2*j));return q*q*(1-c*c)**M};
  for(let i=1;i<=T;i++)o.ct[i]=o.ct[i-1]+th(-1+(i-.5)*2/T);
  // probabilidade -> valor de corte de |ψ|², por histograma em log
  const B=6000,hist=new Float64Array(B),far=new Float64Array(B),nr=360,nt=72,np=M?10:1,LO=-46,HI=0,dr=rmax*.8/nr;let tot=0;
  for(let i=0;i<nr;i++){const r=(i+.5)*dr,R2=Rnl(o,r)**2*r*r*dr;const rr=Rnl(o,r)**2;
    for(let j=0;j<nt;j++){const c=(j+.5)/nt,t=th(c);for(let q=0;q<np;q++){const f=M?Math.cos((q+.5)/np*Math.PI/2)**2:1,d=rr*t*f,w=R2*t*f;tot+=w;
      const e=Math.floor((Math.log(d+1e-300)-LO)/(HI-LO)*B);if(e>=0&&e<B){hist[e]+=w;if(r>far[e])far[e]=r}}}}
  let acc=0,rf=0;const tab=[];for(let e=B-1;e>=0;e--){acc+=hist[e]/tot;rf=Math.max(rf,far[e]);if(hist[e])tab.push([acc,Math.exp(LO+e*(HI-LO)/B),rf])}
  o.level=p=>{let lo=0,hi=tab.length-1;while(lo<hi){const c=lo+hi>>1;tab[c][0]<p?lo=c+1:hi=c}return{d:tab[lo][1],reach:tab[lo][2]+dr}};
  return cache[id]=o}
const inv=(t,u)=>{let lo=0,hi=t.length-1;while(hi-lo>1){const c=lo+hi>>1;t[c]<u?lo=c:hi=c}return lo+(u-t[lo])/(t[hi]-t[lo]||1)};
function sample(o,rnd=Math.random){const r=inv(o.cr,rnd()*o.norm)*o.rmax/(o.cr.length-1),c=-1+2*inv(o.ct,rnd()*o.ct[o.ct.length-1])/(o.ct.length-1),M=Math.abs(o.m);let f;
  do f=rnd()*2*Math.PI;while(M&&rnd()>(o.m<0?Math.sin(M*f):Math.cos(M*f))**2);const s=Math.sqrt(Math.max(0,1-c*c))*r;return[s*Math.cos(f),s*Math.sin(f),c*r]}

// permite usar o mesmo arquivo nos testes com Node
if(typeof module!=='undefined')module.exports={orbital,sample,psi,Rnl,SUBS,LET,NMAX};
