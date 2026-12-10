# RTL disk exchange acceptance

**Passed on 2026-10-23 with corrected core `5b948215404f7bbe1f5b2195cf5cf4453ac72d570a04d7a90cb8f770041c5d92`.** Actual Verilator frames and real browser mouse events exercised the synthesized Disks menu and original Finder. The startup disk stayed mounted while the game was inserted, ejected and reinserted, without restarting the Macintosh.

## Observed sequence

1. Finder repaired the previously interrupted disposable card; its real notice was acknowledged. This is repaired-card acceptance, not a clean-boot or power-loss guarantee.
2. Native Disks → Missile & Orion mapped the second drive. Finder displayed both real volume icons.
3. Original Finder File → Eject removed the game from drive1, retained BOOT in drive0, and displayed the normal outlined ejected icon. At 1,863,101,024 cycles the controller reported `[true,false]` and drive1=255.
4. Native Disks → Missile & Orion reinserted the same working image. At 2,168,211,024 cycles Finder restored its normal solid icon and both disks were mounted. The CPU cycle count increased continuously; no reset or host insertion command was used.
5. Double-clicking the game volume opened its real Finder window, including **Orion 1.82** and **Missile 2.3** application icons. This proves disk-to-icons navigation, not gameplay in this RTL test.
6. Apple → About the Finder displayed the native Enterprise artwork and JMR signature. The shell had `core_menu=true`; no HTML menu or About image supplied substitute pixels.

![Reinserted disk and real application icons](evidence/rtl-disk-corrected-icons.png)
![Native Finder About](evidence/rtl-disk-corrected-about.png)

## Correction and limits

The first full-system run found an overly broad insertion guard: an unrelated startup-drive motor prevented insertion into an empty external drive. The corrected target-drive guard retains the target eject-timer check; rescanning still requires both drives empty, stopped and settled. Metadata mapping now yields at a safe SD boundary to an incoming save and retries after the sector commits, while retaining the unrelated drive's cache and mapping.

The corrected GUI sequence happened to have both motors stopped during reinsertion. The separate `scripts/test_media_guard.py` regression reproduces the old running-other-motor failure and passes 1,024 exhaustive safety cases. Cache/FAT regressions separately exercise bounded save preemption and corrupt-target isolation; GUI success is not a replacement for those checks.

Original ROM/disk masters were not modified. The reused disposable card came from an interrupted earlier run and Finder again rebuilt its folder information. Do not infer physical power-loss resilience, hardware SD reliability or board acceptance. Save and quit applications and eject media in the guest before removing a card.

[Current exact status snapshots and provenance](evidence/rtl-disk-exchange-corrected.json) record all milestones. [Earlier failure evidence](evidence/rtl-disk-exchange-before-fix.json) remains available to explain the correction. The reusable real-input driver is `scripts/rtl_gui_acceptance.py`; the local complete action log is `/tmp/mac-corrected-exchange/actions.jsonl`.
