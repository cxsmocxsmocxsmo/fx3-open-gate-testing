from pathlib import Path
import io,json,struct
from elftools.elf.elffile import ELFFile
from unicorn import *
from unicorn.arm64_const import *
ROOT=Path.cwd();PKG=ROOT/'outputs/FX3-Open-Gate-Guarded-V12';APP=0x100000000;JIT=0x40000000;S1=0x31000000;S2=0x32000000;REST=0x33000000;STACK=0x60000000;STOP=0x70000000;TRAMP=STOP+0x100;CREATE=STOP+0x200;DETACH=STOP+0x204;SLEEP=STOP+0x208;OBJ=0x71000000
u=Uc(UC_ARCH_ARM64,UC_MODE_ARM);mapped=set()
def page(a,n):
 for p in range(a&~4095,(a+n+4095)&~4095,4096):
  if p not in mapped:u.mem_map(p,4096);mapped.add(p)
def q(a,v):u.mem_write(a,struct.pack('<Q',v))
def getq(a):return struct.unpack('<Q',bytes(u.mem_read(a,8)))[0]
def d(a,v):u.mem_write(a,struct.pack('<I',v))
u.mem_map(APP,0xa000000);mapped.update(range(APP,APP+0xa000000,4096));page(JIT,0x50000);page(STACK,0x30000);page(STOP,4096);page(OBJ,4096)
stock=ROOT/'work/fx3-unpacked/firmware.tar_unpacked/0700_part_image/dev/nflasha15_unpacked/lib'
e=ELFFile(io.BytesIO((stock/'appFw.so').read_bytes()))
for s in e.iter_segments():
 if s['p_type']=='PT_LOAD':u.mem_write(APP+s['p_vaddr'],s.data())
u.mem_write(JIT,(stock/'libJiritsu.so').read_bytes())
q(APP+0x4755ad0,APP+0x3d24150);q(APP+0x46f07b8,APP+0x2d94dd0)
def mapelf(blob,base):
 e=ELFFile(io.BytesIO(blob));symbols={}
 for s in e.iter_segments():
  if s['p_type']=='PT_LOAD':page(base+s['p_vaddr'],s['p_memsz']);u.mem_write(base+s['p_vaddr'],bytes(s['p_memsz']));u.mem_write(base+s['p_vaddr'],s.data())
 for s in e.iter_sections():
  if s['sh_type']=='SHT_RELA':
   for r in s.iter_relocations():assert r['r_info_type']==1027;q(base+r['r_offset'],base+r['r_addend'])
  if s['sh_type'] in ['SHT_SYMTAB','SHT_DYNSYM']:
   for x in s.iter_symbols():
    if x['st_value']:symbols[x.name]=base+x['st_value']
 init=base+next(t['d_val'] for t in e.get_section_by_name('.dynamic').iter_tags() if t['d_tag']=='DT_INIT');return init,symbols
apply=(PKG/'libJit_fx3_D21.so').read_bytes();restore=(PKG/'libJit_fx3_D22.so').read_bytes()
def string(a):
 b=bytearray()
 while (v:=u.mem_read(a,1))!=b'\0':b+=v;a+=1
 return b.decode()
