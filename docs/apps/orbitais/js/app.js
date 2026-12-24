{
const $=i=>document.getElementById(i),fmt=(x,d=1)=>x.toLocaleString('pt-BR',{minimumFractionDigits:d,maximumFractionDigits:d}).replace('-','−'),num=x=>x.toLocaleString('pt-BR',{maximumFractionDigits:2});
const src=i=>SHADERS[i],cv=$('gl'),still=matchMedia('(prefers-reduced-motion:reduce)').matches;
const nice=s=>s.replace(/[²³⁴]/g,c=>c),label=o=>`${o.n}${LET[o.l]}${o.l?`<sub>${nice(SUBS[o.l][o.m])}</sub>`:''}`;
const msOf=l=>{const a=[0];for(let i=1;i<=l;i++)a.push(i,-i);return a};

/* ---------- Estado ---------- */
const S={tab:'explorar',o:[4,3,-2],n:4,mode:0,p:50,cut:false,cd:0,nodes:false,fix:false,step:0};
let cur,prev=null,mix=0,sc=1,scT=1,B=1,zoom=1,quat=[0,0,0,1],qT=null,vel=[0,0],spin=!still,drag=null,k=0,dark=0,paused=false,job=null;

/* ---------- Quaternions ---------- */
const qm=(a,b)=>[a[3]*b[0]+a[0]*b[3]+a[1]*b[2]-a[2]*b[1],a[3]*b[1]-a[0]*b[2]+a[1]*b[3]+a[2]*b[0],a[3]*b[2]+a[0]*b[1]-a[1]*b[0]+a[2]*b[3],a[3]*b[3]-a[0]*b[0]-a[1]*b[1]-a[2]*b[2]];
const qa=(x,y,z,t)=>{const s=Math.sin(t/2);return[x*s,y*s,z*s,Math.cos(t/2)]},qn=q=>{const l=Math.hypot(...q);return q.map(v=>v/l)};
const view=(yaw,pitch)=>qm(qa(1,0,0,pitch),qa(0,1,0,yaw));
function rows(q){const[x,y,z,w]=q;return[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]}
// mundo -> objeto (z do átomo aponta para cima): linhas objeto x,y,z = colunas z,x,y de R
function mat(q){const r=rows(q),c=j=>[r[0][j],r[1][j],r[2][j]],X=c(2),Y=c(0),Z=c(1);return[X[0],Y[0],Z[0],X[1],Y[1],Z[1],X[2],Y[2],Z[2]]}

/* ---------- WebGL ---------- */
const gl=cv.getContext('webgl2',{antialias:true,alpha:false,preserveDrawingBuffer:false,powerPreference:'high-performance'});
let P,Dp,Pp,flo,lin,ta=[],fb=[],W=0,H=0,ping=0,buf,ptN=0;
function prog(v,f){const p=gl.createProgram();for(const[t,s]of[[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){const h=gl.createShader(t);gl.shaderSource(h,s);gl.compileShader(h);gl.attachShader(p,h);p['s'+t]=h}
  gl.bindAttribLocation(p,0,'a');gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error((gl.getShaderInfoLog(p['s'+gl.FRAGMENT_SHADER])||'')+(gl.getShaderInfoLog(p['s'+gl.VERTEX_SHADER])||'')+gl.getProgramInfoLog(p));
  const u={};for(let i=0,n=gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);i<n;i++){const a=gl.getActiveUniform(p,i).name;u[a.replace('[0]','')]=gl.getUniformLocation(p,a)}return{p,u}}
const QUAD='#version 300 es\nvoid main(){gl_Position=vec4(vec2(gl_VertexID&1,gl_VertexID>>1)*4.-1.,0,1);}';
function tex(w,h,f){const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);f?gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA8,w,h,0,gl.RGBA,gl.UNSIGNED_BYTE,null):gl.texImage2D(gl.TEXTURE_2D,0,flo?(lin?gl.RGBA32F:gl.RGBA16F):gl.RGBA8,w,h,0,gl.RGBA,flo?(lin?gl.FLOAT:gl.HALF_FLOAT):gl.UNSIGNED_BYTE,null);
  for(const q of[gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(gl.TEXTURE_2D,q,gl.LINEAR);for(const q of[gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,q,gl.CLAMP_TO_EDGE);
  const b=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,b);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,t,0);return{t,b,w,h,free(){gl.deleteTexture(t);gl.deleteFramebuffer(b)}}}
function targets(w,h){if(w===W&&h===H)return;ta.forEach(t=>t.free());ta=[tex(w,h),tex(w,h)];W=w;H=h;k=0}

// dobra escala S e nível c nos coeficientes: campo = ψ(S·p)/√c, superfície em |campo|=1
function pack(o,s,d){const c=1/Math.sqrt(d),a=new Float32Array(5),E=new Float32Array(3),G=new Float32Array(3),M=new Float32Array(8),q=o.l-Math.abs(o.m);
  o.a.forEach((v,i)=>a[i]=v*s**(i+o.l)*c);const b=o.b;if(q<2)E[0]=b[0];else if(q<4){E[1]=b[0];E[2]=b[1]}else G.set(b);
  const m=Math.abs(o.m);if(m)M[(m-1)*2+(o.m<0?1:0)]=1;return{a,E,G,M,odd:q%2,K:s/o.n,m0:m?0:1}}
function field(u,x,y){const two=(f)=>{const p=f(x),q=f(y||x);const r=new Float32Array(p.length*2);r.set(p);r.set(q,p.length);return r};
  gl.uniform1fv(u.uA,two(v=>v.a));gl.uniform3fv(u.uE,two(v=>v.E));gl.uniform3fv(u.uG,two(v=>v.G));gl.uniform2fv(u.uM,two(v=>v.M));
  gl.uniform1fv(u.uOdd,[x.odd,(y||x).odd]);gl.uniform1fv(u.uK,[x.K,(y||x).K]);gl.uniform1fv(u.uM0,[x.m0,(y||x).m0])}
const cutN=o=>{const M=Math.abs(o.m),f=o.m<0?Math.PI/2/M:0;return[-Math.sin(f),Math.cos(f),0]};
const BG=()=>dark?[.030,.031,.037]:[.80,.80,.785];
const TAN=.262,dist=()=>4.7/zoom;
const lev=o=>S.mode===0?o.level(S.p/100):o.level(.5);
const FIX=46;
const fit=o=>{if(S.fix)return FIX;if(S.mode===2)return o.level(.96).reach;if(S.mode===1)return o.level(.93).reach*1.06;const a=o.level(S.p/100).reach,b=o.level(.9).reach;return a**.62*b**.38};
const bound=(o,s)=>S.mode===0?Math.min(o.level(S.p/100).reach*1.03/s+.01,2.2):Math.min(o.level(.985).reach/s,2.2);
function scene(u,w,h,off,frame,acc,q){gl.uniform2f(u.uRes,w,h);gl.uniform2f(u.uOff,...off);gl.uniform1i(u.uFrame,frame);gl.uniform1f(u.uAcc,acc);gl.uniform1i(u.uMode,S.mode);gl.uniform1i(u.uThumb,0);gl.uniform1f(u.uDist,dist());gl.uniform1f(u.uTan,TAN);
  gl.uniform1f(u.uB,B);gl.uniform1f(u.uNodes,S.nodes?1:0);gl.uniform1f(u.uCutOn,S.cut?1:0);gl.uniform1f(u.uCutD,S.cd/100*Math.min(B,1));gl.uniform3fv(u.uCutN,cutN(cur));gl.uniform1f(u.uDark,dark);gl.uniform3fv(u.uBg,BG());gl.uniform1f(u.uQ,q);
  gl.uniformMatrix3fv(u.uR,false,mat(quat));gl.uniform1i(u.uPrev,0);gl.uniform1f(u.uMix,prev?1-mix:0);
  field(u,pack(cur,sc,lev(cur).d),prev&&pack(prev,prev.sc,lev(prev).d))}
function draw(acc){const u=P.u,src=ta[ping],dst=ta[1-ping];gl.useProgram(P.p);gl.bindFramebuffer(gl.FRAMEBUFFER,dst.b);gl.viewport(0,0,W,H);gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,src.t);
  scene(u,W,H,[0,0],k,acc,acc?110:84);gl.drawArrays(gl.TRIANGLES,0,3);ping=1-ping;show(null,cv.width,cv.height,ta[ping].t)}
