/* SPDX-License-Identifier: GPL-3.0-or-later
 * Volatile IO only. DMA writes are bounded by the transaction's pinned sites.
 * AV code alias/cache handling follows OpenGate Studio common/opengated.c.
 */
#include "ram_util.h"
extern u32 io_checkpoint(u32,u64),io_write_allowed(void);
static u32 reads;
struct tx_io {u32 (*read)(u32,u32,u8 *,u32);u32 (*write)(u32,u32,const u8 *,u32);};
static u64 (*alloc_dma)(u32,u32 *);
static u64 (*free_dma)(u32);
static u32 (*dma)(u32,u64,u64,u32);
static u64 mpr,phys,map_len,map_base;
static u32 handle,held;
static i64 fd=-1,fd_sync=-1;
static volatile u8 *buffer;
static char maps[131072];
static i64 mmap6(u64 address,u64 length,u32 prot,u32 flags,i64 file,u64 offset){
    register u64 x0 __asm__("x0")=address,x1 __asm__("x1")=length,x2 __asm__("x2")=prot;
    register u64 x3 __asm__("x3")=flags,x4 __asm__("x4")=(u64)file,x5 __asm__("x5")=offset,x8 __asm__("x8")=222;
    __asm__ volatile("svc #0":"+r"(x0):"r"(x1),"r"(x2),"r"(x3),"r"(x4),"r"(x5),"r"(x8):"memory");return (i64)x0;
}
static void unmap(u64 p,u64 n){(void)wc_syscall3(215,(i64)p,(i64)n,0);}
static void barrier(void){__asm__ volatile("dsb sy":::"memory");}
static u32 word(const u8 *b){return b[0]|(u32)b[1]<<8|(u32)b[2]<<16|(u32)b[3]<<24;}
static u32 same(const u8 *a,const u8 *b,u32 n){return wc_memeq(a,b,n);}
static void clear_code(u64 p,u32 n){
    u64 ctr;__asm__ volatile("mrs %0, ctr_el0":"=r"(ctr));
    u64 d=4ULL<<((ctr>>16)&15),i=4ULL<<(ctr&15);
    for(u64 a=p&~(d-1);a<p+n;a+=d)__asm__ volatile("dc cvau, %0"::"r"(a):"memory");
    __asm__ volatile("dsb ish":::"memory");
    for(u64 a=p&~(i-1);a<p+n;a+=i)__asm__ volatile("ic ivau, %0"::"r"(a):"memory");
    __asm__ volatile("dsb ish\nisb":::"memory");
}
API u32 io_initialize(u64 jit){
    u64 ctr;__asm__ volatile("mrs %0, ctr_el0":"=r"(ctr));
    if(((ctr>>14)&3)<2)return 0;
    u64 n=wc_read_text_file("/proc/self/maps",maps,sizeof(maps));
    if(!n || n==sizeof(maps)-1)return 0;
    mpr=wc_find_map_entry(maps,0,"/libmpr.so",0,0,0,0,0);
    if(!mpr)return 0;
    wc_dlsym_t ds=(wc_dlsym_t)(jit+0x5e00);
    alloc_dma=(void *)ds(0,"_Z9dmm_allocjPj");free_dma=(void *)ds(0,"_Z8dmm_freej");dma=(void *)ds(0,"sen_dma_transfer");
    u64 sen=wc_find_map_entry(maps,0,"/libsencore.so",0,0,0,0,0);
    return sen && (u64)alloc_dma==sen+0xecd0 && (u64)free_dma==sen+0xeed4 && (u64)dma==sen+0x13c24;
}
API void io_close(void){
    u32 had=held||map_base||fd>=0||fd_sync>=0;if(had)(void)io_checkpoint(0x126,handle);
    if(map_base){unmap(map_base,map_len);map_base=0;buffer=0;}
    if(fd>=0){wc_close(fd);fd=-1;}
    if(fd_sync>=0){wc_close(fd_sync);fd_sync=-1;}
    if(held){(void)io_checkpoint(0x127,handle);(void)free_dma(handle);held=0;}
    if(had)(void)io_checkpoint(0x128,0);
    phys=0;
}
API u32 io_open(void){
    if(held || !alloc_dma || !free_dma || !dma)return 0;
    if(!io_checkpoint(0x121,4096))return 0;reads=0;
    handle=0;phys=alloc_dma(4096,&handle);held=phys!=0 || handle!=0;
    if(!phys || phys<0x400000000ULL || phys+4096>0x500000000ULL || (phys&63)){io_close();return 0;}
    if(!io_checkpoint(0x122,phys)){io_close();return 0;}
    fd_sync=wc_openat("/dev/mem",2|0x101000,0);
    fd=wc_openat("/dev/mem",2,0);
    if(fd<0 || fd_sync<0){io_close();return 0;}
    if(!io_checkpoint(0x123,phys)){io_close();return 0;}
    u64 lead=phys&4095;map_len=(lead+4096+4095)&~4095ULL;
    i64 p=mmap6(0,map_len,3,1,fd_sync,phys-lead);
    if(p<0 && p>=-4095){io_close();return 0;}
    map_base=(u64)p;buffer=(volatile u8 *)map_base+lead;if(!io_checkpoint(0x125,map_base)){io_close();return 0;}return 1;
}
static u32 cp(u32 addr,u8 *bytes,u32 n,u32 write){
    if(!buffer || !n || n>4096 || addr<0x108000 || (u64)addr+n>0x10000000ULL)return 0;
    u32 at=0;
    while(at<n){
        u32 pos=addr+at,line=pos&~63U,off=pos&63U,take=64-off;
        if(take>n-at)take=n-at;
        for(u32 k=0;k<64;k++)buffer[k]=0xee;
        barrier();if(dma(0,line,phys,64))return 0;barrier();
        if(write){
            for(u32 k=0;k<take;k++)buffer[off+k]=bytes[at+k];
            barrier();if(dma(1,phys,line,64))return 0;barrier();
        }else for(u32 k=0;k<take;k++)bytes[at+k]=buffer[off+k];
        at+=take;
    }
    return 1;
}
static u32 av(u32 addr,u8 *bytes,u32 n,u32 write,u32 code){
    if(fd<0 || !n || n>64 || (u64)addr+n>0x1000000ULL)return 0;
    u64 page=addr&~4095U,lead=addr&4095,span=(lead+n+4095)&~4095ULL;
    u64 reserve=0,reslen=0;u32 flags=1;
    if(write && code){
        u64 ctr;__asm__ volatile("mrs %0, ctr_el0":"=r"(ctr));
        if(n!=4 || (addr&3) || ((ctr>>14)&3)<2)return 0;
        reslen=0x200000+4096;
        i64 r=mmap6(0,reslen,0,0x22,-1,0);
        if(r<0 && r>=-4095)return 0;
        reserve=(u64)r;
        u64 want=(0xffffffc001000000ULL+page)&0x1fffffULL;
        u64 chosen=reserve+((want-reserve)&0x1fffffULL);
        if(chosen<reserve || chosen+4096>reserve+reslen){unmap(reserve,reslen);return 0;}
        i64 m=mmap6(chosen,4096,3,0x11,fd,0x401000000ULL+page);
        if((u64)m!=chosen){unmap(reserve,reslen);return 0;}
        *(volatile u32 *)(chosen+lead)=word(bytes);
        clear_code(chosen+lead,n);
        u32 ok=*(volatile u32 *)(chosen+lead)==word(bytes);
        unmap(reserve,reslen);return ok;
    }
    i64 p=mmap6(0,span,write?3:1,flags,fd,0x401000000ULL+page);
    if(p<0 && p>=-4095)return 0;
    volatile u8 *v=(volatile u8 *)(u64)p+lead;
    if(write){for(u32 k=0;k<n;k++)v[k]=bytes[k];barrier();}
    else for(u32 k=0;k<n;k++)bytes[k]=v[k];
    unmap((u64)p,span);return 1;
}
static u32 mpr_access(u32 addr,u8 *bytes,u32 n,u32 write){
    /* All approved libmpr sites are in the first file-backed PT_LOAD. */
    if(!n || n>64 || (u64)addr+n>0x2e192cULL)return 0;
    u64 p=mpr+addr;char perms[4];u64 end;
    if(!wc_find_map_entry(maps,p,0,(u64)-1,0,0,&end,perms) || p+n>end || perms[0]!='r')return 0;
    if(!write){for(u32 k=0;k<n;k++)bytes[k]=*(volatile u8 *)(p+k);return 1;}
    u32 prot=1|(perms[1]=='w'?2:0)|(perms[2]=='x'?4:0);
    if(wc_mprotect(p,n,(int)(prot|2)))return 0;
    if(n==4 && !(p&3))__atomic_store_n((u32 *)p,word(bytes),__ATOMIC_RELEASE);
    else if(n==2 && !(p&1))*(volatile unsigned short *)p=(unsigned short)(bytes[0]|(u32)bytes[1]<<8);
    else for(u32 k=0;k<n;k++)*(volatile u8 *)(p+k)=bytes[k];
    clear_code(p,n);
    u32 ok=same((const u8 *)p,bytes,n);
    if(wc_mprotect(p,n,(int)prot))ok=0;
    return ok;
}
static u32 read_dom(u32 dom,u32 addr,u8 *bytes,u32 n){
    if((++reads%128)==0&&!io_checkpoint(0x130,((u64)dom<<32)|addr))return 0;
    if(dom==0)return cp(addr,bytes,n,0);
    if(dom==2 || dom==4)return av(addr,bytes,n,0,dom==4);
    if(dom==3)return mpr_access(addr,bytes,n,0);
    return 0;
}
static u32 write_dom(u32 dom,u32 addr,const u8 *bytes,u32 n){
    if(!io_write_allowed())return 0;
    if(dom==0)return cp(addr,(u8 *)bytes,n,1);
    if(dom==2 || dom==4)return av(addr,(u8 *)bytes,n,1,dom==4);
    if(dom==3)return mpr_access(addr,(u8 *)bytes,n,1);
    return 0;
}
static const struct tx_io table={read_dom,write_dom};
API const void *io_operations(void){return &table;}

API u64 io_mpr_base(void){return mpr;}