class Runtime:
 def __init__(self):
  self.files={'/tmp/jiritsu/libJit.so':bytearray(apply)};self.fds={};self.nextfd=3;self.mount='tmpfs';self.fail=set();self.protects=[];self.syscalls=[];self.symbols={};self.current=S1;self.worker=0;self.resident=False;self.pending=None;self.sleeps=0;self.sequence_calls=[];self.writes=[];self.exit_calls=0;self.start_calls=0;self.exit_error=0;self.start_drop=False;self.lookup_busy=False;self.create_fail=False;self.sym_fail=False;self.run_worker=False
 def ret(self,value=0):u.reg_write(UC_ARM64_REG_X0,value);u.reg_write(UC_ARM64_REG_PC,u.reg_read(UC_ARM64_REG_LR))
 def code(self,u,pc,size,_):
  if APP+0x15918c0<=pc<APP+0x15918e0 or APP+0x1593360<=pc<APP+0x1593370:return
  if pc==APP+0x2f6ff0c:self.ret();return
  if APP+0x2d9e0e4<=pc<APP+0x2d9e130:return
  if pc==APP+0x2e76680:
   assert u.reg_read(UC_ARM64_REG_X0)==0;self.exit_calls+=1;d(u.reg_read(UC_ARM64_REG_X1),self.exit_error);self.ret();return
  if pc==APP+0x2bd202c:
   assert u.reg_read(UC_ARM64_REG_X0)==APP+0x9680760 and u.reg_read(UC_ARM64_REG_X1)==0xc2;self.ret(0x1234 if self.lookup_busy else 0);return
  if pc==APP+0x2c596c8:
   assert u.reg_read(UC_ARM64_REG_X0)==APP+0x9680760 and u.reg_read(UC_ARM64_REG_X1)==0xc2 and u.reg_read(UC_ARM64_REG_X2)==0
   self.start_calls+=1
   if self.start_drop:self.ret();return
   u.reg_write(UC_ARM64_REG_X0,OBJ);u.reg_write(UC_ARM64_REG_PC,getq(APP+0x46f07b8));return
  if APP<=pc<APP+0xa000000:
   assert pc==APP+0x2d94dd0,'observer started Sony operation '+hex(pc)
   assert u.reg_read(UC_ARM64_REG_X0)==OBJ;self.sequence_calls.append(OBJ);self.ret();return
  if pc==JIT+0x6120:
   path=string(u.reg_read(UC_ARM64_REG_X0));flags=u.reg_read(UC_ARM64_REG_X1);assert path=='/tmp_wbshd/fx3_guarded_og_v12.so'
   if flags==6:self.ret(0x1234 if self.resident else 0);return
   assert flags==2
   init,self.symbols=mapelf(bytes(self.files[path]),S2);self.current=S2;self.resident=True;self.pending=(u.reg_read(UC_ARM64_REG_LR),u.reg_read(UC_ARM64_REG_SP));u.reg_write(UC_ARM64_REG_SP,self.pending[1]-0x10000);u.reg_write(UC_ARM64_REG_LR,TRAMP);u.reg_write(UC_ARM64_REG_PC,init)
  elif pc==TRAMP:
   ret,sp=self.pending;u.reg_write(UC_ARM64_REG_SP,sp);u.reg_write(UC_ARM64_REG_X0,0x1234);u.reg_write(UC_ARM64_REG_LR,ret);u.reg_write(UC_ARM64_REG_PC,ret)
  elif pc==JIT+0x5e00:
   name=string(u.reg_read(UC_ARM64_REG_X1));value={'pthread_create':CREATE,'pthread_detach':DETACH,'usleep':SLEEP}.get(name,self.symbols.get(name,0));self.ret(0 if self.sym_fail else value)
  elif pc==CREATE:
   assert u.reg_read(UC_ARM64_REG_X1)==0 and u.reg_read(UC_ARM64_REG_X3)==0
   self.worker=u.reg_read(UC_ARM64_REG_X2);q(u.reg_read(UC_ARM64_REG_X0),123);self.ret(11 if self.create_fail else 0)
  elif pc==DETACH:assert u.reg_read(UC_ARM64_REG_X0)==123;self.ret()
  elif pc==SLEEP:
   assert u.reg_read(UC_ARM64_REG_X0) in (1000,20000,100000);self.sleeps+=1
   if self.run_worker:
    if self.sleeps==1:d(APP+0x8226d90,3)
    if self.sleeps==110:d(APP+0x831ec10,1)
    if self.sleeps==111:d(APP+0x831ec10,2)
    if self.sleeps==112:d(APP+0x831ec10,0)
    if self.sleeps>=115 and self.start_calls<=1:d(self.symbols['stop'],1)
   self.ret()
 def intr(self,u,no,_):
  assert no==2;nr=u.reg_read(UC_ARM64_REG_X8);a=[u.reg_read(UC_ARM64_REG_X0+i) for i in range(4)];self.syscalls.append(nr);ret=0
  if nr==56:
   path=string(a[1]);flags=a[2];assert path in ['/proc/self/maps','/proc/mounts','/tmp/jiritsu/libJit.so','/tmp_wbshd/fx3_guarded_og_v12.so','/tmp_wbshd/readcheck_result.txt'],path
   if path=='/proc/self/maps':self.files[path]=bytearray((f'{APP:x}-{APP+0xa000000:x} r--p 00000000 00:00 1 /usr/lib/appFw.so\n'+'\n'*80+f'{JIT:x}-{JIT+0x50000:x} r-xp 00000000 00:00 2 /usr/lib/libJiritsu.so\n'+f'{self.current:x}-{self.current+0x40000:x} r-xp 00000000 00:00 3 '+('/tmp/jiritsu/libJit.so\n' if self.current!=S2 else '/tmp_wbshd/fx3_guarded_og_v12.so (deleted)\n')).encode())
   if path=='/proc/mounts':self.files[path]=bytearray(('none /tmp_wbshd '+self.mount+' rw 0 0\n').encode())
   if flags&0x40:assert path.startswith('/tmp_wbshd/');self.files[path]=bytearray()
   if path not in self.files:ret=-2
   else:ret=self.nextfd;self.nextfd+=1;self.fds[ret]=[path,0]
  elif nr==57:pass
  elif nr==63:
   path,pos=self.fds[a[0]];b=self.files[path][pos:pos+a[2]];u.mem_write(a[1],bytes(b));self.fds[a[0]][1]+=len(b);ret=len(b)
  elif nr==64:
   path,pos=self.fds[a[0]];assert path.startswith('/tmp_wbshd/');b=bytes(u.mem_read(a[1],a[2]));self.files[path]+=b;ret=len(b)
  elif nr==35:
   path=string(a[1]);assert path=='/tmp_wbshd/fx3_guarded_og_v12.so';self.files.pop(path,None)
  elif nr==226:
   assert a[0]==(APP+0x46f07b8)&~4095 and a[1]==4096 and a[2] in (1,3);self.protects.append(tuple(a[:3]));ret=-13 if len(self.protects) in self.fail else 0
  else:raise AssertionError('forbidden syscall '+str(nr))
  u.reg_write(UC_ARM64_REG_X0,ret&0xffffffffffffffff)
 def write(self,u,access,addr,size,value,_):
  if APP<=addr<APP+0xa000000:
   assert addr==APP+0x46f07b8 and size==8,('target mutation',hex(addr),size);self.writes.append((addr,size,value))