function show(b,w,h,t){gl.bindFramebuffer(gl.FRAMEBUFFER,b);gl.viewport(0,0,w,h);gl.useProgram(Dp.p);gl.bindTexture(gl.TEXTURE_2D,t);gl.uniform1i(Dp.u.uT,0);gl.uniform2f(Dp.u.uRes,w,h);gl.drawArrays(gl.TRIANGLES,0,3);if(S.mode===2)dots(w,h)}
function dots(w,h){if(!ptN)return;const u=Pp.u;gl.useProgram(Pp.p);gl.enableVertexAttribArray(0);gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.vertexAttribPointer(0,3,gl.FLOAT,false,0,0);
  gl.uniformMatrix3fv(u.uR,false,mat(quat));gl.uniform1f(u.uS,sc);gl.uniform1f(u.uDist,dist());gl.uniform1f(u.uTan,TAN);gl.uniform2f(u.uRes,w,h);gl.uniform1f(u.uCutOn,S.cut?1:0);gl.uniform1f(u.uCutD,S.cd/100);gl.uniform3fv(u.uCutN,cutN(cur));gl.uniform1f(u.uDark,dark);
  const sz=Math.min(w,h)/560*(ptN<400?7:ptN<4000?4.6:2.9);gl.uniform1f(u.uPt,sz);gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);
  gl.uniform1f(u.uFloor,1);gl.uniform1f(u.uAl,Math.max(.018,.3/Math.sqrt(1+ptN/40)));gl.drawArrays(gl.POINTS,0,ptN);
  gl.enable(gl.DEPTH_TEST);gl.clear(gl.DEPTH_BUFFER_BIT);gl.uniform1f(u.uFloor,0);gl.drawArrays(gl.POINTS,0,ptN);gl.disable(gl.DEPTH_TEST);gl.disable(gl.BLEND);gl.disableVertexAttribArray(0)}

