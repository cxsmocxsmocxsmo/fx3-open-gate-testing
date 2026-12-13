/* Read-only CP 4K-output capacity gate. Layout/offset provenance: pinned
 * SonyHax FX3 7.02 DMM inspection, commit22b8c7edde0cf4f7460a3585b3b75bdd59a02dc2.
 * This measures known CP output allocations, not every native pipeline object. */
#include "ram_util.h"
struct read_ops{u32 (*read)(u32,u32,u8 *,u32);u32 (*write)(u32,u32,const u8 *,u32);};
#define UNIT_COUNT 0x580U
#define UNIT_BYTES 0x50U
#define POOL_BYTES (UNIT_COUNT*UNIT_BYTES)
#define NEED_BYTES 12288000U
static u8 first_pool[POOL_BYTES],second_pool[POOL_BYTES],first_layout[180],second_layout[180];
static u32 status,error,pool_address,matches,live,min_bytes,snapshots,sample_count;
struct sample{u32 index,size,parent,live;};static struct sample samples[16];
static u32 word(const u8 *p){return p[0]|(u32)p[1]<<8|(u32)p[2]<<16|(u32)p[3]<<24;}
static u32 fail(u32 e){error=e;status=3;return 0;}
static u32 read_cp(const struct read_ops *ops,u32 a,u8 *p,u32 n){return a>=0x108000U&&(u64)a+n<=0x10000000ULL&&ops->read(0,a,p,n);}
static u32 is_live(const u8 *pool,u32 parent){
 if(parent>=pool_address&&(u64)parent<((u64)pool_address+POOL_BYTES)&&!((parent-pool_address)%UNIT_BYTES))return (pool[parent-pool_address+2]&1)!=0;
 return 1; /* Unknown/root parent is treated as live, never as free. */
}
API void resource_reset(void){status=error=pool_address=matches=live=min_bytes=snapshots=sample_count=0;}
API u32 resource_error(void){return error;}
API u32 resource_status(void){return status;}
API u64 resource_summary(void){return ((u64)matches<<32)|min_bytes;}
API u32 resource_check(const void *table,u32 second){
 const struct read_ops *ops=table;u8 ptr[4];if(!ops||!ops->read||second>1)return fail(0xda01);
 if(!read_cp(ops,0x13f8b30,ptr,4))return fail(0xda01);u32 base=word(ptr);
 if((base&3)||base<0x108000U||(u64)base+POOL_BYTES>0x10000000ULL)return fail(0xda02);
 if(second&&base!=pool_address)return fail(0xda05);if(!second)pool_address=base;
 u8 *pool=second?second_pool:first_pool,*layout=second?second_layout:first_layout;
 if(!read_cp(ops,0x1f82a58,layout,180))return fail(0xda01);
 for(u32 i=0;i<8;i++){const u8 *r=layout+i*20;if(word(r+4)!=7||word(r+8)!=0x3f1||word(r+12)!=0xca8000)return fail(0xda03);}
 if(word(layout+8*20+4)!=4||word(layout+8*20+8)!=0xffffffffU)return fail(0xda03);
 for(u32 at=0;at<POOL_BYTES;){u32 n=POOL_BYTES-at;if(n>3200)n=3200;if(!read_cp(ops,base+at,pool+at,n))return fail(0xda01);at+=n;}
 if(!read_cp(ops,0x13f8b30,ptr,4)||word(ptr)!=base)return fail(0xda05);
 if(second&&!wc_memeq(first_layout,second_layout,180))return fail(0xda05);
 matches=live=sample_count=0;min_bytes=0xffffffffU;
 for(u32 i=0;i<UNIT_COUNT;i++){
  const u8 *r=pool+i*UNIT_BYTES,*old=first_pool+i*UNIT_BYTES;u32 key=word(r+0x24),size=word(r+0x14),parent=word(r+0x20);
  if(second&&(key==0x3f1||word(old+0x24)==0x3f1)){
   if(key!=word(old+0x24)||size!=word(old+0x14)||parent!=word(old+0x20))return fail(0xda05);
  }
  if(key!=0x3f1||!size)continue;u32 active=is_live(pool,parent);matches++;live+=active;if(size<min_bytes)min_bytes=size;
  if(sample_count<16)samples[sample_count++]=(struct sample){i,size,parent,active};
  /* Check all nonzero output units, including inactive cached allocations. */
  if(size<NEED_BYTES)return fail(0xda04);
 }
 if(!matches)min_bytes=0;snapshots=second?2:1;status=second?2:1;return 1;
}
API u32 resource_report(char *out,u32 cap){
 u64 n=0;const char *names[]={"RESOURCE_STATUS","RESOURCE_ERROR","RESOURCE_POOL","RESOURCE_MATCHES","RESOURCE_LIVE","RESOURCE_MIN_BYTES","RESOURCE_NEEDED_BYTES","RESOURCE_SNAPSHOTS","RESOURCE_SAMPLES"};u32 values[]={status,error,pool_address,matches,live,min_bytes,NEED_BYTES,snapshots,sample_count};
 for(u32 i=0;i<9;i++){wc_buf_append_str(out,cap,&n,names[i]);wc_buf_append_str(out,cap,&n,"=");wc_buf_append_hex(out,cap,&n,values[i]);wc_buf_append_str(out,cap,&n,"\n");}
 for(u32 i=0;i<sample_count;i++){wc_buf_append_str(out,cap,&n,"RESOURCE_UNIT:");const u32 *r=(const u32 *)&samples[i];for(u32 j=0;j<4;j++){wc_buf_append_str(out,cap,&n," ");wc_buf_append_hex(out,cap,&n,r[j]);}wc_buf_append_str(out,cap,&n,"\n");}return (u32)n;
}
