from pathlib import Path
s=Path('work/test_guarded_v12.py').read_text();exec(compile(s[:s.index('setup();action(1);on=report()')],'v10_resource_fixture','exec'))
# Check every output node, beyond the sixteen diagnostic samples, including the final pool slot.
setup();row=bytearray(0x50);struct.pack_into('<I',row,0x14,0xb00000);struct.pack_into('<I',row,0x24,0x3f1);put_model(0,POOL+(0x580-1)*0x50,row);action(1);assert rt.io_writes==0 and 'ERROR=0xda04' in report()
setup()
for i in range(24):
 row=bytearray(0x50);struct.pack_into('<I',row,0x14,0xca8000);struct.pack_into('<I',row,0x24,0x3f1);put_model(0,POOL+(50+i)*0x50,row)
action(1);r=report();assert 'RESOURCE_MATCHES=0x20' in r and 'RESOURCE_SAMPLES=0x10' in r and 'ON_SUCCESSES=0x1' in r
setup();put_model(0,POOL,bytes(POOL_BYTES));action(1);r=report();assert 'RESOURCE_STATUS=0x2' in r and 'RESOURCE_MATCHES=0x0' in r and 'RESOURCE_MIN_BYTES=0x0' in r and 'ON_SUCCESSES=0x1' in r
setup();put_model(0,0x13f8b30,struct.pack('<I',POOL+1));action(1);assert 'ERROR=0xda02' in report() and rt.io_writes==0
print('PASS final-node undersize refusal, all32 units checked with bounded16 samples, known-layout future-capacity route with no current output allocations, misaligned pool refusal')
print('LIMIT only known CP output allocation capacity; no native allocator or DMA hardware execution')
