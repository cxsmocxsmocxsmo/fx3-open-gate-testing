from pathlib import Path
import struct
from unicorn import *
from unicorn.arm64_const import *
A=0x100000000;S=0x60000000;D=0x71000000;STOP=0x70000000
u=Uc(UC_ARCH_ARM64,UC_MODE_ARM);u.mem_map(A,0xa000000);u.mem_map(S,0x10000);u.mem_map(D,0x10000);u.mem_map(STOP,4096)
b=Path('work/fx3-unpacked/firmware.tar_unpacked/0700_part_image/dev/nflasha15_unpacked/lib/appFw.so').read_bytes()
for a,n in [(0x2da961c,0x1400),(0x2daaa08,0x78)]:u.mem_write(A+a,b[a:a+n])
def d(a,v):u.mem_write(a,struct.pack('<I',v))
d(D+0x314,1);calls=[];events=[]
def ret(v=0):u.reg_write(UC_ARM64_REG_X0,v);u.reg_write(UC_ARM64_REG_PC,u.reg_read(UC_ARM64_REG_LR))
def code(u,pc,n,_):
 a=pc-A
 if 0x2da961c<=a<0x2daaa80:return
 calls.append(a)
 if a==0x2ddaf54:raise AssertionError('StartRec called despite cancellation')
 if a==0x2f6fc68:
  cmd=u.reg_read(UC_ARM64_REG_X0);p=u.reg_read(UC_ARM64_REG_X1);events.append((cmd,bytes(u.mem_read(p,1))));ret();return
 if a in [0x2da9188,0x2da92a4,0x2da92f8,0x2da9524,0x2d1eac4,0x2f6ff0c,0x2bd1618,0x2de02d4,0x2de0094,0x293deac,0x293dec0,0x292d8d4,0x292d8e8,0x2759ee4,0x2aa1ea8,0x2aa1ab4,0x2dd0414]:ret();return
 raise AssertionError('unmodeled callee '+hex(a))
u.hook_add(UC_HOOK_CODE,code,begin=A,end=A+0xa000000-1)
u.reg_write(UC_ARM64_REG_SP,S+0xf000);u.reg_write(UC_ARM64_REG_LR,STOP);u.reg_write(UC_ARM64_REG_X0,D)
u.emu_start(A+0x2daaa08,STOP,count=100000)
assert u.reg_read(UC_ARM64_REG_PC)==STOP and events==[(0x6c,b'\x00')] and 0x2ddaf54 not in calls
print('PASS actual Sony record Run and worker with cancellation flag +0x314=1 return normally, signal event 0x6c false, and never call StartRec')
print('LIMIT: validation delegates and resource callees are modeled; native UI completion on physical hardware remains untested')

# Exercise actual libmpr EnterRec event dispatch instructions, with validator/callback modeled.
M=0x50000000;CB=STOP+0x100
v=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
for a,n in [(M,0x400000),(D,0x10000),(STOP,4096)]:v.mem_map(a,n)
mb=Path('work/fx3-unpacked/firmware.tar_unpacked/0700_part_image/dev/nflasha15_unpacked/lib/libmpr.so').read_bytes();v.mem_write(M+0xb4574,mb[0xb4574:0xb45a0]);v.mem_write(M+0x2fae50,struct.pack('<Q',M+0x3732d8));v.mem_write(M+0x3732d8,struct.pack('<Q',CB));seen=[]
def dispatch(v,pc,n,_):
 if pc==M+0xb3a78:
  assert v.reg_read(UC_ARM64_REG_X0)==D and v.reg_read(UC_ARM64_REG_X1)==12
  v.reg_write(UC_ARM64_REG_PC,v.reg_read(UC_ARM64_REG_LR))
 elif pc==CB:
  assert v.reg_read(UC_ARM64_REG_X0)==D;seen.append(struct.unpack('<3I',bytes(v.mem_read(D,12))));v.reg_write(UC_ARM64_REG_PC,v.reg_read(UC_ARM64_REG_LR))
v.hook_add(UC_HOOK_CODE,dispatch)
for status in (0,7):
 v.mem_write(D,struct.pack('<3I',0x1031,123,status));v.reg_write(UC_ARM64_REG_X19,D);v.emu_start(M+0xb4574,M+0xb4488,count=100)
assert seen==[(0x1031,123,0),(0x1031,123,7)]
print('PASS actual libmpr EnterRec dispatcher passes the complete 12-byte payload to the callback, including status at +8')
