// 2 and 5. The Pacific as the bath: enamel land, water you look down into, the measured heat glowing in it, and NOAA's own vapour as the steam.
{ const LO0=112,LO1=288,LA0=-22,LA1=64,PX=11, w=(LO1-LO0)*PX, h=(LA1-LA0)*PX, c=document.createElement('canvas'); c.width=w; c.height=h;
  const x=c.getContext('2d',{willReadFrequently:true}); x.fillStyle='#000'; x.fillRect(0,0,w,h); x.fillStyle='#fff';
  for(const r of DATA.land){ x.beginPath(); for(let i=0;i<r.length;i+=2)x.lineTo((r[i]-LO0)*PX,(LA1-r[i+1])*PX); x.fill(); }
  const d=x.getImageData(0,0,w,h).data, M=new Float32Array(w*h); for(let i=0;i<M.length;i++)M[i]=d[i*4];
  const blur=(a,r)=>{ const t=new Float32Array(w*h), o=new Float32Array(w*h), n=2*r+1;
    for(let y=0;y<h;y++){ let s=0; for(let i=-r;i<=r;i++)s+=a[y*w+clamp(i,0,w-1)]; for(let i=0;i<w;i++){ t[y*w+i]=s/n; s+=a[y*w+Math.min(w-1,i+r+1)]-a[y*w+Math.max(0,i-r)]; } }
    for(let i=0;i<w;i++){ let s=0; for(let y=-r;y<=r;y++)s+=t[clamp(y,0,h-1)*w+i]; for(let y=0;y<h;y++){ o[y*w+i]=s/n; s+=t[Math.min(h-1,y+r+1)*w+i]-t[Math.max(0,y-r)*w+i]; } } return o; };
  const units={};
  if(G){ const A=blur(blur(M,2),2), B=blur(blur(M,9),7), C=blur(blur(M,26),20), out=new Uint8Array(w*h*4); for(let i=0;i<M.length;i++){ out[i*4]=A[i]; out[i*4+1]=B[i]; out[i*4+2]=C[i]; out[i*4+3]=255; }
    // sea against normal, carried a little way under the land so the coast has no cold fringe
    const q=DATA.sst, s=b64(q.v), S=Float32Array.from(s), W=q.w, H=q.h;
    for(let k=0;k<14;k++){ const p=S.slice(); for(let y=0;y<H;y++)for(let i=0;i<W;i++)if(!p[y*W+i]){ let t=0,n=0; for(let b=-1;b<=1;b++)for(let a=-1;a<=1;a++){ const X=i+a,Y=y+b; if(X>=0&&Y>=0&&X<W&&Y<H&&p[Y*W+X]){t+=p[Y*W+X];n++;} } if(n)S[y*W+i]=t/n; } }
    for(let i=0;i<S.length;i++)if(!S[i])S[i]=128;
    const L=GLX.tex(),T=GLX.tex(),U=GLX.tex({d:28}),I=GLX.tex({d:28}); L.up(out,w,h,4); T.up(Uint8Array.from(S,Math.round),W,H,1); U.up(b64(DATA.uv),96,51,2); I.up(b64(DATA.ivt),191,101,1);
    units.uL=L.unit; units.uS=T.unit; units.uF=U.unit; units.uI=I.unit; }
  const K=.84;
  SCENES.pacific={ units, K, body:`
uniform sampler2D uL,uS; uniform float uQ2; uniform sampler3D uF,uI;
vec2 ll(vec2 f){ vec2 q=(f-uRes*.5)/uX.z; return vec2(uX.x+q.x/${K},uX.y+q.y); }
vec3 land(vec2 p){ return texture(uL,vec2((p.x-${LO0}.)/${LO1-LO0}.,(${LA1}.-p.y)/${LA1-LA0}.)).rgb; }
float sst(vec2 p){ vec2 q=vec2((p.x-119.75)/165.*330.,(60.-p.y)/80.*160.)-.5; vec2 i=floor(q),f=q-i; f=f*f*(3.-2.*f); return (texture(uS,(i+f+.5)/vec2(330.,160.)).r*255.-128.)/20.; }
float hgt(vec2 p){ vec3 l=land(p); return smoothstep(.35,1.,l.r)*.35+l.g*.5+l.b*.5; }
void main(){ vec2 P=ll(gl_FragCoord.xy); float t=uT*.05; vec2 w=P*.028;
  vec2 g=(vec2(N(w+vec2(t*.4,t)).b,N(w+vec2(.37-t,.61+t*.5)).b)-.5)*.6+(vec2(N(w*2.7-vec2(t,t*.7)).b,N(w*2.7+vec2(.2+t,.8)).b)-.5)*.3;
  vec3 L=land(P); float a=sst(P+g*1.3)*.55+sst(P+g*1.3+vec2(.6,.3))*.225+sst(P+g*1.3-vec2(.6,.3))*.225; float hot=smoothstep(.75,3.5,a), core=smoothstep(2.6,5.2,a);
  vec3 sea=mix(vec3(.105,.235,.285),vec3(.155,.315,.365),smoothstep(-2.,1.5,a)); vec3 red=mix(vec3(.64,.13,.06),vec3(.93,.29,.12),core); sea=mix(sea,red,hot*.95);
  float ca=pow(sat(1.-abs(textureLod(uN,w*.62+g*.10+t*.3,1.).b-.5)*4.2),4.)*sat(textureLod(uN,w*.45-t*.2+.4,2.).r*2.2-.5); sea+=ca*mix(vec3(.12,.20,.21),vec3(.42,.20,.10),hot)*.75; sea+=pow(sat(dot(normalize(vec3(g*1.7,1.)),normalize(vec3(-.42,.5,1.)))),70.)*.13;
  sea*=1.-.55*smoothstep(.02,.62,land(P+vec2(-.7,.9)*1.2).g)*(1.-L.r); sea+=smoothstep(.2,.5,L.r)*vec3(.10,.12,.12);
  float e=.35; vec2 dh=vec2(hgt(P+vec2(e,0.))-hgt(P-vec2(e,0.)),hgt(P+vec2(0.,e))-hgt(P-vec2(0.,e))); vec3 n=normalize(vec3(-dh*1.9,1.)); vec3 l=normalize(vec3(-.55,.62,.75)); float df=sat(dot(n,l)); vec3 en=vec3(.80,.79,.745)*(.42+.62*df); en+=pow(sat(dot(reflect(-l,n),vec3(0.,0.,1.))),34.)*.35; en-=.05*smoothstep(.52,.7,N(P*.03).g);
  float edge=fwidth(L.r)*.9+.02; vec3 c=mix(sea,en,smoothstep(.5-edge,.5+edge,L.r));
  // the river in the sky: density is NOAA's vapour flow, the threads run along NOAA's own winds
  if(uX.w>.001){ float on=min(uX.w,1.), lift=max(uX.w-1.,0.), cal=smoothstep(221.,229.,P.x)*smoothstep(22.,29.,P.y)*smoothstep(50.,44.,P.y)*lift;
    // a warm sea steams: threads of vapour leave the red water and drift up into the river. Rose, like the fifth jar
    { vec2 u=P+g*2.; float s=N(vec2(u.x*.11,u.y*.055-uT*.030)).g*.62+N(vec2(u.x*.25+.3,u.y*.12-uT*.062)).r*.38; c=mix(c,mix(vec3(.88,.60,.54),vec3(1.,.92,.88),smoothstep(.46,.72,s)),smoothstep(.38,.68,s)*smoothstep(.9,2.6,a)*cal*(1.-L.r)*.80); }
    vec2 Pw=P+(N(P*.050+t*.2).rg-.5)*1.5+(N(P*.17-t*.3).gb-.5)*.7; vec3 q=vec3((Pw.x-160.)/95.,(60.-Pw.y)/50.,(uQ+.5)/28.); float in_=smoothstep(0.,.05,q.x)*smoothstep(1.,.97,q.x)*smoothstep(0.,.04,q.y)*smoothstep(1.,.9,q.y);
    float I=texture(uI,vec3((q.x*190.+.5)/191.,(q.y*100.+.5)/101.,q.z)).r; I=I*I*1800.; vec2 f=texture(uF,vec3((q.x*95.+.5)/96.,(q.y*50.+.5)/51.,q.z)).rg*2.-1.; f=f*abs(f); vec2 dr=normalize(f+1e-5)*vec2(1./${K},1.);
    float k=smoothstep(110.,560.,I)*in_*on; float d=0.; for(int j=0;j<2;j++){ float ph=fract(uT*.075+float(j)*.5), wt=1.-abs(ph*2.-1.); vec2 b=P-dr*(ph-.5)*7.; float s=0.; for(int i=0;i<7;i++){ vec2 u=b+dr*(float(i)-3.)*.62; s+=N(u*.062+float(j)*.37).r*.55+N(u*.16+float(j)*.21).g*.45; } d+=wt*s/7.; }
    float pk=0.; if(lift>0.){ for(int j=0;j<5;j++)pk=max(pk,smoothstep(.5,2.6,sst(P-dr*float(j)*1.25))*(1.-float(j)*.13)); pk*=cal; } float den=sat(k*1.25*smoothstep(.33,.64,d+k*.11)+k*k*.20+pk*k*.35); vec2 sh=vec2(-.9,1.1); float I2=texture(uI,vec3(((q.x+sh.x/95.)*190.+.5)/191.,((q.y-sh.y/50.)*100.+.5)/101.,q.z)).r; I2=I2*I2*1800.; c*=1.-.42*smoothstep(180.,700.,I2)*in_*on*(1.-den);
    float tx=smoothstep(.36,.62,d); c=mix(c,mix(mix(vec3(.60,.68,.71),vec3(.985,.985,.97),tx),mix(vec3(.80,.50,.45),vec3(1.,.88,.84),tx),sat(pk*1.1)),den*.95); }
  c=mix(c,vec3(.030,.055,.068),.88*smoothstep(53.,61.,P.y)); vec2 v=gl_FragCoord.xy/uRes; c*=1.-uBox.x*smoothstep(uBox.y,1.,v.y)*.62; c*=1.-(uBox.z<0.?step(1000.,uRes.x/uQ2):uBox.z)*smoothstep(.62,.05,v.x)*.55;
  // the rim of the bath, seen from above; it slides out of frame as the reader moves in
  if(uBox.z<0.){ float w=(uRes.x/uQ2<700.?15.:30.)*uQ2, out_=(-uBox.z-1.)*w*1.2, r=w*3.1; vec2 q=abs(gl_FragCoord.xy-uRes*.5)-uRes*.5-out_+w+r; float d=length(max(q,0.))+min(max(q.x,q.y),0.)-r; vec2 gn=normalize(max(q,0.)+1e-3)*sign(gl_FragCoord.xy-uRes*.5); float u=clamp(d/(w*1.5),0.,1.); vec3 nn=normalize(vec3(gn*(u-.5)*2.4,.75)); vec3 ll2=normalize(vec3(-.55,.62,.75)); vec3 en2=vec3(.80,.79,.745)*(.30+.72*sat(dot(nn,ll2)))+pow(sat(dot(reflect(-ll2,nn),vec3(0.,0.,1.))),22.)*.35; c*=mix(1.,.45,smoothstep(-w*1.6,0.,d)); c=mix(c,en2,smoothstep(-.8*uQ2,.8*uQ2,d)); } put(c); }` }; }
