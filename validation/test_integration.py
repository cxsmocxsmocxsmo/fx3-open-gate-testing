from pathlib import Path
import re
APIS={'Fsys_GetDriveInfo':0x31200,'Fsys_Mkdir':0x334dc,'Fsys_Open':0x3170c,'Fsys_WriteAndFlush':0x31d94,'Fsys_Read':0x3199c,'Fsys_Close':0x31880}
exec(compile(Path('work/guarded-v12-fixture.py').read_text(),'photo_v6_fixture','exec'))
def get32(a):return struct.unpack('<I',bytes(u.mem_read(a,4)))[0]
FSYS=0x55000000;u.mem_map(FSYS,0x200000);b=(stock/'libInfraFsys.so').read_bytes()
for off in APIS.values():u.mem_write(FSYS+off,b[off:off+32])
h=(PKG/'source/native_card_identity.h').read_text();identity=bytes(int(n,16) for n in re.search(r'identity\[64\]=\{([^}]+)',h)[1].split(','));card_info=bytearray(136);card_info[32:96]=identity
card_files={};dirs=set();handles={};events=[];native_fault='';short_transfer=False;drive='C';rounds=0;ready_round=1

def directory():return drive+':/FX3T015'
def logfile():return directory()+'/TRACE.LOG'
def card_native(u,pc,n,_):
 global rounds
 assert not rt.depth;args=[u.reg_read(UC_ARM64_REG_X0+i) for i in range(3)];off=pc-FSYS;value=0
 if off==0x31200:
  if args[0]==65:rounds+=1
  if args[0]==ord(drive) and rounds>=ready_round:
   data=bytearray(card_info)
   if native_fault=='identity':data[40]^=1
   if native_fault=='metadata_prefix':data[32]^=1
   u.mem_write(args[1],bytes(data))
  else:value=0x80000031
 elif off==0x334dc:
  assert string(args[0])==directory();events.append('mkdir')
  if directory() in dirs:value=0x80000022
  else:dirs.add(directory())
 elif off==0x3170c:
  assert string(args[0])==logfile();flags=args[2];assert flags in (1,7,0x13);events.append('open'+str(flags))
  if native_fault=='open':value=0x80000085
  elif flags==7:
   assert logfile() not in card_files and directory() in dirs;card_files[logfile()]=bytearray();handles[77]=[0,flags];q(args[1],77)
  elif logfile() not in card_files:value=0x80000022
  else:handles[77]=[len(card_files[logfile()]) if flags==0x13 else 0,flags];q(args[1],77)
 elif off==0x31d94:
  assert args[0] in handles and handles[args[0]][1]!=1;events.append('writeflush')
  if native_fault=='write':value=0x80000085
  else:
   value=min(args[2],9) if short_transfer else args[2];card_files[logfile()].extend(bytes(u.mem_read(args[1],value)));handles[77][0]+=value
 elif off==0x3199c:
  assert args[0] in handles and handles[args[0]][1]==1;offset,flags=handles[77];data=card_files[logfile()][offset:offset+(11 if short_transfer else args[2])];u.mem_write(args[1],bytes(data));value=len(data);handles[77][0]+=value
 elif off==0x31880:assert args[0] in handles;del handles[args[0]];events.append('close')
 else:raise AssertionError(hex(off))
 rt.ret(value)
for off in APIS.values():u.hook_add(UC_HOOK_CODE,card_native,begin=FSYS+off,end=FSYS+off)



