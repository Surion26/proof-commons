import Tasks
open Aeneas Aeneas.Std Result ControlFlow Error
set_option linter.unusedVariables false

namespace adler2

/-! Hand-written proofs that settle a task: a proof of the statement, or a
proof of its negation through a concrete input for which the function fails. -/

/-- `U32X4::from` reads four bytes, so it fails on an empty slice. -/
theorem Settled.algo_U32X4_from : ¬ NeverFails.algo_U32X4_from := by
  intro h
  have h0 := h (Slice.new Std.U8)
  have e : Slice.index_usize (Slice.new Std.U8) 0#usize = fail .arrayOutOfBounds := rfl
  simp [algo.U32X4.from, e] at h0

/-- `rem_assign` fails for the divisor 0. -/
theorem Settled.algo_U32X4_Insts_CoreOpsArithRemAssignU32_rem_assign :
    ¬ NeverFails.algo_U32X4_Insts_CoreOpsArithRemAssignU32_rem_assign := by
  intro h
  have h0 := h (Array.repeat 4#usize 0#u32) 0#u32
  have e : (0#u32 % 0#u32 : Result Std.U32) = fail .divisionByZero := rfl
  simp [algo.U32X4.Insts.CoreOpsArithRemAssignU32.rem_assign, Array.index_usize, e] at h0

/-- `add_assign` fails when a sum exceeds the 32-bit range. -/
theorem Settled.algo_U32X4_Insts_CoreOpsArithAddAssignU32X4_add_assign :
    ¬ NeverFails.algo_U32X4_Insts_CoreOpsArithAddAssignU32X4_add_assign := by
  intro h
  have h0 := h (Array.repeat 4#usize 4294967295#u32) (Array.repeat 4#usize 1#u32)
  have e : (4294967295#u32 + 1#u32 : Result Std.U32) = fail .integerOverflow := rfl
  simp [algo.U32X4.Insts.CoreOpsArithAddAssignU32X4.add_assign, Array.index_usize, e] at h0

/-- `mul_assign` fails when a product exceeds the 32-bit range. -/
theorem Settled.algo_U32X4_Insts_CoreOpsArithMulAssignU32_mul_assign :
    ¬ NeverFails.algo_U32X4_Insts_CoreOpsArithMulAssignU32_mul_assign := by
  intro h
  have h0 := h (Array.repeat 4#usize 65536#u32) 65536#u32
  have e : (65536#u32 * 65536#u32 : Result Std.U32) = fail .integerOverflow := rfl
  simp [algo.U32X4.Insts.CoreOpsArithMulAssignU32.mul_assign, Array.index_usize, e] at h0

end adler2
