import Adler2
open Aeneas Aeneas.Std Result ControlFlow Error

/-! Does the translation behave like the original? The Lean model has to
return the checksums that the Rust library's own tests expect. This is a
check on three inputs, not a proof. -/

namespace adler2

-- Rust test `zeroes`: adler32_slice(&[]) == 1
#guard (adler32_slice (Slice.new Std.U8)).reducesTo 1#u32

-- Rust test `wiki`: adler32_slice(b"Wikipedia") == 0x11E60398
#guard (adler32_slice (Slice.from
  [87#u8, 105#u8, 107#u8, 105#u8, 112#u8, 101#u8, 100#u8, 105#u8, 97#u8] (by scalar_tac))).reducesTo 300286872#u32

-- Rust test `ones`: adler32_slice(&[0xff; 1024]) == 0x79a6fc2e
#guard (adler32_slice (Slice.from (List.replicate 1024 255#u8) (by scalar_tac))).reducesTo 2040986670#u32

end adler2
