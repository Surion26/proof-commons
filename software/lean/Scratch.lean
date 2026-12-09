import Tasks
open Aeneas Aeneas.Std Result ControlFlow Error
set_option linter.unusedVariables false

/-! Experiments. Not part of any result; the run only prints what Lean says. -/

namespace adler2

-- Does the Lean model compute the checksums that the Rust tests expect?
-- Rust test `zeroes`: adler32_slice(&[]) == 1
#eval adler32_slice (Slice.new Std.U8)
-- Rust test `wiki`: adler32_slice(b"Wikipedia") == 0x11E60398
#eval adler32_slice (Slice.from [87#u8, 105#u8, 107#u8, 105#u8, 112#u8, 101#u8, 100#u8, 105#u8, 97#u8] (by simp))
#eval adler32_slice (Slice.from [87#u8, 105#u8, 107#u8, 105#u8, 112#u8, 101#u8, 100#u8, 105#u8, 97#u8] (by scalar_tac))
-- Rust test `ones`: adler32_slice(&[0xff; 1024]) == 0x79a6fc2e
#eval adler32_slice (Slice.from (List.replicate 1024 255#u8) (by simp))
#eval adler32_slice (Slice.from (List.replicate 1024 255#u8) (by scalar_tac))
-- Rust test `mixed`: adler32_slice(&[0xA5; 1024 * 1024]) == 0xd5009ab1
#eval adler32_slice (Slice.from (List.replicate 1048576 165#u8) (by simp))

example (self : Adler32) : WP.spec (Adler32.checksum self) (fun _ => True) := by
  unfold Adler32.checksum
  simp only [lift, bind_tc_ok]
  step*

example (self : Adler32) : WP.spec (Adler32.checksum self) (fun _ => True) := by
  unfold Adler32.checksum
  simp [lift]

example (self : Adler32) (f : core.fmt.Formatter) : WP.spec (Adler32.Insts.CoreFmtDebug.fmt self f) (fun _ => True) := by
  unfold Adler32.Insts.CoreFmtDebug.fmt
  simp

end adler2
