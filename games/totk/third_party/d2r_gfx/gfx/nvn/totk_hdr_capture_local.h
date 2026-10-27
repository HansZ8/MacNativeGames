/* Local comparison tooling only. Deliberately excluded from the upstream HDR PR. */
static NSString *g_hdr_shot_prefix;
static uint64_t g_hdr_shot_id,g_hdr_shot_after;
static int g_hdr_shot_method;
static _Atomic uint64_t g_hdr_shot_complete,g_hdr_shot_failed;
uint64_t dm_gfx_hdr_capture_request(const char *prefix,int method){
 pthread_mutex_lock(&g_shotq_mu);uint64_t ticket=++g_hdr_shot_id;
 g_hdr_shot_prefix=@(prefix);g_hdr_shot_method=method;g_hdr_shot_after=atomic_load(&g_cur_frame)+1;
 pthread_mutex_unlock(&g_shotq_mu);return ticket;
}
int dm_gfx_hdr_capture_status(uint64_t ticket){
 if(atomic_load(&g_hdr_shot_failed)==ticket)return -1;
 return atomic_load(&g_hdr_shot_complete)>=ticket;
}
void dm_gfx_hdr_capture_cancel(void){pthread_mutex_lock(&g_shotq_mu);g_hdr_shot_prefix=nil;pthread_mutex_unlock(&g_shotq_mu);}
static BOOL hdr_shot_write(CGImageRef image,NSString *path,CFStringRef type,CFStringRef encoding){
 CGImageDestinationRef dest=CGImageDestinationCreateWithURL((__bridge CFURLRef)[NSURL fileURLWithPath:path],type,1,NULL);if(!dest)return NO;
 NSDictionary *options=encoding?@{(__bridge NSString *)kCGImageDestinationEncodeRequest:(__bridge NSString *)encoding}:nil;
 CGImageDestinationAddImage(dest,image,(__bridge CFDictionaryRef)options);BOOL ok=CGImageDestinationFinalize(dest);CFRelease(dest);return ok;
}
static void hdr_shot_export(id<MTLBuffer> buffer,size_t w,size_t h,BOOL floating,NSString *prefix,uint64_t frame,uint64_t ticket,int method,double encodedAt,float displayHeadroom){
 static dispatch_queue_t writer;static dispatch_once_t once;dispatch_once(&once,^{writer=dispatch_queue_create("totk.local-hdr-captures",DISPATCH_QUEUE_SERIAL);});
 dispatch_async(writer,^{@autoreleasepool{
  CGColorSpaceRef cs=CGColorSpaceCreateWithName(floating?kCGColorSpaceExtendedLinearSRGB:kCGColorSpaceSRGB);
  CGContextRef context=CGBitmapContextCreate(buffer.contents,w,h,floating?16:8,w*(floating?8:4),cs,floating?(kCGBitmapFloatComponents|kCGBitmapByteOrder16Little|kCGImageAlphaNoneSkipLast):(kCGImageAlphaNoneSkipFirst|kCGBitmapByteOrder32Little));
  CGImageRef image=context?CGBitmapContextCreateImage(context):NULL;
  float peak=0;size_t above=0,bad=0;
  if(floating){const __fp16 *p=buffer.contents;for(size_t i=0;i<w*h;i++){float v=0;for(int c=0;c<3;c++){float x=p[i*4+c];if(isfinite(x))v=fmaxf(v,x);else bad++;}peak=fmaxf(peak,v);above+=v>1.001f;}}
  else peak=1;
  CGImageRef tagged=image?CGImageCreateCopyWithContentHeadroom(fmaxf(peak,1),image):NULL;
  if(tagged){CGImageRelease(image);image=tagged;}
  BOOL tiff=image&&hdr_shot_write(image,[prefix stringByAppendingString:@"-original.tiff"],CFSTR("public.tiff"),NULL);
  BOOL heic=image&&hdr_shot_write(image,[prefix stringByAppendingString:@".heic"],CFSTR("public.heic"),floating?kCGImageDestinationEncodeToISOHDR:kCGImageDestinationEncodeToSDR);
  BOOL png=image&&hdr_shot_write(image,[prefix stringByAppendingString:@"-sdr.png"],CFSTR("public.png"),kCGImageDestinationEncodeToSDR);
  NSDictionary *meta=@{@"method":@(method),@"gameFrame":@(frame),@"presentTicket":@(ticket),@"encodedMonotonicSeconds":@(encodedAt),@"exportedAt":[NSISO8601DateFormatter stringFromDate:NSDate.date timeZone:NSTimeZone.localTimeZone formatOptions:NSISO8601DateFormatWithInternetDateTime],@"width":@(w),@"height":@(h),@"source":floating?@"RGBA16Float drawable, extended linear sRGB":@"BGRA8Unorm SDR drawable, sRGB",@"maxComponent":@(peak),@"pixelsAboveSDRWhite":@(above),@"nonfiniteComponents":@(bad),@"displayHeadroom":@(displayHeadroom),@"originalTIFF":@(tiff),@"isoHDRHEIF":@(floating&&heic),@"heifSaved":@(heic),@"sdrPreview":@(png),@"note":@"GPU drawable readback; originals retain HDR. PNG is an ImageIO SDR rendition. Consecutive modes are different game frames."};
  [[NSJSONSerialization dataWithJSONObject:meta options:NSJSONWritingPrettyPrinted error:NULL]writeToFile:[prefix stringByAppendingString:@".json"] atomically:YES];
  MLOG("[hdr-capture] saved %s: TIFF=%d HEIF=%d SDR=%d frame=%llu peak=%.4f",prefix.fileSystemRepresentation,tiff,heic,png,frame,peak);
  if(image)CGImageRelease(image);if(context)CGContextRelease(context);CGColorSpaceRelease(cs);
 }});
}
