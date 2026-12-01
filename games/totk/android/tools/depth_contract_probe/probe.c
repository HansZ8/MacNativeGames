#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <dlfcn.h>
#define APIS(X) \
 X(CreateInstance) X(EnumeratePhysicalDevices) X(GetPhysicalDeviceProperties) \
 X(GetPhysicalDeviceProperties2) X(GetPhysicalDeviceFeatures2) X(GetPhysicalDeviceQueueFamilyProperties) X(GetPhysicalDeviceMemoryProperties) \
 X(GetPhysicalDeviceFormatProperties) X(CreateDevice) X(GetDeviceQueue) \
 X(CreateImage) X(GetImageMemoryRequirements) X(AllocateMemory) X(BindImageMemory) X(CreateImageView) \
 X(CreateBuffer) X(GetBufferMemoryRequirements) X(BindBufferMemory) X(MapMemory) X(UnmapMemory) \
 X(CreateRenderPass) X(CreateFramebuffer) X(CreateShaderModule) X(CreatePipelineLayout) X(CreateGraphicsPipelines) \
 X(CreateCommandPool) X(AllocateCommandBuffers) X(BeginCommandBuffer) X(EndCommandBuffer) \
 X(CmdBeginRenderPass) X(CmdEndRenderPass) X(CmdBindPipeline) X(CmdSetScissor) X(CmdPushConstants) X(CmdDraw) \
 X(CmdPipelineBarrier) X(CmdCopyImageToBuffer) X(QueueSubmit) X(QueueWaitIdle) \
 X(DestroyPipeline) X(DestroyFramebuffer) X(DestroyRenderPass) X(DestroyImageView) X(DestroyImage) \
 X(DestroyBuffer) X(FreeMemory) X(FreeCommandBuffers) X(DestroyShaderModule) X(DestroyPipelineLayout) \
 X(DestroyCommandPool) X(DestroyDevice) X(DestroyInstance)
