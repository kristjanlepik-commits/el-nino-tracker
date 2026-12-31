// The engine: one canvas, one full-screen shader per object, and steam that carries one object into the next.
const STILL = matchMedia('(prefers-reduced-motion: reduce)').matches || location.search.includes('still');
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)), mix=(a,b,k)=>a+(b-a)*k, sm=(a,b,x)=>{const k=clamp((x-a)/(b-a));return k*k*(3-2*k);};
const b64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
const cv=document.querySelector('#gl'), G=cv.getContext('webgl2',{antialias:false,alpha:false,powerPreference:'high-performance'});
const HEAD=`#version 300 es
precision highp float; precision highp sampler3D;
uniform vec2 uRes; uniform float uT,uP,uV,uQ; uniform vec3 uBox; uniform vec4 uX; uniform sampler2D uN;
out vec4 o;
float sat(float x){return clamp(x,0.,1.);}
vec4 N(vec2 p){return texture(uN,p);}
float fog(vec2 p,float t){ float a=N(p*.55+vec2(.02,-.05)*t).r, b=N(p*1.25+vec2(-.03,-.09)*t+a*.12).g, c=N(p*2.9+vec2(.02,-.16)*t+b*.10).r; return a*.5+b*.33+c*.17; }
vec3 film(vec3 c){ c=max(c,0.); c=c*(2.51*c+.03)/(c*(2.43*c+.59)+.14); return pow(clamp(c,0.,1.),vec3(1./2.2)); }
// steam is the cut between two objects: it closes over one and opens on the next, so the two are never seen at once
void put(vec3 c){ if(uV>.001){ vec2 u=gl_FragCoord.xy/uRes.y; float n=fog(u*.62,uT*1.6+3.), n2=N(u*.45+vec2(.1,-uT*.03)).r, e=mix(1.02,-.02,uV); float m=smoothstep(e-.30,e+.02,n*.9+.06); c=mix(c,mix(vec3(.42,.49,.52),vec3(.80,.84,.845),smoothstep(.2,.8,n*.55+n2*.45))*mix(.80,1.03,u.y),m); }
  c+=(textureLod(uN,gl_FragCoord.xy/512.+fract(uT*7.13),0.).a-.5)*.018; o=vec4(c,1.); }
`;
const VS=`#version 300 es
void main(){ vec2 p=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.); gl_Position=vec4(p,0.,1.); }`;
const GLX={unit:0,
  shader(t,s){ const x=G.createShader(t); G.shaderSource(x,s); G.compileShader(x);
    if(!G.getShaderParameter(x,G.COMPILE_STATUS)){ const l=G.getShaderInfoLog(x), m=+(l.match(/0:(\d+)/)||[0,1])[1]; throw new Error(l+'\n'+s.split('\n').slice(Math.max(0,m-2),m+1).join('\n').slice(0,900)); } return x; },
  program(body){ const p=G.createProgram(); G.attachShader(p,this.shader(G.VERTEX_SHADER,VS)); G.attachShader(p,this.shader(G.FRAGMENT_SHADER,HEAD+body)); G.linkProgram(p); if(!G.getProgramParameter(p,G.LINK_STATUS))throw new Error(G.getProgramInfoLog(p));
    const u={}, n=G.getProgramParameter(p,G.ACTIVE_UNIFORMS); for(let i=0;i<n;i++){const k=G.getActiveUniform(p,i).name; u[k]=G.getUniformLocation(p,k);} return {p,u}; },
  tex(o={}){ const T=o.d?G.TEXTURE_3D:G.TEXTURE_2D, t=G.createTexture(), unit=this.unit++, w=o.wrap||G.CLAMP_TO_EDGE;
    const bind=()=>{ G.activeTexture(G.TEXTURE0+unit); G.bindTexture(T,t); G.pixelStorei(G.UNPACK_ALIGNMENT,1); };
    bind(); for(const p of [G.TEXTURE_WRAP_S,G.TEXTURE_WRAP_T,G.TEXTURE_WRAP_R])G.texParameteri(T,p,w); G.texParameteri(T,G.TEXTURE_MAG_FILTER,G.LINEAR); G.texParameteri(T,G.TEXTURE_MIN_FILTER,o.mip?G.LINEAR_MIPMAP_LINEAR:G.LINEAR);
    const fm=[0,G.RED,G.RG,G.RGB,G.RGBA], im=[0,G.R8,G.RG8,G.RGB8,G.RGBA8];
    const up=(src,w,h,ch=4)=>{ bind(); if(o.d)G.texImage3D(T,0,im[ch],w,h,o.d,0,fm[ch],G.UNSIGNED_BYTE,src);
      else if(src instanceof HTMLCanvasElement){ G.pixelStorei(G.UNPACK_FLIP_Y_WEBGL,true); G.texImage2D(T,0,G.RGBA8,G.RGBA,G.UNSIGNED_BYTE,src); G.pixelStorei(G.UNPACK_FLIP_Y_WEBGL,false); }
      else G.texImage2D(T,0,im[ch],w,h,0,fm[ch],G.UNSIGNED_BYTE,src);
      if(o.mip)G.generateMipmap(T); };
    return {unit,up}; } };

// one tileable texture of smooth noise, made here so nothing is downloaded: r and g soft cloud, b ripples, a grain
{ const S=512, out=new Uint8Array(S*S*4); let sd=11; const rnd=()=>{sd=(sd*16807)%2147483647;return sd/2147483647;};
  const layer=(per,oct,gain)=>{ const L=[]; for(let k=0;k<oct;k++){ const n=per<<k, g=new Float32Array(n*n*2); for(let i=0;i<n*n;i++){ const a=rnd()*6.2832; g[i*2]=Math.cos(a); g[i*2+1]=Math.sin(a); } L.push([n,g,Math.pow(gain,k)]); }
    const r=new Float32Array(S*S); let lo=9,hi=-9;
    for(let y=0;y<S;y++)for(let x=0;x<S;x++){ let v=0; for(const [n,g,a] of L){ const fx=x/S*n,fy=y/S*n,ix=fx|0,iy=fy|0,u=fx-ix,w=fy-iy,jx=(ix+1)%n,jy=(iy+1)%n,U=u*u*u*(u*(u*6-15)+10),V=w*w*w*(w*(w*6-15)+10);
        const i0=(iy*n+ix)*2,i1=(iy*n+jx)*2,i2=(jy*n+ix)*2,i3=(jy*n+jx)*2; const p=g[i0]*u+g[i0+1]*w, q=g[i1]*(u-1)+g[i1+1]*w, s=g[i2]*u+g[i2+1]*(w-1), t=g[i3]*(u-1)+g[i3+1]*(w-1); v+=a*(p+(q-p)*U+(s-p)*V+(p-q-s+t)*U*V); }
      r[y*S+x]=v; if(v<lo)lo=v; if(v>hi)hi=v; }
    return r.map(v=>(v-lo)/(hi-lo)*255); };
  if(G){ const a=layer(4,6,.52), b=layer(5,6,.5), c=layer(12,3,.45); for(let i=0;i<S*S;i++){ out[i*4]=a[i]; out[i*4+1]=b[i]; out[i*4+2]=c[i]; out[i*4+3]=rnd()*255; }
    GLX.noise=GLX.tex({wrap:G.REPEAT,mip:true}); GLX.noise.up(out,S,S,4); } }
