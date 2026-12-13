#include "ram_util.h"
static char maps[131072],out[65536];static u64 olen;
static void say(const char *s){wc_buf_append_str(out,sizeof(out),&olen,s);}
static void save(void){i64 fd=wc_openat("/tmp_wbshd/readcheck_result.txt",WC_O_WRONLY|WC_O_CREAT|WC_O_TRUNC,0644);if(fd>=0){(void)wc_write(fd,out,olen);wc_close(fd);}}
static const u8 open_guard[16]={0x10,2,0,0x90,0x11,0xae,0x41,0xf9,0x10,0x62,0x0d,0x91,0x20,2,0x1f,0xd6};
static const u8 sym_guard[16]={0x10,2,0,0xb0,0x11,0xe6,0x40,0xf9,0x10,0x22,7,0x91,0x20,2,0x1f,0xd6};
API int JNI_OnLoad(void *vm,void *reserved){(void)vm;(void)reserved;return 0x00010006;}
__attribute__((visibility("hidden"))) void _init(void){
    olen=0;say("readcheck 1 level 22\neuid 0\n== level 22\n");
    u64 n=wc_read_text_file("/proc/self/maps",maps,sizeof(maps));
    if(!n || n==sizeof(maps)-1){say("!! maps missing or truncated; nothing is written\n");goto done;}
    u64 app=wc_find_map_entry(maps,0,"/appFw.so",0,0,0,0,0);
    u64 jit=wc_find_map_entry(maps,0,"/libJiritsu.so",0,0,0,0,0);
    if(!app || !jit || !wc_memeq((u8 *)(jit+0x6120ULL),open_guard,16) ||
       !wc_memeq((u8 *)(jit+0x5e00ULL),sym_guard,16)){
        say("!! library identity guard mismatch; nothing is written\n");goto done;
    }
    void *h=((wc_dlopen_t)(jit+0x6120ULL))("/tmp_wbshd/fx3_guarded_og_v12.so",6);
    if(!h){
        say("!! resident module unavailable; complete cleanup cannot be established; nothing is written; cold boot\n");
        goto done;
    }
    wc_dlsym_t ds=(wc_dlsym_t)(jit+0x5e00ULL);
    u32 (*restore)(void)=(u32 (*)(void))ds(h,"fx3_dummy_restore");
    u32 (*report)(char *,u32)=(u32 (*)(char *,u32))ds(h,"fx3_toggle_report");
    if(!restore || !report){say("!! resident API missing; nothing is written\n");goto done;}
    u32 result=0; /* Collect only: cold boot clears all volatile hooks/profile bytes. */
    (void)restore;
    u32 (*stats)(u32)=(u32 (*)(u32))ds(h,"og_text_stat");
    u64 (*detail)(u32,u32)=(u64 (*)(u32,u32))ds(h,"og_hook_detail");
    if(stats){say("TEXT_STATS:");for(u32 i=0;i<5;i++){say(" ");wc_buf_append_hex(out,sizeof(out),&olen,stats(i));}say("\nUI_STATE:");for(u32 i=5;i<8;i++){say(" ");wc_buf_append_hex(out,sizeof(out),&olen,stats(i));}say("\n");}
    if(detail){for(u32 i=0;i<10;i++){say("HOOK_DETAIL:");for(u32 j=0;j<4;j++){say(" ");wc_buf_append_hex(out,sizeof(out),&olen,detail(i,j));}say("\n");}}

    u64 (*diagnostic)(u32)=(u64 (*)(u32))ds(h,"tx_diag");
    u64 (*gate)(u32)=(u64 (*)(u32))ds(h,"backend_guard_diag");
    const char *dn[]={"TX_PRIMARY","TX_ROLLBACK","TX_RECOVERY","TX_LAST","TX_KIND","TX_DOMAIN","TX_ADDRESS","TX_LENGTH","TX_VALID","TX_EXPECTED","TX_ACTUAL","RB_KIND","RB_DOMAIN","RB_ADDRESS","RB_LENGTH","RB_VALID","RB_EXPECTED","RB_ACTUAL"};
    if(diagnostic)for(u32 i=0;i<18;i++){say(dn[i]);say("=");wc_buf_append_hex(out,sizeof(out),&olen,diagnostic(i));say("\n");}
    if(gate)for(u32 i=0;i<11;i++){say("GUARD_DETAIL:");wc_buf_append_hex(out,sizeof(out),&olen,i);say(" ");wc_buf_append_hex(out,sizeof(out),&olen,gate(i));say("\n");}
    u64 (*event_phase)(u32)=(u64 (*)(u32))ds(h,"backend_event_phase");
    if(event_phase)for(u32 i=0;i<32;i++){u64 v=event_phase(i);if(!v)break;say("EVENT_PHASE:");wc_buf_append_hex(out,sizeof(out),&olen,i+1);say(" ");wc_buf_append_hex(out,sizeof(out),&olen,v);say("\n");}
    {u32 count=report(out+olen,(u32)(sizeof(out)-olen));olen+=count;}
    if(result==1)say("DONE: every site holds the target bytes; toggle Off; playback support removed; original callbacks restored\n");
    else if(result==0 && stats && stats(7)!=0 && (stats(7)&~6U)==0)
        say("COLD_BOOT_REQUIRED: private UI ID remains; hooks/profile bytes retained; collection only\n");
    else if(result==0)say("COLD_BOOT_REQUIRED: collection only; all volatile hooks/profile bytes retained\n");
    else say("UNDO INCOMPLETE: keep resident image; stop and cold boot\n");
done:
    say("== done\n");save();
    /* Retain module references. Never unload a possibly referenced callback. */
}