/* ---------- Miniaturas, desenhadas pelo mesmo motor ---------- */
const TH=152,tq=[],pics={};let tt;
function thumb(o,c){if(pics[o.id]){c.getContext('2d').putImageData(pics[o.id],0,0);return}tq.push([o,c])}
function nextThumb(){const[o,c]=tq.shift();if(c.dataset.on&&!c.isConnected)return;if(!pics[o.id]){tt=tt||tex(TH,TH,1);const u=P.u,l=o.level(.5),s=l.reach*1.02;gl.useProgram(P.p);gl.bindTexture(gl.TEXTURE_2D,ta[ping]?.t||null);gl.bindFramebuffer(gl.FRAMEBUFFER,tt.b);gl.viewport(0,0,TH,TH);
  const m=S.mode,f=S.fix,n=S.nodes,q=S.cut,Q=quat,C=cur,pr=prev,z=zoom,b=B,sv=sc,dk=dark;S.mode=0;S.nodes=S.cut=false;cur=o;prev=null;zoom=1.08;B=1.02;sc=s;dark=0;quat=view(-.62,o.m&&o.l===Math.abs(o.m)?.75:.3);
  const pp=S.p;S.p=50;scene(u,TH,TH,[0,0],0,0,70);gl.uniform1i(u.uThumb,1);gl.drawArrays(gl.TRIANGLES,0,3);S.p=pp;S.mode=m;S.fix=f;S.nodes=n;S.cut=q;quat=Q;cur=C;prev=pr;zoom=z;B=b;sc=sv;dark=dk;
  const d=new Uint8Array(TH*TH*4);gl.readPixels(0,0,TH,TH,gl.RGBA,gl.UNSIGNED_BYTE,d);const I=new ImageData(TH,TH);for(let y=0;y<TH;y++)I.data.set(d.subarray((TH-1-y)*TH*4,(TH-y)*TH*4),y*TH*4);pics[o.id]=I}
  c.getContext('2d').putImageData(pics[o.id],0,0)}
const canv=o=>{const c=document.createElement('canvas');c.width=c.height=TH;c.setAttribute('aria-hidden','true');thumb(o,c);return c};

/* ---------- Medições ---------- */
const MAX=60000,pos=new Float32Array(MAX*3);let inN=0,sumR=0,rate=0,born=0;
function clearPts(){ptN=inN=sumR=0;born=0;stats()}
function addPts(n){n=Math.min(n,MAX-ptN);if(n<=0)return;const d=cur.level(S.p/100).d,at=ptN;for(let i=0;i<n;i++){const q=sample(cur);pos.set(q,ptN*3);ptN++;sumR+=Math.hypot(...q);if(psi(cur,...q)**2>=d)inN++}
  gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferSubData(gl.ARRAY_BUFFER,at*12,pos.subarray(at*3,ptN*3))}
function stats(){$('stats').innerHTML=[[ptN.toLocaleString('pt-BR'),'elétrons medidos'],[ptN?fmt(sumR/ptN,2)+' a₀':'–',`distância média (exata: ${fmt(cur?.mean||0,1)})`],[ptN?fmt(inN/ptN*100,1)+'%':'–',`dentro da superfície de ${S.p}%`]].map(([a,b])=>`<div><b>${a}</b>${b}</div>`).join('')}

/* ---------- Laço ---------- */
let last=0,ema=16,rs=.75,ss=1,idle=0;
function moving(){return drag||spin||qT||prev||Math.abs(sc-scT)>.0015*scT||Math.hypot(...vel)>.0004}
function size(m){const r=cv.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2),w=Math.max(2,Math.round(r.width*d)),h=Math.max(2,Math.round(r.height*d));if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h;k=0;rule()}const s=m?rs:ss;targets(Math.max(2,Math.round(w*s)),Math.max(2,Math.round(h*s)))}
function tick(t){requestAnimationFrame(tick);const dt=Math.min(t-last,100)||16;last=t;if(!cur||!P)return;
  if(job){photoStep();return}
  const m=moving();
  if(m){if(spin&&!drag)quat=qn(qm(qa(0,1,0,dt*.00032),quat));
    if(!drag&&Math.hypot(...vel)>.0004){quat=qn(qm(qm(qa(0,1,0,vel[0]*dt/16),qa(1,0,0,vel[1]*dt/16)),quat));vel=vel.map(v=>v*.93**(dt/16))}
    if(qT){const f=1-Math.exp(-dt*.007);let d=quat.reduce((s,v,i)=>s+v*qT[i],0);const g=d<0?-1:1;quat=qn(quat.map((v,i)=>v+(qT[i]*g-v)*f));if(Math.abs(d)>.999995){quat=qT;qT=null}}
    sc*=(scT/sc)**(1-Math.exp(-dt*.009));if(Math.abs(sc-scT)<.0015*scT)sc=scT;if(prev){mix+=dt/650;if(mix>=1)prev=null}
    B=bound(cur,sc);if(prev)B=Math.max(B,bound(prev,prev.sc));k=0;axes();rule();
    ema+=(dt-ema)*.08;if(ema>30&&rs>.28){rs*=.86;ema=22}else if(ema<18&&rs<.95){rs*=1.06;ema=20}}
  if(tq.length){for(let i=0,e=performance.now();i<4&&tq.length&&performance.now()-e<14;i++)nextThumb()}
  if(S.mode===2&&!paused&&!prev){born+=dt;const want=S.tab==='jogo'?(G.done?0:Math.min(6000,6*(born/1000)**2.1)):Math.min(MAX,30*(born/1000)+14*(born/1000)**3.1);if(want>ptN){addPts(Math.min(1500,Math.floor(want-ptN)));stats();if(S.tab==='jogo')gscore();if(!m&&k>=1){show(null,cv.width,cv.height,ta[ping].t)}}}
  const acc=!m&&flo?1:0,cap=S.mode===2?24:320;
  if(k<(flo?cap:1)||m){size(m);if(!m&&k>4&&dt>140&&ss>.4&&k<12){ss*=.75;return}draw(acc);k++;$('q').textContent=m||!flo||S.mode===2?'':k<cap?`Refinando a imagem: ${Math.round(k/cap*100)}%`:'Imagem finalizada'}}

