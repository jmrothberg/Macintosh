Macintosh 128K — two different physical boards

Macintosh-JMR-A100T-D3.bit: repaired JMR D3 plug card on C3 carrier.
Macintosh-Nexys-A7-100T.bit: Digilent Nexys A7-100T.
Do not interchange these images. They contain the original ROM.

Builds passed routed timing and DRC for the source hashes in manifest.json.
Physical Macintosh operation still requires bench acceptance.
Use temporary JTAG with dedicated media and preserve BASIC recovery.
No hardware was programmed by these build/package scripts.

Copy installed disks to a mounted FAT32 card with scripts/copy_disks.py.
Normal Macintosh Save persists inside those images.
See docs/FPGA_READINESS.md and hardware/programming/README.md in the source repository.
