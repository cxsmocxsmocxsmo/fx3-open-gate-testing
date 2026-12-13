/* SPDX-License-Identifier: GPL-3.0-or-later
 * Guarded FX3 3.8K patch transaction. No OS/device operations in this module.
 * IO is supplied only in idle Photo mode; no foreign integration mutex or Movie hot expansion.
 * Tables: OpenGate Studio / ArcaneLantern, pinned FX3 7.02 designs.
 */
typedef unsigned char uint8_t;
typedef unsigned short uint16_t;
typedef unsigned int uint32_t;
typedef unsigned long long uint64_t;
#define API __attribute__((visibility("default")))
#include "og_sites.h"
#include "og_l5_records.h"
typedef uint32_t u32;
typedef uint64_t u64;
typedef uint8_t u8;
struct io {
    u32 (*read)(u32 domain,u32 address,u8 *dst,u32 count);
    u32 (*write)(u32 domain,u32 address,const u8 *src,u32 count);
};
static struct io ops;
static u8 saved[OG_SITE_COUNT][64],rec_saved[N_RECS][REC_BYTES];
static u32 rec_address[N_RECS],variant,prepared,before,attempted,rec_attempted,last_error;
extern u32 tx_checkpoint(u32,u64);
static u8 temp[64],touched[OG_SITE_COUNT],rec_touched[N_RECS],record[L5_REC];
struct diagnostic{u32 kind,domain,address,length,valid;u64 expected,actual;};
static struct diagnostic evidence[2];static u32 primary_error,rollback_error,recovery,rolling;
static u64 pack(const u8 *p,u32 n){u64 v=0;for(u32 i=0;i<n&&i<8;i++)v|=(u64)p[i]<<(i*8);return v;}
static u32 bad(u32 code,u32 kind,u32 domain,u32 address,const u8 *want,const u8 *have,u32 n,u32 valid){
 last_error=code;u32 *e=rolling?&rollback_error:&primary_error;
 if(!*e){*e=code;evidence[rolling]=(struct diagnostic){kind,domain,address,n,valid,want?pack(want,n):0,valid&&have?pack(have,n):0};}return 0;
}
API u64 tx_diag(u32 i){
 if(i<4)return i==0?primary_error:i==1?rollback_error:i==2?recovery:last_error;
 if(i>=18)return 0;u32 j=i>=11;const struct diagnostic *d=&evidence[j];switch((i-4)%7){case 0:return d->kind;case 1:return d->domain;case 2:return d->address;case 3:return d->length;case 4:return d->valid;case 5:return d->expected;default:return d->actual;}
}
static u32 enabled(u32 state,u32 group){return (state&(group==GRP_PB?2U:1U))!=0;}
static u32 eq(const u8 *a,const u8 *b,u32 n){for(u32 i=0;i<n;i++)if(a[i]!=b[i])return 0;return 1;}
static u32 le32(const u8 *p){return p[0]|(u32)p[1]<<8|(u32)p[2]<<16|(u32)p[3]<<24;}
static u32 cp_ptr(u32 p,u32 n){return !(p&3) && p>=L5_CP_LO && (u64)p+n<=L5_CP_HI;}
static u32 read_cp(u32 p,u8 *b,u32 n){return cp_ptr(p,n) && ops.read(DOM_CP,p,b,n);}
static u32 resolve(void){
    u8 b[24],ids[256];
    if(!read_cp(L5_IMAGER,b,4))return 0;u32 ctrl=le32(b);
    if(!cp_ptr(ctrl,L5_CTRL_DRVPARAM+4) || !read_cp(ctrl+L5_CTRL_DRVPARAM,b,4))return 0;
    u32 object=le32(b);if(!read_cp(object,b,24))return 0;
    u32 count=le32(b+4),list=le32(b+8),base=le32(b+16);
    if(!count || count>64 || !read_cp(list,ids,count*4) || !cp_ptr(base,L5_REC))return 0;
    for(u32 r=0;r<N_RECS;r++){
        u32 found=0;
        for(u32 i=0;i<count;i++)if(le32(ids+4*i)==rec_modes[r]){
            if(found++ || (u64)base+(u64)(i+1)*L5_REC>L5_CP_HI)return 0;
            rec_address[r]=base+i*L5_REC;
        }
        if(!found)return 0;
    }
    u32 fits=0;
    for(u32 v=0;v<REC_VARIANTS;v++){
        u32 match=1;
        for(u32 r=0;r<N_RECS && match;r++){
            for(u32 k=0;k<REC_BYTES;k++){
                u8 byte;
                if(!ops.read(DOM_CP,rec_address[r]+rec_offs[k],&byte,1))return 0;
                if(byte!=((before&1)?rec_new[r][v][k]:rec_stock[r][v][k])){match=0;break;}
            }
        }
        if(match){fits++;variant=v;}
    }
    return fits==1;
}
API u32 tx_error(void){return last_error;}
API u32 tx_site_count(void){return OG_SITE_COUNT;}
API const void *tx_sites(void){return OG_SITES;}
API const void *tx_guards(void){return OG_GUARDS;}
API const void *tx_pool(void){return OG_POOL;}
API u32 tx_guard_count(void){return OG_GUARD_COUNT;}
API const void *tx_rec_offsets(void){return rec_offs;}
API const void *tx_rec_stock(void){return rec_stock;}
API const void *tx_rec_new(void){return rec_new;}
API u32 tx_prepare(const struct io *io,u32 current){
    prepared=0;attempted=0;rec_attempted=0;last_error=0;primary_error=rollback_error=recovery=rolling=0;evidence[0]=(struct diagnostic){0};evidence[1]=(struct diagnostic){0};
    for(u32 i=0;i<OG_SITE_COUNT;i++)touched[i]=0;
    for(u32 i=0;i<N_RECS;i++)rec_touched[i]=0;
    if(!io || !io->read || !io->write || current>3)return 0;
    ops=*io;before=current;
    for(u32 i=0;i<OG_GUARD_COUNT;i++){
        const struct og_guard *g=&OG_GUARDS[i];
        u32 read=g->len<=64 && ops.read(g->dom,g->addr,temp,g->len);
        if(!read || !eq(temp,OG_POOL+g->off,g->len)){
            return bad(0x10000000U+i,read?2:1,g->dom,g->addr,OG_POOL+g->off,temp,g->len,read);
        }
    }
    for(u32 i=0;i<OG_SITE_COUNT;i++){
        const struct og_site *s=&OG_SITES[i];
        u32 read=s->len<=64 && ops.read(s->dom,s->addr,saved[i],s->len);
        if(!read ||
           !eq(saved[i],OG_POOL+(enabled(current,s->grp)?s->new_off:s->old_off),s->len)){
            return bad(0x20000000U+i,read?2:1,s->dom,s->addr,OG_POOL+(enabled(current,s->grp)?s->new_off:s->old_off),saved[i],s->len,read);
        }
    }
    if(!resolve())return bad(0x30000000U,5,DOM_CP,L5_IMAGER,0,0,0,0);
    for(u32 r=0;r<N_RECS;r++)for(u32 k=0;k<REC_BYTES;k++)rec_saved[r][k]=(before&1)?rec_new[r][variant][k]:rec_stock[r][variant][k];
    prepared=1;return 1;
}
static u32 verify(u32 target){
 for(u32 i=0;i<OG_SITE_COUNT;i++){
  const struct og_site *s=&OG_SITES[i];const u8 *want=OG_POOL+(enabled(target,s->grp)?s->new_off:s->old_off);
  u32 read=ops.read(s->dom,s->addr,temp,s->len);
  if(!read||!eq(temp,want,s->len))return bad(0x40000000U+i,read?2:1,s->dom,s->addr,want,temp,s->len,read);
 }
 for(u32 r=0;r<N_RECS;r++)for(u32 k=0;k<REC_BYTES;k++){
  u8 byte,want=(target&1)?rec_new[r][variant][k]:rec_stock[r][variant][k];u32 read=ops.read(DOM_CP,rec_address[r]+rec_offs[k],&byte,1);
  if(!read||byte!=want)return bad(0x50000000U+r*REC_BYTES+k,read?2:1,DOM_CP,rec_address[r]+rec_offs[k],&want,&byte,1,read);
 }
 return 1;
}
/* Restore only owned byte ranges. Unknown third-party bytes are not overwritten.
 * Failed writes count as attempted and are included in recovery. */
