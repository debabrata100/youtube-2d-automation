// Earth globe renderer: real day texture, city lights at night, time-zone glow, atmosphere.
#include <math.h>
#include <stdint.h>
#include <string.h>
typedef struct { const uint8_t *p; int w, h, c; } Tex;
static inline float clampf(float x,float a,float b){return x<a?a:(x>b?b:x);}
static inline float sstep(float a,float b,float x){float t=clampf((x-a)/(b-a),0,1);return t*t*(3-2*t);}
static inline void bil(const Tex*t,float u,float v,float*o){
  // u in [0,1) wraps, v in [0,1]
  float x=u*t->w-0.5f, y=v*t->h-0.5f; int x0=(int)floorf(x), y0=(int)floorf(y); float fx=x-x0, fy=y-y0;
  int x1=x0+1,y1=y0+1; x0=((x0%t->w)+t->w)%t->w; x1=((x1%t->w)+t->w)%t->w;
  if(y0<0)y0=0; if(y1>t->h-1)y1=t->h-1; if(y0>t->h-1)y0=t->h-1; if(y1<0)y1=0;
  for(int c=0;c<t->c;c++){
    float a=t->p[(y0*t->w+x0)*t->c+c], b=t->p[(y0*t->w+x1)*t->c+c], d=t->p[(y1*t->w+x0)*t->c+c], e=t->p[(y1*t->w+x1)*t->c+c];
    o[c]=((a*(1-fx)+b*fx)*(1-fy)+(d*(1-fx)+e*fx)*fy)/255.f;
  }
}
static inline int zid(const uint8_t*z,int zw,int zh,float u,float v){int x=(int)(u*zw); int y=(int)(v*zh); x=((x%zw)+zw)%zw; if(y<0)y=0; if(y>=zh)y=zh-1; return z[y*zw+x];}