BaseRuntime=Runtime
MPR=0x50000000;SEN=0x42000000;LOCK=STOP+0x300;UNLOCK=STOP+0x304;READ=STOP+0x500;WRITE=STOP+0x504;CLOSE=STOP+0x600;CTRL=0x72000000;MANAGER=0x73000000
for address,length in [(MPR,0x500000),(SEN,0x80000),(CTRL,0x12000),(MANAGER,8192)]:
 u.mem_map(address,length);mapped.update(range(address,address+length,4096))
E=ELFFile(io.BytesIO((stock/'libmpr.so').read_bytes()))
for segment in E.iter_segments():
 if segment['p_type']=='PT_LOAD':u.mem_write(MPR+segment['p_vaddr'],segment.data())
CB=APP+0x2e50000;CB_SLOT=MPR+0x3732d8;CALLBACK_PARAM=OBJ+0x800;IO_TABLE=OBJ+0x900
q(IO_TABLE,READ);q(IO_TABLE+8,WRITE)
q(CTRL+0x10f50,MANAGER);q(MANAGER,MANAGER+4096);q(MANAGER+4096+0x20,CLOSE)
rels={int(k):v for k,v in json.loads((ROOT/'work/appfw-relocations.json').read_text()).items()}
SLOTS={0x47cc010:STOP+0x804,0x47ccd40:STOP+0x800,0x4708c70:APP+0x4316878,0x47c63c8:APP+0x247a690,0x46f07b8:APP+0x2d94dd0,0x46f23e0:APP+0x2daaa08,0x46e5450:APP+0x2b6f1e8,0x46ea0b0:APP+0x2d2e950,0x4755ad0:APP+0x3d24150}
q(APP+0x47cc010,STOP+0x804)
for a,v in rels.items():
 if 0x4316878<=a<0x4316878+297*8:q(APP+a,APP+v)
