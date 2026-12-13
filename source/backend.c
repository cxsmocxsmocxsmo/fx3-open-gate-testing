/* V11: settle callbacks, verify Movie readback before READY, preserve stock recovery. */
#include "ram_util.h"
#include "mode_guards.h"
#include "backend_native_guards.h"
extern u32 io_initialize(u64),io_open(void),tx_prepare(const void *,u32),tx_apply(u32),tx_verify_current(u32),tx_error(void);
extern u64 tx_diag(u32);
extern void io_close(void);extern u64 io_mpr_base(void);extern const void *io_operations(void);
extern u32 cardlog_initialize(u64,u64),cardlog_begin(u32),cardlog_event(u32,u64),cardlog_recover(void),cardlog_error(void),cardlog_native(void),cardlog_report(char *,u32);
extern void og_backend_publish(u32,u32),og_check_publish(u32);
struct hook{u64 offset,before,after;};static struct hook hooks[5];static u64 app,enter_slot;static void (*original_enter)(const u32 *);
static int (*create_thread)(u64 *,const void *,void *(*)(void *),void *),(*detach_thread)(u64),(*sleep_us)(u32);
static u32 busy,fault,phase,error,requested,started,success,requests,epoch,active,entered,finished,last_target,last_old,last_mode,last_option,saved_mode,saved_option,armed_epoch,complete_epoch,reject;
static int (*clock_fn)(int,void *);static u64 operation_start;static u32 elapsed_ms;
extern void resource_reset(void);extern u32 resource_check(const void *,u32),resource_error(void),resource_report(char *,u32);extern u64 resource_summary(void);static u32 resource_ok;
static u32 ready,post_movie_check;static u32 ctx[9],ctx_pending;
static u32 applied,playback,warm_stock,applying,native_stage,on_successes,off_successes,op_preflight,last_tx_phase,last_tx_detail,mode_blocks,record_blocks,last_action,last_phase,last_error,last_fault,reject_reason,reject_want,reject_mode,reject_current;
struct event{u32 sequence,kind,target,previous,desired,current,option,current_option,recording;};
static struct event events[32];static u64 event_phase[32];static u32 used,dropped,trace_lock;
static u32 load(u32 *p){return __atomic_load_n(p,__ATOMIC_ACQUIRE);}static void set(u32 *p,u32 v){__atomic_store_n(p,v,__ATOMIC_RELEASE);}static u32 get(u64 o){return *(volatile u32 *)(app+o);}
static u32 mode(void){return get(0x8226d90);}static u32 option(void){return get(0x8226db8);}static u32 idle(void){return get(0x831ec10)==0;}
static u32 fps(void){u32 v=get(0x8319bf4);return v==8?get(0x8319bf8):v;}
static u32 supported(void){return option()==0&&get(0x831e9c4)==9&&get(0x8319b6c)==9&&get(0x8319b68)==9&&fps()==4;}
static u32 allowed(void){return idle()&&supported();}
static u32 photo(void){return mode()==2&&get(0x8226da4)==2&&option()==0&&get(0x8226dd8)==0&&idle();}
static void observe(void){if(mode()==3&&load(&applied)==0)set(&warm_stock,1);}
static void trace(u32 kind,u32 target,u32 previous){
 u32 zero=0;if(!__atomic_compare_exchange_n(&trace_lock,&zero,1,0,__ATOMIC_ACQ_REL,__ATOMIC_ACQUIRE)){__atomic_add_fetch(&dropped,1,__ATOMIC_RELAXED);return;}
 u32 count=load(&used);if(count>=32){__atomic_add_fetch(&dropped,1,__ATOMIC_RELAXED);set(&trace_lock,0);return;}
 event_phase[count]=((u64)load(&phase)<<32)|0x80000000U|load(&busy)|(load(&applying)<<1)|(load(&native_stage)<<2)|(load(&fault)<<3);
 events[count]=(struct event){count+1,kind,target,previous,mode(),get(0x8226da4),option(),get(0x8226dd8),get(0x831ec10)};set(&used,count+1);set(&trace_lock,0);
}
API u64 backend_event_phase(u32 i){return i<load(&used)?event_phase[i]:0;}
static void transition_hook(u64 object){
 __atomic_add_fetch(&active,1,__ATOMIC_ACQ_REL);
 /* Full sequence object is allocated as 0x106c0 bytes by stock constructor.
  * 0x1c0 contains base sequence headers; actual mode fields are at 0xf6d8. */
 u32 target=*(u32 *)(object+0xf6d8),previous=*(u32 *)(object+0xf6dc);observe();
 if(load(&applying)||(load(&fault)&&load(&applied)!=0&&target==3)||(load(&applied)==1&&target==3&&!supported())){__atomic_add_fetch(&mode_blocks,1,__ATOMIC_RELAXED);trace(0xf,target,previous);__atomic_sub_fetch(&active,1,__ATOMIC_ACQ_REL);return;}
 __atomic_add_fetch(&entered,1,__ATOMIC_RELAXED);trace(1,target,previous);
 ((void (*)(u64))(app+0x2d2e950))(object);
 set(&last_target,target);set(&last_old,previous);set(&last_mode,get(0x8226da4));set(&last_option,get(0x8226dd8));trace(2,target,previous);
 observe();__atomic_add_fetch(&finished,1,__ATOMIC_RELAXED);__atomic_add_fetch(&epoch,1,__ATOMIC_RELEASE);__atomic_sub_fetch(&active,1,__ATOMIC_ACQ_REL);
}
static u32 fail(u32 code){set(&error,code);return 0;}
static u32 checkpoint(u32 p,u64 d){set(&phase,p);if(p>=0x500&&p<0x600){set(&last_tx_phase,p);set(&last_tx_detail,(u32)d);}return cardlog_event(p,d)?1:fail(cardlog_error());}
/* Worker-only snapshots; native callbacks never perform filesystem IO. */
static u32 context(u32 stage){
 u32 v[]={stage,mode(),get(0x8226da4),option(),get(0x8226dd8),get(0x831ec10),load(&active),load(&record_blocks),load(&epoch)};
 for(u32 i=0;i<9;i++)ctx[i]=v[i];ctx_pending=1;
 if(!idle())return 1; /* Preserve RAM evidence, defer filesystem work while non-idle. */
 if(!checkpoint(stage,((u64)ctx[1]<<32)|ctx[2])||!checkpoint(stage+1,((u64)ctx[3]<<32)|ctx[4])||!checkpoint(stage+2,((u64)ctx[5]<<32)|ctx[6])||!checkpoint(stage+3,((u64)ctx[7]<<32)|ctx[8]))return 0;
 ctx_pending=0;return 1;
}
static u64 tick_ms(void);
static u32 gate_wait_ms;static u64 gate_first[5],gate_last[5];
static u32 gate_flags(void){return (!load(&busy)?1U:0U)|(!load(&applying)?2U:0U)|(load(&native_stage)?4U:0U)|(load(&fault)?8U:0U)|(load(&active)?16U:0U)|(!photo()?32U:0U)|((load(&requested)==1&&!load(&resource_ok))?64U:0U);}
static u32 gate_no(u32 flags){
 u64 v[]={flags,((u64)mode()<<32)|get(0x8226da4),((u64)option()<<32)|get(0x8226dd8),((u64)get(0x831ec10)<<32)|load(&active),((u64)load(&phase)<<32)|gate_wait_ms};
 u32 first=gate_first[0]==0;for(u32 i=0;i<5;i++){gate_last[i]=v[i];if(first)gate_first[i]=v[i];}return 0;
}
API u64 backend_guard_diag(u32 i){return i<5?gate_first[i]:i<10?gate_last[i-5]:i==10?gate_wait_ms:0;}
API u32 io_write_allowed(void){
 u32 flags=gate_flags();if(flags&~16U)return gate_no(flags);if(!flags)return 1;
 u64 start=tick_ms();u32 prior_wait=gate_wait_ms;if(!start)return gate_no(flags|128U);
 /* Worker-only bounded wait. Never acquire a Sony integration mutex or wait
  * in native callbacks. One1000ms budget is shared across this operation. */
 for(u32 i=0;i<1000;i++){
  u64 now=tick_ms();if(!now||now<start)return gate_no(flags|128U);
  u64 total=(u64)prior_wait+now-start;gate_wait_ms=total>=1000?1000:(u32)total;
  flags=gate_flags();if(flags&~16U)return gate_no(flags);
  if(total>=1000)return gate_no(flags?flags:256U);
  if(!flags)return 1;
  (void)sleep_us(1000);
 }gate_wait_ms=1000;return gate_no(gate_flags()|128U);
}
API u32 tx_checkpoint(u32 p,u64 d){return io_write_allowed()?checkpoint(p,d):fail(0xd901);}
API u32 io_checkpoint(u32 p,u64 d){return checkpoint(p,d);}
static void enter_hook(const u32 *p){__atomic_add_fetch(&active,1,__ATOMIC_ACQ_REL);observe();original_enter(p);observe();__atomic_sub_fetch(&active,1,__ATOMIC_ACQ_REL);}
static void format_hook(u64 object){
 __atomic_add_fetch(&active,1,__ATOMIC_ACQ_REL);observe();u32 valid=*(u32 *)(object+0x1c0)==9&&*(u32 *)(object+0x1cc)==9&&*(u32 *)(object+0x1e8)==4;
 if(load(&applying)||(load(&fault)&&load(&applied)!=0)||(load(&applied)==1&&mode()==3&&!valid))__atomic_add_fetch(&mode_blocks,1,__ATOMIC_RELAXED);
 else ((void (*)(u64))(app+0x2d94dd0))(object);
 observe();__atomic_sub_fetch(&active,1,__ATOMIC_ACQ_REL);
}
static void record_hook(u64 object){
 __atomic_add_fetch(&active,1,__ATOMIC_ACQ_REL);observe();
 if(load(&busy)||load(&fault)||(load(&started)&&!load(&ready))||(load(&applied)==1&&(mode()!=3||!supported()))){*(u32 *)(object+0x314)=1;__atomic_add_fetch(&record_blocks,1,__ATOMIC_RELAXED);}
 trace(4,load(&ready),load(&busy));((void (*)(u64))(app+0x2daaa08))(object);observe();__atomic_sub_fetch(&active,1,__ATOMIC_ACQ_REL);
}
static void pin_hook(u64 object){
 __atomic_add_fetch(&active,1,__ATOMIC_ACQ_REL);observe();
 if(load(&applying)||(load(&fault)&&load(&applied)!=0)||(load(&applied)==1&&mode()==3&&!supported()))__atomic_add_fetch(&mode_blocks,1,__ATOMIC_RELAXED);
 else ((void (*)(u64))(app+0x2b6f1e8))(object);
 observe();__atomic_sub_fetch(&active,1,__ATOMIC_ACQ_REL);
}
static u64 tick_ms(void){struct {i64 sec,nsec;} t;if(!clock_fn||clock_fn(1,&t)||t.sec<0||t.nsec<0||t.nsec>=1000000000){set(&error,0xd90c);return 0;}return (u64)t.sec*1000+(u64)t.nsec/1000000+1;}
static u32 stable(u32 m,u32 opt,u32 ticks,u32 require_epoch){
 u64 start=tick_ms(),since=0;if(!start)return 0;
 for(u32 i=0;i<20000;i++){
  if(!allowed())return fail(0xd801);u64 now=tick_ms();if(!now)return 0;if(now<start||now-start>=10000)return fail(0xd802);
  if(mode()==m&&get(0x8226da4)==m&&option()==opt&&get(0x8226dd8)==opt&&!load(&active)&&(!require_epoch||(load(&epoch)>load(&armed_epoch)&&load(&last_target)==m&&load(&last_mode)==m&&load(&last_option)==opt))){if(!since)since=now;if(now-since>=(u64)ticks*20){set(&complete_epoch,load(&epoch));return 1;}}else since=0;
  (void)sleep_us(20000);
 }return fail(0xd802);
}
static u32 hold(u32 m,u32 opt,u32 ms){
 u64 start=tick_ms();if(!start)return 0;for(u32 i=0;i<20000;i++){
  observe();if(!allowed()||mode()!=m||get(0x8226da4)!=m||option()!=opt||get(0x8226dd8)!=opt||load(&active))return fail(0xd906);
  u64 now=tick_ms();if(!now)return 0;if(now<start)return fail(0xd90c);if(now-start>=ms)return 1;(void)sleep_us(20000);
 }return fail(0xd90c);
}
static u32 request_mode(u32 m,u32 opt,u32 stage){
 if((m!=2&&m!=3)||opt!=0||!allowed()||load(&active))return fail(0xd803);
 if(!checkpoint(stage,((u64)m<<32)|opt))return 0;
 /* Journal is closed before the native transition. No card calls in hook. */
 set(&armed_epoch,load(&epoch));trace(3,m,mode());__atomic_add_fetch(&requests,1,__ATOMIC_RELAXED);
 set(&native_stage,1);((void (*)(u32,u32))(app+0x27bee0c))(m,opt);
 u32 ok=stable(m,opt,25,1);set(&native_stage,0);return ok;
}
static void *worker(void *arg){
 (void)arg;u32 action=load(&requested),ok=0,journal=0,opened=0,changed=0,post_epoch=0,prior=(load(&applied)?1U:0U)|(load(&playback)?2U:0U),target=action?3U:2U;
 set(&phase,1);set(&error,0);set(&applying,0);set(&native_stage,0);
 if(action==4){ok=idle()&&cardlog_recover();if(!ok)set(&error,cardlog_error()?cardlog_error():0xd904);else og_check_publish(4);goto done;}
 operation_start=tick_ms();set(&elapsed_ms,0);if(!operation_start)goto done;gate_wait_ms=0;for(u32 i=0;i<5;i++)gate_first[i]=gate_last[i]=0;set(&ready,0);set(&post_movie_check,0);set(&success,0);set(&requests,0);set(&op_preflight,0);set(&resource_ok,0);if(action==1)resource_reset();set(&last_tx_phase,0);set(&last_tx_detail,0);set(&started,1);set(&saved_mode,mode());set(&saved_option,option());observe();
 if((mode()!=2&&mode()!=3)||option()!=0||!stable(mode(),0,25,0)){if(!load(&error))set(&error,0xd905);goto done;}
 
 if(!cardlog_begin(action)){set(&error,cardlog_error());goto done;}journal=1;
 if(!checkpoint(0x810,((u64)load(&warm_stock)<<32)|mode()))goto done;
 if(!hold(load(&saved_mode),load(&saved_option),5000))goto done;
 if(mode()==3){if(!request_mode(2,0,0x820))goto done;}else if(!stable(2,0,25,0))goto done;
 if(!checkpoint(0x830,((u64)load(&complete_epoch)<<32)|2))goto done;
 if(!photo()||load(&active)){set(&error,0xd907);goto done;}
 if(!io_open()){if(!load(&error))set(&error,0xd90a);goto done;}opened=1;
 if(action==1){if(!checkpoint(0x880,12288000U))goto done;if(!resource_check(io_operations(),0)){set(&error,resource_error());goto done;}}
 if(!tx_prepare(io_operations(),prior)){set(&error,tx_error());goto done;}set(&op_preflight,1);
 if(!checkpoint(0x870,prior))goto done;
 if(!context(0x890))goto done;
 if(!stable(2,0,25,0)){if(!load(&error))set(&error,0xd907);goto done;}
 if(!context(0x894))goto done;
 if(action==1){if(!checkpoint(0x881,0))goto done;if(!resource_check(io_operations(),1)){set(&error,resource_error());goto done;}set(&resource_ok,1);if(!checkpoint(0x882,resource_summary()))goto done;}
 set(&applying,1);u32 result=tx_apply(target);
 if(result!=1){set(&error,tx_error());if(result==2){set(&applied,0xffffffffU);set(&playback,0xffffffffU);}goto done;}changed=1;
 if(!photo()||!tx_verify_current(target)){set(&error,tx_error()?tx_error():0xd90b);set(&applied,0xffffffffU);set(&playback,0xffffffffU);goto done;}
 set(&applying,0);io_close();opened=0;if(load(&error))goto done;
 set(&applied,action);set(&playback,1);
 if(!checkpoint(0x860,target))goto done;
 if(!request_mode(3,0,0x840))goto done;
 if(!checkpoint(0x850,((u64)load(&complete_epoch)<<32)|3))goto done;
 post_epoch=load(&epoch);if(!context(0x898)||!checkpoint(0x8a0,target))goto done;
 if(!io_open()){set(&error,0xd90a);goto done;}opened=1;
 if(!tx_prepare(io_operations(),target)){set(&error,tx_error());goto done;}
 io_close();opened=0;if(load(&error)||!stable(3,0,25,0))goto done;
 if(load(&epoch)!=post_epoch){set(&error,0xd90e);goto done;}
 set(&post_movie_check,1);if(!checkpoint(0x8a1,target))goto done;ok=1;
 done:
 if(!ok&&action!=4)set(&fault,1);
 set(&applying,0);set(&native_stage,0);if(opened)io_close();
 if(action!=4){u64 end=tick_ms();if(!end||end<operation_start){ok=0;if(!load(&error))set(&error,0xd90c);}else set(&elapsed_ms,(u32)(end-operation_start));}
 if(journal&&idle()){for(u32 i=0;i<18;i++)if(!checkpoint(0x8c0+i,tx_diag(i)))break;for(u32 i=0;i<11;i++)if(!checkpoint(0x8e0+i,backend_guard_diag(i)))break;u32 count=load(&used);for(u32 i=0;i<count;i++)if(!checkpoint(0x900+i,event_phase[i]))break;}
 if(journal){if(idle())(void)checkpoint(ok?0x700:0x7ff,load(&error));if(cardlog_error()){ok=0;if(!load(&error))set(&error,cardlog_error());}if(idle()&&!load(&active)&&!cardlog_recover()){ok=0;if(!load(&error))set(&error,cardlog_error());}}
 if(!ok&&action!=4){set(&ready,0);set(&fault,1);if(changed){set(&applied,0xffffffffU);set(&playback,0xffffffffU);}og_backend_publish(load(&applied),3);}
 if(ok&&action<2){set(&ready,1);set(&success,1);__atomic_add_fetch(action?&on_successes:&off_successes,1,__ATOMIC_RELAXED);og_backend_publish(action,0);}
 set(&phase,ok?0x40:0x4f);if(action!=4){set(&last_action,action);set(&last_phase,load(&phase));set(&last_error,load(&error));set(&last_fault,load(&fault));}set(&busy,0);return 0;
}
API u32 backend_ready(void){return load(&ready);}
API u32 backend_busy(void){return load(&busy);}API u32 backend_fault(void){return load(&fault);}API u32 backend_failed(void){return load(&phase)==0x4f&&!load(&busy);}API u32 backend_success(void){return load(&success);}API u32 backend_phase(void){return load(&phase);}API u32 backend_mode(void){return mode();}
API u32 backend_applied(void){return load(&applied);}API u32 backend_warm_stock(void){observe();return load(&warm_stock);}API u32 backend_refusal(void){return load(&reject_current)?load(&reject_reason):0;}
API u32 backend_can_change(void){observe();return !load(&busy)&&!load(&active)&&!load(&fault)&&load(&applied)<=1&&allowed()&&(mode()==2||mode()==3)&&get(0x8226da4)==mode()&&get(0x8226dd8)==0;}
API u32 backend_can_action(u32 row){return row==3&&!load(&busy)&&!load(&active)&&idle();}
static u32 denied(u32 want,u32 reason){set(&reject_want,want);set(&reject_reason,reason);set(&reject_mode,mode());set(&reject_current,1);return 0;}
static u32 start(u32 action){u32 zero=0;if(!__atomic_compare_exchange_n(&busy,&zero,1,0,__ATOMIC_ACQ_REL,__ATOMIC_ACQUIRE))return denied(action,1);if(load(&active)){set(&busy,0);return denied(action,3);}if(action<2)set(&ready,0);set(&requested,action);u64 tid=0;int rc=create_thread(&tid,0,worker,0);if(rc){set(&error,0xd908);set(&reject,(u32)rc);set(&busy,0);return denied(action,8);}if(action<2)set(&reject_current,0);(void)detach_thread(tid);return 1;}
API u32 backend_request(u32 want){observe();if(want>1||want==load(&applied))return denied(want,9);if(!backend_can_change())return denied(want,2);return start(want);}
API u32 backend_action(u32 row){return backend_can_action(row)?start(4):0;}
API void backend_menu_attempt(u32 row,u32 choice,u32 stage,u32 result){if(row==0&&stage==1&&result)(void)denied(choice,2);}
API u32 backend_prepare(u64 base,u64 jit){
 app=base;for(u32 i=0;i<sizeof(guards)/sizeof(guards[0]);i++)if(!wc_memeq((const u8 *)(app+guards[i].off),guards[i].bytes,guards[i].n))return 0;
 for(u32 i=0;i<sizeof(native_guards)/sizeof(native_guards[0]);i++)if(!wc_memeq((const u8 *)(app+native_guards[i].offset),native_guards[i].bytes,16))return 0;
 wc_dlsym_t ds=(wc_dlsym_t)(jit+0x5e00);create_thread=(void *)ds(0,"pthread_create");detach_thread=(void *)ds(0,"pthread_detach");sleep_us=(void *)ds(0,"usleep");clock_fn=(void *)ds(0,"clock_gettime");enter_slot=(u64)ds(0,"_ZN3mpr26gp_evtEnterRecFinishedFuncE");
 if(!create_thread||!detach_thread||!sleep_us||!clock_fn||!io_initialize(jit)||!cardlog_initialize(base,jit)||enter_slot!=io_mpr_base()+0x3732d8)return 0;
 original_enter=*(void (**)(const u32 *))enter_slot;u64 cb=(u64)original_enter,mp=io_mpr_base();if(cb>=app+0x15918c0&&cb<app+0x1594680)return 0;if(!((cb>=app&&cb<app+0x3d0f79d)||(cb>=mp&&cb<mp+0x2e192c)))return 0;
 const u64 slots[]={0x46f07b8,0x46f23e0,0x46e5450,0x46ea0b0},codes[]={0x2d94dd0,0x2daaa08,0x2b6f1e8,0x2d2e950},handlers[]={(u64)format_hook,(u64)record_hook,(u64)pin_hook,(u64)transition_hook};
 for(u32 i=0;i<4;i++){if(*(u64 *)(app+slots[i])!=app+codes[i])return 0;hooks[i]=(struct hook){slots[i],app+codes[i],handlers[i]};}hooks[4]=(struct hook){enter_slot-app,cb,(u64)enter_hook};observe();return 1;
}
API const void *backend_hooks(void){return hooks;}API u32 backend_cleanup(void){return !load(&busy)&&!load(&active)&&!load(&applied)&&!load(&playback)&&!load(&fault);}API u32 backend_can_restore(void){return backend_cleanup();}
API u32 fx3_toggle_report(char *out,u32 cap){
 u64 n=0;wc_buf_append_str(out,cap,&n,"FX3_GUARDED_OG_TOGGLE_V12\nPROFILE=V7_38K_METADATA\nNATIVE_REQUEST=V8_VERIFIED_PATH\nINITIAL_ON=MOVIE_OR_PHOTO_RESOURCE_GATED\nON_ROUTE=MOVIE_PHOTO_CHECK_APPLY_MOVIE\nOFF_ROUTE=MOVIE_PHOTO_RESTORE_MOVIE\n");
 if(load(&busy)){wc_buf_append_str(out,cap,&n,"BUSY=0x1\n");return (u32)n;}
 const char *names[]={"BUSY","FAULT","PHASE","ERROR","REQUESTED","STARTED","SUCCESS","NATIVE_REQUESTS","ENTERED","FINISHED","EPOCH","ACTIVE","LAST_TARGET","LAST_OLD","LAST_CURRENT","LAST_OPTION","SAVED_MODE","SAVED_OPTION","ARMED_EPOCH","COMPLETE_EPOCH","REJECT","SYSTEM_MODE","CURRENT_MODE","OPTION","CURRENT_OPTION","RECORD_NOW","CARD_ERROR","CARD_NATIVE","TRACE_COUNT","TRACE_DROPPED","APPLIED","PLAYBACK","WARM_STOCK_MOVIE","APPLYING","NATIVE_STAGE","ON_SUCCESSES","OFF_SUCCESSES","OP_PREFLIGHT","LAST_TX_PHASE","LAST_TX_DETAIL","MODE_BLOCKS","RECORD_BLOCKS","LAST_ACTION","LAST_PHASE","LAST_ERROR","LAST_FAULT","REJECT_WANT","REJECT_REASON","REJECT_MODE","REJECT_CURRENT","ELAPSED_MS"};
 u32 v[]={load(&busy),load(&fault),load(&phase),load(&error),load(&requested),load(&started),load(&success),load(&requests),load(&entered),load(&finished),load(&epoch),load(&active),load(&last_target),load(&last_old),load(&last_mode),load(&last_option),load(&saved_mode),load(&saved_option),load(&armed_epoch),load(&complete_epoch),load(&reject),mode(),get(0x8226da4),option(),get(0x8226dd8),get(0x831ec10),cardlog_error(),cardlog_native(),load(&used),load(&dropped),load(&applied),load(&playback),load(&warm_stock),load(&applying),load(&native_stage),load(&on_successes),load(&off_successes),load(&op_preflight),load(&last_tx_phase),load(&last_tx_detail),load(&mode_blocks),load(&record_blocks),load(&last_action),load(&last_phase),load(&last_error),load(&last_fault),load(&reject_want),load(&reject_reason),load(&reject_mode),load(&reject_current),load(&elapsed_ms)};
 for(u32 i=0;i<51;i++){wc_buf_append_str(out,cap,&n,names[i]);wc_buf_append_str(out,cap,&n,"=");wc_buf_append_hex(out,cap,&n,v[i]);wc_buf_append_str(out,cap,&n,"\n");}
 u32 count=load(&used);if(count>32)count=32;for(u32 i=0;i<count;i++){wc_buf_append_str(out,cap,&n,"MODE_EVENT:");const u32 *r=(const u32 *)&events[i];for(u32 j=0;j<9;j++){wc_buf_append_str(out,cap,&n," ");wc_buf_append_hex(out,cap,&n,r[j]);}wc_buf_append_str(out,cap,&n,"\n");}
 const char *extra[]={"READY","POST_MOVIE_CHECK","CONTEXT_PENDING","CTX_STAGE","CTX_MODE","CTX_CURRENT","CTX_OPTION","CTX_CURRENT_OPTION","CTX_RECORD","CTX_ACTIVE","CTX_RECORD_BLOCKS","CTX_EPOCH"};u32 ev[]={load(&ready),load(&post_movie_check),ctx_pending,ctx[0],ctx[1],ctx[2],ctx[3],ctx[4],ctx[5],ctx[6],ctx[7],ctx[8]};for(u32 i=0;i<12;i++){wc_buf_append_str(out,cap,&n,extra[i]);wc_buf_append_str(out,cap,&n,"=");wc_buf_append_hex(out,cap,&n,ev[i]);wc_buf_append_str(out,cap,&n,"\n");}
 n+=resource_report(out+n,cap-(u32)n);n+=cardlog_report(out+n,cap-(u32)n);return (u32)n;
}