/* ---------- Foto 4K em blocos, para não travar a placa ---------- */
function photo(done){const as=cv.width/cv.height,w=as>1?3840:Math.round(3840*as),h=as>1?Math.round(3840/as):3840;job={w,h,s:0,i:0,N:64,a:[tex(w,h),tex(w,h)],done,x:4,y:4}}
function photoStep(){const J=job,t0=performance.now();do{const x=J.i%J.x,y=J.i/J.x|0,x0=Math.floor(J.w*x/J.x),x1=Math.floor(J.w*(x+1)/J.x),y0=Math.floor(J.h*y/J.y),y1=Math.floor(J.h*(y+1)/J.y);
    gl.useProgram(P.p);gl.bindFramebuffer(gl.FRAMEBUFFER,J.a[1].b);gl.viewport(0,0,J.w,J.h);gl.enable(gl.SCISSOR_TEST);gl.scissor(x0,y0,x1-x0,y1-y0);gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,J.a[0].t);scene(P.u,J.w,J.h,[0,0],J.s,1,130);gl.drawArrays(gl.TRIANGLES,0,3);gl.disable(gl.SCISSOR_TEST);
    if(++J.i>=J.x*J.y){J.i=0;J.s++;J.a.reverse()}gl.flush()}while(J.s<J.N&&performance.now()-t0<8&&J.i%4);
  $('q').textContent=`Foto em 4K: ${Math.round((J.s+J.i/16)/J.N*100)}%`;
  if(J.s>=J.N){const o=tex(J.w,J.h,1);show(o.b,J.w,J.h,J.a[0].t);gl.bindFramebuffer(gl.FRAMEBUFFER,o.b);const d=new Uint8Array(J.w*J.h*4);gl.readPixels(0,0,J.w,J.h,gl.RGBA,gl.UNSIGNED_BYTE,d);const c=document.createElement('canvas');c.width=J.w;c.height=J.h;const I=new ImageData(J.w,J.h),r=J.w*4;for(let y=0;y<J.h;y++)I.data.set(d.subarray((J.h-1-y)*r,(J.h-y)*r),y*r);for(let i=3;i<I.data.length;i+=4)I.data[i]=255;c.getContext('2d').putImageData(I,0,0);o.free();J.a.forEach(t=>t.free());job=null;k=0;c.toBlob(J.done,'image/png')}}

/* ---------- Sobreposições ---------- */
function axes(){const r=rows(quat),dirs={x:2,y:0,z:1};$('axes').innerHTML=Object.entries(dirs).map(([n,j])=>({n,x:r[0][j]*29,y:-r[1][j]*29,z:r[2][j]})).sort((a,b)=>a.z-b.z).map(a=>`<line x2="${a.x}" y2="${a.y}" stroke="var(--ink)" stroke-width="2" opacity="${.55+.45*(a.z*.5+.5)}"/><text x="${a.x*1.32}" y="${a.y*1.32+5}" text-anchor="middle">${a.n}</text>`).join('')}
function rule(){const r=cv.getBoundingClientRect(),px=Math.min(r.width,r.height)/2/(TAN*dist())/sc;let v=1;for(const c of[.2,.5,1,2,5,10,20,50])if(c*px<Math.min(150,r.width*.3))v=c;$('bar').style.width=v*px+'px';$('barl').textContent=`${fmt(v,v<1?1:0)} a₀ = ${fmt(v*.0529177,v<1?3:2)} nm`}

