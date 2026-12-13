/* FX3-specific descriptor draft, derived from stock 7.02 accessors.
 * Builds private buffers only. No GOT, menu table, tree or camera PID is changed.
 */
#include "dummy_menu.h"
#define GROUP_BASE 0x1f50U
#define ROOT_GROUP 0x1f40U
#define KEY_BASE 0x2000U
#define RID_ROOT 0x02ffef00U
#define RID_ROW 0x02ffef10U
#define RID_CHOICE 0x02ffef40U
#define RID_HELP 0x02ffef80U
#define RID_EMPTY 0x02ffefffU
#define GROUP_SIZE 0xa0U
#define ROW_SIZE 0x98U
#define NS_SIZE 0x50U
typedef unsigned char u8;
static u8 parent[NS_SIZE+OG_ROWS*16] __attribute__((aligned(16)));
static u8 groups[OG_ROWS][GROUP_SIZE] __attribute__((aligned(16)));
static u8 rows[OG_ROWS][3][ROW_SIZE] __attribute__((aligned(16)));
static u32 built;
static void cp(u8 *d,const u8 *s,u32 n){for(u32 i=0;i<n;i++)d[i]=s[i];}
static void w32(u8 *p,u32 off,u32 value){*(u32 *)(p+off)=value;}
static void w64(u8 *p,u32 off,u64 value){*(u64 *)(p+off)=value;}
static u32 visible(void){return 1;}
static u32 get(u32 row){return og_current_value(row);}
static void set(u32 row,u32 value){
    if(og_begin(row)!=OG_OK)return;
    if(og_choose(value)!=OG_OK){og_back();return;}
    if(og_commit()!=OG_OK)og_back();
}
#define CB(N) static u32 get##N(void){return get(N);} static void set##N(u32 v){set(N,v);}
CB(0) CB(1) CB(2) CB(3) CB(4)
static u32 (*const getters[OG_ROWS])(void)={get0,get1,get2,get3,get4};
static void (*const setters[OG_ROWS])(u32)={set0,set1,set2,set3,set4};

API u32 og_build_descriptors(u64 appfw){
    if(!appfw || (appfw&4095))return 0;
    /* Verified file-backed templates: native generic list and option picker. */
    cp(parent,(const u8 *)(appfw+0x436ce90ULL),NS_SIZE);
    w32(parent,0,RID_ROOT);w32(parent,4,RID_ROOT);w32(parent,0xc,0x276);
    w64(parent,0x20,(u64)visible);w64(parent,0x28,0);
    w32(parent,0x44,OG_ROWS);
    for(u32 r=0;r<OG_ROWS;r++){
        u8 *g=groups[r];
        cp(g,(const u8 *)(appfw+0x4317c98ULL),GROUP_SIZE);
        w32(g,0,RID_ROW+r);w32(g,0xc,RID_HELP);
        w32(g,0x20,0x289);w32(g,0x34,og_count(r));
        w64(g,0x38,(u64)rows[r]);
        /* Sony visibility mask: one byte for each of nine UI modes. */
        for(u32 mode=0;mode<9;mode++)g[0x2b+mode]=1;
        for(u32 off=0x50;off<GROUP_SIZE;off+=8)w64(g,off,0);
        /* +0x9c is a context selector, not a pointer. 0x4ba means any context. */
        w32(g,0x98,0x1e71);
        w32(g,0x44,0x1520);w32(g,0x9c,0x4ba);
        w64(g,0x50,(u64)visible);w64(g,0x58,(u64)getters[r]);w64(g,0x60,(u64)setters[r]);
        for(u32 c=0;c<og_count(r);c++){
            u8 *v=rows[r][c];
            cp(v,(const u8 *)(appfw+0x43d5f50ULL),ROW_SIZE);
            w32(v,0,KEY_BASE+r*8+c);w32(v,4,RID_CHOICE+r*8+c);
            w32(v,0xc,RID_HELP);w32(v,0x40,c);
            for(u32 mode=0;mode<9;mode++)v[0x1b+mode]=1;
            w64(v,0x38,(u64)visible);
            for(u32 off=0x50;off<ROW_SIZE;off+=8)w64(v,off,0);
            w32(v,0x44,0x1520);w32(v,0x88,0x1e71);
        }
        u8 *slot=parent+NS_SIZE+r*16;
        w32(slot,0,GROUP_BASE+r);w32(slot,4,0);w64(slot,8,(u64)g);
    }
    built=1;return 1;
}
API const void *og_parent_descriptor(void){return built?parent:0;}
API const void *og_group_descriptor(u32 gid){
    return built && gid>=GROUP_BASE && gid<GROUP_BASE+OG_ROWS?groups[gid-GROUP_BASE]:0;
}
API const void *og_row_descriptor(u32 key){
    if(!built || key<KEY_BASE)return 0;
    u32 row=(key-KEY_BASE)/8,choice=(key-KEY_BASE)%8;
    return row<OG_ROWS && choice<og_count(row)?rows[row][choice]:0;
}
API u32 og_row_group(u32 key){
    return og_row_descriptor(key)?GROUP_BASE+(key-KEY_BASE)/8:0;
}
API const char *og_rid_string(u32 rid){
    if(rid==RID_ROOT)return "Open Gate Guarded V12";
    if(rid==RID_HELP)return "Dummy menu only. Camera recording settings are unchanged.";
    if(rid==RID_EMPTY)return "";
    if(rid>=RID_ROW && rid<RID_ROW+OG_ROWS)return og_row_label(rid-RID_ROW);
    if(rid>=RID_CHOICE && rid<RID_CHOICE+OG_ROWS*8){
        u32 row=(rid-RID_CHOICE)/8,choice=(rid-RID_CHOICE)%8;
        return choice<og_count(row)?og_choice_label(row,choice):0;
    }
    return 0;
}
