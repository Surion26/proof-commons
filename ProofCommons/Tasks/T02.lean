/-!
# T02: Distance between two numbers

Two ways to compute how far apart two numbers are. Note: on natural numbers, `a - b` is 0 when `b` is larger.

Task: prove `T02.Statement`, i.e. that the old version `v1` and the new
version `v2` always give the same result.
-/

namespace T02

def v1 (a b : Nat) : Nat := if a ≤ b then b - a else a - b

def v2 (a b : Nat) : Nat := (a - b) + (b - a)

/-- The claim to prove. -/
def Statement : Prop := ∀ a b : Nat, v1 a b = v2 a b

end T02