static u32 refused(u32,u32,u32,const u8 *,u32);
static u32 undo(void){
    u32 ok=1;rolling=1;
    (void)tx_checkpoint(0x580,before);
    for(u32 j=rec_attempted;j;j--){
        u32 r=j-1;if(!rec_touched[r])continue;
        if(!ops.read(DOM_CP,rec_address[r],record,L5_REC)){bad(0xe1000000U+r,1,DOM_CP,rec_address[r],0,0,L5_REC,0);ok=0;continue;}
        u32 owned=1,missing=0;for(u32 k=0;k<REC_BYTES;k++){u8 byte=record[rec_offs[k]];if(byte!=rec_stock[r][variant][k]&&byte!=rec_new[r][variant][k]){owned=0;missing=k;break;}}
        if(!owned){bad(0xe2000000U+r*REC_BYTES+missing,2,DOM_CP,rec_address[r]+rec_offs[missing],&rec_saved[r][missing],&record[rec_offs[missing]],1,1);ok=0;continue;}
        for(u32 k=0;k<REC_BYTES;k++)record[rec_offs[k]]=rec_saved[r][k];
        if(!ops.write(DOM_CP,rec_address[r],record,L5_REC)){refused(0xe3000000U+r,DOM_CP,rec_address[r],record,L5_REC);ok=0;}
    }
    for(u32 j=attempted;j;j--){
        if(!touched[j-1])continue;
        const struct og_site *s=&OG_SITES[j-1];
        if(!ops.read(s->dom,s->addr,temp,s->len)){bad(0xe4000000U+j-1,1,s->dom,s->addr,saved[j-1],0,s->len,0);ok=0;continue;}
        u32 own=1;
        for(u32 k=0;k<s->len;k++)if(temp[k]!=OG_POOL[s->old_off+k] && temp[k]!=OG_POOL[s->new_off+k])own=0;
        if(!own){bad(0xe5000000U+j-1,2,s->dom,s->addr,saved[j-1],temp,s->len,1);ok=0;continue;}
        if(!ops.write(s->dom,s->addr,saved[j-1],s->len)){refused(0xe6000000U+j-1,s->dom,s->addr,saved[j-1],s->len);ok=0;}
    }
    if(!verify(before))ok=0;
    recovery=ok?1:2;rolling=0;last_error=primary_error;return ok;
}
static u32 aborted(void){if(!primary_error)bad(last_error,4,0,0,0,0,0,0);return undo()?0:2;}
static u32 refused(u32 code,u32 domain,u32 address,const u8 *want,u32 n){
 u8 have[8];u32 take=n>8?8:n,read=ops.read(domain,address,have,take);return bad(code,3,domain,address,want,have,n,read);
}
static u32 record_check(u32 r){
 if(!ops.read(DOM_CP,rec_address[r],record,L5_REC))return bad(0x90000000U+r,1,DOM_CP,rec_address[r],0,0,L5_REC,0);
 for(u32 k=0;k<REC_BYTES;k++)if(record[rec_offs[k]]!=rec_saved[r][k])return bad(0x90000000U+r*REC_BYTES+k,2,DOM_CP,rec_address[r]+rec_offs[k],&rec_saved[r][k],&record[rec_offs[k]],1,1);
 return 1;
}
/* 1=target verified; 0=failed and prior profile verified; 2=unknown recovery.
 * Does not publish menu state or claim that native encoder setup succeeded. */
