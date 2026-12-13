/* Private native-UI bridge construction. This module does not publish hooks.
 * Installation requires a separately validated resident loader/restore pair.
 */
#include "dummy_menu.h"
typedef unsigned char u8;
#define ROOT_GROUP 0x1f40U
#define GROUP_BASE 0x1f50U
#define KEY_BASE 0x2000U
#define VT_SLOTS 295U
extern u32 og_build_descriptors(u64);
extern const void *og_parent_descriptor(void);
extern const void *og_group_descriptor(u32);
extern const void *og_row_descriptor(u32);
extern u32 og_row_group(u32);
extern const char *og_rid_string(u32);
static u8 menu[0xd988] __attribute__((aligned(16)));
static u64 accessor[VT_SLOTS+2] __attribute__((aligned(16)));
static u64 original[VT_SLOTS];
struct hook { u64 offset,before,after; };
static struct hook plan[10];
extern const void *backend_hooks(void);
extern u32 backend_can_restore(void),backend_can_change(void),backend_can_action(u32);
static u64 app_base;
static void (*set_rid)(void *,u32);
static void (*set_cstr)(void *,const char *);
static u64 (*stock_confirm)(u64,u64);
static void cp(u8 *d,const u8 *s,u32 n){for(u32 i=0;i<n;i++)d[i]=s[i];}
static u32 group(u32 k){return k>=GROUP_BASE && k<GROUP_BASE+OG_ROWS;}
static u32 own(u32 k){return k==ROOT_GROUP || group(k) || og_row_descriptor(k)!=0;}
static const void *group_hook(void *self,u32 k){
    const void *p=og_group_descriptor(k);
    return p?p:((const void *(*)(void *,u32))original[2])(self,k);
}
static const void *row_hook(void *self,u32 k){
    const void *p=og_row_descriptor(k);
    return p?p:((const void *(*)(void *,u32))original[189])(self,k);
}
static const void *ns_hook(void *self,u32 k){
    if(k==ROOT_GROUP)return og_parent_descriptor();
    if(own(k))return 0;
    return ((const void *(*)(void *,u32))original[192])(self,k);
}
static u32 key_value_hook(void *self,u32 k){
    if(og_row_descriptor(k))return (k-KEY_BASE)%8;
    return ((u32 (*)(void *,u32))original[4])(self,k);
}
static u32 key_group_hook(void *self,u32 k){
    u32 gid=og_row_group(k);
    return gid?gid:((u32 (*)(void *,u32))original[84])(self,k);
}
static u32 row_visible_hook(void *self,u32 k){
    return own(k)?1:((u32 (*)(void *,u32))original[49])(self,k);
}
static u32 group_enabled_hook(void *self,u32 k){
    if(og_row_descriptor(k))return 1;
    if(k==ROOT_GROUP)return 1;if(group(k)){u32 row=k-GROUP_BASE;return row==0?backend_can_change():row==3?backend_can_action(row):1;}
    return ((u32 (*)(void *,u32))original[52])(self,k);
}
static u32 text_stats[4],last_text_rid;
API u32 og_bridge_restore_reason(void);
API u32 og_text_stat(u32 index){
    if(index<4)return __atomic_load_n(&text_stats[index],__ATOMIC_ACQUIRE);
    if(index==4)return last_text_rid;
    if(index==5)return *(volatile u32 *)(app_base+0x822d3d0ULL);
    if(index==6)return *(volatile u32 *)(app_base+0x822d400ULL);
    return og_bridge_restore_reason();
}
static void text_hook(void *sprite,u32 rid){
    __atomic_add_fetch(&text_stats[0],1,__ATOMIC_RELAXED);
    const char *s=og_rid_string(rid);
    if(s){__atomic_add_fetch(&text_stats[1],1,__ATOMIC_RELAXED);last_text_rid=rid;set_cstr(sprite,s);}else set_rid(sprite,rid);
}
/* Capture incoming callee-saved x19 before a C prologue can reuse it.
 * Only the firmware-guarded cached-text callsite has this owner layout. */
__attribute__((used,noinline)) static void cstr_route(void *sprite,const char *text,u64 owner,u64 caller){
    __atomic_add_fetch(&text_stats[2],1,__ATOMIC_RELAXED);
    if(caller==app_base+0x1778304ULL && owner){
        u32 rid=*(volatile u32 *)(owner+0x1e8);
        const char *s=og_rid_string(rid);
        if(s){text=s;last_text_rid=rid;__atomic_add_fetch(&text_stats[3],1,__ATOMIC_RELAXED);}
    }
    set_cstr(sprite,text);
}
__attribute__((naked)) static void cstr_entry(void){
    __asm__ volatile("mov x2, x19\nmov x3, x30\nb cstr_route");
}
/* The stock confirm route indexes Sony's fixed group table after closing.
 * Private IDs must never enter that route. Commit them privately, then invoke
 * only Sony's screen-manager close operation. Stock pickers still chain.
 */