// P: 0-2 cam pos, 3-5 fwd, 6-8 right, 9-11 up, 12 focal px, 13-15 sun dir, 16 day gain, 17 night lights gain,
// 18 atmosphere gain, 19 zone border gain, 20 texture dim (0..1 multiplies surface), 21 cx offset px, 22 cy offset px, 23 night base
void render(int W,int H,uint8_t*out,const float*P,
            const uint8_t*day,int dw,int dh,const uint8_t*lt,int lw,int lh,
            const uint8_t*zone,int zw,int zh,const float*zgold,const float*ztint,const float*zcol,const float*zhr,const uint8_t*st,int sw,int shh)
{
  Tex D={day,dw,dh,3}, L={lt,lw,lh,1};
  float C[3]={P[0],P[1],P[2]}, F[3]={P[3],P[4],P[5]}, R[3]={P[6],P[7],P[8]}, U[3]={P[9],P[10],P[11]};
  float fpx=P[12]; float S[3]={P[13],P[14],P[15]};
  float cc=C[0]*C[0]+C[1]*C[1]+C[2]*C[2];
  for(int j=0;j<H;j++) for(int i=0;i<W;i++){
    float sx=(i+0.5f-W*0.5f-P[21])/fpx, sy=-(j+0.5f-H*0.5f-P[22])/fpx;
    float d[3]={F[0]+R[0]*sx+U[0]*sy, F[1]+R[1]*sx+U[1]*sy, F[2]+R[2]*sx+U[2]*sy};
    float dn=1.f/sqrtf(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]); d[0]*=dn; d[1]*=dn; d[2]*=dn;
    float b=C[0]*d[0]+C[1]*d[1]+C[2]*d[2]; float disc=b*b-(cc-1.f);
    float col[3]={0,0,0};
    // atmosphere halo: closest approach
    float tca=-b; float px=C[0]+d[0]*tca, py=C[1]+d[1]*tca, pz=C[2]+d[2]*tca; float rmin=sqrtf(px*px+py*py+pz*pz);
    if(disc>0){
      float t=-b-sqrtf(disc);
      if(t>0){
        float n[3]={C[0]+d[0]*t, C[1]+d[1]*t, C[2]+d[2]*t};
        float lon=atan2f(n[1],n[0]), lat=asinf(clampf(n[2],-1,1));
        float u=(lon+3.14159265f)/(2*3.14159265f), v=(1.5707963f-lat)/3.14159265f;
        float tc[3]; bil(&D,u,v,tc); float lc[1]; bil(&L,u,v,lc);
        float mu=n[0]*S[0]+n[1]*S[1]+n[2]*S[2];
        float dayw=sstep(-0.08f,0.12f,mu); float diff=clampf(mu,0,1)*0.85f+0.15f;
        float view=-(n[0]*d[0]+n[1]*d[1]+n[2]*d[2]); // cos of view angle
        float dim=P[20];
        for(int c=0;c<3;c++) col[c]=tc[c]*dayw*diff*P[16]*dim + tc[c]*(1-dayw)*P[23]*dim;
        // night lights, warm; zones already in 2027 glow gold
        float li=lc[0]; li=li*li*1.3f; float nl=(1-dayw)*P[17]*li*dim;
        int z=zid(zone,zw,zh,u,v); float g=zgold[z], en=ztint[z];
        float lr=1.00f, lg=0.80f-0.08f*en, lb=0.48f-0.26f*en;
        col[0]+=nl*lr*(1+0.35f*en); col[1]+=nl*lg*(1+0.2f*en); col[2]+=nl*lb;
        if(g>0){ float a=g*0.07f*dim; col[0]+=a*zcol[3*z]; col[1]+=a*zcol[3*z+1]; col[2]+=a*zcol[3*z+2];
          float f=g*li*3.0f*dim; col[0]+=f*1.0f; col[1]+=f*0.8f; col[2]+=f*0.4f; }
        if(P[19]>0){
          float du=P[25]/zw, dv=P[25]/zh; int z2=zid(zone,zw,zh,u+du,v), z3=zid(zone,zw,zh,u,v+dv), z4=zid(zone,zw,zh,u-du,v), z5=zid(zone,zw,zh,u,v-dv);
          float e2=ztint[z2],e3=ztint[z3],e4=ztint[z4],e5=ztint[z5];
          if(e2!=en||e3!=en||e4!=en||e5!=en){ float gm=fmaxf(fmaxf(g,zgold[z2]),fmaxf(fmaxf(zgold[z3],zgold[z4]),zgold[z5]));
            float gb=P[19]*(0.5f+1.5f*gm); col[0]+=gb*1.0f; col[1]+=gb*0.78f; col[2]+=gb*0.35f; }
          else if(P[24]>0 && (z2!=z||z3!=z||z4!=z||z5!=z)){ col[0]+=P[24]*.5f; col[1]+=P[24]*.5f; col[2]+=P[24]*.6f; }
        }
        // atmosphere rim on disc
        float rim=powf(1.f-clampf(view,0,1),3.0f)*P[18];
        float rs=sstep(-0.3f,0.4f,mu);
        col[0]+=rim*(0.10f+0.25f*rs); col[1]+=rim*(0.25f+0.45f*rs); col[2]+=rim*(0.6f+0.6f*rs);
      }
    }
    if(!(disc>0 && (-b-sqrtf(disc))>0) && P[26]>0){
      float lon=atan2f(d[1],d[0]), lat=asinf(clampf(d[2],-1,1)); float u=(lon+3.14159265f)/(2*3.14159265f), v=(1.5707963f-lat)/3.14159265f;
      int sx=(int)(u*sw)%sw, sy=(int)(v*shh); if(sy>=shh)sy=shh-1; float sv=st[sy*sw+sx]/255.f*P[26];
      col[0]+=sv*0.9f; col[1]+=sv*0.95f; col[2]+=sv*1.05f;
    }
    if(disc<=0 && rmin<1.08f && tca>0){
      float h=(rmin-1.f)/0.08f; float a=expf(-h*4.f)*P[18]*0.9f;
      float pn[3]={px/rmin,py/rmin,pz/rmin}; float mu=pn[0]*S[0]+pn[1]*S[1]+pn[2]*S[2]; float rs=sstep(-0.35f,0.3f,mu);
      col[0]+=a*(0.05f+0.25f*rs); col[1]+=a*(0.12f+0.45f*rs); col[2]+=a*(0.35f+0.65f*rs);
    }
    uint8_t*o=out+(j*W+i)*3;
    for(int c=0;c<3;c++){ float x=col[c]; x=x/(1+0.35f*x); o[c]=(uint8_t)(clampf(powf(clampf(x,0,1),1/1.0f),0,1)*255.f+0.5f);} 
  }
}
