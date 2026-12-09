import Tasks
open Aeneas Aeneas.Std Result ControlFlow Error
set_option linter.unusedVariables false

/-! Experiments. Not part of any result; the run only prints what Lean says. -/

namespace adler2

-- Does the Lean model compute the same checksums as the Rust tests expect?
#eval adler32_slice (Slice.new Std.U8)
#eval adler32_slice (Slice.from [87#u8, 105#u8, 107#u8, 105#u8, 112#u8, 101#u8, 100#u8, 105#u8, 97#u8] (by decide))
#eval algo.U32X4.from (Slice.new Std.U8)
#eval algo.U32X4.Insts.CoreOpsArithRemAssignU32.rem_assign (Array.repeat 4#usize 0#u32) 0#u32
#eval algo.U32X4.Insts.CoreOpsArithAddAssignU32X4.add_assign (Array.repeat 4#usize 4294967295#u32) (Array.repeat 4#usize 1#u32)
#eval algo.U32X4.Insts.CoreOpsArithMulAssignU32.mul_assign (Array.repeat 4#usize 65536#u32) 65536#u32

example : Slice.index_usize (Slice.new Std.U8) 0#usize = fail .arrayOutOfBounds := by simp [Slice.index_usize, Slice.new]
example : Slice.index_usize (Slice.new Std.U8) 0#usize = fail .arrayOutOfBounds := by rfl
example : (0#u32 % 0#u32 : Result Std.U32) = fail .divisionByZero := by simp
example : (0#u32 % 0#u32 : Result Std.U32) = fail .divisionByZero := by rfl
example : (0#u32 % 0#u32 : Result Std.U32) = fail .divisionByZero := by simp [HMod.hMod, UScalar.rem]
example : (4294967295#u32 + 1#u32 : Result Std.U32) = fail .integerOverflow := by simp
example : (4294967295#u32 + 1#u32 : Result Std.U32) = fail .integerOverflow := by rfl
example : (4294967295#u32 + 1#u32 : Result Std.U32) = fail .integerOverflow := by simp +decide [HAdd.hAdd, UScalar.add]
example : (65536#u32 * 65536#u32 : Result Std.U32) = fail .integerOverflow := by simp
example : (65536#u32 * 65536#u32 : Result Std.U32) = fail .integerOverflow := by rfl
example : Array.index_usize (Array.repeat 4#usize 0#u32) 0#usize = ok 0#u32 := by simp [Array.index_usize]
example : Array.index_usize (Array.repeat 4#usize 0#u32) 0#usize = ok 0#u32 := by rfl

-- What does a plain attempt leave open?
example (sum : Std.U32) : WP.spec (Adler32.from_checksum sum) (fun _ => True) := by
  unfold Adler32.from_checksum
  step*

example (self : Adler32) : WP.spec (Adler32.checksum self) (fun _ => True) := by
  unfold Adler32.checksum
  step*

example (self : Adler32) (f : core.fmt.Formatter) : WP.spec (Adler32.Insts.CoreFmtDebug.fmt self f) (fun _ => True) := by
  unfold Adler32.Insts.CoreFmtDebug.fmt
  step*

end adler2
