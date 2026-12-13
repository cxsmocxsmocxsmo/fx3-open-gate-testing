# V12 supervised camera trial

One On, one Open Gate clip, one Off, one native clip. Collect after Off or the first failure. Do not deliberately press REC early to stress the interlock.

1. Preserve the V11 results. Disconnect USB and full cold boot with battery removal to clear its partial profile/hooks. Boot normally in **Movie**, without manual Photo selection.
2. Use **XAVC S-I4K /23.98, Proxy Off, SteadyShot Off**, ordinary Movie (no S&Q). Insert only the same identified Sony CEA-G160 card in **slot1**, with space available and important footage backed up. Keep the Portkeys setup unchanged.
3. Extract the entire V12 folder. Run **Verify-V12.cmd** offline. Close other camera utilities; connect through the existing working MSC/libusb setup and run **Install-V12.cmd**. Enter **7.02** and **GUARDED OG V12**. Follow the stock-check/USB-reconnect prompt while keeping power on. Do not change drivers. Explorer card visibility is unnecessary.
4. Disconnect USB and let Movie live view settle. Open **Setup > Operation Customize > Open Gate Guarded V12**. Choose **Open Gate3.8K > On**, then promptly close MENU. The worker gives a five-second grace period, automatically requests Photo, performs capacity/preflight/record checks, applies/readbacks, requests Movie, then verifies again. Leave MODE and REC untouched.
5. After automatic switching settles, reopen the menu to inspect **Live status**. It must explicitly say **READY - Open Gate3.8K** (spacing may vary). If still Working, Switching, Checking, Applying or NOT READY, close MENU and wait; do not record or toggle again.3:2 live view and Movie overlays alone are not readiness. IO/flush/verification duration is variable; no fixed total duration is promised.
6. Only after READY, close MENU and record one five-second Open Gate clip. Confirm the recording indicator, normal stop and finished card activity. Check camera playback, then return to Movie shooting. Keep the original MP4; expected encoded/container dimensions3840x2560 with corrected XML. The nominal Sony codec-name token may retain2160 by design.
7. From idle Movie choose **Off**, then promptly close MENU. Photo/restore/Movie/readback is automatic. Check for **READY - native16:9** before a separate five-second native clip. Confirm normal start/stop and playback of both clips. Expected native3840x2160. Do not repeat On/Off loops in this first trial.
8. When idle after Off or the first completed failure, connect USB and run **Collect-Results.cmd**. Send **guarded-og-v12-results.zip**, original clips if saved, and observations about READY, record start/stop, playback and whether any controls beyond MENU were used. Send the ZIP even if collection says STOP; raw sessions are archived.
9. After collection, full cold boot with USB disconnected clears retained hooks/profile/playback changes. Preserve FX3T015/TRACE.LOG; do not repeat over its directory before review.

## Failure and recovery

After Failed/refused, do not select Off, force Movie or try recording. If responsive and the failed stage has finished, collect before cold boot. V12 reports the original error separately from rollback and keeps READY off when imaging state is uncertain. A true context change still refuses; this test does not force a transition over a partial profile.

Do not connect USB during active applying. Polling timeouts cannot interrupt a blocked native/driver/filesystem call. If it hangs/reboots and live collection is unavailable: cold boot, reinstall V12 from the same folder, disconnect USB, choose **Recover V12 card journal > Read saved log**, then collect. Do not choose On/Off after reinstalling over an existing journal. Recovery reads durable checkpoints only; its fresh-instance counters do not describe the lost attempt. Use V11 for the older FX3T014 journal. Non-idle RAM evidence lost by battery removal cannot be recreated.

This remains a supervised RAM candidate, not a confirmed physical recording fix. No persistent firmware/startup patch is installed. The USB helper is temporarily staged/removed on service flash; card diagnostic files persist.
