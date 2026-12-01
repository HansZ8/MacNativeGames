#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <math.h>
#include "totk_motion.h"
static uint64_t clock_ns=1000000000ull;
uint64_t runtime_now_ns(void){return clock_ns;}
void runtime_fail(const char *s){fprintf(stderr,"%s\n",s);exit(2);}
void runtime_hid_feedback_stats(uint64_t *a,uint64_t *b){*a=*b=0;}
#define CHECK(c) do{if(!(c)){fprintf(stderr,"failed: %s\n",#c);return 1;}}while(0)
int main(void){
 const double acc[3]={0,0,-1},gyro[3]={0,0,M_PI/2};RuntimeMotionState states[64];
 runtime_motion_deadzone_default(0);runtime_motion_phone(1);runtime_motion_start();
 for(int i=0;i<=100;i++){clock_ns=1000000000ull+(uint64_t)i*5000000;runtime_motion_feed(acc,gyro,clock_ns);}
 int n=runtime_motion_read(states,64);CHECK(n==64);CHECK(fabs(states[0].gyro[2]-.25)<1e-5);CHECK(fabs(states[0].angle[2]-.125)<.002);
 for(int i=0;i<n-1;i++){CHECK(states[i].sampling==states[i+1].sampling+1);CHECK(states[i].delta_ns==5000000);}
 for(int i=0;i<3;i++)for(int j=0;j<3;j++){double dot=0;for(int k=0;k<3;k++)dot+=states[0].dir[3*i+k]*states[0].dir[3*j+k];CHECK(fabs(dot-(i==j))<1e-4);}
 runtime_motion_phone(0);CHECK(runtime_motion_read(states,64)==0);
 clock_ns+=3000000000ull;runtime_motion_phone(1);runtime_motion_start();runtime_motion_feed(acc,gyro,clock_ns);
 CHECK(runtime_motion_read(states,1)==1);CHECK(fabs(states[0].angle[2])<.002);
 CHECK(runtime_motion_axes("x,x,z")==-1);CHECK(runtime_motion_axes("-x,y,-z")==1);
 puts("{\"passed\":true,\"scope\":\"200 Hz history, angular units, orthonormal attitude, pause/resume, axis validation; no physical sensor test\"}");return 0;
}
