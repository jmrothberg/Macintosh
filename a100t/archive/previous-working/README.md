# Previous working image

`Macintosh.bit` is the last image confirmed on the A100T D3 / C3 board, on 2026-10-23, before the Screen menu. Trackball, keyboard, the Disks menu, and five-page help worked. SHA256 `4a89449bd03d63758327601b83de40482b8c230274efc1e4b1045fabcbc85a2c`.

`Macintosh-128k.bit` is a copy of the working 128K image, [fpga/Macintosh.bit](../../fpga/Macintosh.bit), including the Screen menu. SHA256 `83680390bd9943e51ac76641f7c8e16841ad58a2b983a3f2e51ebd40c30c40bf`.

`Macintosh-512k-no-two-disk.bit` is a copy of [fpga/Macintosh-512k.bit](../../fpga/Macintosh-512k.bit). It boots a 512K desktop. It does not run two-disk games, because choosing a startup disk does not insert the second disk. Screen and Disks also cover an application's last menu. SHA256 `e9a2c226b2c67adefcd11809c5304c1e49b3583b87d286707bd6419f8f59e126`. The working 512K image is [fpga/Macintosh-512k-3.bit](../../fpga/Macintosh-512k-3.bit).

`Macintosh-512k-2-finder-menus.bit` is the 512K image from before Disks was left in the last menu position during a game. Screen and Disks both appear only in Finder. It does mount the second disk of a two-disk game. SHA256 `dddf29222420f40b6a26b00a4e0e955f33d6bc87031160dff5ff9784858bc6dd`.

`Macintosh-512k-2-disks-on-game-menus.bit` adds Disks in the last menu position during a game. It is the same file as [fpga/Macintosh-512k-2.bit](../../fpga/Macintosh-512k-2.bit), flashed and confirmed on 2026-10-31; saving through Disks works. The working image after it, with Restart, is [fpga/Macintosh-512k-3.bit](../../fpga/Macintosh-512k-3.bit). SHA256 `7549c950c3763f3a404116d280af8eb193baca725372f29ba691cb74c146dba8`.