/* ---------- Gráfico radial ---------- */
let probe=null,seen='';
function chart(){const v=$('chart'),w=v.clientWidth||320,h=168,o=cur,x1=S.fix?FIX*1.2:Math.min(o.rmax,o.level(.985).reach*1.12),L=4,R=w-6,T=20,Bt=h-24,X=r=>L+(R-L)*r/x1,Y=p=>Bt-(Bt-T)*p/o.pmax;
  let d='';for(let i=0;i<=260;i++){const r=x1*i/260;d+=`${i?'L':'M'}${X(r).toFixed(1)} ${Y((r*Rnl(o,r))**2).toFixed(1)}`}
  const st=[1,2,5,10,20].find(s=>x1/s<=6)||10,tk=[];for(let r=0;r<x1*.97;r+=st)tk.push(r);
  const mx=X(o.mean),end=mx>w*.62;
  v.setAttribute('viewBox',`0 0 ${w} ${h}`);v.innerHTML=`<path d="${d}L${X(x1)} ${Bt}L${L} ${Bt}Z" fill="var(--ink)" opacity=".12"/><path d="${d}" fill="none" stroke="var(--ink)" stroke-width="2"/>`+
  o.nodes.filter(r=>r<x1).map(r=>`<line x1="${X(r)}" x2="${X(r)}" y1="${Bt-9}" y2="${Bt+5}" stroke="var(--neg)" stroke-width="3"/>`).join('')+
  `<line x1="${mx}" x2="${mx}" y1="${T-6}" y2="${Bt}" stroke="var(--pos)" stroke-width="2"/><text x="${mx+(end?-6:6)}" y="13" text-anchor="${end?'end':'start'}" style="fill:var(--pos)">raio médio ${fmt(o.mean)} a₀</text>`+
  (probe!=null?`<line x1="${X(probe*x1)}" x2="${X(probe*x1)}" y1="${T}" y2="${Bt}" stroke="var(--ink)" stroke-dasharray="3 3"/>`:'')+
  tk.map((r,i)=>`<text x="${X(r)}" y="${h-6}" text-anchor="${i?'middle':'start'}">${r}${i===tk.length-1?' a₀':''}</text>`).join('');
  if(probe!=null){const r=probe*x1,i=Math.min(o.cr.length-1,Math.round(r/o.rmax*(o.cr.length-1)));$('cn').textContent=`Até ${fmt(r)} a₀ do núcleo: ${fmt(o.cr[i]/o.norm*100)}% de chance.`}
  else $('cn').textContent=o.nodes.length?`${o.nodes.length>1?'Marcas vermelhas: distâncias':'Marca vermelha: distância'} em que a chance é zero (${o.nodes.map(num).join('; ')} a₀).`:'Passe o dedo ou o mouse para ver a chance acumulada até cada distância.'}
{const v=$('chart'),mv=e=>{const r=v.getBoundingClientRect();probe=Math.max(0,Math.min(1,(e.clientX-r.left-4)/(r.width-10)));chart()};v.addEventListener('pointermove',mv);v.addEventListener('pointerdown',mv);v.addEventListener('pointerleave',()=>{probe=null;chart()})}

/* ---------- Texto do orbital ---------- */
const pl=(n,a,b)=>`${n?n:'nenhum'} ${n>1?b:a}`;
function info(){const o=cur,M=Math.abs(o.m),nr=o.n-o.l-1,secret=S.tab==='jogo'&&!G.done;
  $('nm').innerHTML=secret?'?':label(o);
  $('desc').textContent=secret?'Que orbital é este?':`${pl(nr,'nó radial','nós radiais')}, ${pl(o.l,'nó angular','nós angulares')}`;
  $('p-dados').hidden=secret;if(secret)return;
  $('nums').innerHTML=[[`${fmt(-13.6057/o.n**2,2)} eV`,'energia'],[`${num(o.rmp)} a₀`,'raio mais provável'],[`${o.n}, ${o.l}, ${M}`,'n, l, |m|']].map(([a,b])=>`<div><b>${a}</b>${b}</div>`).join('');
  const cone=o.l-M,parts=[];if(M)parts.push(M>1?`${M} planos que passam pelo eixo z`:'1 plano que passa pelo eixo z');if(cone%2)parts.push('o plano horizontal');if(cone>1)parts.push(`${cone-cone%2} cones em torno de z`);
  $('why').textContent=(o.l?`Nós angulares: ${parts.join(' e ')}. `:'Sem nós angulares: é uma esfera. ')+(nr?`${nr>1?`${nr} cascas esféricas vazias separam`:'1 casca esférica vazia separa'} as camadas de dentro e de fora; corte a peça para ver.`:`Com l máximo para n = ${o.n}, o pico fica exatamente em n² = ${o.n**2} a₀.`)}

/* ---------- Troca de orbital e controles ---------- */
function setO(n,l,m,face=true){const o=orbital(n,l,m);if(cur&&cur!==o&&!still){prev=cur;prev.sc=sc;mix=0}cur=o;S.o=[n,l,m];if(S.n!==n){S.n=n;shelf()}
  scT=fit(o);if(!prev||S.fix===false)sc=scT;if(prev&&S.fix)prev.sc=sc=scT;clearPts();if(face)aim();sync()}
function aim(){const M=Math.abs(cur.m);let q;if(S.cut){const N=cutN(cur);q=view(.42-Math.atan2(N[1],N[0]),.2)}else q=view(-.62,M&&cur.l===M?.72:.3);if(still)quat=q;else qT=q}
const NOTE=['A peça contém a fração escolhida da probabilidade. A cor é o sinal de ψ, não carga elétrica.','A opacidade acompanha |ψ|²: onde a nuvem é mais densa, é mais fácil achar o elétron.','Cada ponto é uma medição em um átomo novo. O sinal de ψ não aparece: só |ψ|² se mede.'];
function sync(){if(!cur)return;scT=fit(cur);B=bound(cur,sc);k=0;
  document.querySelectorAll('#modes button').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.v===S.mode));
  $('mnote').textContent=NOTE[S.mode];$('lp').hidden=S.mode===1;$('op').textContent=S.p+'%';$('prob').value=S.p;$('cut').setAttribute('aria-pressed',S.cut);$('nodes').setAttribute('aria-pressed',S.nodes);$('nodes').disabled=S.mode===2;$('scale').setAttribute('aria-pressed',S.fix);
  $('lc').hidden=!S.cut;$('oc').textContent=S.cd;$('cutd').value=S.cd;$('live').hidden=$('stats').hidden=S.mode!==2||S.tab!=='explorar';$('leg').hidden=S.mode===2;$('pause').textContent=paused?'Continuar':'Pausar';$('spin').setAttribute('aria-pressed',spin);
  $('shelf').hidden=S.tab==='jogo';for(const t of['explorar','roteiro','jogo']){$('p-'+t).hidden=t!==S.tab;$('t-'+t).setAttribute('aria-selected',t===S.tab)}
  document.querySelectorAll('.sub button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.i===cur.id));document.querySelectorAll('#ns button').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.n===S.n));
  {const b=document.querySelector('.sub button[aria-pressed=true]'),L=$('list');if(b&&b.dataset.i!==seen){seen=b.dataset.i;L.scrollLeft=b.offsetLeft-L.offsetLeft-L.clientWidth/2+41}}info();if(!$('p-dados').hidden)chart();stats();rule();axes()}
