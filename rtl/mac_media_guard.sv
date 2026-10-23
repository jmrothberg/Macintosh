// Media operations must not depend on an unrelated drive's motor latch.
// Cache/mapper arbitration separately drains writes and serializes SD access.
module mac_media_guard (
 input wire enabled,
 input wire [1:0] command,
 input wire target_drive,
 input wire [1:0] motor,inserted,ejecting,
 output wire allowed
);
 // Rescan replaces the entire catalogue/mappings and requires both drives out.
 // Idle command uses target readiness, as does insertion; the caller only
 // issues a transaction when command is nonzero. Guest unmap bypasses this
 // guard and is serialized after the cache drains by mac128_top.
 assign allowed=enabled && (command==2'd1 ?
   (motor==0 && inserted==0 && ejecting==0) :
   (!motor[target_drive] && !inserted[target_drive] && !ejecting[target_drive]));
endmodule
