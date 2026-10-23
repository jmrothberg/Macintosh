# Superseded releases — retained for rollback

Normal setup uses **[../fpga/](../fpga/README.md)** and the main README. This folder is not the current programming path.

- `two-slot/`: the owner's hardware-confirmed trackball/two-drive build, before the five-page help refinement. This is the preferred Macintosh rollback image.
- `first-trackball/`: the earlier trackball image and reports, before the disk fixes.
- `non-trackball/`: older custom joystick and Nexys images. Never interchange board targets.
- `basic-recovery/`: preserved BASIC images, sources and bring-up references.
- `legacy-keyboard/`: superseded keyboard-only source/tool copies.
- `old-docs/`: previous instructions, preserved as snapshots. Their paths and status statements may be obsolete.
- `local-builds/`: local-only generated runs and exploratory preparation; excluded from Git.
- `release-*`: previous current releases saved automatically by the packager.

Keep this folder until the current release is confirmed, then it can be discarded. Current setup/builds do not depend on it. The optional `--firmware recovery` command deliberately reads the archived BASIC U3 image and will no longer work after archive removal. The BASIC project itself has not been modified.

The images were moved, not rebuilt. Historical source manifests retain their original paths as provenance. No hardware was flashed and no microSD data was changed during cleanup.
