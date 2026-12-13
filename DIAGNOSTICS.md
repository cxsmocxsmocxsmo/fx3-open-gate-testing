# V12 transaction and native-event diagnostics

The collect helper reads resident accessors without changing the imaging profile. The worker also writes transaction fields to card phases8c0..8d1, guard fields8e0..8ea and captured event contexts900..91f after closing imaging IO when idle. The final700/7ff follows diagnostics. Callback functions perform no card IO. A filesystem failure or non-idle state can prevent durable snapshots; raw RAM fields remain collectable while the resident survives.

| Field | Meaning |
|---|---|
|TX_PRIMARY|First transaction/preflight failure; preserved across rollback|
|TX_ROLLBACK|First rollback read/write/ownership/verification failure; separate from primary|
|TX_RECOVERY|0 not attempted,1 prior profile verified,2 recovery unverified|
|TX_LAST|Transaction error accessor; remains primary after rollback|
|TX_KIND / RB_KIND|0 none,1 read failed,2 mismatch/foreign data,3 write returned failure,4 checkpoint failure,5 pointer/record-resolution failure|
|TX_DOMAIN / RB_DOMAIN|0 CP,2 AV data,3 libmpr,4 AV instruction alias|
|TX_ADDRESS / RB_ADDRESS|Affected site/block/owned byte; resolution kind5 records the entry address, not a recovered child failure address|
|TX_LENGTH / RB_LENGTH|Operation/diagnostic range length; not a claim that this many bytes are printed|
|TX_VALID / RB_VALID|Observed prefix valid flag;0 means actual bytes unavailable|
|TX_EXPECTED / TX_ACTUAL|Little-endian first up-to8 bytes; shorter ranges use only their length|
|RB_EXPECTED / RB_ACTUAL|Same bounded prefix convention for rollback; owned sensor mismatches identify the exact byte|

Prefixes are bounded diagnostics, not a complete348-byte record dump. A write-return failure can have partially changed memory; the observed prefix alone does not establish the full write result. Unknown/foreign owned bytes remain protected during rollback. Immediate readback errors usec0000000+static index or d0000000+sensor byte/index; existing precondition/write/checkpoint codes remain. Separate rollback codes usee1..e6 prefixes. Neither an error code nor a completed checkpoint is an exception PC.

GUARD_DETAIL indices0..4 capture the first refused guard,5..9 the last,10 the consumed callback-wait budget. For each five-value group: flags; desired/current modes (high/low32); desired/current options; raw record state/active callback count; backend phase/wait milliseconds. Flags:1 not busy,2 not applying,4 native transition stage,8 fault,16 active callback,32 Photo/normal-option/idle context invalid,64 missing On resource pass,128 clock/iteration failure,256 deadline reached at settling boundary. Multiple flags can be set. The1000ms monotonic budget is shared across worker write/checkpoint waits; it cannot preempt a blocked native call or OS sleep.

MODE_EVENT remains the bounded nine-word trace. EVENT_PHASE has the matching1-based sequence number and packed value: high32 backend phase; low32 validity bit80000000 plus busy1, applying2, native-stage4, fault8. This associates an attempted/blocked native Movie transition with application or later fault/USB context. It is phase evidence, not a per-event timestamp. Current RAM traces can include later USB events not in the worker's earlier durable snapshot.

Fresh reinstall recovery has empty transaction/guard RAM fields. Inspect the saved card phases for the lost attempt; do not interpret fresh zeros as proof that the earlier apply succeeded or never ran. Capacity evidence still concerns known CP output allocations only; no diagnostic field certifies every sensor resource, native serialization or physical recording safety.
