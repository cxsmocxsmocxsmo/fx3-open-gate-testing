"""FX3 7.02 experimental automatic3.8K Open Gate integration candidate and persistent card journal; default verifies offline."""
from pathlib import Path
import argparse,hashlib,json,os,sys,zipfile
HERE=Path(__file__).resolve().parent

def verify():
    pins=json.loads((HERE/'package-hashes.json').read_text(encoding='utf8'))
    for rel,want in pins.items():
        p=HERE/rel
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=want:
            raise RuntimeError('Missing or changed package file: '+rel)
    helpers={p.name for p in (HERE/'vendor').rglob('*.so')}
    if helpers!={'libJit_fx3_check.so','libJit_fx3_dump.so','libJit_fx3_D21.so','libJit_fx3_D22.so'}:
        raise RuntimeError('Unexpected helper set; nothing sent')

def load():
    sys.path.insert(0,str(HERE/'vendor/cli'))
    os.environ['OPENGATE_CAMERA_PRIVATE']=str(HERE/'sessions')
    import studio_step_run as S
    S.c.use_pmca()
    S.BODY_CONFIG["fx3_702"]["power_switch_note"]="Full cold boot clears RAM hooks/profile changes. Shared playback remains until cold boot after Off. FX3T015/TRACE.LOG remains on the card. No startup/firmware installation."
    return S

def validate(m,which):
    ct=m.get('results',{}).get('ct6',{})
    if m.get('status')!='completed' or m.get('error'):
        raise RuntimeError('Session stopped. Preserve logs before retrying.')
    if ct.get('library_on_camera_after') is not False:
        raise RuntimeError('Temporary helper removal was not confirmed. Stop and preserve logs.')
    f=ct.get('result') or {};s=f.get('s3') or {}
    if not (f.get('header_ok') and f.get('complete')):
        raise RuntimeError('Incomplete or unexpected camera result')
    if which=='check':
        if not(s.get('ready') and s.get('state')=='stock' and s.get('identity_same')==7 and s.get('identity_differs')==0):
            raise RuntimeError('Fresh stock FX3 7.02 firmware check required')
    elif which=='D22':return m
    elif not s.get('ok'):
        raise RuntimeError('RAM menu installation did not complete: '+str(s.get('outcome')))
    return m

def saved_sha():
    # Only delete a diagnostic result whose exact bytes were already saved.
    for p in sorted((HERE/'sessions').glob('*/manifest.json'),reverse=True):
        m=json.loads(p.read_text(encoding='utf8'));f=p.parent/'readcheck_result.txt'
        ct=m.get('results',{}).get('ct6',{})
        want=m.get('files',{}).get('readcheck_result.txt',{}).get('sha256')
        if m.get('status')=='completed' and ct.get('library_on_camera_after') is False and f.is_file():
            got=hashlib.sha256(f.read_bytes()).hexdigest()
            if got==want:return got
    p=HERE/'prior-results/check.txt'
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None

def step(S,which,binding=None):
    if which not in ('check','D21','D22'):raise RuntimeError('Step outside menu test')
    root=HERE/'sessions';root.mkdir(exist_ok=True);old=set(root.glob('*/manifest.json'))
    args=['--body','fx3_702',which,'--go','--firmware-shown','7.02']
    if which!='check':args.append('--writes-memory')
    sha=saved_sha()
    if sha:args.extend(['--clear-result',sha])
    for key,opt in [('serial_sha256','--expect-serial-sha256'),('msc_usb_id','--expect-msc-usb-id')]:
        if binding and binding.get(key):args.extend([opt,binding[key]])
    S.main(args)
    paths=set(root.glob('*/manifest.json'))-old
    if len(paths)!=1:raise RuntimeError('Expected one new session manifest')
    p=paths.pop();m=json.loads(p.read_text(encoding='utf8'))
    return validate(m,which)

