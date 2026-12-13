from pathlib import Path
import json,struct
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import *
stock=Path('work/fx3-unpacked/firmware.tar_unpacked/0700_part_image/dev/nflasha15_unpacked/lib/libmpr.so').read_bytes();design=json.loads(Path('outputs/FX3-Open-Gate-Guarded-V12/METADATA-PROVENANCE.json').read_text());patched=bytearray(stock)
for p in design['new_sites']:
 a=int(p['va'],16);old=bytes.fromhex(p['old']);new=bytes.fromhex(p['new']);assert stock[a:a+len(old)]==old;patched[a:a+len(new)]=new

def run(blob,w,h,aspect):
 u=Uc(UC_ARCH_ARM64,UC_MODE_ARM);u.mem_map(0,0x2e2000);u.mem_write(0,bytes(blob[:0x2e192c]));u.mem_map(0x10000000,0x10000);param=0x10001000;frame=0x10003000;u.mem_write(frame,b'\xa5'*0xe0);u.mem_write(param+0x48,struct.pack('<I',aspect));u.mem_write(param+0x5c,struct.pack('<HH',w,h));u.reg_write(UC_ARM64_REG_X20,param);u.reg_write(UC_ARM64_REG_X21,frame+0x70);u.reg_write(UC_ARM64_REG_X26,frame+0x6c);u.reg_write(UC_ARM64_REG_X29,frame);u.reg_write(UC_ARM64_REG_X24,frame+0x88)
 u.emu_start(0x25025c,0x2502a0);out=bytes(u.mem_read(frame,0xe0));return u,out,frame
for w,h,aspect,expected,valid in [(3840,2160,1,2560,0),(4096,2160,2,2160,1),(1920,1080,1,1080,1),(1280,720,1,720,1),(7680,4320,1,4320,1)]:
 u,b,frame=run(patched,w,h,aspect);width,height=struct.unpack_from('<II',b,0x70);assert (width,height,b[0x78],struct.unpack_from('<I',b,0x7c)[0])==(w,expected,valid,aspect)
 assert struct.unpack_from('<Q',b,0x88)[0]==frame+0x98 and struct.unpack_from('<Q',b,0x90)[0]==0 and b[0x98]==0
 assert b[:0x70]==b'\xa5'*0x70 and b[0xb0:]==b'\xa5'*0x30 and u.reg_read(UC_ARM64_REG_X2)==frame+0x70 and u.reg_read(UC_ARM64_REG_X1)&0xffffffff==0xffffffff
 print('PASS actual native guarded NRT block:',w,h,'aspect',aspect,'->',width,height,'explicit aspect valid',b[0x78],'; valid empty-string object and adjacent stack preserved')
# Off restores every instruction exactly; nominal VideoFrame/Device calls stay byte-identical.
restored=bytearray(patched)
for p in design['new_sites']:
 a=int(p['va'],16);old=bytes.fromhex(p['old']);restored[a:a+len(old)]=old
assert restored==stock
u,b,_=run(restored,3840,2160,1);assert struct.unpack_from('<II',b,0x70)==(3840,2160) and b[0x78]==1
assert patched[0x2501dc:0x25025c]==stock[0x2501dc:0x25025c] and patched[0x2502a0:0x250410]==stock[0x2502a0:0x250410]
print('PASS native Off block writes original 3840x2160 / aspect valid; all 14 instructions restore exactly; VideoFrame and subsequent native metadata code unchanged')
print('LIMIT: validated native instruction behavior, not a new physical recording or downstream editor/gyro compatibility result; nominal Sony VideoFrame token retained')