function shelf(){const L=$('list');L.textContent='';lazy.length=0;for(let l=0;l<S.n;l++){const d=document.createElement('div');d.className='sub';d.innerHTML=`<i>${S.n}${LET[l]}</i>`;
  for(const m of msOf(l)){const o={id:[S.n,l,m].join(),n:S.n,l,m},b=document.createElement('button');b.dataset.i=o.id;b.title=`n=${o.n}, l=${l}, |m|=${Math.abs(m)}`;const c=document.createElement('canvas');c.width=c.height=TH;b.append(c);const s=document.createElement('span');s.textContent=l?SUBS[l][m]:'s';s.style.fontSize=s.textContent.length>8?'11.5px':'';b.append(s);b.setAttribute('aria-label',`Orbital ${S.n}${LET[l]} ${SUBS[l][m]}`);b.onclick=()=>setO(S.n,l,m);d.append(b);
    if(pics[o.id])c.getContext('2d').putImageData(pics[o.id],0,0);else lazy.push([S.n,l,m,c])}L.append(d)}L.scrollLeft=0;seen=''}
const lazy=[];setInterval(()=>{if(lazy.length&&!tq.length){const v=$('list'),mid=v.getBoundingClientRect(),x=mid.left+mid.width/2,g=q=>Math.abs(q[3].getBoundingClientRect().left+38-x);let j=0;lazy.forEach((q,i)=>{if(g(q)<g(lazy[j]))j=i});const[n,l,m,c]=lazy.splice(j,1)[0];if(c.isConnected)thumb(orbital(n,l,m),c)}},45);
for(let n=1;n<=NMAX;n++){const b=document.createElement('button');b.textContent=n;b.dataset.n=n;b.setAttribute('aria-label','Nível n = '+n);b.onclick=()=>{S.n=n;shelf();const l=Math.min(S.o[1],n-1);setO(n,l,Math.max(-l,Math.min(l,S.o[2])))};$('ns').append(b)}
$('modes').onclick=e=>{const b=e.target.closest('button');if(!b)return;S.mode=+b.dataset.v;paused=false;clearPts();sync()};
$('prob').oninput=e=>{S.p=+e.target.value;inN=0;const d=cur.level(S.p/100).d;for(let i=0;i<ptN;i++)if(psi(cur,pos[i*3],pos[i*3+1],pos[i*3+2])**2>=d)inN++;sync();if(S.mode===0){sc=scT;B=bound(cur,sc);k=0;rule()}};
$('cutd').oninput=e=>{S.cd=+e.target.value;sync()};
$('cut').onclick=()=>{S.cut=!S.cut;spin=spin&&!S.cut;if(S.cut)aim();sync()};$('nodes').onclick=()=>{S.nodes=!S.nodes;sync()};$('scale').onclick=()=>{S.fix=!S.fix;zoom=1;sync()};
$('spin').onclick=()=>{spin=!spin;qT=null;sync()};$('pause').onclick=()=>{paused=!paused;sync()};$('clear').onclick=()=>{paused=false;clearPts();k=0};
$('full').onclick=()=>{const p=document.fullscreenElement?document.exitFullscreen():$('stage').requestFullscreen?.();p?.catch(()=>{$('q').textContent='Tela cheia não disponível aqui'})};
document.addEventListener('fullscreenchange',()=>{$('full').textContent=document.fullscreenElement?'Sair da tela cheia':'Tela cheia'});
// giro, zoom, teclado
const pts=new Map();let pinch=0;
cv.addEventListener('pointerdown',e=>{try{cv.setPointerCapture(e.pointerId)}catch{}pts.set(e.pointerId,[e.clientX,e.clientY]);drag=true;qT=null;vel=[0,0];if(spin){spin=false;$('spin').setAttribute('aria-pressed',false)}pinch=0});
cv.addEventListener('pointermove',e=>{const p=pts.get(e.pointerId);if(!p)return;const s=Math.min(cv.clientWidth,cv.clientHeight);if(pts.size===2){pts.set(e.pointerId,[e.clientX,e.clientY]);const[a,b]=[...pts.values()],d=Math.hypot(a[0]-b[0],a[1]-b[1]);if(pinch)setZoom(zoom*d/pinch);pinch=d;return}
  const x=(e.clientX-p[0])/s*3.2,y=(e.clientY-p[1])/s*3.2;pts.set(e.pointerId,[e.clientX,e.clientY]);quat=qn(qm(qm(qa(0,1,0,x),qa(1,0,0,y)),quat));vel=[x*.6,y*.6];k=0;idle=performance.now()});
