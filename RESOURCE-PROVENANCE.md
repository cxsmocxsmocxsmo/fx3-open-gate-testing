# V12: unchanged known-output capacity method from V10

Read-only DMM inspection constants come from the locally pinned SonyHax/fx3-open-gate-research revision **22b8c7edde0cf4f7460a3585b3b75bdd59a02dc2**, deploy_permanent/opengated.c. That source was inspected for structures/constants; V10 does not install its permanent loader or copy its allocator-writing behavior. Local source SHA-256 is recorded in RELEASE-REVIEW.json.

| CP address/field | Meaning used by V10 |
|---|---|
|0x013f8b30|Pointer to g_units; bounded, aligned and reread after each snapshot|
|0x580 ×0x50 bytes|1408 allocation nodes,112640-byte complete pool snapshot|
|node+0x14 /+0x20 /+0x24|Size / parent / key|
|parent byte2 bit0|Live classification when parent points into pool; unknown/root treated live|
|key0x3f1|Known 4K output allocations; every nonzero allocation checked regardless live flag|
|0x01f82a58|Stock layout2a template: eight20-byte records count7/key3f1/sizeca8000, then terminal count4/keyffffffff|

The known 3.8K compressed-YC requirement is3840×2560×5/4 = **12,288,000 bytes (0xbb8000)**, consistent with the existing4800-byte stride×2560-row profile/playback path. Known stock template allocations are0xca8000 =13,271,040 bytes. This capacity comparison addresses these output buffers only, not every recording/ISP/DMA resource or sensor readout object.

Two snapshots surround the complete671-site transaction preflight after native Photo acknowledgment and500ms stability. Each rereads the pointer after copying the pool in chunks no larger than3200bytes. Pool pointer, full template and each known-output node's key/size/parent must agree across snapshots. Liveness flags may change through native recycling; they are diagnostic only. All nonzero known-output sizes, including cached nodes and nodes beyond the16 logged samples, must meet the requirement. If no matching nodes exist in Photo, the validated template supplies future known-output capacity; this is not proof of native future allocation success.

The profile itself does not rewrite the layout2a definitions or DMM state. CP snapshots are read-only. Errors da01/da02/da03/da04/da05 respectively indicate read failure, invalid pointer, unknown template, undersize, or changed snapshots. A failure stops before tx_apply and does not force Movie. Resource state reports the last On and remains available after Off; Off still fully preflights owned bytes but does not expand output size.

No allocation capacity check alone proves sensor quiescence, all-buffer correctness, firmware crash safety or a working Movie-boot clip. Original metadata and native ABI tests are preserved; physical V10 results are required.
