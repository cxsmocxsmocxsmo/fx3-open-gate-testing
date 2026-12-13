from pathlib import Path
import io,struct,json,sys
from elftools.elf.elffile import ELFFile
from unicorn import *
from unicorn.arm64_const import *
P=Path('outputs/FX3-Open-Gate-Guarded-V12/validation');M=0x30000000;STACK=0x60000000;STOP=0x70000000;DATA=0x71000000;READ=STOP+0x100;WRITE=STOP+0x104
u=Uc(UC_ARCH_ARM64,UC_MODE_ARM);u.mem_map(M,0x40000);u.mem_map(STACK,0x10000);u.mem_map(STOP,4096);u.mem_map(DATA,4096)
e=ELFFile(io.BytesIO((P/'transaction-core.so').read_bytes()));sym={};rw=[]
for s in e.iter_segments():
 if s['p_type']=='PT_LOAD':u.mem_write(M+s['p_vaddr'],s.data());rw.append((M+s['p_vaddr'],s['p_memsz'])) if s['p_flags']&2 else None
for sec in e.iter_sections():
 if sec['sh_type']=='SHT_RELA':
  for r in sec.iter_relocations():assert r['r_info_type']==1027;u.mem_write(M+r['r_offset'],struct.pack('<Q',M+r['r_addend']))
for s in e.get_section_by_name('.dynsym').iter_symbols():
 if s['st_value']:sym[s.name]=M+s['st_value']
def call(name,*args):
 u.reg_write(UC_ARM64_REG_SP,STACK+0xf000);u.reg_write(UC_ARM64_REG_LR,STOP)
 for i,v in enumerate(args):u.reg_write(UC_ARM64_REG_X0+i,v)
 u.emu_start(sym[name],STOP,count=20000000);assert u.reg_read(UC_ARM64_REG_PC)==STOP;return u.reg_read(UC_ARM64_REG_X0)
count=call('tx_site_count');gcount=call('tx_guard_count');pool=bytes(u.mem_read(call('tx_pool'),len(json.loads(Path('work/og-profile-v7.json').read_text())['pool'])));sites=[struct.unpack('<BBBBHHI',bytes(u.mem_read(call('tx_sites')+i*12,12))) for i in range(count)];guards=[struct.unpack('<BBBBHHI',bytes(u.mem_read(call('tx_guards')+i*12,12))) for i in range(gcount)];offsets=struct.unpack('<62H',bytes(u.mem_read(call('tx_rec_offsets'),124)));stocks=bytes(u.mem_read(call('tx_rec_stock'),248));news=bytes(u.mem_read(call('tx_rec_new'),248))
mem={};writes=0;reads=0;fail_write=0;fail_read=0;partial=False;scribble=False
key=lambda dom,a:(2 if dom==4 else dom,a)
def put(dom,a,b):
 for i,v in enumerate(b):mem[key(dom,a+i)]=v
def get(dom,a,n):return bytes(mem[key(dom,a+i)] for i in range(n))
def seed(dom,a,b):
 for i,v in enumerate(b):
  k=key(dom,a+i)
  if k in mem:assert mem[k]==v,('conflicting baseline',k,mem[k],v)
  mem[k]=v
for dom,grp,n,pad,off,pad2,a in guards:seed(dom,a,pool[off:off+n])
for dom,grp,n,step,old,new,a in sites:seed(dom,a,pool[old:old+n])
CTRL=0x2000000;OBJECT=0x2100000;IDS=0x2200000;RECS=0x2300000
put(0,0x127ab68,struct.pack('<I',CTRL));put(0,CTRL+0x698,struct.pack('<I',OBJECT));put(0,OBJECT,struct.pack('<6I',0,2,IDS,0,RECS,0));put(0,IDS,struct.pack('<2I',0x820,0x8c0))
for r in range(2):
 put(0,RECS+r*0x15c,bytes((i*7)&255 for i in range(0x15c)))
 for k,off in enumerate(offsets):put(0,RECS+r*0x15c+off,stocks[r*124+k:r*124+k+1])