const up=e=>{pts.delete(e.pointerId);pinch=0;if(!pts.size){drag=null;if(still||performance.now()-idle>70)vel=[0,0]}};cv.addEventListener('pointerup',up);cv.addEventListener('pointercancel',up);
function setZoom(z){zoom=Math.max(.6,Math.min(S.fix?3.6:2.6,z));k=0;rule()}
cv.addEventListener('wheel',e=>{e.preventDefault();setZoom(zoom*Math.exp(-e.deltaY*.0012))},{passive:false});
cv.addEventListener('keydown',e=>{const a={ArrowLeft:[0,1,0,-.14],ArrowRight:[0,1,0,.14],ArrowUp:[1,0,0,-.14],ArrowDown:[1,0,0,.14]}[e.key];if(a){e.preventDefault();spin=false;qT=null;quat=qn(qm(qa(...a),quat));sync()}else if(e.key==='+'||e.key==='=')setZoom(zoom*1.12);else if(e.key==='-')setZoom(zoom/1.12)});

/* ---------- Roteiro ---------- */
const TOUR=[
{t:'O elétron não orbita',x:'Este é o hidrogênio no estado de menor energia, 1s. Não há trajetória: a equação de Schrödinger só diz onde o elétron tem mais chance de ser encontrado. A nuvem é essa chance.',n:'Arraste para girar. É uma esfera: todas as direções são iguais.',s:{o:[1,0,0],mode:1}},
{t:'Uma medição, um ponto',x:'Meça a posição e você encontra o elétron inteiro em um lugar só. Repita em milhares de átomos iguais e a forma do orbital aparece aos poucos.',n:'Repare no plano vazio no meio do 2p: nunca cai ponto exatamente ali.',s:{o:[2,1,0],mode:2}},
{t:'A superfície é uma escolha',x:'A nuvem não tem borda. Os desenhos dos livros mostram a menor região que guarda uma fração da probabilidade. Aqui ela guarda 50%.',n:'As cores são o sinal de ψ. Ele não se mede sozinho, mas decide se dois orbitais se somam ou se cancelam numa ligação.',s:{o:[2,1,0],mode:0}},
{t:'Existe um lobo dentro do lobo',x:'O 3p parece um 2p maior, até você cortar. Dentro há outro par de lobos com o sinal trocado, separado por uma casca onde ψ = 0, a 6 a₀ do núcleo.',n:'Compare com o gráfico: a marca vermelha é essa casca.',s:{o:[3,1,0],mode:0,cut:true}},
{t:'Nós contam a história toda',x:'Todo orbital tem n − 1 nós. Desses, l são angulares (planos e cones) e o resto são cascas esféricas. O 4d tem 3: dois cones e uma casca.',n:'As películas transparentes são os lugares onde ψ = 0.',s:{o:[4,2,0],mode:0,nodes:true}},
{t:'Por que cresce tão rápido',x:'Agora a escala está travada. Do 1s ao 4f o raio médio vai de 1,5 a 18 a₀, 12 vezes. A cauda decai como e^(−r/n), n vezes mais longe, e o pico fica a cerca de n dessas distâncias: n × n = n².',n:'Clique em 1, 2, 3, 4 e 5 na barra de baixo e veja o tamanho saltar.',s:{o:[4,3,-2],mode:0,fix:true}}];
function tour(i){S.step=i;const T=TOUR[i];Object.assign(S,{mode:0,cut:false,nodes:false,fix:false,cd:0,p:50},T.s);S.o=[...T.s.o];paused=false;zoom=1;$('rt').textContent=T.t;$('rx').textContent=T.x;$('rn').textContent=T.n;$('rp').disabled=!i;$('rq').textContent=i<TOUR.length-1?'Próximo':'Ir para o jogo';setO(...T.s.o)}
$('rp').onclick=()=>tour(S.step-1);$('rq').onclick=()=>S.step<TOUR.length-1?tour(S.step+1):go('jogo');

/* ---------- Jogo ---------- */
const G={r:0,s:0,done:false,opt:[]};const pick=a=>a[Math.random()*a.length|0];
const pool=n=>{const a=[];for(let l=0;l<n;l++)for(const m of msOf(l))if(m>=0||l>1&&m===-2)a.push([n,l,m]);return a};
const POOL=[[...pool(1),...pool(2)],[...pool(2),...pool(3)],pool(3),[...pool(3),...pool(4)],pool(4)];
// formas iguais, só giradas, não podem disputar a mesma rodada
const shape=([n,l,m])=>l===1?n+'p':l===2&&m&&!(m===0)?n+'d':l===3&&Math.abs(m)===2?n+'f2':[n,l,m].join();
const val=()=>Math.max(10,Math.round(100-45*Math.max(0,Math.log10(Math.max(ptN,1)/30))));
function round(){if(G.r>=5){G.r=0;G.s=0}G.r++;G.done=false;Object.assign(S,{mode:2,cut:false,nodes:false,fix:false,p:50,cd:0});const a=pick(POOL[G.r-1]),opt=[a],all=[...POOL[G.r-1],...pool(3),...pool(4)].sort(()=>Math.random()-.5);
  for(const c of all)if(opt.length<4&&!opt.some(o=>shape(o)===shape(c)))opt.push(c);opt.sort(()=>Math.random()-.5);G.a=a;
  $('go').textContent='';for(const o of opt){const q=orbital(...o),b=document.createElement('button');b.append(canv(q));const s=document.createElement('span');s.innerHTML=label(q);b.append(s);b.onclick=()=>guess(o,b);b.dataset.i=q.id;$('go').append(b)}
  $('gn').hidden=true;$('gr').textContent=`Rodada ${G.r} de 5`;prev=null;cur=null;paused=false;setO(...a);spin=!still;$('spin').setAttribute('aria-pressed',spin);gscore()}
