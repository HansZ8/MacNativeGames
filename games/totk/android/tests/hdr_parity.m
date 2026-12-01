#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import "../../third_party/d2r_gfx/gfx/nvn/totk_hdr_compose.h"
#include <math.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#define COUNT 1040
static int run(id<MTLDevice> d,NSString *source,NSString *entry,const float *input,float *output) {
 NSError *e=nil;MTLCompileOptions *options=[MTLCompileOptions new];options.mathMode=MTLMathModeSafe;
 id<MTLLibrary> lib=[d newLibraryWithSource:source options:options error:&e];
 if(!lib){fprintf(stderr,"Metal compile: %s\n",e.description.UTF8String);return 0;}
 id<MTLFunction> f=[lib newFunctionWithName:entry];if(!f){fprintf(stderr,"missing entry\n");return 0;}
 id<MTLComputePipelineState> p=[d newComputePipelineStateWithFunction:f error:&e];
 if(!p){fprintf(stderr,"pipeline: %s\n",e.description.UTF8String);return 0;}
 id<MTLBuffer> b=[d newBufferWithBytes:input length:COUNT*16 options:MTLResourceStorageModeShared];
 id<MTLCommandQueue> q=[d newCommandQueue];id<MTLCommandBuffer> cb=[q commandBuffer];
 id<MTLComputeCommandEncoder> c=[cb computeCommandEncoder];[c setComputePipelineState:p];[c setBuffer:b offset:0 atIndex:0];
 [c dispatchThreads:MTLSizeMake(COUNT,1,1) threadsPerThreadgroup:MTLSizeMake(1,1,1)];[c endEncoding];[cb commit];[cb waitUntilCompleted];
 if(cb.error){fprintf(stderr,"GPU: %s\n",cb.error.description.UTF8String);return 0;}
 memcpy(output,b.contents,COUNT*16);return 1;
}
int main(int argc,char **argv){@autoreleasepool {
 if(argc!=3){fprintf(stderr,"usage: hdr-parity cross-compiled.metal hdr10.glsl\n");return 2;}
 NSString *candidate=[NSString stringWithContentsOfFile:@(argv[1]) encoding:NSUTF8StringEncoding error:nil];
 NSString *pq=[NSString stringWithContentsOfFile:@(argv[2]) encoding:NSUTF8StringEncoding error:nil];
 pq=[pq stringByReplacingOccurrencesOfString:@"vec3" withString:@"float3"];
 NSString *reference=[@"#include <metal_stdlib>\nusing namespace metal;\n" stringByAppendingString:totk_hdr_scene_msl()];
 reference=[reference stringByAppendingString:pq];
 reference=[reference stringByAppendingString:@"\nkernel void reference(device float4 *values [[buffer(0)]],uint i [[thread_position_in_grid]]) { float3 raw=values[i].rgb;float3 mapped=hdr_scene_map(raw,float3(0.2989000082,0.587,0.114),0.6666666865,float2(1,0),5.0,float4(1),float4(1,1,0.18,0.7),float4(0.65,1,0,0));values[i]=float4(totk_hdr10(mapped,200.0,1000.0),1);}"];
 float input[COUNT][4],expected[COUNT][4],actual[COUNT][4];uint32_t rng=0x58301027;
 for(int i=0;i<COUNT;i++){for(int c=0;c<3;c++){rng=rng*1664525u+1013904223u;input[i][c]=exp2f((rng>>8)/16777216.f*18-10);}input[i][3]=1;}
 const float levels[16]={0,.001,.01,.05,.1,.18,.5,1,2,4,8,16,32,64,128,1024};
 for(int i=0;i<16;i++)for(int c=0;c<3;c++)input[i][c]=levels[i];
 input[16][0]=NAN;input[17][1]=INFINITY;input[18][2]=-10;
 id<MTLDevice>d=MTLCreateSystemDefaultDevice();if(!d){fprintf(stderr,"no GPU\n");return 2;}
 if(!run(d,reference,@"reference",&input[0][0],&expected[0][0]) || !run(d,candidate,@"main0",&input[0][0],&actual[0][0]))return 2;
 float maxerr=0;int failed=0;
 for(int i=0;i<COUNT;i++)for(int c=0;c<4;c++){float err=fabsf(expected[i][c]-actual[i][c]);if(err>maxerr)maxerr=err;
  if(!isfinite(actual[i][c]) || !isfinite(expected[i][c]) || err>0.0005f){if(failed++<8)fprintf(stderr,"sample %d channel %d expected %.9g got %.9g\n",i,c,expected[i][c],actual[i][c]);}}
 printf("{\"cases\":%d,\"max_absolute_error\":%.9g,\"passed\":%s,\"scope\":\"SPIR-V to MSL numerical comparison against original PR MSL on Mac GPU; not Adreno or display validation\"}\n",COUNT,maxerr,failed?"false":"true");
 return failed?1:0;
}}