def archive():
    files=list((HERE/'sessions').glob('*/*'))
    if not files:return
    p=HERE/'guarded-og-v12-results.zip'
    with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for f in files:
            if f.is_file():z.write(f,f.relative_to(HERE))
    print('Saved results:',p)

def decode_log(text):
    import re
    rows=re.findall(r'^CARD_LOG_HEX=([0-9a-f]*)$',text,re.M)
    if len(rows)!=1 or len(rows[0])>49152 or len(rows[0])%2:raise RuntimeError('Missing/malformed bounded journal snapshot')
    return bytes.fromhex(rows[0])

def summarize_log(data):
    import re
    if not data.startswith(b'FX3_GUARDED_OG_JOURNAL_V12\n'):raise RuntimeError('Missing/unexpected card journal header')
    lines=data.splitlines(keepends=True);events=[];tail=False
    for line in lines[1:]:
        if not line.endswith(b'\n'):tail=True;break
        match=re.fullmatch(rb'seq=(0x[0-9a-f]+) phase=(0x[0-9a-f]+) detail=(0x[0-9a-f]+)\n',line)
        if not match:raise RuntimeError('Malformed complete journal line')
        seq,phase,detail=[int(x,16) for x in match.groups()]
        if seq!=len(events)+1:raise RuntimeError('Out-of-order journal sequence')
        events.append({'seq':seq,'phase':hex(phase),'detail':hex(detail)})
    return {'events':events,'incomplete_tail':tail,'last_complete':events[-1] if events else None,'interpretation':'Last completed checkpoint narrows a stage; it is not an exception PC or proof of crash cause.'}