profile=json.loads((ROOT/'work/og-profile-v7.json').read_text());pool=bytes(profile['pool']);sites=profile['sites'];guards=profile['guards']
header=(PKG/'source/og_l5_records.h').read_text()
import re
ro=tuple(int(x,0) for x in re.findall(r'0x[0-9a-f]+|\d+',header.split('rec_offs[REC_BYTES] = {',1)[1].split('}',1)[0]));assert len(ro)==62
stocks=bytes(int(x,16) for x in re.findall(r'0x([0-9a-f]{2})\b',header.split('rec_stock',1)[1].split('rec_new',1)[0]));assert len(stocks)==248
model={};norm=lambda dom,a:(2 if dom==4 else dom,a)
def put_model(dom,a,b):
 for i,v in enumerate(b):model[norm(dom,a+i)]=v
def get_model(dom,a,n):return bytes(model[norm(dom,a+i)] for i in range(n))
for dom,g,n,pad,off,pad2,a in guards:put_model(dom,a,pool[off:off+n])
for dom,g,n,step,old,new,a in sites:put_model(dom,a,pool[old:old+n])
LCTRL=0x2000000;LOBJ=0x2100000;LIDS=0x2200000;LRECS=0x2300000
put_model(0,0x127ab68,struct.pack('<I',LCTRL));put_model(0,LCTRL+0x698,struct.pack('<I',LOBJ));put_model(0,LOBJ,struct.pack('<6I',0,2,LIDS,0,LRECS,0));put_model(0,LIDS,struct.pack('<2I',0x820,0x8c0))
for r in range(2):
 put_model(0,LRECS+r*0x15c,bytes((i*7)&255 for i in range(0x15c)))
 for k,off in enumerate(ro):put_model(0,LRECS+r*0x15c+off,stocks[r*124+k:r*124+k+1])
