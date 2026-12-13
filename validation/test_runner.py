from pathlib import Path
import importlib.util,re
p=Path('outputs/FX3-Open-Gate-Guarded-V12/run_guarded_og_test.py');sp=importlib.util.spec_from_file_location('v10_runner',p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
on=Path('work/guarded-v12-on.txt').read_text();off=Path('work/guarded-v12-off.txt').read_text();assert m.classify_report(on) and m.classify_report(off)
def reject(s):
 try:m.classify_report(s)
 except RuntimeError:return
 raise AssertionError('accepted invalid V10 state')
for before,after in [('BUSY=0x0','BUSY=0x1'),('ACTIVE=0x0','ACTIVE=0x1'),('FAULT=0x0','FAULT=0x1'),('ERROR=0x0','ERROR=0xda04'),('SUCCESS=0x1','SUCCESS=0x0'),('NATIVE_REQUESTS=0x2','NATIVE_REQUESTS=0x1'),('APPLIED=0x1','APPLIED=0x0'),('PLAYBACK=0x1','PLAYBACK=0x0'),('SAVED_MODE=0x3','SAVED_MODE=0x4'),('OP_PREFLIGHT=0x1','OP_PREFLIGHT=0x0'),('APPLYING=0x0','APPLYING=0x1'),('NATIVE_STAGE=0x0','NATIVE_STAGE=0x1'),('CARD_ERROR=0x0','CARD_ERROR=0xc009'),('RESOURCE_STATUS=0x2','RESOURCE_STATUS=0x1'),('RESOURCE_ERROR=0x0','RESOURCE_ERROR=0xda04'),('RESOURCE_SNAPSHOTS=0x2','RESOURCE_SNAPSHOTS=0x1'),('RESOURCE_POOL=0x2400000','RESOURCE_POOL=0xfffffff0'),('RESOURCE_MIN_BYTES=0xca8000','RESOURCE_MIN_BYTES=0xb00000'),('RESOURCE_MATCHES=0x8','RESOURCE_MATCHES=0x9'),('RESOURCE_SAMPLES=0x8','RESOURCE_SAMPLES=0x7'),('RESOURCE_NEEDED_BYTES=0xbb8000','RESOURCE_NEEDED_BYTES=0x100'),('INITIAL_ON=MOVIE_OR_PHOTO_RESOURCE_GATED','INITIAL_ON=FRESH_PHOTO_ONLY'),('COLD_BOOT_REQUIRED:','UNCERTAIN:')]:
 assert before in on,before;reject(on.replace(before,after))
assert 'WARM_STOCK_MOVIE=0x1' in on
reject(off.replace('OFF_SUCCESSES=0x1','OFF_SUCCESSES=0x0'))
reject(on+'SUCCESS=0x1\n');reject(re.sub(r'^HOOK_DETAIL:.*\n','',on,count=1,flags=re.M));reject(re.sub(r'^MODE_EVENT:.*\n','',on,count=1,flags=re.M));reject(re.sub(r'^RESOURCE_UNIT:.*\n','',on,count=1,flags=re.M));reject(re.sub(r'^ELAPSED_MS=0x[0-9a-f]+$','ELAPSED_MS=0x100',on,flags=re.M))
assert m.classify_report(off.replace('CARD_DRIVE=0x43','CARD_DRIVE=0x44').replace('LOG_PATH=C:','LOG_PATH=D:'))
us=on.replace('\nEPOCH=0x2\n','\nEPOCH=0x3\n').replace('SYSTEM_MODE=0x3','SYSTEM_MODE=0x4').replace('CURRENT_MODE=0x3','CURRENT_MODE=0x4').replace('LAST_TARGET=0x3','LAST_TARGET=0x4');assert m.classify_report(us)
r=off.replace('REQUESTED=0x0','REQUESTED=0x4').replace('PLAYBACK=0x1','PLAYBACK=0x0').replace('SUCCESS=0x1','SUCCESS=0x0').replace('RESOURCE_STATUS=0x2','RESOURCE_STATUS=0x0');assert m.classify_report(r)
raw=m.decode_log(on)
for a,b in [(b'phase=0x860 detail=0x3',b'phase=0x860 detail=0x2'),(b'phase=0x820 detail=0x200000000',b'phase=0x820 detail=0x300000000'),(b'phase=0x882 detail=0x800ca8000',b'phase=0x882 detail=0x800bb8000'),(b'phase=0x870 detail=0x0',b'phase=0x870 detail=0x3'),(b'phase=0x881',b'phase=0x999')]:
 changed=raw.replace(a,b);assert changed!=raw,a;reject(on.replace(raw.hex(),changed.hex()))
assert m.summarize_log(raw+b'seq=0xdead')['incomplete_tail'];reject(on.replace(raw.hex(),(raw+b'seq=0xdead').hex()))
for value in ['CARD_LOG_HEX=0\n','CARD_LOG_HEX=zz\n','CARD_LOG_HEX='+'00'*24577+'\n','CARD_LOG_HEX=00\nCARD_LOG_HEX=00\n']:
 try:m.decode_log(value)
 except RuntimeError:pass
 else:raise AssertionError('accepted malformed export')
print('PASS Movie-boot On with warm history and automatic Off routes; resource capacity/pool/sample gates and before-write checkpoint order; timing; ten hooks; recovery separation; later USB state; malformed/torn export refusal')
print('LIMIT synthetic compiled-integration reports; no physical Movie-boot recording proof')

for before,after in [('READY=0x1','READY=0x0'),('POST_MOVIE_CHECK=0x1','POST_MOVIE_CHECK=0x0'),('CTX_MODE=0x3','CTX_MODE=0x2'),('CTX_RECORD=0x0','CTX_RECORD=0x1')]:
 assert before in on;reject(on.replace(before,after))
raw=m.decode_log(on);changed=raw.replace(b'phase=0x8a1 ',b'phase=0x999 ');assert raw!=changed;reject(on.replace(raw.hex(),changed.hex()))
print('PASS V12 requires READY and post-Movie readback/context/checkpoint; rejects earlier partial success')

for a,b in [('TX_PRIMARY=0x0','TX_PRIMARY=0xa0000000'),('TX_ROLLBACK=0x0','TX_ROLLBACK=0xe6000000'),('TX_RECOVERY=0x0','TX_RECOVERY=0x2')]:
 assert a in on;reject(on.replace(a,b))
reject(re.sub(r'^GUARD_DETAIL:.*\n','',on,count=1,flags=re.M));reject(re.sub(r'^EVENT_PHASE:.*\n','',on,count=1,flags=re.M))
print('PASS V12 primary/rollback/guard/native-phase evidence validation and success refuses any unverified recovery')
