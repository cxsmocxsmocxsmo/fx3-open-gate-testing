from pathlib import Path
import io,struct
from elftools.elf.elffile import ELFFile
from unicorn import *
from unicorn.arm64_const import *
M=0x30000000;JIT=0x40000000;MPR=0x50000000;STACK=0x60000000;STOP=0x70000000;DATA=0x71000000;SEN=0x42000000;ALLOC=SEN+0xecd0;FREE=SEN+0xeed4;DMA=SEN+0x13c24;PHYS=0x430000040
u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
for a,n in [(M,0x40000),(JIT,0x10000),(SEN,0x20000),(MPR,0x300000),(STACK,0x10000),(STOP,4096),(DATA,4096)]:u.mem_map(a,n)
u.reg_write(UC_ARM64_REG_CP_REG,(0,0,3,3,1,0x8444c004))
e=ELFFile(io.BytesIO(Path('outputs/FX3-Open-Gate-Guarded-V12/validation/io-core.so').read_bytes()));syms={}
for s in e.iter_segments():
 if s['p_type']=='PT_LOAD':u.mem_write(M+s['p_vaddr'],s.data())
for sec in e.iter_sections():
 if sec['sh_type']=='SHT_RELA':
  for r in sec.iter_relocations():assert r['r_info_type']==1027;u.mem_write(M+r['r_offset'],struct.pack('<Q',M+r['r_addend']))
for s in e.get_section_by_name('.dynsym').iter_symbols():
 if s['st_value']:syms[s.name]=M+s['st_value']
def string(a):
 b=bytearray()
 while(v:=u.mem_read(a,1))!=b'\0':b+=v;a+=1
 return b.decode()
fds={};fdnext=3;maps={};vnext=0x80000000;dmava=0;cp={i:(i*17)&255 for i in range(0x108000,0x108100)};av={};calls=[];freed=[];alloc_bad=False;dma_fail=False;map_fail=False;protect_fail=False
proc=(f'{MPR:x}-{MPR+0x300000:x} r-xp 00000000 00:00 1 /usr/lib/libmpr.so\n'+f'{SEN:x}-{SEN+0x20000:x} r-xp 00000000 00:00 2 /usr/lib/libsencore.so\n').encode()
def native(u,pc,size,_):
 global dmava
 if pc==JIT+0x5e00:r={'_Z9dmm_allocjPj':ALLOC,'_Z8dmm_freej':FREE,'sen_dma_transfer':DMA}.get(string(u.reg_read(UC_ARM64_REG_X1)),0)
 elif pc==ALLOC:u.mem_write(u.reg_read(UC_ARM64_REG_X1),struct.pack('<I',111));r=0x1234 if alloc_bad else PHYS
 elif pc==FREE:freed.append(u.reg_read(UC_ARM64_REG_X0));r=0
 else:
  args=[u.reg_read(UC_ARM64_REG_X0+i) for i in range(4)];calls.append(tuple(args));direction,src,dst,n=args;assert n==64
  if dma_fail:r=1
  elif direction==0:
   assert dst==PHYS;u.mem_write(dmava,bytes(cp.get(src+i,0) for i in range(n)));r=0
  else:
   assert direction==1 and src==PHYS
   for i,b in enumerate(bytes(u.mem_read(dmava,n))):cp[dst+i]=b
   r=0
 u.reg_write(UC_ARM64_REG_X0,r);u.reg_write(UC_ARM64_REG_PC,u.reg_read(UC_ARM64_REG_LR))
u.hook_add(UC_HOOK_CODE,native,begin=ALLOC,end=DMA);u.hook_add(UC_HOOK_CODE,native,begin=JIT+0x5e00,end=JIT+0x5e00)
def intr(u,no,_):
 global fdnext,vnext,dmava
 assert no==2;nr=u.reg_read(UC_ARM64_REG_X8);a=[u.reg_read(UC_ARM64_REG_X0+i) for i in range(6)];r=0
 if nr==56:
  p=string(a[1]);assert p in ['/proc/self/maps','/dev/mem'];r=fdnext;fdnext+=1;fds[r]=[p,a[2],0]
 elif nr==57:fds.pop(a[0])
 elif nr==63:
  p,flags,pos=fds[a[0]];assert p=='/proc/self/maps';b=proc[pos:pos+a[2]];u.mem_write(a[1],b);fds[a[0]][2]+=len(b);r=len(b)
 elif nr==226:
  assert MPR<=a[0]<MPR+0x300000 and a[1]==4096 and a[2] in [5,7];r=-13 if protect_fail else 0
 elif nr==222:
  address,n,prot,flags,fd,off=a;assert n%4096==0
  if map_fail:r=-12
  else:
   fixed=bool(flags&0x10)
   if fixed:
    assert any(lo<=address and address+n<=lo+v[0] and v[1]==0 for lo,v in maps.items());r=address
   else:r=vnext;vnext+=((n+4095)&~4095)+4096;u.mem_map(r,n)
   maps[r]=[n,prot,fd,off,fixed]
   if flags==0x22:assert prot==0
   elif off==(PHYS&~4095):
    assert fds[fd][1]==2|0x101000;dmava=r+(PHYS&4095)
   else:
    assert fds[fd][0]=='/dev/mem' and fds[fd][1]==2 and 0x401000000<=off<0x402000000
    if fixed:assert (r&0x1fffff)==((off-0x401000000+0xffffffc001000000)&0x1fffff)
    u.mem_write(r,bytes(av.get(off+i,0) for i in range(n)))
 elif nr==215:
  p,n=a[:2];children=[lo for lo,v in maps.items() if p<=lo and lo+v[0]<=p+n]
  for lo in children:
   size,prot,fd,off,fixed=maps.pop(lo)
   if prot&2 and fd in fds and 0x401000000<=off<0x402000000:
    for i,b in enumerate(bytes(u.mem_read(lo,size))):av[off+i]=b
  u.mem_unmap(p,n)
 else:raise AssertionError('forbidden syscall '+str(nr))
 u.reg_write(UC_ARM64_REG_X0,r&0xffffffffffffffff)