NativeBase=ToggleRuntime
GUARD_RETURN=STOP+0xe00
CLOCK=STOP+0xe04
class AutoOGRuntime(NativeBase):
 def __init__(self):
  super().__init__();self.mode_requests=[];self.pending_mode=None;self.never_complete=False;self.wrong_current=False;self.arm_interruption=False;self.guard_checks=0;self.pending_write=None;self.native_formats=0;self.record_cancels=[];self.background_format=False;self.foreign_after_photo=False;self.now_ms=1000;self.sleep_ms=20;self.clock_fail=False;self.frozen_clock=False;self.resource_ptr_reads=0;self.change_pool=False;self.change_unit=False
 def code(self,u,pc,size,data):
  if pc==JIT+0x5e00 and string(u.reg_read(UC_ARM64_REG_X1))=='clock_gettime':self.ret(CLOCK);return
  if pc==CLOCK:
   assert u.reg_read(UC_ARM64_REG_X0)==1
   if self.clock_fail:self.ret(-1 & 0xffffffffffffffff);return
   u.mem_write(u.reg_read(UC_ARM64_REG_X1),struct.pack('<qq',self.now_ms//1000,(self.now_ms%1000)*1000000));self.ret(0);return
  if pc==READ:
   dom,a,p,n=[u.reg_read(UC_ARM64_REG_X0+i) for i in range(4)]
   if dom==0 and a==0x13f8b30:
    self.resource_ptr_reads+=1
    if self.change_pool and self.resource_ptr_reads==3:put_model(0,a,struct.pack('<I',POOL+0x1000))
    if self.change_unit and self.resource_ptr_reads==3:put_model(0,POOL+0x14,struct.pack('<I',0xcc8000))
  if pc==WRITE:
   assert self.pending_write is None;self.pending_write=([u.reg_read(UC_ARM64_REG_X0+i) for i in range(4)],u.reg_read(UC_ARM64_REG_LR));u.reg_write(UC_ARM64_REG_LR,GUARD_RETURN);u.reg_write(UC_ARM64_REG_PC,self.symbols['io_write_allowed']);return
  if pc==GUARD_RETURN:
   assert u.reg_read(UC_ARM64_REG_X0)==1 and get32(APP+0x8226d90)==2 and get32(APP+0x8226da4)==2
   args,lr=self.pending_write;self.pending_write=None;self.guard_checks+=1
   for i,v in enumerate(args):u.reg_write(UC_ARM64_REG_X0+i,v)
   u.reg_write(UC_ARM64_REG_LR,lr);super().code(u,WRITE,size,data);return
  if pc==APP+0x27bee0c:
   m,opt=[u.reg_read(UC_ARM64_REG_X0+i) for i in range(2)];assert m in (2,3) and opt==0 and get32(APP+0x831ec10)==0 and not self.io_opened
   self.mode_requests.append((m,opt));old=get32(APP+0x8226da4);d(APP+0x8226d90,m);d(APP+0x8226db8,opt);d(OBJ+0xf6d8,m);d(OBJ+0xf6dc,old);self.pending_mode=(m,opt,self.sleeps+3);self.ret();return
  if pc==SLEEP:
   if not self.frozen_clock:self.now_ms+=self.sleep_ms
   if self.background_format and self.sleeps==3:
    self.background_format=False;d(OBJ+0x1c0,9);d(OBJ+0x1cc,9);d(OBJ+0x1e8,4);u.reg_write(UC_ARM64_REG_X0,OBJ);u.reg_write(UC_ARM64_REG_PC,getq(APP+0x46f07b8));return
   if self.arm_interruption and self.sleeps==10:d(APP+0x831ec10,1)
   if self.pending_mode and self.sleeps>=self.pending_mode[2] and not self.never_complete:
    u.reg_write(UC_ARM64_REG_X0,OBJ);u.reg_write(UC_ARM64_REG_PC,getq(APP+0x46ea0b0));return
  if pc==APP+0x2d2e950:
   assert self.pending_mode;m,opt,_=self.pending_mode;self.pending_mode=None;self.original_modes+=1;d(APP+0x8226da4,4 if self.wrong_current else m);d(APP+0x8226dd8,opt)
   if self.foreign_after_photo and m==2:
    dom,g,n,step,old,new,a=sites[0];put_model(dom,a,bytes([get_model(dom,a,1)[0]^0x80]))
   # Execute the installed formatting hook inside the native transition while
   # worker BUSY is true; its MPR completion callback must also be forwarded.
   d(OBJ+0x1c0,9);d(OBJ+0x1cc,9);d(OBJ+0x1e8,4);self.native_formats+=1;u.reg_write(UC_ARM64_REG_X0,OBJ);u.reg_write(UC_ARM64_REG_PC,getq(APP+0x46f07b8));return
  if pc==APP+0x2daaa08:self.record_cancels.append(get32(OBJ+0x314))
  super().code(u,pc,size,data)
ToggleRuntime=AutoOGRuntime
page(OBJ,0x11000)
def setup(keep=False,mode=3):
 global card_files,dirs,handles,events,native_fault,short_transfer,drive,rounds,ready_round
 if not keep:card_files={};dirs=set();drive='C'
 handles={};events=[];native_fault='';short_transfer=False;rounds=0;ready_round=1;reset();u.mem_write(FSYS+0xb6728,b'\1\0');assert 'DONE:' in install();d(APP+0x8226d90,mode);d(APP+0x8226da4,mode);d(APP+0x8226db8,0);d(APP+0x8226dd8,0)
def action(code):
 r=call(rt.symbols['backend_request'],code) if code<2 else call(rt.symbols['backend_action'],3);assert r==1;call(rt.worker,0)
def report():call(rt.symbols['fx3_toggle_report'],S1+0x40000,64000);return string(S1+0x40000)

# Static tables and live-object layout match pinned native CP DMM inspection.
POOL=0x2400000;POOL_BYTES=0x580*0x50
put_model(0,0x13f8b30,struct.pack('<I',POOL));put_model(0,POOL,bytes(POOL_BYTES))
for i in range(8):
 row=bytearray(0x50);row[2]=1;struct.pack_into('<I',row,0x14,0xca8000);struct.pack_into('<I',row,0x20,POOL+8*0x50);struct.pack_into('<I',row,0x24,0x3f1);put_model(0,POOL+i*0x50,row)
put_model(0,POOL+8*0x50+2,b'\1')
layout=bytearray(180)
for i in range(8):struct.pack_into('<5I',layout,i*20,0,7,0x3f1,0xca8000,0)
struct.pack_into('<5I',layout,160,0,4,0xffffffff,0xffffffff,0)
put_model(0,0x1f82a58,layout);baseline=model.copy()
setup();action(1);on=report();assert 'APPLIED=0x1' in on and 'ON_SUCCESSES=0x1' in on and 'FAULT=0x0' in on and 'NATIVE_REQUESTS=0x2' in on and 'WARM_STOCK_MOVIE=0x1' in on
assert 'RESOURCE_STATUS=0x2' in on and 'RESOURCE_SNAPSHOTS=0x2' in on and rt.resource_ptr_reads==4 and rt.mode_requests==[(2,0),(3,0)] and rt.guard_checks==rt.io_writes>0
assert 'SAVED_MODE=0x3' in on;Path('work/guarded-v12-on.txt').write_text(remove())
print('PASS Movie boot On accepted with warm history; automatic Photo, two stable known-capacity snapshots, full671-site preflight/apply/readback, automatic Movie; real compiled write gate checked for every patch write',flush=True)
action(0);off=report();assert 'APPLIED=0x0' in off and 'PLAYBACK=0x1' in off and 'OFF_SUCCESSES=0x1' in off and 'FAULT=0x0' in off and rt.mode_requests==[(2,0),(3,0),(2,0),(3,0)]
expected=baseline.copy()
for dom,g,n,step,old,new,a in sites:
 if g==2:
  for i,v in enumerate(pool[new:new+n]):expected[norm(dom,a+i)]=v
assert model==expected;Path('work/guarded-v12-off.txt').write_text(remove());saved=bytes(card_files[logfile()])
action(1);assert 'ON_SUCCESSES=0x2' in report() and 'RESOURCE_STATUS=0x2' in report() and rt.mode_requests[-2:]==[(2,0),(3,0)]
print('PASS automatic Off retains playback and returns Movie; re-On is capacity/preimage gated rather than history-only denied (repeated hardware toggles not certified)',flush=True)
# Fresh recovery must be read-only with no native requests or profile writes.
setup(keep=True);action(4);assert not rt.mode_requests and rt.io_writes==0 and 'writeflush' not in events
print('PASS post-restart journal recovery has zero mode/profile/card writes',flush=True)
setup();put_model(0,POOL+0x14,struct.pack('<I',0xb00000));action(1);assert rt.mode_requests==[(2,0)] and rt.io_writes==0 and 'ERROR=0xda04' in report()
setup();put_model(0,0x1f82a58+12,struct.pack('<I',0xe90000));action(1);assert rt.io_writes==0 and 'ERROR=0xda03' in report()
setup();put_model(0,0x13f8b30,struct.pack('<I',0xfffffff0));action(1);assert rt.io_writes==0 and 'ERROR=0xda02' in report()
setup();rt.change_pool=True;action(1);assert rt.io_writes==0 and 'ERROR=0xda05' in report()
setup();rt.change_unit=True;action(1);assert rt.io_writes==0 and 'ERROR=0xda05' in report()
print('PASS undersized output, unknown allocation layout, invalid pointer, changing pool and changing unit all stop in Photo before profile writes; no forced Movie return',flush=True)
setup();rt.never_complete=True;action(1);assert rt.mode_requests==[(2,0)] and rt.io_writes==0 and 'FAULT=0x1' in report()
setup();rt.fail_io_write=1;action(1);assert rt.mode_requests==[(2,0)] and model==baseline and 'FAULT=0x1' in report()
setup();native_fault='write';action(1);assert not rt.mode_requests and rt.io_writes==0
setup();rt.clock_fail=True;action(1);assert not rt.mode_requests and rt.io_writes==0
setup();rt.sleep_ms=1;action(1);assert 'ON_SUCCESSES=0x1' in report() and int(re.search(r'^ELAPSED_MS=(0x[0-9a-f]+)$',report(),re.M)[1],16)>=6000
print('PASS native timeout, rollback, logger/clock errors and interrupted sleeps fail safely; monotonic waits do not advance early',flush=True)
for pos in range(1,21):
 reset();u.mem_write(FSYS+0xb6728,b'\1\0');rt.fail={pos};assert 'DONE:' not in install() and all(getq(APP+x)==v for x,v in SLOTS.items()) and getq(CB_SLOT)==CB
print('PASS all twenty hook protection/publication failures roll back',flush=True)
print('LIMIT native scheduling/DMA/resources modeled. Known CP output capacity check is not proof of all buffer lifecycles; Movie-boot hardware recording still experimental',flush=True)
