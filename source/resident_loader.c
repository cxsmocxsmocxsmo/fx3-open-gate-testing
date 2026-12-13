/* Experimental RAM residency for the dummy UI. No recording/PID/CP changes.
 * This source is not an authorization to run an untested binary on hardware.
 */
#include "ram_util.h"
typedef struct {u64 offset,before,after;} hook;
extern u32 og_bridge_build(u64,u64);
extern const hook *og_bridge_plan(void);
extern u32 og_bridge_publish(u32 (*)(u64,u32));
extern u32 og_bridge_restore(u32 (*)(u64,u32));
static char maps[131072],out[1536];
static u64 olen,base;
#define RAM_PATH "/tmp_wbshd/fx3_guarded_og_v12.so"
#define LOG_PATH "/tmp_wbshd/readcheck_result.txt"
static const u8 open_guard[16]={0x10,2,0,0x90,0x11,0xae,0x41,0xf9,0x10,0x62,0x0d,0x91,0x20,2,0x1f,0xd6};
static void say(const char *s){wc_buf_append_str(out,sizeof(out),&olen,s);}
static void save(void){
    i64 fd=wc_openat(LOG_PATH,WC_O_WRONLY|WC_O_CREAT|WC_O_TRUNC,0644);
    if(fd>=0){(void)wc_write(fd,out,olen);wc_close(fd);}
}
static u32 protect(u64 address,u32 writable){
    char p[4];
    if(!wc_find_map_entry(maps,address,0,(u64)-1,0,0,0,p) || p[0]!='r' || p[2]=='x')return 0;
    int prot=WC_PROT_READ|(p[1]=='w'?WC_PROT_WRITE:0);
    if(writable)prot|=WC_PROT_WRITE;
    return wc_mprotect(address,8,prot)==0;
}
API u32 fx3_dummy_restore(void){extern u32 backend_cleanup(void);if(!backend_cleanup())return 0;return og_bridge_restore(protect);}
API const struct og_state *fx3_dummy_get_state(void){return og_snapshot();}
API int JNI_OnLoad(void *vm,void *reserved){(void)vm;(void)reserved;return 0x00010006;}
static int copy_pin(const char *self,u64 libjit){
    char mounts[8192];
    u64 mn=wc_read_text_file("/proc/mounts",mounts,sizeof(mounts));
    if(!mn || mn==sizeof(mounts)-1)return 0;
    const char *needle=" /tmp_wbshd tmpfs ";int ram=0;
    for(u64 i=0;i<mn;i++){
        u64 j=0;while(needle[j] && i+j<mn && mounts[i+j]==needle[j])j++;
        if(!needle[j]){ram=1;break;}
    }
    if(!ram)return 0;
    i64 in=wc_openat(self,WC_O_RDONLY,0);if(in<0)return 0;
    i64 dst=wc_openat(RAM_PATH,WC_O_WRONLY|WC_O_CREAT|WC_O_TRUNC,0755);
    if(dst<0){wc_close(in);return 0;}
    u8 buf[1024];u64 total=0;int ok=1;
    for(;;){
        i64 n=wc_read(in,buf,sizeof(buf));if(n<0){ok=0;break;}if(!n)break;
        total+=(u64)n;if(total>65520){ok=0;break;}
        i64 at=0;while(at<n){i64 w=wc_write(dst,buf+at,(u64)(n-at));if(w<=0){ok=0;break;}at+=w;}
        if(!ok)break;
    }
    wc_close(dst);wc_close(in);
    void *handle=0;
    if(ok)handle=((wc_dlopen_t)(libjit+0x6120ULL))(RAM_PATH,2);
    (void)wc_unlinkat(RAM_PATH);
    /* Retain ANY successful load. A failed rollback must never leave callbacks
     * pointing to an unloaded stage. A cold boot releases the resident image. */
    return handle!=0;
}
__attribute__((visibility("hidden"))) void _init(void){
    olen=0;out[0]=0;
    u64 n=wc_read_text_file("/proc/self/maps",maps,sizeof(maps));
    if(!n || n==sizeof(maps)-1){say("readcheck 1 level 21\neuid 0\n== level 21\n!! maps missing or truncated; nothing is written\n== done, bytes written before this line: 0\n");save();return;}
    base=wc_find_map_entry(maps,0,"/appFw.so",0,0,0,0,0);
    u64 libjit=wc_find_map_entry(maps,0,"/libJiritsu.so",0,0,0,0,0);
    char self[256];self[0]=0;
    (void)wc_find_map_entry(maps,wc_cur_pc(),0,(u64)-1,self,sizeof(self),0,0);
    if(!base || !libjit || !self[0]){say("readcheck 1 level 21\neuid 0\n== level 21\n!! module maps missing; nothing is written\n== done, bytes written before this line: 0\n");save();return;}
    if(wc_ends_with(self,wc_strlen(self),"/libJit.so")){
        if(*(u64 *)(base+0x4755ad0ULL)!=base+0x3d24150ULL ||
           !wc_memeq((u8 *)(libjit+0x6120ULL),open_guard,16) || !copy_pin(self,libjit)){
            say("readcheck 1 level 21\neuid 0\n== level 21\n!! stage-1 guard/copy/load refused; inspect state before retry\n== done, bytes written before this line: 0\n");save();
        }
        return;
    }
    say("readcheck 1 level 21\neuid 0\n== level 21\n");
    {static const u8 sym_guard[16]={0x10,2,0,0xb0,0x11,0xe6,0x40,0xf9,0x10,0x22,7,0x91,0x20,2,0x1f,0xd6};
     if(!wc_memeq((void *)(libjit+0x5e00ULL),sym_guard,16)){say("!! dlsym identity guard mismatch; nothing is written\n== done\n");save();return;}}
    og_reset();
    extern u32 backend_prepare(u64,u64);
    if(!backend_prepare(base,libjit)){say("!! backend preparation refused; no imaging changes\n== done\n");save();return;}
    if(!og_bridge_build(base,libjit)){say("!! dummy menu preimage mismatch; nothing is written\n== done, bytes written before this line: 0\n");save();return;}
    extern u64 og_text_binding(u32);
    say("TEXT_BINDINGS:");for(u32 i=0;i<4;i++){say(" ");wc_buf_append_hex(out,sizeof(out),&olen,og_text_binding(i));}say("\n");
    u32 installed=og_bridge_publish(protect);
    if(installed==1)say("DONE: every site holds the target bytes; V12 guarded Open Gate test installed; imaging Off until selected\n== done, bytes written before this line: 80\n");
    else if(installed==0)say("!! install refused and rolled back; nothing is written\n== done, bytes written before this line: 0\n");
    else say("UNDO INCOMPLETE: keep resident module; stop and cold boot\n== done, bytes written before this line: 80\n");
    save();
}
