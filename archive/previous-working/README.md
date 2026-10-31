# Previous working image

`Macintosh.bit` is the last image confirmed on the A100T D3 / C3 board, on 2026-10-23, before the Screen menu. Trackball, keyboard, the Disks menu, and five-page help worked. SHA256 `4a89449bd03d63758327601b83de40482b8c230274efc1e4b1045fabcbc85a2c`.

`Macintosh-128k.bit` is a copy of the working 128K image, [fpga/Macintosh.bit](../../fpga/Macintosh.bit), including the Screen menu. SHA256 `83680390bd9943e51ac76641f7c8e16841ad58a2b983a3f2e51ebd40c30c40bf`.

`Macintosh-512k-no-two-disk.bit` is a copy of [fpga/Macintosh-512k.bit](../../fpga/Macintosh-512k.bit). It boots a 512K desktop. It does not run two-disk games, because choosing a startup disk does not insert the second disk. Screen and Disks also cover an application's last menu. SHA256 `e9a2c226b2c67adefcd11809c5304c1e49b3583b87d286707bd6419f8f59e126`. The working 512K image is [fpga/Macintosh-512k-2.bit](../../fpga/Macintosh-512k-2.bit).