u.hook_add(UC_HOOK_INTR,intr)
def call(name,*args):
 u.reg_write(UC_ARM64_REG_SP,STACK+0xf000);u.reg_write(UC_ARM64_REG_LR,STOP)
 for i,x in enumerate(args):u.reg_write(UC_ARM64_REG_X0+i,x)
 u.emu_start(syms.get(name,name),STOP,count=2000000);assert u.reg_read(UC_ARM64_REG_PC)==STOP;return u.reg_read(UC_ARM64_REG_X0)
assert call('io_initialize',JIT)==1;assert call('io_open')==1
read,write=struct.unpack('<QQ',bytes(u.mem_read(call('io_operations'),16)))
call('test_set_quiet',0);u.mem_write(DATA,b'abcde');before_calls=len(calls);assert call(write,0,0x10803f,DATA,5)==0 and len(calls)==before_calls;call('test_set_quiet',1)
print('PASS physical imaging writes refused unless verified io_write_allowed is true')
old=cp.copy();assert call(read,0,0x10803f,DATA,5)==1;assert bytes(u.mem_read(DATA,5))==bytes(old[0x10803f+i] for i in range(5))
u.mem_write(DATA,b'abcde');assert call(write,0,0x10803f,DATA,5)==1
for a,v in cp.items():assert v==(b'abcde'[a-0x10803f] if 0x10803f<=a<0x108044 else old.get(a,0))
assert call(write,0,0x107fff,DATA,5)==0
print('PASS read/write DMA direction, own aligned buffer, cross-line preservation and range refusal')
# The new resource snapshots use CP reads up to3200 bytes, crossing fifty DMA lines.
for i in range(4096):cp[0x109000+i]=(i*29+7)&255
assert call(read,0,0x109003,DATA,3200)==1
assert bytes(u.mem_read(DATA,3200))==bytes(cp[0x109003+i] for i in range(3200))
assert call(read,0,0x109000,DATA,4097)==0
print('PASS 3200-byte unaligned CP snapshot across51 DMA lines, exact bytes and oversized-read refusal')

for dom in [2,4]:
 u.mem_write(DATA,bytes.fromhex('00112233'));assert call(write,dom,0x1c6628,DATA,4)==1;assert call(read,dom,0x1c6628,DATA+8,4)==1;assert bytes(u.mem_read(DATA+8,4))==bytes.fromhex('00112233')
assert call(write,4,0x1c6629,DATA,4)==0
print('PASS AV data / aligned instruction writes, bounded VIPT reservation and readback; no cache coherence claim from emulation')
u.mem_write(MPR+0x21ff3c,b'ABCD');u.mem_write(DATA,b'WXYZ');assert call(write,3,0x21ff3c,DATA,4)==1 and bytes(u.mem_read(MPR+0x21ff3c,4))==b'WXYZ'
assert call(read,3,0x300000,DATA,4)==0
protect_fail=True;assert call(write,3,0x21ff3c,DATA,4)==0;protect_fail=False
print('PASS libmpr COW/protection paths and RX/data-bound preservation')
dma_fail=True;assert call(write,0,0x10803f,DATA,5)==0;dma_fail=False
call('io_close');assert not maps and freed==[111]
alloc_bad=True;assert call('io_open')==0;alloc_bad=False
map_fail=True;assert call('io_open')==0;map_fail=False
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
ins=next(x for x in Cs(CS_ARCH_ARM64,CS_MODE_ARM).disasm(bytes(u.mem_read(syms['io_initialize'],64)),syms['io_initialize']) if x.mnemonic=='mrs')
reg=int(ins.op_str.split(',')[0].strip()[1:]);u.mem_write(ins.address,struct.pack('<I',0xd2800000+reg));u.ctl_remove_cache(ins.address,ins.address+4)
assert call('io_initialize',JIT)==0 and not maps and not fds
print('PASS DMA, allocation, mapping and unsupported-cache refusal with buffer/map/FD cleanup')
print('LIMIT: DMA, physical mappings and cache effects are modeled; native device behavior still requires supervised hardware validation')
