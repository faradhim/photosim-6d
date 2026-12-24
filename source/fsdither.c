/* Palette mapping with serpentine Floyd-Steinberg, exact nearest colour. mask==0 pixels are left alone. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
void fsmap(const uint8_t *rgb,const uint8_t *mask,int w,int h,const uint8_t *pal,int n,float k,int bayer,uint8_t *out){
  static const int B[8][8]={{0,32,8,40,2,34,10,42},{48,16,56,24,50,18,58,26},{12,44,4,36,14,46,6,38},{60,28,52,20,62,30,54,22},{3,35,11,43,1,33,9,41},{51,19,59,27,49,17,57,25},{15,47,7,39,13,45,5,37},{63,31,55,23,61,29,53,21}};
  float *e=calloc((size_t)(w+2)*2*3,sizeof(float));
  for(int y=0;y<h;y++){float *a=e+(y&1)*(w+2)*3,*b=e+(~y&1)*(w+2)*3;memset(b,0,(w+2)*3*sizeof(float));int d=y&1?-1:1;
    for(int i=0;i<w;i++){int x=d>0?i:w-1-i;long p=(long)y*w+x;if(mask&&!mask[p])continue;float v[3];
      for(int c=0;c<3;c++){v[c]=rgb[p*3+c]+(bayer?((B[y&7][x&7]-31.5f)/64.f)*bayer:a[(x+1)*3+c]*k);if(v[c]<0)v[c]=0;if(v[c]>255)v[c]=255;}
      float bd=1e18f;int q=0;for(int j=0;j<n;j++){float r=v[0]-pal[j*3],g=v[1]-pal[j*3+1],u=v[2]-pal[j*3+2],t=.3f*r*r+.59f*g*g+.2f*u*u;if(t<bd){bd=t;q=j;}}
      out[p]=q; if(!bayer)for(int c=0;c<3;c++){float r=v[c]-pal[q*3+c];a[(x+1+d)*3+c]+=r*7/16;b[(x+1)*3+c]+=r*5/16;b[(x+1+d)*3+c]+=r/16;b[(x+1-d)*3+c]+=r*3/16;}}}
  free(e);}