baseline=model.copy()
class ToggleRuntime(BaseRuntime):
 def __init__(self):
  super().__init__();self.depth=0;self.io_opened=False;self.io_writes=0;self.enter_error=0;self.fail_io_write=0;self.bad_entry=False;self.original_records=0;self.original_modes=0;self.cb_calls=0;self.closed=0
 def code(self,u,pc,size,_):
  if pc in (APP+0x2e76680,APP+0x2c596c8):raise AssertionError("explicit recording exit/resume called")
  if self.resident:
   if pc==self.symbols.get('io_initialize'):self.ret(1);return
   if pc==self.symbols.get('io_mpr_base'):self.ret(MPR);return
   if pc==self.symbols.get('io_open'):assert not self.io_opened;self.io_opened=True;self.ret(1);return
   if pc==self.symbols.get('io_close'):self.io_opened=False;self.ret();return
   if pc==self.symbols.get('io_operations'):self.ret(IO_TABLE);return
  if pc==JIT+0x5e00:
   name=string(u.reg_read(UC_ARM64_REG_X1))
   if name in ('_ZN2ux6gfxeng10TextSprite9setStringEj','_ZN2ux6gfxeng10TextSprite9setStringEPKc'):
    bad=getattr(self,'text_resolve_bad',0);self.ret((0 if bad==1 else APP+0x15918c0) if bad else STOP+(0x800 if name.endswith('Ej') else 0x804));return
   if name in ('pthread_mutex_lock','pthread_mutex_trylock','pthread_mutex_timedlock','pthread_mutex_unlock','_ZN3mpr15g_integApiMutexE'):raise AssertionError('foreign mutex API resolved')
   extra={'pthread_mutex_lock':LOCK,'pthread_mutex_unlock':UNLOCK,'_ZN3mpr15g_integApiMutexE':MPR+0x372190,'_ZN3mpr26gp_evtEnterRecFinishedFuncE':CB_SLOT}
   if name in APIS:self.ret(FSYS+APIS[name]);return
   if name=='g_fsysStatus':self.ret(FSYS+0xb6728);return
   if name in extra:self.ret(extra[name]);return
  if pc in [LOCK,UNLOCK]:
   assert u.reg_read(UC_ARM64_REG_X0)==MPR+0x372190
   self.depth+=(1 if pc==LOCK else -1);assert self.depth in [0,1];self.ret();return
  if pc in [READ,WRITE]:
   dom,a,p,n=[u.reg_read(UC_ARM64_REG_X0+i) for i in range(4)];assert self.io_opened and 0<n<=4096
   if pc==READ:u.mem_write(p,get_model(dom,a,n));self.ret(1)
   else:
    assert self.depth==0 and get32(APP+0x8226d90)==2;self.io_writes+=1
    if self.io_writes==self.fail_io_write:self.ret(0)
    else:put_model(dom,a,bytes(u.mem_read(p,n)));self.ret(1)
   return
  if APP+0x247a608<=pc<APP+0x247a678:return # Execute the stock picker-close wrapper.
  if pc==CLOSE:
   assert u.reg_read(UC_ARM64_REG_X0)==MANAGER and u.reg_read(UC_ARM64_REG_X1)==CTRL+0x10f48
   self.closed+=1;d(APP+0x822d400,0x1f40);self.ret();return
  if pc==APP+0x2c596c8:
   assert not self.depth
   assert [u.reg_read(UC_ARM64_REG_X0+i) for i in range(3)]==[APP+0x9680760,0xc2,0]
   self.start_calls+=1
   if self.start_drop:self.ret();return
   d(OBJ+0x1c0,9);d(OBJ+0x1cc,9);d(OBJ+0x1e8,2 if self.bad_entry else 4);d(OBJ+0x47c,0)
   u.reg_write(UC_ARM64_REG_X0,OBJ);u.reg_write(UC_ARM64_REG_PC,getq(APP+0x46f07b8));return
  if pc==SLEEP and getattr(self,'event_pending',False):
   self.sleeps+=1
   if self.sleeps>=getattr(self,'deliver_at',55):
    self.event_pending=False;u.mem_write(CALLBACK_PARAM,struct.pack('<3I',0x1031,123,self.enter_error));u.reg_write(UC_ARM64_REG_X0,CALLBACK_PARAM);u.reg_write(UC_ARM64_REG_PC,getq(CB_SLOT));return
   self.ret();return
  if pc==APP+0x2d94dd0:
   assert u.reg_read(UC_ARM64_REG_X0)==OBJ;self.sequence_calls.append(OBJ)
   if getattr(self,'linger_queue',False):self.lookup_busy=True
   if getattr(self,'defer_enter',False):self.event_pending=True;self.deliver_at=self.sleeps+4;self.ret();return
   if getattr(self,'drop_enter',False):self.ret();return
   u.mem_write(CALLBACK_PARAM,struct.pack('<3I',0x1031,123,self.enter_error));u.reg_write(UC_ARM64_REG_X0,CALLBACK_PARAM);u.reg_write(UC_ARM64_REG_PC,getq(CB_SLOT));return
  if pc==CB:
   assert u.reg_read(UC_ARM64_REG_X0)==CALLBACK_PARAM;self.cb_calls+=1;self.ret();return
  if pc==APP+0x2daaa08:
   self.original_records+=1;self.ret();return
  if pc in [APP+0x2b6f1e8,APP+0x2d2e950]:
   self.original_modes+=1;self.ret();return
  super().code(u,pc,size,_)
 def intr(self,u,no,_):
  nr=u.reg_read(UC_ARM64_REG_X8)
  if nr==56:
   path=string(u.reg_read(UC_ARM64_REG_X1))
   if path=='/proc/self/maps':
    current_path='/tmp_wbshd/fx3_guarded_og_v12.so (deleted)' if self.current==S2 else '/tmp/jiritsu/libJit.so'
    text=f'{APP:x}-{APP+0xa000000:x} r--p 00000000 00:00 1 /usr/lib/appFw.so\n'+'\n'*80+f'{JIT:x}-{JIT+0x50000:x} r-xp 00000000 00:00 2 /usr/lib/libJiritsu.so\n'+f'{MPR:x}-{MPR+0x2e2000:x} r-xp 00000000 00:00 3 /usr/lib/libmpr.so\n'+f'{MPR+0x2f2000:x}-{MPR+0x500000:x} rw-p 002e2000 00:00 3 /usr/lib/libmpr.so\n'+f'{SEN:x}-{SEN+0x80000:x} r-xp 00000000 00:00 4 /usr/lib/libsencore.so\n'+f'{self.current:x}-{self.current+0x80000:x} r-xp 00000000 00:00 5 {current_path}\n'
    text+=f'{FSYS:x}-{FSYS+0x200000:x} r-xp 00000000 00:00 8 /usr/lib/libInfraFsys.so\n';self.files[path]=bytearray(text.encode());r=self.nextfd;self.nextfd+=1;self.fds[r]=[path,0];u.reg_write(UC_ARM64_REG_X0,r);return
  if nr==226:
   a=[u.reg_read(UC_ARM64_REG_X0+i) for i in range(3)]
   assert a[0] in {((APP+x)&~4095) for x in SLOTS}|{CB_SLOT&~4095} and a[1]==4096 and a[2] in [1,3]
   self.protects.append(tuple(a));u.reg_write(UC_ARM64_REG_X0,(-13 if len(self.protects) in self.fail else 0)&0xffffffffffffffff);return
  super().intr(u,no,_)
 def write(self,u,access,a,n,value,_):
  if APP<=a<APP+0xa000000 or MPR<=a<MPR+0x500000:
   assert a in {APP+x for x in SLOTS}|{CB_SLOT} and n==8,('unexpected native target write',hex(a),n)
   self.writes.append((a,n,value))
