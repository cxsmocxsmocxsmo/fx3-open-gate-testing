from pathlib import Path
s=Path('work/test_guarded_v12.py').read_text();exec(compile(s[:s.index('setup();action(1);on=report()')],'v11_fixture','exec'))
arm='';seen_preflight=False
private=json.loads(Path('work/guarded-v12-test-symbols.json').read_text())
def boundary(u,pc,n,_):
 global seen_preflight,arm
 p=u.reg_read(UC_ARM64_REG_X1);size=u.reg_read(UC_ARM64_REG_X2);line=bytes(u.mem_read(p,size))
 if b'phase=0x870 ' in line:
  seen_preflight=True
  if arm=='transient_callback':d(S2+private['active'],1)
 if arm=='foreign_movie' and b'phase=0x8a0 ' in line:
  dom,g,n,step,old,new,a=sites[0];put_model(dom,a,pool[old:old+n]);arm=''
 if arm=='epoch_changed' and b'phase=0x8a0 ' in line:arm='epoch_sleep'
u.hook_add(UC_HOOK_CODE,boundary,begin=FSYS+0x31d94,end=FSYS+0x31d94)
Parent=ToggleRuntime
class RegressionRuntime(Parent):
 def code(self,u,pc,size,data):
  global arm
  if pc==SLEEP and arm=='epoch_sleep':
   d(S2+private['epoch'],get32(S2+private['epoch'])+1);arm=''
  if pc==SLEEP and seen_preflight and arm=='transient_callback':
   d(S2+private['active'],0);arm=''
  if pc==SLEEP and seen_preflight and arm=='early_rec':
   arm='';d(OBJ+0x314,0);u.reg_write(UC_ARM64_REG_X0,OBJ);u.reg_write(UC_ARM64_REG_PC,getq(APP+0x46f23e0));return
  super().code(u,pc,size,data)
ToggleRuntime=RegressionRuntime

setup();arm='transient_callback';seen_preflight=False;action(1);r=report()
assert 'READY=0x1' in r and 'FAULT=0x0' in r
assert b'phase=0x892 detail=0x1\n' in bytes(card_files[logfile()])
print('PASS callback activity immediately after preflight is captured and settled for500ms instead of V10 instant abort; full write gate still runs',flush=True)

setup();seen_preflight=False;arm='';assert call(rt.symbols['backend_request'],1)==1
d(OBJ+0x314,0);call(getq(APP+0x46f23e0),OBJ);assert rt.record_cancels==[1]
call(rt.worker,0);assert 'READY=0x1' in report()
print('PASS REC is cancelled between accepted request and worker scheduling, before activation starts',flush=True)

setup();arm='early_rec';seen_preflight=False;action(1);r=report()
assert 'READY=0x1' in r and 'POST_MOVIE_CHECK=0x1' in r and rt.record_cancels==[1]
assert 'RECORD_BLOCKS=0x1' in r and 'CTX_STAGE=0x898' in r
d(OBJ+0x314,0);call(getq(APP+0x46f23e0),OBJ);assert rt.record_cancels==[1,0]
print('PASS compiled REC hook cancels an early start during post-preflight settling, activation completes READY; fresh start delegates normally after READY',flush=True)

setup();arm='foreign_movie';seen_preflight=False;action(1);r=report()
assert 'READY=0x0' in r and 'POST_MOVIE_CHECK=0x0' in r and 'ON_SUCCESSES=0x0' in r and 'FAULT=0x1' in r
assert rt.mode_requests==[(2,0),(3,0)]
print('PASS native Movie rebuild resetting a profile byte is detected by fresh read-only preflight; no READY or successful-On publication',flush=True)

setup();arm='epoch_changed';seen_preflight=False;action(1);r=report()
assert 'READY=0x0' in r and 'ERROR=0xd90e' in r and 'ON_SUCCESSES=0x0' in r
print('PASS native transition epoch changing during final verification/settling prevents READY even when profile bytes match',flush=True)

setup();rt.foreign_after_photo=True;action(1);r=report();assert rt.io_writes==0 and 'FAULT=0x1' in r and 'APPLIED=0x0' in r
before=rt.original_modes;rt.pending_mode=(3,0,0);d(APP+0x8226d90,3);d(OBJ+0xf6d8,3);d(OBJ+0xf6dc,2)
call(getq(APP+0x46ea0b0),OBJ);assert rt.original_modes==before+1 and get32(APP+0x8226da4)==3
# These exact callbacks were suppressed by V10's blanket fault guard.
d(OBJ+0x1c0,9);d(OBJ+0x1cc,9);d(OBJ+0x1e8,4);before=rt.original_modes;call(getq(APP+0x46e5450),OBJ);assert rt.original_modes==before+1
d(OBJ+0x314,0);call(getq(APP+0x46f23e0),OBJ);assert rt.record_cancels[-1]==1
print('PASS pre-apply stock fault keeps native transition/format/pin completion delegates alive while REC remains cancelled; no profile writes',flush=True)

print('LIMIT native queues/resources and REC delegate are modeled; companion stock instruction test checks cancellation never calls StartRec; physical hang not reproduced',flush=True)
