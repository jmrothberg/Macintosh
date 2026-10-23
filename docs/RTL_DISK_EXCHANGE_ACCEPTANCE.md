# RTL disk exchange acceptance

The first full-system run found a reinsertion guard defect. It is **not a completed disk-exchange pass**. This evidence records the real guest behavior before the correction; the corrected-core result must be recorded separately.

The disposable FAT32 card had survived an interrupted earlier simulator run. Finder displayed a repair notice and rebuilt its directory before testing. Original disk masters were unchanged. This is neither a clean boot test nor a physical power-loss guarantee.

## Observed before correction

1. The synthesized Disks menu inserted Missile & Orion alongside Write & Paint. Finder eventually displayed both real disk icons.
2. Selecting the game icon and choosing the original Finder File → Eject flushed writes, changed drive1 to255/unmounted and left the startup disk mounted in drive0. Finder displayed the normal outlined ejected icon.
3. Selecting Missile & Orion again in the native Disks menu remained at “Opening disk…”. The startup motor stayed on, with no additional reads or writes. The insertion guard incorrectly required both motors off even though the target external drive was empty and stopped.
4. Finder remained responsive: Apple → About the Finder displayed the native Enterprise artwork and JMR signature. The HTTP shell used core_menu=true and supplied no substitute HTML About overlay.

No restart, host insertion command, RAM patch or fake screen was used between steps. The service was stopped while storage was idle and its card/binary preserved before applying the fix.

![Both real Finder disk icons](evidence/rtl-disk-game-recognized.png)
![Finder after guest eject](evidence/rtl-disk-game-ejected.png)
![Blocked reinsertion](evidence/rtl-disk-reinsertion-blocked.png)
![Native Finder About](evidence/rtl-disk-native-about.png)

Executable/card hashes, exact status snapshots and provenance are in [the evidence record](evidence/rtl-disk-exchange-before-fix.json). The reusable input driver is `scripts/rtl_gui_acceptance.py`; the complete local action log is `/tmp/mac-final-exchange/actions.jsonl`. No physical-board or game-play result is implied.