function gscore(){if(G.done)return;$('gs').textContent=G.s;$('gt').textContent=`Vale ${val()} pontos agora`;$('gx').textContent=`${ptN.toLocaleString('pt-BR')} medições. Quanto antes você acertar, mais vale. Gire e corte para procurar os nós.`}
function guess(o,b){if(G.done)return;const v=val(),ok=o.join()===G.a.join(),N=ptN,c=orbital(...G.a);G.done=true;if(ok)G.s+=v;document.querySelectorAll('#go button').forEach(x=>{x.disabled=true;if(x.dataset.i===c.id)x.classList.add('ok')});if(!ok)b.classList.add('no');
  $('gs').textContent=G.s;$('gt').textContent=ok?`Certo: +${v} pontos com ${N.toLocaleString('pt-BR')} medições`:'Não era esse';
  const nr=c.n-c.l-1;$('gx').textContent=`O ${c.n}${LET[c.l]} tem ${nr||'zero'} ${nr===1?'nó radial':'nós radiais'} e ${c.l||'zero'} ${c.l===1?'nó angular':'nós angulares'}: ${c.n-1} no total, sempre n − 1.`+(G.r===5?` Fim: você fez ${G.s} de 500.`:'');
  S.mode=0;$('gn').hidden=false;$('gn').textContent=G.r<5?'Próxima rodada':'Jogar de novo';sync();sc=scT=fit(cur);B=bound(cur,sc);k=0}
$('gn').onclick=round;

/* ---------- Abas e início ---------- */
let kept=null;
function go(t){if(t===S.tab&&t!=='roteiro')return;if(S.tab==='explorar')kept={...S};S.tab=t;$('cut').hidden=false;const tg=$('cut').parentNode;(t==='jogo'?$('p-jogo'):$('p-explorar')).append(tg,$('lc'));if(t!=='jogo'){$('p-explorar').insertBefore(tg,$('live'));$('p-explorar').insertBefore($('lc'),$('live'))}$('nodes').hidden=$('scale').hidden=t==='jogo';
  if(t==='explorar'){if(kept)Object.assign(S,kept,{tab:t});G.done=true;setO(...S.o)}else if(t==='roteiro')tour(S.step);else{G.r=G.s=0;round()}sync()}
for(const t of['explorar','roteiro','jogo'])$('t-'+t).onclick=()=>go(t);
const mq=matchMedia('(prefers-color-scheme:dark)'),theme=()=>{const a=document.documentElement.dataset.theme;dark=a?+(a==='dark'):+mq.matches;k=0};mq.addEventListener('change',theme);const mo=new MutationObserver(theme);mo.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});theme();
const ro=new ResizeObserver(()=>{if(cur){k=0;rule();if(!$('p-dados').hidden)chart()}});ro.observe($('stage'));ro.observe($('chart'));
const d={save:async({filename,data})=>{const a=document.createElement('a');a.href=URL.createObjectURL(data);a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),9e3)}};
function fotoPronta(){if(!flo)return;const b=$('photo');b.hidden=false;b.onclick=()=>{if(job)return;b.disabled=true;prev=qT=null;vel=[0,0];spin=false;sync();photo(async data=>{b.disabled=false;try{await d.save({filename:`orbital-${cur.n}${LET[cur.l]}-m${cur.m}.png`,data})}catch{$('q').textContent='A foto não foi salva'}})}}
function start(d){if(d?.S){Object.assign(S,d.S);if(d.quat)quat=d.quat}
  try{if(!gl)throw Error('WebGL2');flo=!!gl.getExtension('EXT_color_buffer_float');lin=!!gl.getExtension('OES_texture_float_linear');P=prog(QUAD,src('fs'));Dp=prog(QUAD,src('ds'));Pp=prog(src('pv'),src('pf'));buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,pos.byteLength,gl.DYNAMIC_DRAW)}
  catch(e){console.error(e);const f=document.createElement('p');f.id='fail';f.textContent='O 3D precisa de WebGL 2. Ative a aceleração por hardware nas configurações do navegador e recarregue. Os gráficos e números continuam funcionando.';$('stage').append(f)}
  const n=S.n;S.n=0;S.o[0]=n;const o=S.o,t=S.tab;S.tab='explorar';if(!d?.quat)quat=view(-1.5,.3);setO(...o);if(t==='roteiro')go(t);requestAnimationFrame(tick)}
cv.addEventListener('webglcontextlost',e=>{e.preventDefault();$('q').textContent='A placa de vídeo reiniciou: recarregue a página'});
self.__lab={S,G,setO,sync,go,tour,round,guess,get k(){return k},get pt(){return ptN},stop(){spin=false;qT=null;vel=[0,0]},pose(y,p){quat=view(y,p);qT=null;spin=false;k=0},get sc(){return sc},born(v){born=v}};
start();fotoPronta();
}
