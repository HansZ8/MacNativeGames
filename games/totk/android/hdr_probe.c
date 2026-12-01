/* Android ARM64 compute probe for the imported scene map and HDR10 encoder.
 * It does not test a display surface or claim that the game is HDR-enabled.
 * Run with: adb shell /data/local/tmp/totk-hdr-probe /data/local/tmp/hdr_probe.spv
 */
#include <vulkan/vulkan.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(call) do { VkResult r=(call); if(r!=VK_SUCCESS){fprintf(stderr,"%s: VkResult %d\n",#call,r);exit(2);} } while(0)
#define N 16
int main(int argc,char **argv) {
    if(argc!=2){fprintf(stderr,"usage: totk-hdr-probe hdr_probe.spv\n");return 2;}
    FILE *f=fopen(argv[1],"rb"); if(!f){perror(argv[1]);return 2;}
    fseek(f,0,SEEK_END); long size=ftell(f); rewind(f);
    if(size<20 || size%4){fclose(f);return 2;}
    uint32_t *code=malloc((size_t)size);
    if(!code || fread(code,1,(size_t)size,f)!=(size_t)size){fclose(f);free(code);return 2;} fclose(f);
    VkApplicationInfo ai={.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO,.pApplicationName="TOTK scene HDR probe",.apiVersion=VK_API_VERSION_1_1};
    VkInstanceCreateInfo ici={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&ai};
    VkInstance inst; CHECK(vkCreateInstance(&ici,NULL,&inst));
    uint32_t np=0; CHECK(vkEnumeratePhysicalDevices(inst,&np,NULL)); if(!np)return 2;
    VkPhysicalDevice *pds=calloc(np,sizeof(*pds)); CHECK(vkEnumeratePhysicalDevices(inst,&np,pds));
    VkPhysicalDevice pd=VK_NULL_HANDLE; VkPhysicalDeviceProperties props;
    for(uint32_t i=0;i<np;i++) {vkGetPhysicalDeviceProperties(pds[i],&props);
        if(props.vendorID==0x5143 && strstr(props.deviceName,"830")){pd=pds[i];break;}}
    free(pds);
    if(!pd){fprintf(stderr,"target is Qualcomm Adreno 830; no matching GPU\n");return 3;}
    VkPhysicalDeviceFeatures features; vkGetPhysicalDeviceFeatures(pd,&features);
    if(!features.textureCompressionBC){fprintf(stderr,"BC texture support missing\n");return 3;}
    uint32_t nq=0; vkGetPhysicalDeviceQueueFamilyProperties(pd,&nq,NULL);
    VkQueueFamilyProperties *qp=calloc(nq,sizeof(*qp)); vkGetPhysicalDeviceQueueFamilyProperties(pd,&nq,qp);
    uint32_t q=0; for(;q<nq;q++)if(qp[q].queueCount && (qp[q].queueFlags&VK_QUEUE_COMPUTE_BIT))break;
    free(qp); if(q==nq)return 3;
    float priority=1; VkDeviceQueueCreateInfo qi={.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,.queueFamilyIndex=q,.queueCount=1,.pQueuePriorities=&priority};
    VkDeviceCreateInfo di={.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,.queueCreateInfoCount=1,.pQueueCreateInfos=&qi};
    VkDevice dev; CHECK(vkCreateDevice(pd,&di,NULL,&dev)); VkQueue queue; vkGetDeviceQueue(dev,q,0,&queue);
    VkBufferCreateInfo bi={.sType=VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,.size=N*4*sizeof(float),.usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT};
    VkBuffer buffer; CHECK(vkCreateBuffer(dev,&bi,NULL,&buffer));
    VkMemoryRequirements req; vkGetBufferMemoryRequirements(dev,buffer,&req);
    VkPhysicalDeviceMemoryProperties mp; vkGetPhysicalDeviceMemoryProperties(pd,&mp);
    uint32_t mt=0; for(;mt<mp.memoryTypeCount;mt++)if((req.memoryTypeBits&(1u<<mt)) &&
        (mp.memoryTypes[mt].propertyFlags&(VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT))==
        (VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT))break;
    if(mt==mp.memoryTypeCount)return 3;
    VkMemoryAllocateInfo ma={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=req.size,.memoryTypeIndex=mt};
    VkDeviceMemory mem; CHECK(vkAllocateMemory(dev,&ma,NULL,&mem)); CHECK(vkBindBufferMemory(dev,buffer,mem,0));
    float (*v)[4]; CHECK(vkMapMemory(dev,mem,0,VK_WHOLE_SIZE,0,(void**)&v));
    const float levels[N]={0,0.001f,0.01f,0.05f,0.1f,0.18f,0.5f,1,2,4,8,16,32,64,128,1024};
    for(int i=0;i<N;i++){v[i][0]=v[i][1]=v[i][2]=levels[i];v[i][3]=1;}
    VkShaderModuleCreateInfo smi={.sType=VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,.codeSize=(size_t)size,.pCode=code};
    VkShaderModule sm; CHECK(vkCreateShaderModule(dev,&smi,NULL,&sm)); free(code);
    VkDescriptorSetLayoutBinding binding={.binding=0,.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,.descriptorCount=1,.stageFlags=VK_SHADER_STAGE_COMPUTE_BIT};
    VkDescriptorSetLayoutCreateInfo dli={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,.bindingCount=1,.pBindings=&binding};
    VkDescriptorSetLayout dl; CHECK(vkCreateDescriptorSetLayout(dev,&dli,NULL,&dl));
    VkPipelineLayoutCreateInfo pli={.sType=VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,.setLayoutCount=1,.pSetLayouts=&dl};
    VkPipelineLayout pl; CHECK(vkCreatePipelineLayout(dev,&pli,NULL,&pl));
    VkComputePipelineCreateInfo ci={.sType=VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,.layout=pl,
        .stage={.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_COMPUTE_BIT,.module=sm,.pName="main"}};
    VkPipeline pipe; CHECK(vkCreateComputePipelines(dev,VK_NULL_HANDLE,1,&ci,NULL,&pipe));
    VkDescriptorPoolSize ps={VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1};
    VkDescriptorPoolCreateInfo dpi={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,.maxSets=1,.poolSizeCount=1,.pPoolSizes=&ps};
    VkDescriptorPool pool; CHECK(vkCreateDescriptorPool(dev,&dpi,NULL,&pool));
    VkDescriptorSetAllocateInfo dai={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,.descriptorPool=pool,.descriptorSetCount=1,.pSetLayouts=&dl};
    VkDescriptorSet set; CHECK(vkAllocateDescriptorSets(dev,&dai,&set));
    VkDescriptorBufferInfo db={buffer,0,bi.size};
    VkWriteDescriptorSet wr={.sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,.dstSet=set,.dstBinding=0,.descriptorCount=1,.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,.pBufferInfo=&db};
    vkUpdateDescriptorSets(dev,1,&wr,0,NULL);
    VkCommandPoolCreateInfo cpi={.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,.queueFamilyIndex=q};
    VkCommandPool cp; CHECK(vkCreateCommandPool(dev,&cpi,NULL,&cp));
    VkCommandBufferAllocateInfo cai={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,.commandPool=cp,.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY,.commandBufferCount=1};
    VkCommandBuffer cb; CHECK(vkAllocateCommandBuffers(dev,&cai,&cb));
    VkCommandBufferBeginInfo begin={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; CHECK(vkBeginCommandBuffer(cb,&begin));
    vkCmdBindPipeline(cb,VK_PIPELINE_BIND_POINT_COMPUTE,pipe);
    vkCmdBindDescriptorSets(cb,VK_PIPELINE_BIND_POINT_COMPUTE,pl,0,1,&set,0,NULL); vkCmdDispatch(cb,N,1,1);
    VkMemoryBarrier barrier={.sType=VK_STRUCTURE_TYPE_MEMORY_BARRIER,.srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT,.dstAccessMask=VK_ACCESS_HOST_READ_BIT};
    vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&barrier,0,NULL,0,NULL);
    CHECK(vkEndCommandBuffer(cb));
    VkSubmitInfo si={.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO,.commandBufferCount=1,.pCommandBuffers=&cb};
    CHECK(vkQueueSubmit(queue,1,&si,VK_NULL_HANDLE)); CHECK(vkQueueWaitIdle(queue));
    int failed=0;
    for(int i=0;i<N;i++)for(int c=0;c<3;c++)if(!isfinite(v[i][c]) || v[i][c]<0 || v[i][c]>0.7519f || (i && v[i][c]+1e-5f<v[i-1][c]))failed++;
    if(v[0][0]>1e-5f || v[N-1][0]<0.7f)failed++;
    printf("{\"gpu\":\"%s\",\"scene_math_pass\":%s,\"display_tested\":false,\"samples\":[",props.deviceName,failed?"false":"true");
    for(int i=0;i<N;i++)printf("%s[%.6g,%.6g,%.6g,%.6g]",i?",":"",levels[i],v[i][0],v[i][1],v[i][2]); puts("]}");
    vkUnmapMemory(dev,mem); vkDestroyCommandPool(dev,cp,NULL); vkDestroyDescriptorPool(dev,pool,NULL);
    vkDestroyPipeline(dev,pipe,NULL); vkDestroyPipelineLayout(dev,pl,NULL); vkDestroyDescriptorSetLayout(dev,dl,NULL);
    vkDestroyShaderModule(dev,sm,NULL); vkDestroyBuffer(dev,buffer,NULL); vkFreeMemory(dev,mem,NULL);
    vkDestroyDevice(dev,NULL); vkDestroyInstance(inst,NULL); return failed?1:0;
}