API u32 tx_apply(u32 target){
    if(!prepared || target>3 || target==before){last_error=0x60000000U;return 0;}
    prepared=0;
    if(!tx_checkpoint(0x500,target))return bad(0xb0000000U,4,0,0,0,0,0,0);
    for(u32 r=0;r<N_RECS;r++)if(!record_check(r))return aborted();
    for(u32 i=0;i<OG_SITE_COUNT;i++){
        if((i%64)==0&&!tx_checkpoint(0x510,i)){last_error=0xb1000000U+i;return aborted();}
        const struct og_site *s=&OG_SITES[i];
        u32 read=ops.read(s->dom,s->addr,temp,s->len);if(!read || !eq(temp,saved[i],s->len)){
            bad(0x70000000U+i,read?2:1,s->dom,s->addr,saved[i],temp,s->len,read);return aborted();
        }
        attempted=i+1;
        const u8 *want=OG_POOL+(enabled(target,s->grp)?s->new_off:s->old_off);
        if(eq(want,saved[i],s->len))continue;
        touched[i]=1;
        if(!ops.write(s->dom,s->addr,want,s->len)){
            refused(0x80000000U+i,s->dom,s->addr,want,s->len);return aborted();
        }
        u32 matched=ops.read(s->dom,s->addr,temp,s->len);
        if(!matched||!eq(temp,want,s->len)){bad(0xc0000000U+i,matched?2:1,s->dom,s->addr,want,temp,s->len,matched);return aborted();}
    }
    for(u32 r=0;r<N_RECS;r++){
        if(!tx_checkpoint(0x520,r)){last_error=0xb2000000U+r;return aborted();}
        if(!record_check(r))return aborted();
        u32 change=0;for(u32 k=0;k<REC_BYTES;k++){u8 want=(target&1)?rec_new[r][variant][k]:rec_stock[r][variant][k];if(want!=record[rec_offs[k]])change=1;record[rec_offs[k]]=want;}
        rec_attempted=r+1;if(!change)continue;rec_touched[r]=1;
        if(!ops.write(DOM_CP,rec_address[r],record,L5_REC)){refused(0xa0000000U+r,DOM_CP,rec_address[r],record,L5_REC);return aborted();}
        u8 check[L5_REC];u32 read=ops.read(DOM_CP,rec_address[r],check,L5_REC);
        if(!read){bad(0xd0000000U+r,1,DOM_CP,rec_address[r],0,0,L5_REC,0);return aborted();}
        for(u32 k=0;k<REC_BYTES;k++)if(check[rec_offs[k]]!=record[rec_offs[k]]){bad(0xd0000000U+r*REC_BYTES+k,2,DOM_CP,rec_address[r]+rec_offs[k],&record[rec_offs[k]],&check[rec_offs[k]],1,1);return aborted();}
    }
    if(!verify(target))return aborted();
    return 1;
}

API u32 tx_verify_current(u32 target){return target<=3 && verify(target);}
API u32 tx_rollback(void){if(!primary_error)primary_error=last_error;return undo();}
