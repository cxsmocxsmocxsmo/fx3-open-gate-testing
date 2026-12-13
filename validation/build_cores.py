from pathlib import Path
import subprocess
root=Path.cwd();zig=root/'work/firmware-venv/Lib/site-packages/ziglang/zig.exe';p=root/'outputs/FX3-Open-Gate-Guarded-V12';b=root/'work/dummy-menu-build'
(b/'v12-core-stubs.c').write_text('typedef unsigned int u32;typedef unsigned long long u64;u32 tx_checkpoint(u32 a,u64 b){(void)a;(void)b;return 1;}u32 io_checkpoint(u32 a,u64 b){(void)a;(void)b;return 1;}static u32 quiet=1;u32 io_write_allowed(void){return quiet;}void test_set_quiet(u32 q){quiet=q;}')
for core,name in [('transaction','transaction-core.so'),('io_bridge','io-core.so')]:
 objs=[]
 for src in [p/'source'/(core+'.c'),b/'v12-core-stubs.c']:
  o=b/('v10-'+src.stem+'.o');objs.append(o);subprocess.run([str(zig),'-cc1','-triple','aarch64-unknown-linux-gnu','-emit-obj','-Oz','-ffreestanding','-mrelocation-model','pic','-pic-level','2','-fno-jump-tables','-I',str(p/'source'),'-o',str(o),'-x','c',str(src)],check=True)
 subprocess.run([str(zig),'ld.lld','-shared','--no-undefined','-Bsymbolic','-z','max-page-size=4096',*[str(o) for o in objs],'-o',str(p/'validation'/name)],check=True)
