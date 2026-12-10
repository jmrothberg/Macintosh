# Third-party material and local assets

## FPGA source

The source snapshot is from [MiSTer-devel/MacPlus_MiSTer](https://github.com/MiSTer-devel/MacPlus_MiSTer), commit `e5e54c7f77b1502019e51690ffa9c38725a9072a`. Download archive URL and SHA-256 are recorded in [download manifest](docs/evidence/download-manifest.json). The source descends from Plus Too and MiST and contains contributions with their own notices.

The [upstream fx68k license](a100t/source/MacPlus_MiSTer-e5e54c7f77b1502019e51690ffa9c38725a9072a/rtl/fx68k/LICENSE) and all file-level notices are preserved. No blanket license is asserted over the mixed upstream tree. Review applicable licenses before distributing a derivative. The preserved source snapshot is unmodified; adapted modules live separately in `rtl/`, with hashes in `docs/rtl-provenance.json`. MiSTer-specific host/platform logic is reference material for the Artix port, not proof that the project builds in Vivado.

The upstream `releases/` directory is tracked in this private repository. It includes packaged ROMs, disk images and non-Artix FPGA bitstreams from the pinned source archive. CPU microcode `.mem` files are source dependencies and remain tracked.

## Board reference copies

`board-reference/` holds existing JMR design references copied from `JMR-BASIC-FPGA-COMPUTER`. These are not new manufacturing files and do not supersede the original project's release gates, ordered revisions or bring-up instructions.

## Local archival software

`roms/`, `disks/` and `disks/downloads/` are tracked in this private repository so a clone has the installed ROM, the shared `disks/` images and the original archives. Those disks retain their original authorship. Keeping this repository private is not permission to redistribute copyrighted ROMs or commercial applications.

Sources include [Early Macintosh disk images](https://www.earlymacintosh.org/disk_images.html) and Macintosh Repository's [ROM archive](https://www.macintoshrepository.org/7038-all-macintosh-roms-68k-ppc-) and [Dark Castle archive](https://www.macintoshrepository.org/3868-dark-castle). No redistribution license for these commercial assets has been verified.

A clone includes the compatible ROM and disk files used by the current simulator. There is no automatic commercial-software downloader in this repository. Packaged bitstreams that embed ROM bytes are stored with the private repository; Vivado implementation output is not.

## JMR simulation reuse references

`reference/jmr-simulation/` contains selected unchanged working-tree sources from the owner's JMR BASIC computer. The provenance manifest records their source revision and individual hashes. These files retain existing notices and are a reference subset, not a self-contained program or a completed Macintosh integration. BASIC-machine architectural rules are not imported as Macintosh CPU requirements.

## Detailed attribution

See [Code origins](docs/CODE_ORIGINS.md) for the distinction between unchanged upstream code, adapted upstream/JMR components and newly written integration, tests and tooling.

## Browser software emulator

The separate [web-emulator subtree](web-emulator/README.md) includes Mini vMac, its SDL2/Emscripten adaptations, source and generated WebAssembly/JavaScript under GPL-2.0-only. See its [notices](web-emulator/THIRD_PARTY.md), [license](web-emulator/LICENSE) and pinned provenance. The source subtree does not embed the installed ROM or boot disk. The local server supplies those installed assets; the hosted build packages the ROM and disk library for automatic startup. Original software and artwork retain their respective authors’ rights and are not covered by the emulator’s GPL license.
