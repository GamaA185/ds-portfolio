/* Shaders GLSL (WebGL 2) */
const SHADERS={
// cena: traçado de raios no campo ψ, resina, nuvem, nós e corte
fs:`#version 300 es
precision highp float;precision highp int;
out vec4 outC;
uniform vec2 uRes,uOff;uniform int uFrame,uMode,uThumb;uniform float uAcc,uDist,uTan,uMix,uB,uNodes,uCutOn,uCutD,uDark,uQ;
uniform mat3 uR;uniform vec3 uCutN,uBg;uniform sampler2D uPrev;
uniform float uA[10];uniform vec3 uE[2],uG[2];uniform float uOdd[2],uK[2],uM0[2];uniform vec2 uM[8];
const vec3 POS=vec3(.0,.40,.52),NEG=vec3(.80,.012,.045);
uint sd;float rnd(){sd=sd*747796405u+2891336453u;uint w=((sd>>((sd>>28u)+4u))^sd)*277803737u;return float((w>>22u)^w)*2.3283064e-10;}
float psi(vec3 p,int i){
  float r2=dot(p,p),r=sqrt(r2),z2=p.z*p.z;int k=i*5;
  float R=uA[k]+r*(uA[k+1]+r*(uA[k+2]+r*(uA[k+3]+r*uA[k+4])));
  float Q=uE[i].x+uE[i].y*z2+uE[i].z*r2+uG[i].x*z2*z2+uG[i].y*z2*r2+uG[i].z*r2*r2;
  vec2 a=p.xy,b=vec2(a.x*a.x-a.y*a.y,2.*a.x*a.y),c=vec2(b.x*a.x-b.y*a.y,b.x*a.y+b.y*a.x),d=vec2(b.x*b.x-b.y*b.y,2.*b.x*b.y);k=i*4;
  return exp(-uK[i]*r)*R*Q*mix(1.,p.z,uOdd[i])*(uM0[i]+dot(uM[k],a)+dot(uM[k+1],b)+dot(uM[k+2],c)+dot(uM[k+3],d));}
float F(vec3 p){float v=psi(p,0);if(uMix>0.)v=mix(v,psi(p,1),uMix);return v;}
vec3 grad(vec3 p){vec2 e=vec2(.0025,-.0025);return e.xyy*F(p+e.xyy)+e.yyx*F(p+e.yyx)+e.yxy*F(p+e.yxy)+e.xxx*F(p+e.xxx);}
bool span(vec3 o,vec3 d,out float t0,out float t1,out bool pl){
  pl=false;float b=dot(o,d),c=dot(o,o)-uB*uB,h=b*b-c;if(h<0.)return false;h=sqrt(h);t0=max(-b-h,0.);t1=-b+h;
  if(uCutOn>.5){float dn=dot(d,uCutN),s=uCutD-dot(o,uCutN);if(abs(dn)<1e-5){if(s<0.)return false;}else{float t=s/dn;if(dn>0.)t1=min(t1,t);else if(t>t0){t0=t;pl=true;}}}
  return t1>t0;}
// devolve t (<0 = nada), sinal e se bateu na tampa do corte
float trace(vec3 o,vec3 d,float n,float j,out float s,out bool cap){
  float t0,t1;cap=false;s=1.;if(!span(o,d,t0,t1,cap))return -1.;
  float v=F(o+d*t0);if(abs(v)>1.){s=sign(v);return t0;}cap=false;
  float dt=2.*uB/n,a=t0,t=t0+dt*j;
  for(int i=0;i<200;i++){if(t>t1)t=t1;v=F(o+d*t);if(abs(v)>1.){float b=t;for(int k=0;k<7;k++){float c=.5*(a+b);if(abs(F(o+d*c))>1.)b=c;else a=c;}s=sign(v);return .5*(a+b);}if(t>=t1)break;a=t;t+=dt;}
  return -1.;}
vec3 tint(float s){return s>0.?POS:NEG;}
float dens(float v){return min(v*v,40.);}
// luz que atravessa a peça: resina colorida
vec3 through(vec3 o,vec3 d,float n){float t0,t1;bool c;if(!span(o,d,t0,t1,c))return vec3(1);float dt=min(2.*uB/n,(t1-t0)/3.),t=t0+dt*(uAcc>.5?rnd():.5),a=0.,b=0.;
  for(int i=0;i<60;i++){if(t>t1)break;float v=F(o+d*t),w=uMode==1?dens(v)*.9:smoothstep(.8,1.1,abs(v))*5.;if(v>0.)a+=w*dt;else b+=w*dt;t+=dt;}
  vec3 k=uMode==1?vec3(1.):vec3(1.);return exp(-(1.-POS*.85)*a*k-(1.-NEG*.85)*b*k);}
float box(vec3 d,vec3 c,vec3 u,vec3 v,vec2 s,float e){float k=dot(d,c);if(k<=0.)return 0.;vec3 q=d/k-c;vec2 p=abs(vec2(dot(q,u),dot(q,v)))-s;return smoothstep(e,-e,max(p.x,p.y));}
const vec3 L=vec3(-.473,.788,.394);
vec3 env(vec3 d){float up=d.y*.5+.5;vec3 c=mix(uBg*.55,uBg*1.0,up);
  vec3 u=normalize(cross(vec3(0,1,0),L)),v=cross(L,u);c+=vec3(5.2,5.,4.7)*box(d,L,u,v,vec2(.42,.3),.03)*mix(1.,.75,uDark);
  vec3 S=normalize(vec3(.93,.25,.28));u=normalize(cross(vec3(0,1,0),S));v=cross(S,u);c+=vec3(2.1,2.25,2.5)*box(d,S,u,v,vec2(.1,.75),.03);
  vec3 T=normalize(vec3(.25,.35,-.9));u=normalize(cross(vec3(0,1,0),T));v=cross(T,u);c+=vec3(1.6)*box(d,T,u,v,vec2(.8,.16),.06);return c;}
const float FY=-1.13;
vec3 basis(vec3 n,float a,float b){float s=n.z<0.?-1.:1.,q=-1./(s+n.z),r=n.x*n.y*q;vec3 t=vec3(1.+s*n.x*n.x*q,s*r,-s*n.x),u=vec3(r,s+n.y*n.y*q,-n.y);return t*a+u*b+n*sqrt(max(0.,1.-a*a-b*b));}
vec3 lightDir(){if(uAcc<.5)return L;float a=6.2832*rnd(),r=.24*sqrt(rnd());return basis(L,r*cos(a),r*sin(a));}
vec3 resin(vec3 w,vec3 rd,vec3 n,float s,bool cap);
vec3 floorCol(vec3 w){float r=length(w.xz-vec2(.1,.1));vec3 T=uMode==2?vec3(1):through(uR*w,uR*lightDir(),26.);float o=1.;
  if(uMode!=2){float d=length(w-vec3(0));o=1.-.38*exp(-max(0.,d-.9)*2.4);}
  float pool=mix(1.,1.+.9*exp(-r*r*.16),uDark);return uBg*pool*(mix(.30,.20,uDark)*o+mix(.76,.8,uDark)*T);}
vec3 back(vec3 ro,vec3 rd){vec3 far=uBg*mix(1.02,.62,smoothstep(-.05,.5,rd.y));
  if(rd.y<-.001){float t=(FY-ro.y)/rd.y;vec3 w=ro+rd*t;vec3 c=floorCol(w);return mix(c,far,smoothstep(4.,11.,length(w.xz)));}return far;}
vec3 shadeSimple(vec3 n,float s){float l=max(dot(n,L),0.);return tint(s)*(.45+.75*l)+.05;}
vec3 resin(vec3 w,vec3 rd,vec3 n,float s,bool cap){
  vec3 o=uR*w,alb=tint(s);float ndv=max(dot(n,-rd),0.);
  if(cap){float v=F(o),d=v*v;float g=clamp(log2(max(d,1.))/6.,0.,1.);vec3 deep=mix(alb,alb*.12,g);alb=mix(mix(alb,vec3(1),.26),deep,smoothstep(0.,.8,g+.1));
    float q=log2(max(d,1.)),fw=fwidth(q);float ln=abs(fract(q+.5)-.5)/max(fw,1e-3);alb=mix(alb*.6,alb,smoothstep(.4,1.3,ln));}
  else{vec3 rf=uR*refract(rd,n,.7);float th=0.;for(int i=1;i<=9;i++){th+=step(1.,abs(F(o+rf*(float(i)*.085))));}th*=.085;alb=mix(mix(alb,vec3(1),.05)*1.15,alb*.66,1.-exp(-th*4.));}
  vec3 l=lightDir();float nl=max(dot(n,l),0.);vec3 sh=nl>0.?through(o+uR*n*.03,uR*l,24.):vec3(0);
  vec3 dir=vec3(2.35)*mix(1.,.95,uDark)*nl*sh;
  vec3 ind;
  if(uAcc>.5){float a=6.2832*rnd(),r=sqrt(rnd());vec3 d=basis(n,r*cos(a),r*sin(a));float s2;bool c2;float t=trace(uR*(w+n*.012),uR*d,22.,rnd()*.9+.1,s2,c2);
    if(t>0.)ind=tint(s2)*.55;else{ind=min(env(d),vec3(1.5));if(d.y<0.)ind=uBg*.75;}}
  else{float ao=0.;for(int i=1;i<=4;i++){float h=float(i)*.09;ao+=smoothstep(.75,1.,abs(F(o+uR*n*h)))*(.42-.07*float(i));}ind=mix(uBg*.72,uBg*1.05,n.y*.5+.5)*(1.-ao)+.06;}
  // luz que vaza pelo corpo, como em resina
  vec3 sss=alb*alb*(.55*pow(max(dot(rd,l),0.),2.)+.16)*(uThumb==1?0.:1.);
  vec3 c=alb*(dir*.5+ind*.8)+sss;
  float fr=.045+.955*pow(1.-ndv,5.);if(cap)fr*=.4;vec3 rr=reflect(rd,n);if(uAcc>.5)rr=normalize(rr+.035*(vec3(rnd(),rnd(),rnd())-.5));
  float s3;bool c3;vec3 rc;float t=trace(uR*(w+n*.015),uR*rr,20.,.7,s3,c3);if(t>0.)rc=tint(s3)*.7;else{rc=env(rr);if(rr.y<0.)rc=mix(rc,uBg*.85,smoothstep(0.,-.15,rr.y));}
  return c+rc*fr*1.25;}
void main(){
  vec2 px=gl_FragCoord.xy+uOff;sd=uint(px.x)*1973u+uint(px.y)*9277u+uint(uFrame)*26699u+1u;rnd();rnd();
  vec2 jt=uAcc>.5?vec2(rnd(),rnd()):vec2(.5);vec2 uv=(floor(px)+jt)*2./uRes-1.;float as=uRes.x/uRes.y;uv*=as>1.?vec2(as,1.):vec2(1.,1./as);
  float el=.13;vec3 ro=vec3(0,sin(el),cos(el))*uDist,f=normalize(-ro+vec3(0,-.03,0)),rt=vec3(1,0,0),up=cross(rt,f);vec3 rd=normalize(f+uTan*(rt*uv.x+up*uv.y));
  vec3 O=uR*ro,D=uR*rd,col;float alpha=0.;vec3 film=vec3(0);float fa=0.;
  if(uMode==1){
    float t0,t1;bool pl;vec3 acc=vec3(0),T=vec3(1);
    if(span(O,D,t0,t1,pl)){float dt=2.*uB/uQ,t=t0+dt*(uAcc>.5?rnd():.5);
      for(int i=0;i<200;i++){if(t>t1||T.g+T.r<.01)break;vec3 p=O+D*t;float v=F(p),d=dens(v);
        if(d>.004){float a=1.-exp(-d*dt*2.6);vec3 li=vec3(1);if(d>.03){vec3 l=uR*(uAcc>.5?lightDir():L);float q=0.;for(int k=0;k<3;k++)q+=dens(F(p+l*(float(k)*.09+.05)));li=vec3(exp(-q*.12));}
          vec3 c=tint(v)*(mix(.42,.5,uDark)+1.35*li);if(uDark>.5)c+=tint(v)*.35*min(d,3.);acc+=T*c*a;T*=1.-a;}
        t+=dt;}}
    alpha=1.-T.g;col=acc+(uThumb==1?vec3(0):T*back(ro,rd));
  }else{
    float s=1.;bool cap=false;float t=-1.;if(uMode==0)t=trace(O,D,uQ,uAcc>.5?rnd()*.9+.1:1.,s,cap);
    if(t>0.){vec3 w=ro+rd*t;vec3 g;if(cap)g=uCutN;else{g=normalize(grad(uR*w))*-s;}vec3 n=g*uR;if(!cap&&dot(n,rd)>0.)n=normalize(n-rd*dot(n,rd)*1.02);col=resin(w,rd,n,s,cap);alpha=1.;}
    else col=uThumb==1?vec3(0):back(ro,rd);
    if(uNodes>.5&&uMode!=2){float t0,t1;bool pl;if(span(O,D,t0,t1,pl)){if(t>0.)t1=min(t1,t);float dt=2.*uB/70.,q=t0+1e-4,a=F(O+D*q);vec3 cs=vec3(0);float Tn=1.;
      for(int i=0;i<90;i++){float qn=min(q+dt,t1);float b=F(O+D*qn);if(a*b<0.){float u=q,v=qn;for(int k=0;k<6;k++){float h=.5*(u+v);if(F(O+D*h)*a>0.)u=h;else v=h;}vec3 p=O+D*u;vec3 n=normalize(grad(p));float e=1.-abs(dot(n,D));float al=(.13+.62*e*e*e)*smoothstep(uB,uB*.9,length(p));cs+=Tn*al*mix(vec3(.10,.11,.13),vec3(.85),uDark);Tn*=1.-al;}
        a=b;q=qn;if(q>=t1)break;}
      col=col*Tn+cs;alpha=max(alpha,1.-Tn);}}
  }
  col=max(col,0.);
  if(uThumb==1){col=col/(1.+.18*col);outC=vec4(pow(col,vec3(1./2.2)),alpha);return;}
  if(any(isnan(col)))col=vec3(0);
  vec3 pv=uFrame>0&&uAcc>.5?texelFetch(uPrev,ivec2(gl_FragCoord.xy),0).rgb:vec3(0);float k=uAcc>.5?float(uFrame):0.;
  outC=vec4((pv*k+col)/(k+1.),1.);}`,
// exibição: tom, vinheta e granulado
ds:`#version 300 es
precision highp float;uniform sampler2D uT;uniform vec2 uRes;out vec4 o;
void main(){vec2 u=gl_FragCoord.xy/uRes;vec3 c=texture(uT,u).rgb;vec2 q=u-.5;c*=1.-.22*dot(q,q);
  c=c*(1.+c*.06)/(1.+c*.16);c=pow(max(c,0.),vec3(1./2.2));
  float d=fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453);o=vec4(c+(d-.5)/255.,1);}`,
// medições: posição de cada ponto
pv:`#version 300 es
in vec3 a;uniform mat3 uR;uniform float uS,uDist,uTan,uPt,uFloor,uCutOn,uCutD;uniform vec3 uCutN;uniform vec2 uRes;out float vD;
void main(){vec3 q=a/uS;vec3 w=q*uR;const vec3 L=vec3(-.473,.788,.394);if(uFloor>.5)w=w-L*((w.y+1.13)/L.y);
  float el=.13;vec3 ro=vec3(0,sin(el),cos(el))*uDist,f=normalize(-ro+vec3(0,-.03,0)),rt=vec3(1,0,0),up=cross(rt,f),e=w-ro;float z=dot(e,f);vec2 p=vec2(dot(e,rt),dot(e,up))/(z*uTan);
  float as=uRes.x/uRes.y;p/=as>1.?vec2(as,1.):vec2(1.,1./as);vD=clamp((z-uDist)*.5+.5,0.,1.);
  gl_Position=vec4(p,clamp((z-1.)/(uDist*3.),0.,.999)*2.-1.,1.);gl_PointSize=uPt*uDist/z*(uFloor>.5?2.2:1.);if(uCutOn>.5&&dot(q,uCutN)>uCutD)gl_Position=vec4(9,9,9,1);}`,
// medições: cor de cada ponto
pf:`#version 300 es
precision highp float;in float vD;uniform float uFloor,uDark,uAl;out vec4 o;
void main(){vec2 q=gl_PointCoord*2.-1.;float r=dot(q,q);if(r>1.)discard;if(uFloor>.5){o=vec4(0,0,0,uAl*(1.-r));return;}
  float l=.6+.4*dot(normalize(vec3(q.x,-q.y,sqrt(1.-r)+.2)),vec3(-.47,.6,.64));vec3 c=mix(mix(vec3(.07,.08,.10),vec3(.50,.51,.53),vD),mix(vec3(1.,.98,.94),vec3(.42,.43,.46),vD),uDark);
  o=vec4(c*mix(1.,l,uDark)+(1.-uDark)*(l-.6)*.35,smoothstep(1.,.7,r));}`};