rt=ToggleRuntime()
for lo,hi in [(APP,APP+0xa000000-1),(JIT+0x5e00,JIT+0x6120),(TRAMP,STOP+0x1000),(S1,S1+0x80000-1),(S2,S2+0x80000-1),(REST,REST+0x80000-1)]:u.hook_add(UC_HOOK_CODE,lambda *a:rt.code(*a),begin=lo,end=hi)
u.hook_add(UC_HOOK_INTR,lambda *a:rt.intr(*a));u.hook_add(UC_HOOK_MEM_WRITE,lambda *a:rt.write(*a))
def call(addr,*args):
 u.reg_write(UC_ARM64_REG_SP,STACK+0x2f000);u.reg_write(UC_ARM64_REG_LR,STOP)
 for i,a in enumerate(args):u.reg_write(UC_ARM64_REG_X0+i,a)
 u.emu_start(addr,STOP,count=100000000);assert u.reg_read(UC_ARM64_REG_PC)==STOP,hex(u.reg_read(UC_ARM64_REG_PC));return u.reg_read(UC_ARM64_REG_X0)
def install():
 init,_=mapelf(apply,S1);rt.current=S1;call(init);return bytes(rt.files.get('/tmp_wbshd/readcheck_result.txt',b'')).decode()
def remove():
 rt.files['/tmp/jiritsu/libJit.so']=bytearray(restore);init,_=mapelf(restore,REST);rt.current=REST;call(init);return bytes(rt.files.get('/tmp_wbshd/readcheck_result.txt',b'')).decode()
def reset():
 global rt,model
 rt=ToggleRuntime();model=baseline.copy()
 for off,before in SLOTS.items():q(APP+off,before)
 q(CB_SLOT,CB);q(APP+0x47cc010,STOP+0x804)
 for a,v in rels.items():
  if 0x4316878<=a<0x4316878+297*8:q(APP+a,APP+v)
 d(APP+0x8226d90,4);d(APP+0x831e9c4,9);d(APP+0x8319b6c,9);d(APP+0x8319b68,9);d(APP+0x8319bf4,4);d(APP+0x831ec10,0);d(APP+0x822d3d0,0x2f);d(APP+0x822d400,0x289)
def request(value):
 d(APP+0x822d400,0x1f50);d(APP+0x822d40c,0x2000+value)
 return call(getq(APP+0x47c63c8),CTRL,0x99)
def report():
 return call(rt.symbols['fx3_toggle_report'],OBJ+0xa00,1024),string(OBJ+0xa00)
