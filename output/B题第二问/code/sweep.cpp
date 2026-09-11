#include <cmath>
#include <algorithm>
#include <vector>
struct P {double x,y;};
int clip(P* in,int n,P* out,double ax,double ay,double b){
 int m=0; if(!n)return 0;
 P u=in[n-1]; double fu=ax*u.x+ay*u.y-b;
 for(int i=0;i<n;i++){
  P v=in[i];double fv=ax*v.x+ay*v.y-b;
  if((fu<=0)!=(fv<=0)){double t=fu/(fu-fv);out[m++]={u.x+t*(v.x-u.x),u.y+t*(v.y-u.y)};}
  if(fv<=0)out[m++]=v;
  u=v;fu=fv;
 } return m;
}
extern "C" double sweep(const double* poly,int n,double x,double y,double eps,double start,double stop,int steps,double* result){
 std::vector<P> orig(n),a(n+8),b(n+8);
 for(int i=0;i<n;i++)orig[i]={poly[2*i],poly[2*i+1]};
 double best=-1;
 for(int k=0;k<=steps;k++){
  double theta=start+(stop-start)*k/steps,lo=theta-eps,hi=theta+eps;
  double ax=sin(lo),ay=-cos(lo);
  int m=clip(orig.data(),n,a.data(),ax,ay,ax*x+ay*y);
  ax=-sin(hi);ay=cos(hi);
  m=clip(a.data(),m,b.data(),ax,ay,ax*x+ay*y);
  for(int i=0;i<m;i++)for(int j=0;j<i;j++){
   double dx=b[i].x-b[j].x,dy=b[i].y-b[j].y,d=dx*dx+dy*dy;
   if(d>best){best=d;result[0]=theta;result[1]=b[i].x;result[2]=b[i].y;result[3]=b[j].x;result[4]=b[j].y;}
  }
 }return sqrt(std::max(0.,best));
}
