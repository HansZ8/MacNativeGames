/* Local rapid-comparison controls; not included in the HDR contribution. */
extern uint64_t dm_gfx_hdr_capture_request(const char *,int);
extern int dm_gfx_hdr_capture_status(uint64_t);
extern void dm_gfx_hdr_capture_cancel(void);
static NSString *hdrCaptureDirectory,*hdrCaptureControl,*hdrCaptureLastCommand;
static NSTimer *hdrCaptureTimer;
static uint64_t hdrCapturePending;
static int hdrCaptureBurstIndex=-1,hdrCaptureRestoreMethod,hdrCaptureRestoreEnabled;
static double hdrCaptureDeadline,hdrCaptureGroupStarted;
static NSString *hdrCaptureGroup;
static const char *const hdrCaptureNames[]={"sdr","renodx","pr582","sdr-hlg"};
static void front_hdr_capture_one(int method){
 NSString *name=[NSString stringWithFormat:@"%02d-%s",method,hdrCaptureNames[method]];
 NSString *prefix=[hdrCaptureGroup stringByAppendingPathComponent:name];
 float values[TOTK_HDR_PARAMETER_COUNT];front_hdr_parameters(values);NSMutableDictionary *settings=[NSMutableDictionary dictionary];
 for(int i=0;i<TOTK_HDR_PARAMETER_COUNT;i++)settings[@(totk_hdr_parameters[i].file)]=@(values[i]);
 settings[@"method"]=@(method);settings[@"groupStartedMonotonicSeconds"]=@(hdrCaptureGroupStarted);
 [[NSJSONSerialization dataWithJSONObject:settings options:NSJSONWritingPrettyPrinted error:NULL]writeToFile:[prefix stringByAppendingString:@".settings.json"] atomically:YES];
 hdrCapturePending=dm_gfx_hdr_capture_request(prefix.fileSystemRepresentation,method);hdrCaptureDeadline=CACurrentMediaTime()+15;
 fprintf(stderr,"[hdr-capture] armed %s\n",prefix.fileSystemRepresentation);
}
static void front_hdr_capture_finish(void){
 hdrCapturePending=0;hdrCaptureBurstIndex=-1;dm_gfx_hdr_capture_cancel();
 front_hdr_method_set(hdrCaptureRestoreMethod);front_hdr_apply(hdrCaptureRestoreEnabled);
 fprintf(stderr,"[hdr-capture] group finished in %.3f s; original mode restored\n",CACurrentMediaTime()-hdrCaptureGroupStarted);
}
static void front_hdr_capture_start(BOOL burst){
 if(hdrCapturePending){fprintf(stderr,"[hdr-capture] request already active; ignored\n");return;}
 runtime_input_clear();
 if(settingsOpen)settings_show(0);
 hdrCaptureRestoreMethod=front_hdr_method();hdrCaptureRestoreEnabled=front_hdr_enabled();
 hdrCaptureGroupStarted=CACurrentMediaTime();NSDateFormatter *fmt=[NSDateFormatter new];fmt.dateFormat=@"yyyyMMdd-HHmmss-SSS";
 hdrCaptureGroup=[hdrCaptureDirectory stringByAppendingPathComponent:[fmt stringFromDate:NSDate.date]];
 if(![NSFileManager.defaultManager createDirectoryAtPath:hdrCaptureGroup withIntermediateDirectories:YES attributes:nil error:NULL])return;
 hdrCaptureBurstIndex=burst?0:-1;int method=burst?TOTK_HDR_SDR:(front_hdr_enabled()?front_hdr_method():TOTK_HDR_SDR);
 if(burst)front_hdr_method_set(method);front_hdr_capture_one(method);
}
static void front_hdr_capture_init(void){
 if(!totk_hdr_available())return;
 NSString *support=[NSSearchPathForDirectoriesInDomains(NSApplicationSupportDirectory,NSUserDomainMask,YES) firstObject];
 NSString *root=[support stringByAppendingPathComponent:@"MacNativeGames/TOTK"];
 hdrCaptureDirectory=[root stringByAppendingPathComponent:@"HDR Captures"];
 hdrCaptureControl=[root stringByAppendingPathComponent:@"hdr-capture-control.txt"];
 /* Ignore a previous session's command; never automatically capture on launch. */
 hdrCaptureLastCommand=[NSString stringWithContentsOfFile:hdrCaptureControl encoding:NSUTF8StringEncoding error:NULL];
 hdrCaptureTimer=[NSTimer scheduledTimerWithTimeInterval:.02 repeats:YES block:^(NSTimer *timer){(void)timer;
  NSString *command=[NSString stringWithContentsOfFile:hdrCaptureControl encoding:NSUTF8StringEncoding error:NULL];
  if(command.length&&![command isEqualToString:hdrCaptureLastCommand]){
   hdrCaptureLastCommand=command;NSArray *words=[[command stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet] componentsSeparatedByString:@" "];
   /* Format: unique-id burst | unique-id capture | unique-id mode 0..3 | unique-id cancel. */
   if(words.count>=2){NSString *verb=words[1];
    if([verb isEqualToString:@"burst"])front_hdr_capture_start(YES);
    else if([verb isEqualToString:@"capture"])front_hdr_capture_start(NO);
    else if([verb isEqualToString:@"cancel"]&&hdrCapturePending)front_hdr_capture_finish();
    else if([verb isEqualToString:@"mode"]&&words.count==3&&!hdrCapturePending){NSString *m=words[2];if([@[@"0",@"1",@"2",@"3"]containsObject:m])front_hdr_method_set(m.intValue);}
   }
  }
  if(!hdrCapturePending)return;int status=dm_gfx_hdr_capture_status(hdrCapturePending);
  if(status<0||CACurrentMediaTime()>hdrCaptureDeadline){fprintf(stderr,"[hdr-capture] failed/timed out; group incomplete\n");front_hdr_capture_finish();return;}
  if(!status)return;hdrCapturePending=0;
  if(hdrCaptureBurstIndex>=0&&++hdrCaptureBurstIndex<TOTK_HDR_METHOD_COUNT){front_hdr_method_set(hdrCaptureBurstIndex);front_hdr_capture_one(hdrCaptureBurstIndex);}
  else front_hdr_capture_finish();
 }];
 fprintf(stderr,"[hdr-capture] Ctrl+Option+1..4: SDR/RenoDX/PR582/SDR-HLG; Ctrl+Option+0: rapid four-mode burst; Ctrl+Option+9: current-mode capture; local file %s\n",hdrCaptureControl.fileSystemRepresentation);
}
static BOOL front_hdr_capture_key(NSEvent *event){
 NSEventModifierFlags required=NSEventModifierFlagControl|NSEventModifierFlagOption;
 if((event.modifierFlags&(required|NSEventModifierFlagCommand))!=required||event.isARepeat||!totk_hdr_available())return NO;
 int method=-1;switch(event.keyCode){case 18:method=0;break;case 19:method=1;break;case 20:method=2;break;case 21:method=3;break;case 29:front_hdr_capture_start(YES);return YES;case 25:front_hdr_capture_start(NO);return YES;default:return NO;}
 if(!hdrCapturePending)front_hdr_method_set(method);return YES;
}
