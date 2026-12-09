/-!
# T09: Clamping to a range

Two ways to force a number into the range from `lo` to `hi`; the two checks are done in a different order.
The versions only agree when the range is not empty, so the claim has the condition `lo ≤ hi`.

Task: prove `T09.Statement`, i.e. that the old version `v1` and the new
version `v2` always give the same result.
-/

namespace T09

def v1 (x lo hi : Nat) : Nat := if x < lo then lo else if hi < x then hi else x

def v2 (x lo hi : Nat) : Nat := if hi < x then hi else if x < lo then lo else x

/-- The claim to prove. -/
def Statement : Prop := ∀ x lo hi : Nat, lo ≤ hi → v1 x lo hi = v2 x lo hi

end T09
