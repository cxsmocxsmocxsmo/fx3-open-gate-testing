from pathlib import Path
import subprocess,io,json
from elftools.elf.elffile import ELFFile
p=Path('outputs/FX3-Open-Gate-Guarded-V12');b=Path('work/dummy-menu-build');zig=Path('work/firmware-venv/Lib/site-packages/ziglang/zig.exe').resolve();names=['dummy_menu','fx3_descriptors','fx3_bridge','transaction','io_bridge','backend','resource_check','card_log','resident_loader']
subprocess.run([str(zig),'ld.lld','-shared','-soname','libJit.so','-Bsymbolic','--no-undefined','-z','now','-z','max-page-size=4096','-init','_init',*[str(b/('D21_'+n+'.o')) for n in names],'-o','work/guarded-v12-debug.so'],check=True)
e=ELFFile(io.BytesIO(Path('work/guarded-v12-debug.so').read_bytes()));f=ELFFile(io.BytesIO((p/'libJit_fx3_D21.so').read_bytes()))
for a,c in zip([s for s in e.iter_segments() if s['p_type']=='PT_LOAD'],[s for s in f.iter_segments() if s['p_type']=='PT_LOAD']):
 assert a['p_vaddr']==c['p_vaddr'];start=64 if a['p_vaddr']==0 else 0;assert a.data()[start:]==c.data()[start:]
symbols={s.name:s['st_value'] for s in e.get_section_by_name('.symtab').iter_symbols() if s['st_value']}
Path('work/guarded-v12-test-symbols.json').write_text(json.dumps({k:symbols[k] for k in ['active','ready','fault','epoch']}))
print('PASS symbol-bearing test ELF has identical loadable code/data; only section-table fields in ELF header differ')
