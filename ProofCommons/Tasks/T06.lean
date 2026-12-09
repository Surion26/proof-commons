/-!
# T06: The smaller of two numbers

Two ways to pick the smaller of two numbers; the second one subtracts the larger number from the sum.

Task: prove `T06.Statement`, i.e. that the old version `v1` and the new
version `v2` always give the same result.
-/

namespace T06

def v1 (a b : Nat) : Nat := if a ≤ b then a else b

def v2 (a b : Nat) : Nat := a + b - (if a ≤ b then b else a)

/-- The claim to prove. -/
def Statement : Prop := ∀ a b : Nat, v1 a b = v2 a b

end T06