#define DECL(n) static PFN_vk##n vk##n;
APIS(DECL)
#define CHECK(x) do {VkResult check_result=(x);if(check_result){fprintf(stderr,"%s failed: %d\n",#x,check_result);exit(2);}}while(0)
static VkPhysicalDevice physical;
static VkDevice device;
static VkQueue queue;
static VkCommandPool pool;
static VkPhysicalDeviceMemoryProperties memory;
static VkPipelineLayout layout;
static VkShaderModule vertex,writer,reader;
static int clip_control;
static uint32_t memory_type(uint32_t bits,VkMemoryPropertyFlags flags){
 for(uint32_t i=0;i<memory.memoryTypeCount;i++)if((bits&(1u<<i))&&(memory.memoryTypes[i].propertyFlags&flags)==flags)return i;
 fprintf(stderr,"No suitable memory type\n");exit(3);
}
typedef struct {VkImage image;VkImageView view;VkDeviceMemory memory;} Image;
static Image image_create(VkFormat format,VkImageAspectFlags aspect){
 Image out={0};VkImageCreateInfo ci={.sType=VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO,.imageType=VK_IMAGE_TYPE_2D,.format=format,.extent={256,1,1},.mipLevels=1,.arrayLayers=1,.samples=VK_SAMPLE_COUNT_1_BIT,.tiling=VK_IMAGE_TILING_OPTIMAL,.usage=VK_IMAGE_USAGE_TRANSFER_SRC_BIT|(aspect==VK_IMAGE_ASPECT_COLOR_BIT?VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT:VK_IMAGE_USAGE_DEPTH_STENCIL_ATTACHMENT_BIT)};
 CHECK(vkCreateImage(device,&ci,NULL,&out.image));VkMemoryRequirements req;vkGetImageMemoryRequirements(device,out.image,&req);
 VkMemoryAllocateInfo ai={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=req.size,.memoryTypeIndex=memory_type(req.memoryTypeBits,VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT)};
 CHECK(vkAllocateMemory(device,&ai,NULL,&out.memory));CHECK(vkBindImageMemory(device,out.image,out.memory,0));
 VkImageViewCreateInfo vi={.sType=VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,.image=out.image,.viewType=VK_IMAGE_VIEW_TYPE_2D,.format=format,.subresourceRange={aspect,0,1,0,1}};
 CHECK(vkCreateImageView(device,&vi,NULL,&out.view));return out;
}
static void image_destroy(Image im){vkDestroyImageView(device,im.view,NULL);vkDestroyImage(device,im.image,NULL);vkFreeMemory(device,im.memory,NULL);}
static VkShaderModule shader(const char *dir,const char *name){
 char path[1024];snprintf(path,sizeof path,"%s/%s",dir,name);FILE *f=fopen(path,"rb");if(!f){perror(path);exit(4);}fseek(f,0,SEEK_END);long size=ftell(f);rewind(f);void *bytes=malloc(size);if(fread(bytes,1,size,f)!=(size_t)size)exit(5);fclose(f);
 VkShaderModuleCreateInfo ci={.sType=VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,.codeSize=size,.pCode=bytes};VkShaderModule mod;CHECK(vkCreateShaderModule(device,&ci,NULL,&mod));free(bytes);return mod;
}
static VkPipeline pipeline(VkRenderPass rp,int write,int negative){
 VkPipelineShaderStageCreateInfo stages[2]={{.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_VERTEX_BIT,.module=vertex,.pName="main"},{.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_FRAGMENT_BIT,.module=write?writer:reader,.pName="main"}};
 VkPipelineVertexInputStateCreateInfo vi={.sType=VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
 VkPipelineInputAssemblyStateCreateInfo ia={.sType=VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO,.topology=VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST};
 VkViewport vp={0,0,256,1,0,1};VkRect2D sc={{0,0},{256,1}};
 VkPipelineViewportDepthClipControlCreateInfoEXT clip={.sType=VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_DEPTH_CLIP_CONTROL_CREATE_INFO_EXT,.negativeOneToOne=negative};
 VkPipelineViewportStateCreateInfo vs={.sType=VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO,.pNext=negative?&clip:NULL,.viewportCount=1,.pViewports=&vp,.scissorCount=1,.pScissors=&sc};
 VkPipelineRasterizationStateCreateInfo raster={.sType=VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO,.polygonMode=VK_POLYGON_MODE_FILL,.cullMode=VK_CULL_MODE_NONE,.frontFace=VK_FRONT_FACE_COUNTER_CLOCKWISE,.lineWidth=1};
 VkPipelineMultisampleStateCreateInfo ms={.sType=VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO,.rasterizationSamples=VK_SAMPLE_COUNT_1_BIT};
 VkPipelineDepthStencilStateCreateInfo ds={.sType=VK_STRUCTURE_TYPE_PIPELINE_DEPTH_STENCIL_STATE_CREATE_INFO,.depthTestEnable=1,.depthWriteEnable=write,.depthCompareOp=write?VK_COMPARE_OP_ALWAYS:VK_COMPARE_OP_EQUAL};
 VkPipelineColorBlendAttachmentState attachment={.colorWriteMask=VK_COLOR_COMPONENT_R_BIT};VkPipelineColorBlendStateCreateInfo blend={.sType=VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO,.attachmentCount=1,.pAttachments=&attachment};
 VkDynamicState dyn=VK_DYNAMIC_STATE_SCISSOR;VkPipelineDynamicStateCreateInfo dynamic={.sType=VK_STRUCTURE_TYPE_PIPELINE_DYNAMIC_STATE_CREATE_INFO,.dynamicStateCount=1,.pDynamicStates=&dyn};
 VkGraphicsPipelineCreateInfo ci={.sType=VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO,.stageCount=2,.pStages=stages,.pVertexInputState=&vi,.pInputAssemblyState=&ia,.pViewportState=&vs,.pRasterizationState=&raster,.pMultisampleState=&ms,.pDepthStencilState=&ds,.pColorBlendState=&blend,.pDynamicState=&dynamic,.layout=layout,.renderPass=rp};
 VkPipeline result;CHECK(vkCreateGraphicsPipelines(device,VK_NULL_HANDLE,1,&ci,NULL,&result));return result;
}
static void run_case(VkFormat format,int negative,int snap){
 VkFormatProperties fp;vkGetPhysicalDeviceFormatProperties(physical,format,&fp);if(!(fp.optimalTilingFeatures&VK_FORMAT_FEATURE_DEPTH_STENCIL_ATTACHMENT_BIT)){printf("skip format=%d unsupported\n",format);return;}
 VkImageAspectFlags aspect=VK_IMAGE_ASPECT_DEPTH_BIT;if(format==VK_FORMAT_D24_UNORM_S8_UINT)aspect|=VK_IMAGE_ASPECT_STENCIL_BIT;
 Image depth=image_create(format,aspect),color=image_create(VK_FORMAT_R32_SFLOAT,VK_IMAGE_ASPECT_COLOR_BIT);
 VkAttachmentDescription attachments[2]={{.format=format,.samples=VK_SAMPLE_COUNT_1_BIT,.loadOp=VK_ATTACHMENT_LOAD_OP_CLEAR,.storeOp=VK_ATTACHMENT_STORE_OP_STORE,.stencilLoadOp=VK_ATTACHMENT_LOAD_OP_DONT_CARE,.stencilStoreOp=VK_ATTACHMENT_STORE_OP_DONT_CARE,.initialLayout=VK_IMAGE_LAYOUT_UNDEFINED,.finalLayout=VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL},{.format=VK_FORMAT_R32_SFLOAT,.samples=VK_SAMPLE_COUNT_1_BIT,.loadOp=VK_ATTACHMENT_LOAD_OP_CLEAR,.storeOp=VK_ATTACHMENT_STORE_OP_STORE,.initialLayout=VK_IMAGE_LAYOUT_UNDEFINED,.finalLayout=VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL}};
 VkAttachmentReference dr={0,VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL},cr={1,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};VkSubpassDescription sub={.pipelineBindPoint=VK_PIPELINE_BIND_POINT_GRAPHICS,.colorAttachmentCount=1,.pColorAttachments=&cr,.pDepthStencilAttachment=&dr};
 VkSubpassDependency dependency={.srcSubpass=0,.dstSubpass=VK_SUBPASS_EXTERNAL,.srcStageMask=VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,.dstStageMask=VK_PIPELINE_STAGE_TRANSFER_BIT,.srcAccessMask=VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT,.dstAccessMask=VK_ACCESS_TRANSFER_READ_BIT};
 VkRenderPassCreateInfo ri={.sType=VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO,.attachmentCount=2,.pAttachments=attachments,.subpassCount=1,.pSubpasses=&sub,.dependencyCount=1,.pDependencies=&dependency};VkRenderPass rp;CHECK(vkCreateRenderPass(device,&ri,NULL,&rp));
 VkImageView views[]={depth.view,color.view};VkFramebufferCreateInfo fi={.sType=VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO,.renderPass=rp,.attachmentCount=2,.pAttachments=views,.width=256,.height=1,.layers=1};VkFramebuffer fb;CHECK(vkCreateFramebuffer(device,&fi,NULL,&fb));
 VkPipeline pipes[]={pipeline(rp,1,negative),pipeline(rp,0,negative)};
 VkBufferCreateInfo bi={.sType=VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,.size=1024,.usage=VK_BUFFER_USAGE_TRANSFER_DST_BIT};VkBuffer buffer;CHECK(vkCreateBuffer(device,&bi,NULL,&buffer));VkMemoryRequirements req;vkGetBufferMemoryRequirements(device,buffer,&req);VkMemoryAllocateInfo ai={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=req.size,.memoryTypeIndex=memory_type(req.memoryTypeBits,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)};VkDeviceMemory mem;CHECK(vkAllocateMemory(device,&ai,NULL,&mem));CHECK(vkBindBufferMemory(device,buffer,mem,0));
 VkCommandBufferAllocateInfo ca={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,.commandPool=pool,.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY,.commandBufferCount=1};VkCommandBuffer cb;CHECK(vkAllocateCommandBuffers(device,&ca,&cb));VkCommandBufferBeginInfo begin={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};CHECK(vkBeginCommandBuffer(cb,&begin));
 VkClearValue clear[2]={ {.depthStencil={1,0}}, {.color={{0,0,0,0}}} };VkRenderPassBeginInfo rb={.sType=VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO,.renderPass=rp,.framebuffer=fb,.renderArea={{0,0},{256,1}},.clearValueCount=2,.pClearValues=clear};vkCmdBeginRenderPass(cb,&rb,VK_SUBPASS_CONTENTS_INLINE);
 for(int phase=0;phase<2;phase++){vkCmdBindPipeline(cb,VK_PIPELINE_BIND_POINT_GRAPHICS,pipes[phase]);for(uint32_t id=0;id<256;id++){uint32_t params[]={id,(uint32_t)negative,phase?(uint32_t)snap:0,0};VkRect2D rect={{(int32_t)id,0},{1,1}};vkCmdSetScissor(cb,0,1,&rect);vkCmdPushConstants(cb,layout,VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,16,params);vkCmdDraw(cb,3,1,0,0);}}
 vkCmdEndRenderPass(cb);VkBufferImageCopy copy={.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1},.imageExtent={256,1,1}};vkCmdCopyImageToBuffer(cb,color.image,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,buffer,1,&copy);CHECK(vkEndCommandBuffer(cb));VkSubmitInfo submit={.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO,.commandBufferCount=1,.pCommandBuffers=&cb};CHECK(vkQueueSubmit(queue,1,&submit,VK_NULL_HANDLE));CHECK(vkQueueWaitIdle(queue));
 float *values;CHECK(vkMapMemory(device,mem,0,1024,0,(void**)&values));unsigned failed=0;printf("format=%d negative=%d snap=%d mismatches=[",format,negative,snap);for(unsigned i=0;i<256;i++)if(values[i]!=1.0f){printf("%s%u",failed?",":"",i);failed++;}printf("] count=%u\n",failed);vkUnmapMemory(device,mem);fflush(stdout);
 vkFreeCommandBuffers(device,pool,1,&cb);vkDestroyBuffer(device,buffer,NULL);vkFreeMemory(device,mem,NULL);for(int i=0;i<2;i++)vkDestroyPipeline(device,pipes[i],NULL);vkDestroyFramebuffer(device,fb,NULL);vkDestroyRenderPass(device,rp,NULL);image_destroy(depth);image_destroy(color);
}
int main(int argc,char **argv){
 if(argc!=3){fprintf(stderr,"usage: probe system|native-library-dir shader-dir\n");return 1;}void *lib;
 if(!strcmp(argv[1],"system"))lib=dlopen("libvulkan.so",RTLD_NOW|RTLD_LOCAL);
 else {char helper[1024],dir[1024];snprintf(helper,sizeof helper,"%s/libadrenotools.so",argv[1]);snprintf(dir,sizeof dir,"%s/",argv[1]);void *h=dlopen(helper,RTLD_NOW|RTLD_LOCAL);if(!h){puts(dlerror());return 1;}typedef void *(*Loader)(int,int,const char*,const char*,const char*,const char*,const char*,void**);Loader load=(Loader)dlsym(h,"adrenotools_open_libvulkan");lib=load(RTLD_NOW|RTLD_LOCAL,1,NULL,argv[1],dir,"libvulkan_freedreno.so",NULL,NULL);}
 if(!lib){puts("driver load failed");return 1;}PFN_vkGetInstanceProcAddr get=(PFN_vkGetInstanceProcAddr)dlsym(lib,"vkGetInstanceProcAddr");vkCreateInstance=(PFN_vkCreateInstance)get(NULL,"vkCreateInstance");VkApplicationInfo app={.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO,.apiVersion=VK_API_VERSION_1_2};VkInstanceCreateInfo ic={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&app};VkInstance instance;CHECK(vkCreateInstance(&ic,NULL,&instance));
 #define LOAD(n) vk##n=(PFN_vk##n)get(!strcmp(#n,"CreateInstance")?VK_NULL_HANDLE:instance,"vk"#n);if(!vk##n){fprintf(stderr,"missing vk%s\n",#n);return 1;}
 APIS(LOAD)
 uint32_t count=1;CHECK(vkEnumeratePhysicalDevices(instance,&count,&physical));VkPhysicalDeviceProperties props;vkGetPhysicalDeviceProperties(physical,&props);printf("device=%s driver=%u\n",props.deviceName,props.driverVersion);vkGetPhysicalDeviceMemoryProperties(physical,&memory);VkPhysicalDeviceFloatControlsProperties fc={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FLOAT_CONTROLS_PROPERTIES};VkPhysicalDeviceProperties2 props2={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2,.pNext=&fc};vkGetPhysicalDeviceProperties2(physical,&props2);printf("RTE32=%u RTZ32=%u preserve32=%u\n",fc.shaderRoundingModeRTEFloat32,fc.shaderRoundingModeRTZFloat32,fc.shaderSignedZeroInfNanPreserveFloat32);
 VkPhysicalDeviceDepthClipControlFeaturesEXT clip={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DEPTH_CLIP_CONTROL_FEATURES_EXT};VkPhysicalDeviceFeatures2 features={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2,.pNext=&clip};vkGetPhysicalDeviceFeatures2(physical,&features);clip_control=clip.depthClipControl;
 count=0;vkGetPhysicalDeviceQueueFamilyProperties(physical,&count,NULL);VkQueueFamilyProperties *families=calloc(count,sizeof *families);vkGetPhysicalDeviceQueueFamilyProperties(physical,&count,families);uint32_t family=0;while(family<count&&!(families[family].queueFlags&VK_QUEUE_GRAPHICS_BIT))family++;free(families);if(family==count)return 1;
 float priority=1;VkDeviceQueueCreateInfo qi={.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,.queueFamilyIndex=family,.queueCount=1,.pQueuePriorities=&priority};const char *extension="VK_EXT_depth_clip_control";VkDeviceCreateInfo dc={.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,.pNext=clip_control?&clip:NULL,.queueCreateInfoCount=1,.pQueueCreateInfos=&qi,.enabledExtensionCount=clip_control?1:0,.ppEnabledExtensionNames=clip_control?&extension:NULL};CHECK(vkCreateDevice(physical,&dc,NULL,&device));vkGetDeviceQueue(device,family,0,&queue);
 VkCommandPoolCreateInfo pc={.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,.queueFamilyIndex=family};CHECK(vkCreateCommandPool(device,&pc,NULL,&pool));VkPushConstantRange range={VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,16};VkPipelineLayoutCreateInfo lc={.sType=VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,.pushConstantRangeCount=1,.pPushConstantRanges=&range};CHECK(vkCreatePipelineLayout(device,&lc,NULL,&layout));vertex=shader(argv[2],"depth.vert.spv");writer=shader(argv[2],"write.frag.spv");reader=shader(argv[2],"test.frag.spv");
 VkFormat formats[]={VK_FORMAT_D16_UNORM,VK_FORMAT_D24_UNORM_S8_UINT,VK_FORMAT_D32_SFLOAT};for(unsigned f=0;f<3;f++)for(int neg=0;neg<=clip_control;neg++)run_case(formats[f],neg,0);for(int neg=0;neg<=clip_control;neg++)run_case(VK_FORMAT_D16_UNORM,neg,1);
 vkDestroyShaderModule(device,vertex,NULL);vkDestroyShaderModule(device,writer,NULL);vkDestroyShaderModule(device,reader,NULL);vkDestroyPipelineLayout(device,layout,NULL);vkDestroyCommandPool(device,pool,NULL);vkDestroyDevice(device,NULL);vkDestroyInstance(instance,NULL);return 0;
}
