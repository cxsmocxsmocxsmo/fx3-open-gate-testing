/* Native card journal. New directory only; per-checkpoint append/flush/close. */
#include "ram_util.h"
#include "native_card_identity.h"
static char maps_card[131072],snapshot[24576];static u64 fsys_card,card_api[6],app_card;static volatile unsigned short *fsys_ready;static int (*sleep_media)(u32);
static u32 card_error,card_native,sequence,begun,snapshot_len,selected_drive,bind_passes,file_opens,file_reads,file_writes,file_closes;
static char selected_directory[64],selected_logfile[80];
static const char header[]="FX3_GUARDED_OG_JOURNAL_V12\n";
static u32 card_fail(u32 code,int status){if(!card_error){card_error=code;card_native=(u32)status;}return 0;}
static u32 probe_media(u32 letter,u32 *match){
 u8 b[544];*match=0;for(u32 i=0;i<sizeof(b);i++)b[i]=0xa5;
 int rc=((int (*)(unsigned char,void *))card_api[0])((u8)letter,b+16);
 for(u32 i=0;i<16;i++)if(b[i]!=0xa5)return card_fail(0xc003,0);
 for(u32 i=152;i<sizeof(b);i++)if(b[i]!=0xa5)return card_fail(0xc003,0);
 if(!rc&&wc_memeq(b+54,identity+6,58))*match=1;
 card_native=(u32)rc;return 1;
}
static u32 bind_media(void){
 u32 initial=*(volatile u32 *)(app_card+0x8226d90ULL);
 for(u32 pass=0;pass<80;pass++){
  if(*(volatile u32 *)(app_card+0x831ec10ULL)!=0||*(volatile u32 *)(app_card+0x8226d90ULL)!=initial)return card_fail(0xc012,0);
  bind_passes++;if(*fsys_ready&1){u32 matches=0,candidate=0;
   for(u32 i=0;i<26;i++){if(*(volatile u32 *)(app_card+0x831ec10ULL)||*(volatile u32 *)(app_card+0x8226d90ULL)!=initial)return card_fail(0xc012,0);u32 found=0;if(!probe_media('A'+i,&found))return 0;if(found){matches++;candidate='A'+i;}}
   if(matches>1)return card_fail(0xc013,0);
   if(matches==1){selected_drive=candidate;char letter[2]={(char)candidate,0};u64 n=0;wc_buf_append_str(selected_directory,sizeof(selected_directory),&n,letter);wc_buf_append_str(selected_directory,sizeof(selected_directory),&n,":/FX3T015");n=0;wc_buf_append_str(selected_logfile,sizeof(selected_logfile),&n,selected_directory);wc_buf_append_str(selected_logfile,sizeof(selected_logfile),&n,"/TRACE.LOG");card_native=0;return 1;}
  }
  sleep_media(100000);
 }return card_fail(0xc005,(int)card_native);
}
static u32 card_media(void){u32 match=0;if(!selected_drive)return bind_media();if(!(*fsys_ready&1))return card_fail(0xc002,0);if(!probe_media(selected_drive,&match))return 0;return match?(card_native=0,1):card_fail(0xc006,(int)card_native);}
static u32 card_close(u64 h){file_closes++;int rc=((int (*)(u64))card_api[5])(h);return rc?card_fail(0xc00a,rc):1;}
static u32 append_bytes(const char *data,u32 count,u32 flags){
 if(card_error||!card_media())return 0;u64 h=0;file_opens++;int rc=((int (*)(const char *,u64 *,u32))card_api[2] )(selected_logfile,&h,flags);if(rc||!h){if(h)(void)card_close(h);return card_fail(0xc008,rc);}u32 at=0,ok=1;
 for(u32 tries=0;at<count&&tries<128;tries++){file_writes++;rc=((int (*)(u64,const void *,u32))card_api[3])(h,data+at,count-at);if(rc<=0||(u32)rc>count-at){ok=card_fail(0xc009,rc);break;}at+=(u32)rc;}
 if(at!=count)ok=card_fail(0xc009,0);if(!card_close(h))ok=0;return ok;
}
API u32 cardlog_initialize(u64 base,u64 jit){app_card=base;u64 n=wc_read_text_file("/proc/self/maps",maps_card,sizeof(maps_card));if(!n||n==sizeof(maps_card)-1)return 0;fsys_card=wc_find_map_entry(maps_card,0,"/libInfraFsys.so",0,0,0,0,0);if(!fsys_card)return 0;wc_dlsym_t ds=(wc_dlsym_t)(jit+0x5e00);for(u32 i=0;i<6;i++){card_api[i]=(u64)ds(0,api_names[i]);if(card_api[i]!=fsys_card+api_offsets[i]||!wc_memeq((void *)card_api[i],api_code[i],32))return 0;}fsys_ready=(void *)ds(0,"g_fsysStatus");sleep_media=(void *)ds(0,"usleep");return (u64)fsys_ready==fsys_card+0xb6728&&app_card&&sleep_media;
}
API u32 cardlog_event(u32 phase,u64 detail){
 if(!begun||card_error||sequence>=320)return card_fail(0xc010,0);char line[112];u64 n=0;wc_buf_append_str(line,sizeof(line),&n,"seq=");wc_buf_append_hex(line,sizeof(line),&n,++sequence);wc_buf_append_str(line,sizeof(line),&n," phase=");wc_buf_append_hex(line,sizeof(line),&n,phase);wc_buf_append_str(line,sizeof(line),&n," detail=");wc_buf_append_hex(line,sizeof(line),&n,detail);wc_buf_append_str(line,sizeof(line),&n,"\n");return append_bytes(line,(u32)n,0x13);
}
API u32 cardlog_begin(u32 action){
 if(card_error)return 0;if(!begun){if(!card_media())return 0;int rc=((int (*)(const char *))card_api[1])(selected_directory);if(rc)return card_fail(0xc007,rc);if(!append_bytes(header,sizeof(header)-1,7))return 0;begun=1;}return cardlog_event(0x100,action);
}
API u32 cardlog_recover(void){
 snapshot_len=0;selected_drive=0;if(!card_media())return 0;u64 h=0;file_opens++;int rc=((int (*)(const char *,u64 *,u32))card_api[2] )(selected_logfile,&h,1);if(rc||!h){if(h)(void)card_close(h);return card_fail(0xc00b,rc);}u32 ok=1,read_mode=*(volatile u32 *)(app_card+0x8226d90ULL);
 for(u32 i=0;i<97;i++){if(*(volatile u32 *)(app_card+0x831ec10ULL)||*(volatile u32 *)(app_card+0x8226d90ULL)!=read_mode){ok=card_fail(0xc012,0);break;}u8 b[288];for(u32 k=0;k<sizeof(b);k++)b[k]=0xa5;file_reads++;rc=((int (*)(u64,void *,u32))card_api[4])(h,b+16,256);for(u32 k=0;k<16;k++)if(b[k]!=0xa5)ok=card_fail(0xc003,0);for(u32 k=272;k<288;k++)if(b[k]!=0xa5)ok=card_fail(0xc003,0);if(!ok)break;if(rc<0||rc>256){ok=card_fail(0xc00c,rc);break;}if(!rc)break;if(snapshot_len+(u32)rc>sizeof(snapshot)){ok=card_fail(0xc00d,0);break;}for(u32 k=0;k<(u32)rc;k++)snapshot[snapshot_len+k]=(char)b[16+k];snapshot_len+=(u32)rc;if(i==96)ok=card_fail(0xc00d,0);}
 if(!card_close(h))ok=0;if(ok&&(snapshot_len<sizeof(header)-1||!wc_memeq((const u8 *)snapshot,(const u8 *)header,sizeof(header)-1)))ok=card_fail(0xc014,0);return ok;
}
API u32 cardlog_error(void){return card_error;}API u32 cardlog_native(void){return card_native;}API const char *cardlog_path(void){return selected_logfile;}
API u32 cardlog_report(char *out,u32 cap){u64 n=0;const char *names[]={"CARD_DRIVE","MEDIA_PASSES","FS_OPENS","FS_READS","FS_WRITES","FS_CLOSES"};u32 vals[]={selected_drive,bind_passes,file_opens,file_reads,file_writes,file_closes};for(u32 k=0;k<6;k++){wc_buf_append_str(out,cap,&n,names[k]);wc_buf_append_str(out,cap,&n,"=");wc_buf_append_hex(out,cap,&n,vals[k]);wc_buf_append_str(out,cap,&n,"\n");}wc_buf_append_str(out,cap,&n,"LOG_PATH=");wc_buf_append_str(out,cap,&n,selected_logfile);wc_buf_append_str(out,cap,&n,"\nCARD_LOG_HEX=");const char *h="0123456789abcdef";for(u32 i=0;i<snapshot_len;i++){u8 v=(u8)snapshot[i];char s[3]={h[v>>4],h[v&15],0};wc_buf_append_str(out,cap,&n,s);}wc_buf_append_str(out,cap,&n,"\n");return (u32)n;}
