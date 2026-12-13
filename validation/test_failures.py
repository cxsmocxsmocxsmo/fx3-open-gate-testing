from pathlib import Path
s=Path('work/test_guarded_v12.py').read_text();exec(compile(s[:s.index('setup();action(1);on=report()')],'v12_fixture','exec'))
private=json.loads(Path('work/guarded-v12-test-symbols.json').read_text());arm='';Parent=ToggleRuntime
class FaultRuntime(Parent):
 def code(self,u,pc,size,data):
  global arm
  if pc==SLEEP and arm in ('clear_active','hold_active'):
   if arm=='clear_active':d(S2+private['active'],0);arm=''
  if pc==GUARD_RETURN:
   args,lr=self.pending_write
   if u.reg_read(UC_ARM64_REG_X0)==0:
    self.pending_write=None;u.reg_write(UC_ARM64_REG_LR,lr);self.ret(0);return
   record_written=args[0]==0 and args[1]==RECS and args[3]==0x15c
   drop=arm=='drop_site' and args[0]==sites[0][0] and args[1]==sites[0][-1]
   super().code(u,pc,size,data)
   if record_written and arm=='after_record':d(S2+private['active'],1);arm='clear_active'
   if record_written and arm=='scribble_sensor':put_model(0,RECS+6,b'\x7f');arm=''
   if drop:
    dom,g,n,step,old,new,a=sites[0];put_model(dom,a,pool[old:old+n]);arm=''
   return
  super().code(u,pc,size,data)
ToggleRuntime=FaultRuntime
RECS=0x2300000
def boundary(u,pc,size,_):
 global arm
 p=u.reg_read(UC_ARM64_REG_X1);n=u.reg_read(UC_ARM64_REG_X2);line=bytes(u.mem_read(p,n))
 if b'phase=0x520 detail=0x0\n' in line:
  if arm in ('at_record','permanent_active'):
   d(S2+private['active'],1);arm='clear_active' if arm=='at_record' else 'hold_active'
  elif arm=='mode_conflict':d(APP+0x8226d90,3);arm=''
 if b'phase=0x500 detail=0x3\n' in line and arm=='stale_record':
  off=6
  put_model(0,RECS+off,b'\x7f');arm=''
u.hook_add(UC_HOOK_CODE,boundary,begin=FSYS+0x31d94,end=FSYS+0x31d94)
def diag(i):return call(rt.symbols['tx_diag'],i)
for point in ('at_record','after_record'):
 setup();arm=point;action(1);assert 'READY=0x1' in report() and diag(0)==0 and call(rt.symbols['backend_guard_diag'],10)>0
 print('PASS bounded callback settling at '+point+' avoids instant sensor-stage abort and retains the real per-write gate',flush=True)

setup();arm='mode_conflict';action(1);r=report()
assert 'ERROR=0xa0000000' in r and 'READY=0x0' in r and 'APPLIED=0xffffffff' in r
assert diag(0)==0xa0000000 and diag(1)!=0 and diag(2)==2 and diag(4)==3 and diag(6)==RECS and diag(7)==348
assert call(rt.symbols['backend_guard_diag'],0)&32
Path('work/guarded-v12-mode-conflict-report.txt').write_text(remove())
print('PASS Movie-context loss refuses writes, keeps originala0000000 separate from rollback error and exact record-write evidence; unknown recovery never READY',flush=True)

setup();arm='drop_site';action(1);assert diag(0)==0xc0000000 and diag(2)==1 and diag(1)==0
assert diag(4)==2 and diag(6)==sites[0][-1] and diag(8)==1 and diag(9)!=diag(10) and model==baseline
print('PASS immediate readback catches silently lost write at its actual site, retains expected/actual bytes and verifies clean rollback',flush=True)

setup();arm='scribble_sensor';action(1)
assert diag(0)==0xd0000000 and diag(1)==0xe2000000 and diag(2)==2
assert diag(13)==RECS+6 and diag(14)==1 and diag(15)==1 and diag(17)==0x7f
assert get_model(0,RECS+6,1)==b'\x7f'
print('PASS foreign sensor byte is preserved; primary readback and rollback ownership errors retain distinct exact-byte evidence',flush=True)

setup();arm='stale_record';action(1);assert rt.io_writes==0 and diag(0)==0x90000000 and diag(6)==RECS+6 and diag(10)==0x7f
print('PASS runtime record changed after preflight is found before any profile write, with exact owned-byte mismatch evidence',flush=True)

setup();arm='permanent_active';action(1);r=report();wait=call(rt.symbols['backend_guard_diag'],10)
assert diag(0)==0xa0000000 and diag(2)==2 and wait==1000 and 'READY=0x0' in r
assert rt.sleeps<500
print('PASS persistent callback contention exhausts one1000ms shared budget; rollback does not repeat unbounded waits or bypass guard',flush=True)
print('LIMIT injected native activity/IO; not a physical reproduction or recording-success proof',flush=True)