def classify_report(text):
    import re
    for marker in ('FX3_GUARDED_OG_TOGGLE_V12','PROFILE=V7_38K_METADATA','NATIVE_REQUEST=V8_VERIFIED_PATH','INITIAL_ON=MOVIE_OR_PHOTO_RESOURCE_GATED','ON_ROUTE=MOVIE_PHOTO_CHECK_APPLY_MOVIE','OFF_ROUTE=MOVIE_PHOTO_RESTORE_MOVIE'):
        if text.splitlines().count(marker)!=1:raise RuntimeError('Missing/unexpected V12 scope marker')
    if 'COLD_BOOT_REQUIRED:' not in text:raise RuntimeError('Collection state unavailable; preserve ZIP')
    pairs=re.findall(r'^([A-Z_]+)=(0x[0-9a-f]+)$',text,re.M);v={k:int(n,16) for k,n in pairs}
    if len(v)!=len(pairs):raise RuntimeError('Duplicate numeric state')
    required=('BUSY','FAULT','PHASE','ERROR','REQUESTED','SUCCESS','NATIVE_REQUESTS','EPOCH','ACTIVE','SAVED_MODE','SAVED_OPTION','ARMED_EPOCH','COMPLETE_EPOCH','RECORD_NOW','CARD_ERROR','CARD_NATIVE','CARD_DRIVE','TRACE_COUNT','TRACE_DROPPED','APPLIED','PLAYBACK','WARM_STOCK_MOVIE','APPLYING','NATIVE_STAGE','ON_SUCCESSES','OFF_SUCCESSES','OP_PREFLIGHT','LAST_ACTION','LAST_PHASE','LAST_ERROR','LAST_FAULT','REJECT_WANT','REJECT_REASON','REJECT_CURRENT','ELAPSED_MS','RESOURCE_STATUS','RESOURCE_ERROR','RESOURCE_POOL','RESOURCE_MATCHES','RESOURCE_LIVE','RESOURCE_MIN_BYTES','RESOURCE_NEEDED_BYTES','RESOURCE_SNAPSHOTS','RESOURCE_SAMPLES','READY','POST_MOVIE_CHECK','CONTEXT_PENDING','CTX_STAGE','CTX_MODE','CTX_CURRENT','CTX_OPTION','CTX_CURRENT_OPTION','CTX_RECORD','CTX_ACTIVE','CTX_RECORD_BLOCKS','CTX_EPOCH','TX_PRIMARY','TX_ROLLBACK','TX_RECOVERY','TX_LAST','TX_KIND','TX_DOMAIN','TX_ADDRESS','TX_LENGTH','TX_VALID','TX_EXPECTED','TX_ACTUAL','RB_KIND','RB_DOMAIN','RB_ADDRESS','RB_LENGTH','RB_VALID','RB_EXPECTED','RB_ACTUAL')
    if any(k not in v for k in required) or v['BUSY'] or v['ACTIVE'] or v['RECORD_NOW'] or v['APPLYING'] or v['NATIVE_STAGE']:raise RuntimeError('Incomplete/active V12 operation; preserve ZIP, no automatic retry')
    hooks=re.findall(r'^HOOK_DETAIL: (0x[0-9a-f]+) (0x[0-9a-f]+) (0x[0-9a-f]+) (0x[0-9a-f]+)$',text,re.M)
    expected={0x47ccd40,0x47cc010,0x4708c70,0x47c63c8,0x46f07b8,0x46f23e0,0x46e5450,0x46ea0b0,0x4755ad0}
    if len(hooks)!=10 or len({int(r[0],16) for r in hooks})!=10 or not expected.issubset({int(r[0],16) for r in hooks}) or any(int(r[2],16)!=int(r[3],16) or int(r[2],16)==0 for r in hooks):raise RuntimeError('Ten-hook inventory mismatch')
    if v['TX_RECOVERY'] not in (0,1,2) or v['TX_KIND']>5 or v['RB_KIND']>5 or v['TX_VALID'] not in (0,1) or v['RB_VALID'] not in (0,1):raise RuntimeError('Malformed transaction diagnostic state')
    guard=re.findall(r'^GUARD_DETAIL:(0x[0-9a-f]+) (0x[0-9a-f]+)$',text,re.M);guard=[(int(i,16),int(n,16)) for i,n in guard]
    if [r[0] for r in guard]!=list(range(11)) or guard[10][1]>1000:raise RuntimeError('Missing/malformed guard diagnostics')
    event_ctx=re.findall(r'^EVENT_PHASE:(0x[0-9a-f]+) (0x[0-9a-f]+)$',text,re.M);event_ctx=[(int(i,16),int(n,16)) for i,n in event_ctx]
    if len(event_ctx)!=v['TRACE_COUNT'] or [r[0] for r in event_ctx]!=list(range(1,len(event_ctx)+1)) or any(not n&0x80000000 or n&0x7ffffff0 for i,n in event_ctx):raise RuntimeError('Malformed native event phase context')
    if v['TX_PRIMARY'] or v['TX_ROLLBACK']:
        print('Transaction primary=',hex(v['TX_PRIMARY']),'rollback=',hex(v['TX_ROLLBACK']),'recovery=',v['TX_RECOVERY'],'domain/address=',v['TX_DOMAIN'],hex(v['TX_ADDRESS']),'valid prefix=',v['TX_VALID'],'expected/actual=',hex(v['TX_EXPECTED']),hex(v['TX_ACTUAL']))
    # A failed operation may never have opened a journal: report its actual error first.
    if v['FAULT'] or v['ERROR'] or v['CARD_ERROR'] or v['CARD_NATIVE'] or v['RESOURCE_ERROR'] or v['PHASE']!=0x40 or v['APPLIED'] not in (0,1) or v['PLAYBACK'] not in (0,1):
        names={0xda01:'CP resource read failed',0xda02:'CP pool pointer outside permitted range',0xda03:'Unknown 4K allocation layout',0xda04:'Known output allocation smaller than 3.8K requirement',0xda05:'Resource pool/layout/unit changed between reads'}
        raise RuntimeError('V12 operation failed: '+names.get(v['ERROR'],'error '+hex(v['ERROR']))+'. Preserve ZIP; do not retry or force Movie. State: '+str(v))
    paths=re.findall(r'^LOG_PATH=(.*)$',text,re.M)
    if not 65<=v['CARD_DRIVE']<=90 or paths!=[chr(v['CARD_DRIVE'])+':/FX3T015/TRACE.LOG']:raise RuntimeError('Unexpected identity-matched journal path')
    rows=re.findall(r'^MODE_EVENT:((?: 0x[0-9a-f]+){9})$',text,re.M)
    if v['TRACE_COUNT']>32 or len(rows)!=v['TRACE_COUNT'] or any(int(r.split()[0],16)!=i+1 for i,r in enumerate(rows)):raise RuntimeError('Malformed bounded mode trace')
    summary=summarize_log(decode_log(text))
    if v['REJECT_CURRENT']:print('REVIEW: last request refused; want=',v['REJECT_WANT'],'reason=',hex(v['REJECT_REASON']))
    if v['REQUESTED']==4:
        print('PASS V12 journal read completed; this is not an On/Off/recording verdict.')
        return summary
    if v['TX_PRIMARY'] or v['TX_ROLLBACK'] or v['TX_RECOVERY'] or v['READY']!=1 or v['POST_MOVIE_CHECK']!=1 or v['CONTEXT_PENDING'] or v['CTX_STAGE']!=0x898 or v['CTX_MODE']!=3 or v['CTX_CURRENT']!=3 or v['CTX_OPTION'] or v['CTX_CURRENT_OPTION'] or v['CTX_RECORD'] or v['CTX_ACTIVE']:raise RuntimeError('No verified Movie READY state; do not record')
    action=v['REQUESTED']
    if action not in (0,1) or v['SUCCESS']!=1 or v['OP_PREFLIGHT']!=1 or v['PLAYBACK']!=1 or v['LAST_ACTION']!=action or v['LAST_PHASE']!=0x40 or v['LAST_ERROR'] or v['LAST_FAULT'] or v['SAVED_OPTION']!=0 or v['ELAPSED_MS']<7000:raise RuntimeError('Incomplete profile operation/preflight/native timing')
    if not v['ARMED_EPOCH']<v['COMPLETE_EPOCH']<=v['EPOCH']:raise RuntimeError('Missing Movie return acknowledgment')
    if not (v['SAVED_MODE'] in (2,3) and v['NATIVE_REQUESTS']==(2 if v['SAVED_MODE']==3 else 1)):raise RuntimeError('Automatic native route mismatch')
    if action==1:
        if not (v['APPLIED']==1 and v['ON_SUCCESSES']>0):raise RuntimeError('On profile state mismatch')
    elif not (v['APPLIED']==0 and v['OFF_SUCCESSES']>0):raise RuntimeError('Off recording-profile state mismatch')
    # Resource state describes the last On and is retained across Off.
    if v['RESOURCE_STATUS']!=2 or v['RESOURCE_SNAPSHOTS']!=2 or v['RESOURCE_NEEDED_BYTES']!=12288000:raise RuntimeError('Missing stable known-output capacity snapshots')
    pool=v['RESOURCE_POOL'];matches=v['RESOURCE_MATCHES'];minimum=v['RESOURCE_MIN_BYTES'];count=v['RESOURCE_SAMPLES']
    if pool&3 or pool<0x108000 or pool+0x580*0x50>0x10000000 or not 0<=v['RESOURCE_LIVE']<=matches<=0x580 or count!=min(matches,16) or (minimum<12288000 if matches else minimum!=0):raise RuntimeError('Invalid capacity/pool summary')
    units=re.findall(r'^RESOURCE_UNIT:((?: 0x[0-9a-f]+){4})$',text,re.M);units=[[int(x,16) for x in r.split()] for r in units]
    if len(units)!=count or len({r[0] for r in units})!=count or any(r[0]>=0x580 or r[1]<12288000 or r[1]<minimum or r[3] not in (0,1) for r in units):raise RuntimeError('Malformed bounded output-unit samples')
    if matches<=16 and matches and (min(r[1] for r in units)!=minimum or sum(r[3] for r in units)!=v['RESOURCE_LIVE']):raise RuntimeError('Capacity sample/summary mismatch')
    events=summary['events'];starts=[i for i,r in enumerate(events) if int(r['phase'],16)==0x100]
    if not starts or summary['incomplete_tail']:raise RuntimeError('Incomplete operation journal')
    tail=events[starts[-1]:];phases=[int(r['phase'],16) for r in tail];details=[int(r['detail'],16) for r in tail]
    if details[0]!=action or phases[-1]!=0x700 or details[-1]!=0:raise RuntimeError('Last journal operation did not finish successfully')
    def one(code):
        found=[(i,details[i]) for i,p in enumerate(phases) if p==code]
        if len(found)!=1:raise RuntimeError('Missing/duplicate operation checkpoint '+hex(code))
        return found[0]
    photo_i,photo_d=one(0x830);pre_i,pre_d=one(0x870);apply_i,apply_d=one(0x500);verified_i,verified_d=one(0x860);back_i,back_d=one(0x840);done_i,done_d=one(0x850)
    if not (photo_i<pre_i<apply_i<verified_i<back_i<done_i<len(tail)-1 and photo_d&0xffffffff==2 and (pre_d in (0,2) if action else pre_d==3) and apply_d==(3 if action else 2) and verified_d==apply_d and back_d==3<<32 and done_d&0xffffffff==3 and done_d>>32==v['COMPLETE_EPOCH']):raise RuntimeError('Profile/native checkpoint order or argument mismatch')
    photo_requests=[(i,details[i]) for i,p in enumerate(phases) if p==0x820]
    if v['SAVED_MODE']==3:
        if len(photo_requests)!=1 or photo_requests[0][0]>=photo_i or photo_requests[0][1]!=2<<32 or not 0<photo_d>>32<done_d>>32:raise RuntimeError('Missing automatic Photo acknowledgment before profile writes')
    elif photo_requests:raise RuntimeError('Unexpected Photo request for Photo-start operation')
    if action:
        first_i,first_d=one(0x880);second_i,second_d=one(0x881);capacity_i,capacity_d=one(0x882)
        if not (photo_i<first_i<pre_i<second_i<capacity_i<apply_i and first_d==12288000 and second_d==0 and capacity_d==(matches<<32)|minimum):raise RuntimeError('Missing/mismatched before-write resource checkpoints')
    elif any(p in (0x880,0x881,0x882) for p in phases):raise RuntimeError('Unexpected On capacity checkpoint in Off operation')
    movie_i,movie_d=one(0x898);post_i,post_d=one(0x8a0);ready_i,ready_d=one(0x8a1)
    if not (done_i<movie_i<post_i<ready_i<len(tail)-1 and movie_d==(3<<32)|3 and post_d==apply_d and ready_d==apply_d):raise RuntimeError('Missing post-Movie read-only verification before READY')
    opts_i,opts_d=one(0x899);state_i,state_d=one(0x89a)
    if not (movie_i<opts_i<state_i<post_i and opts_d==0 and state_d==0):raise RuntimeError('Post-Movie verification context mismatch')
    primary_i,primary_d=one(0x8c0);rb_i,rb_d=one(0x8c1);recover_i,recover_d=one(0x8c2)
    if not (ready_i<primary_i<rb_i<recover_i<len(tail)-1 and primary_d==0 and rb_d==0 and recover_d==0):raise RuntimeError('Missing successful transaction diagnostic finalization')
    for j in range(11):
        gi,gd=one(0x8e0+j)
        if gd!=guard[j][1]:raise RuntimeError('Guard RAM/journal mismatch')
    print('Candidate reports READY: '+('On 3.8K' if action else 'Off/native recording with playback retained')+' verified and returned to Movie. Validate original clips and playback separately.')
    print('Known CP output capacity was measured; other pipeline resources and Movie-boot hardware behavior remain experimental. Full cold boot clears retained RAM hooks/profile.')
    return summary


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=('verify','install','restore'),nargs='?',default='verify')
    ap.add_argument('--go',action='store_true');args=ap.parse_args()
    if args.action!='verify' and not args.go:ap.error('Live action requires --go; nothing sent')
    verify();S=load()
    for which in ('check','D21','D22'):
        S.main(['--body','fx3_702',which,'--selftest'])
    if args.action=='verify':print('PASS offline checks. No camera contacted.');return
    print('FX3 7.02 experimental automatic Open Gate integration. On accepts Movie boot and uses an automatic Photo detour with measured capacity and preimage checks. Ten RAM hooks plus volatile imaging profile writes. Persistent checkpoints use <identity-matched card letter>:/FX3T015/TRACE.LOG.')
    print('RAM menu hooks can still crash the camera. USB transport temporarily stages and removes a helper on service flash.')
    if input('Type the firmware shown on your FX3 (required: 7.02): ').strip()!='7.02':
        raise RuntimeError('Firmware did not match; nothing sent')
    try:
        if args.action=='install':
            if input('After reading TEST-SEQUENCE.md, type GUARDED OG V12 to start: ').strip()!='GUARDED OG V12':
                raise RuntimeError('Menu test not started')
            m=step(S,'check');binding=m.get('results',{}).get('camera_usb_identity')
            input('Fresh stock check passed. Keep camera ON; unplug/reconnect USB, wait for MSC, then press Enter: ')
            verify();step(S,'D21',binding)
            print('Automatic Open Gate UI installed; profile still Off until selected. READY is required before recording after a toggle. Disconnect USB, then look under Setup > Operation Customize > Open Gate Guarded V12.')
            print('Follow TEST-SEQUENCE.md: boot normally in Movie; select On and close MENU. Photo/check/apply/Movie is automatic. Wait for Live status READY before REC. After the recording trial select Off from Movie and close MENU. Collect AFTER Off or the first failure, BEFORE cold boot when responsive.')
        else:
            binding=None
            for p in sorted((HERE/'sessions').glob('*/manifest.json'),reverse=True):
                m=json.loads(p.read_text(encoding='utf8'))
                if m.get('status')=='completed' and m.get('results',{}).get('which')=='D21':
                    binding=m.get('results',{}).get('camera_usb_identity');break
            if not binding:raise RuntimeError('No completed install binding in this package; nothing sent')
            m=step(S,'D22',binding)
            want=m.get('files',{}).get('readcheck_result.txt',{}).get('sha256')
            rows=[f for f in (HERE/'sessions').glob('*/readcheck_result.txt') if hashlib.sha256(f.read_bytes()).hexdigest()==want]
            if not rows:raise RuntimeError('Collected diagnostic report missing')
            text=rows[0].read_text(encoding='utf8')
            if 'CARD_LOG_HEX=' in text:
                data=decode_log(text);dest=rows[0].parent/'native-card-journal.log';dest.write_bytes(data);print('Saved card journal:',dest)
                if data.startswith(b'FX3_GUARDED_OG_JOURNAL_V12\n'):
                    (rows[0].parent/'journal-summary.json').write_text(json.dumps(summarize_log(data),indent=2))
            classify_report(text)
            print('Collection saved. Send guarded-og-v12-results.zip and test observations. Full cold boot clears RAM hooks/profile. Journal remains; do not repeat over an existing journal.')
    finally:archive()

if __name__=='__main__':
    try:main()
    except (RuntimeError,AssertionError) as exc:
        print('STOP:',exc,file=sys.stderr);sys.exit(1)