baseline=mem.copy();u.mem_write(DATA,struct.pack('<QQ',READ,WRITE))
def code(u,pc,size,_):
 global writes,reads
 dom=u.reg_read(UC_ARM64_REG_X0);a=u.reg_read(UC_ARM64_REG_X1);p=u.reg_read(UC_ARM64_REG_X2);n=u.reg_read(UC_ARM64_REG_X3);ok=1
 assert 0<n<=348
 if pc==READ:
  reads+=1
  if reads==fail_read:ok=0
  else:
   try:b=get(dom,a,n)
   except KeyError:raise AssertionError(('unexpected read',dom,hex(a),n))
   u.mem_write(p,b)
 else:
  assert pc==WRITE;writes+=1;b=bytes(u.mem_read(p,n))
  allowed=any(dom==d and a==addr and n==length for d,grp,length,step,old,new,addr in sites) or (dom==0 and n==0x15c and a in [RECS,RECS+0x15c])
  assert allowed,('write outside pinned range',dom,hex(a),n)
  if writes==fail_write:
   if partial:put(dom,a,b[:max(1,n//2)])
   if scribble:put(dom,a,bytes([next(v for v in range(256) if v not in [get(dom,a,1)[0],b[0]])]))
   ok=0
  else:put(dom,a,b)
 u.reg_write(UC_ARM64_REG_X0,ok);u.reg_write(UC_ARM64_REG_PC,u.reg_read(UC_ARM64_REG_LR))
u.hook_add(UC_HOOK_CODE,code,begin=READ,end=WRITE)
def reset(old):
 global mem,writes,reads,fail_write,fail_read,partial,scribble
 mem=old.copy();writes=reads=fail_write=fail_read=0;partial=scribble=False
reset(baseline);assert call('tx_prepare',DATA,0)==1;prepared0=[(a,bytes(u.mem_read(a,n))) for a,n in rw]
assert call('tx_apply',3)==1;on=mem.copy();on_writes=writes
assert call('tx_prepare',DATA,3)==1;prepared3=[(a,bytes(u.mem_read(a,n))) for a,n in rw]
writes=0;assert call('tx_apply',2)==1;off=mem.copy();off_writes=writes
assert all(get(d,a,n)==pool[new:new+n] for d,g,n,st,old,new,a in sites if g==2)
assert call('tx_prepare',DATA,2)==1;prepared2=[(a,bytes(u.mem_read(a,n))) for a,n in rw]
writes=0;assert call('tx_apply',0)==1 and mem==baseline;cleanup_writes=writes
print('PASS compiled complete profile transitions and bulk sensor records; exact baseline restored',flush=True)
for state,snapshot,want,total in [(baseline,prepared0,3,on_writes),(on,prepared3,2,off_writes),(off,prepared2,0,cleanup_writes)]:
 cases=range(1,total+1) if '--full' in sys.argv else sorted(set([1,2,max(1,total//2),total]))
 for i in cases:
  reset(state)
  for a,b in snapshot:u.mem_write(a,b)
  fail_write=i;partial=True
  assert call('tx_apply',want)==0,(i,hex(call('tx_error')))
  assert mem==state,('unclean rollback',i)
  if '--full' in sys.argv and i%128==0:print('PASS partial-write rollback positions',i,'target state',want,flush=True)
print('PASS all tested partial-write failures restore owned bytes for On, capture-Off and playback cleanup',flush=True)
reset(baseline);assert call('tx_prepare',DATA,0)==1;reads=0;fail_read=count+124+1;assert call('tx_apply',3)==0 and mem==baseline
print('PASS post-write readback failure rolls back and verifies baseline',flush=True)
reset(baseline);assert call('tx_prepare',DATA,0)==1;fail_write=1;scribble=True;assert call('tx_apply',3)==2;assert mem!=baseline
print('PASS foreign failed-write bytes produce unknown-recovery result and are not overwritten',flush=True)
reset(baseline);put(0,IDS,struct.pack('<2I',0x820,0x820));assert call('tx_prepare',DATA,0)==0 and writes==0
reset(baseline);put(0,0x127ab68,struct.pack('<I',0xfffffffc));assert call('tx_prepare',DATA,0)==0 and writes==0
print('PASS duplicate runtime IDs and invalid pointer chain refuse with zero target writes',flush=True)
print('LIMIT: domain IO is modeled; native lifecycle serialization and physical camera behavior are not certified',flush=True)