extern void backend_menu_attempt(u32,u32,u32,u32);
static u64 confirm_hook(u64 ctrl,u64 event){
    u32 gid=*(volatile u32 *)(app_base+0x822d400ULL);
    u32 key=*(volatile u32 *)(app_base+0x822d40cULL);
    if(group(gid)){
        u32 row=gid-GROUP_BASE;
        if(!ctrl || og_row_group(key)!=gid)return 1;
        u32 attempt=og_begin(row);if(attempt!=OG_OK){backend_menu_attempt(row,(key-KEY_BASE)%8,1,attempt);return 1;}
        if(og_choose((key-KEY_BASE)%8)!=OG_OK){og_back();return 1;}
        attempt=og_commit();if(attempt!=OG_OK){backend_menu_attempt(row,(key-KEY_BASE)%8,2,attempt);og_back();return 1;}
        ((void (*)(u64))(app_base+0x247a608ULL))(ctrl);
        return 1;
    }
    if(gid==ROOT_GROUP || (key>=KEY_BASE && key<KEY_BASE+OG_ROWS*8))return 1;
    return stock_confirm(ctrl,event);
}
API u32 og_bridge_hook_count(void){return 10;}
API const struct hook *og_bridge_plan(void){return plan;}
API u64 og_bridge_accessor(void){return (u64)(accessor+2);}
static u64 bindings[4];
API u64 og_text_binding(u32 i){return i<4?bindings[i]:0;}
API u64 og_hook_detail(u32 i,u32 part){if(i>=10)return 0;if(part==0)return plan[i].offset;if(part==1)return plan[i].before;if(part==2)return plan[i].after;return *(volatile u64 *)(app_base+plan[i].offset);}
API u32 og_bridge_build(u64 base,u64 jit){
    if(!base || (base&4095))return 0;
    if(*(u64 *)(base+0x4755ad0ULL)!=base+0x3d24150ULL ||
       *(u64 *)(base+0x4708c70ULL)!=base+0x4316878ULL ||
       *(u64 *)(base+0x47c63c8ULL)!=base+0x247a690ULL)return 0;
    const u8 *grp=(const u8 *)(base+0x3d30398ULL);
    if(*(const u32 *)grp!=0x2f || *(const u32 *)(grp+4)!=0x020061c4 ||
       *(const u32 *)(grp+8)!=12)return 0;
    const u64 *empty=(const u64 *)(base+0x3d304c8ULL);
    if(empty[0] || empty[1] || empty[2])return 0;
    const u64 *vt=(const u64 *)(base+0x4316888ULL);
    if(vt[2]!=base+0x1dbd2ecULL || vt[4]!=base+0x1dbe440ULL ||
       vt[49]!=base+0x1dc78a0ULL || vt[52]!=base+0x1dc78b8ULL ||
       vt[84]!=base+0x1dc62c0ULL || vt[189]!=base+0x1dbd320ULL ||
       vt[192]!=base+0x1dbd2ccULL)return 0;
    u64 rid=*(u64 *)(base+0x47ccd40ULL),cstr=*(u64 *)(base+0x47cc010ULL);
    if(!rid || (rid&3) || !cstr || (cstr&3))return 0;
    /* JUMP_SLOT values can still point to appFw PLT0. Never call those saved
     * values as ordinary function pointers: x16 would name the wrong slot.
     * Resolve native implementations by symbol, before publishing any hook. */
    if(!jit || (jit&4095))return 0;
    typedef void *(*resolve_fn)(void *,const char *);
    resolve_fn resolve=(resolve_fn)(jit+0x5e00ULL);
    u64 native_rid=(u64)resolve(0,"_ZN2ux6gfxeng10TextSprite9setStringEj");
    u64 native_cstr=(u64)resolve(0,"_ZN2ux6gfxeng10TextSprite9setStringEPKc");
    if(!native_rid || !native_cstr || (native_rid&3) || (native_cstr&3) ||
       (native_rid>=base+0x15918c0ULL && native_rid<base+0x1594680ULL) ||
       (native_cstr>=base+0x15918c0ULL && native_cstr<base+0x1594680ULL))return 0;
    bindings[0]=rid;bindings[1]=native_rid;bindings[2]=cstr;bindings[3]=native_cstr;
    rid=*(volatile u64 *)(base+0x47ccd40ULL);cstr=*(volatile u64 *)(base+0x47cc010ULL);
    if(!rid || !cstr || (rid&3) || (cstr&3))return 0;

    {static const u8 expected[32]={0x61,0xfa,0x40,0xf9,0xa1,0x0a,0x00,0xb5,0xe0,0x03,0x13,0xaa,0xd2,0xfd,0xff,0x97,0xe1,0x03,0x00,0x2a,0xe0,0x03,0x14,0xaa,0x69,0x6c,0xf8,0x97,0xe0,0x03,0x14,0xaa};for(u32 i=0;i<32;i++)if(*(const u8 *)(base+0x17781a4ULL+i)!=expected[i])return 0;}
    {static const u8 expected[12]={0xe0,0x03,0x14,0xaa,0x80,0x65,0xf8,0x97,0xaf,0xff,0xff,0x17};for(u32 i=0;i<12;i++)if(*(const u8 *)(base+0x17782fcULL+i)!=expected[i])return 0;}
    if(!og_build_descriptors(base))return 0;
    stock_confirm=(u64 (*)(u64,u64))(base+0x247a690ULL);
    app_base=base;set_rid=(void (*)(void *,u32))native_rid;set_cstr=(void (*)(void *,const char *))native_cstr;
    cp(menu,(const u8 *)(base+0x3d24150ULL),sizeof(menu));
    cp((u8 *)accessor,(const u8 *)(base+0x4316878ULL),sizeof(accessor));
    for(u32 i=0;i<VT_SLOTS;i++)original[i]=accessor[i+2];
    accessor[2+2]=(u64)group_hook;accessor[4+2]=(u64)key_value_hook;
    accessor[49+2]=(u64)row_visible_hook;accessor[52+2]=(u64)group_enabled_hook;
    accessor[84+2]=(u64)key_group_hook;accessor[189+2]=(u64)row_hook;
    accessor[192+2]=(u64)ns_hook;
    *(u32 *)(menu+0xc248+8)=13;
    u64 *slot=(u64 *)(menu+0xc378);
    slot[0]=ROOT_GROUP;slot[1]=0;slot[2]=(u64)og_parent_descriptor();
    plan[0]=(struct hook){0x47ccd40ULL,rid,(u64)text_hook};
    plan[1]=(struct hook){0x47cc010ULL,cstr,(u64)cstr_entry};
    plan[2]=(struct hook){0x4708c70ULL,base+0x4316878ULL,(u64)accessor};
    plan[3]=(struct hook){0x47c63c8ULL,base+0x247a690ULL,(u64)confirm_hook};
    const struct hook *extra=backend_hooks();
    for(u32 i=0;i<5;i++)plan[4+i]=extra[i];
    plan[9]=(struct hook){0x4755ad0ULL,base+0x3d24150ULL,(u64)menu};
    return 1;
}
/* Read-only gate for a later restore: exact installed pointers, no dummy page active.
 * The resident allocation must stay pinned even after pointer restoration.
 */
