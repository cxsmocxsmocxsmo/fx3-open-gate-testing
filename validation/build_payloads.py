from pathlib import Path
import subprocess,json,hashlib,io
from elftools.elf.elffile import ELFFile
root=Path.cwd();out=root/'outputs/FX3-Open-Gate-Guarded-V12';src=out/'source';build=root/'work/dummy-menu-build';zig=root/'work/firmware-venv/Lib/site-packages/ziglang/zig.exe'
reports={}
for step,names in [('D21',['dummy_menu','fx3_descriptors','fx3_bridge','transaction','io_bridge','backend','resource_check','card_log','resident_loader']),('D22',['restore_loader'])]:
 objs=[]
 for name in names:
  obj=build/(step+'_'+name+'.o');objs.append(obj)
  subprocess.run([str(zig),'-cc1','-triple','aarch64-unknown-linux-gnu','-emit-obj','-Oz','-ffreestanding','-mrelocation-model','pic','-pic-level','2','-fvisibility=hidden','-fno-jump-tables','-Wall','-Wextra','-Werror','-DFX3_DUMMY_RESIDENT','-I',str(src),'-o',str(obj),'-x','c',str(src/(name+'.c'))],check=True)
 binary=out/('libJit_fx3_'+step+'.so')
 subprocess.run([str(zig),'ld.lld','--strip-all','-shared','-soname','libJit.so','-Bsymbolic','--no-undefined','-z','now','-z','max-page-size=4096','-init','_init',*[str(p) for p in objs],'-o',str(binary)],check=True)
 e=ELFFile(io.BytesIO(binary.read_bytes()));rel=[]
 for s in e.iter_sections():
  if s['sh_type']=='SHT_RELA':rel.extend(r['r_info_type'] for r in s.iter_relocations())
 assert binary.stat().st_size<65520 and set(rel)<={1027}
 init=next(t['d_val'] for t in e.get_section_by_name('.dynamic').iter_tags() if t['d_tag']=='DT_INIT');assert init
 reports[step]={'sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),'bytes':binary.stat().st_size,'relative_relocations':len(rel),'init':hex(init)}
 print(step,reports[step])
(out/'PAYLOAD-BUILD.json').write_text(json.dumps(reports,indent=2))
# Verify the hand-encoded dl* identity gates against actual stock FX3 bytes.
p=root/'work/fx3-unpacked/firmware.tar_unpacked/0700_part_image/dev/nflasha15_unpacked/lib/libJiritsu.so'
b=p.read_bytes();assert b[0x5e00:0x5e10]==bytes.fromhex('100200b011e640f91022079120021fd6');assert b[0x6120:0x6130]==bytes.fromhex('1002009011ae41f910620d9120021fd6')
print('PASS dlopen/dlsym guards match stock FX3 libJiritsu')