API u32 og_bridge_restore_ready(void){
    return og_bridge_restore_reason()==0;
}
API u32 og_bridge_restore_reason(void){
    if(!app_base)return 16;
    u32 reason=(og_can_restore() && backend_can_restore())?0:1;
    u32 current=*(u32 *)(app_base+0x822d3d0ULL);
    u32 selected=*(u32 *)(app_base+0x822d400ULL);
    if(own(current))reason|=2;
    if(own(selected))reason|=4;
    for(u32 i=0;i<10;i++)if(*(u64 *)(app_base+plan[i].offset)!=plan[i].after)reason|=8;
    return reason;
}

typedef u32 (*protect_fn)(u64 address,u32 writable);
static u64 live(u32 i){return *(volatile u64 *)(app_base+plan[i].offset);}
static u32 change(u32 i,u64 before,u64 after,protect_fn protect){
    u64 address=app_base+plan[i].offset;
    if(live(i)!=before || !protect(address,1))return 0;
    if(live(i)!=before){(void)protect(address,0);return 0;}
    __atomic_store_n((u64 *)address,after,__ATOMIC_RELEASE);
    u32 ok=live(i)==after;
    if(!protect(address,0))ok=0;
    return ok;
}
/* 0=not installed/clean rollback, 1=installed, 2=partial; keep module pinned.
 * Menu pointer is published last, after descriptor and text dependencies.
 */
API u32 og_bridge_publish(protect_fn protect){
    if(!app_base || !protect)return 0;
    for(u32 i=0;i<10;i++)if(live(i)!=plan[i].before)return 0;
    for(u32 i=0;i<10;i++){
        if(change(i,plan[i].before,plan[i].after,protect))continue;
        u32 clean=1;
        for(int j=(int)i;j>=0;j--){
            if(live((u32)j)==plan[j].after &&
               !change((u32)j,plan[j].after,plan[j].before,protect))clean=0;
            if(live((u32)j)!=plan[j].before)clean=0;
        }
        return clean?0:2;
    }
    return 1;
}
/* Exact reverse order; refuse while a dummy page is selected. The caller
 * deliberately retains the resident module even after a successful restore.
 */
API u32 og_bridge_restore(protect_fn protect){
    if(!protect || !og_bridge_restore_ready())return 0;
    for(int i=9;i>=0;i--)if(!change((u32)i,plan[i].after,plan[i].before,protect))return 2;
    return 1;
}
