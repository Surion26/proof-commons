/-!
# T01: The larger of two numbers

Two ways to pick the larger of two numbers; the comparison is written the other way round.

Task: prove `T01.Statement`, i.e. that the old version `v1` and the new
version `v2` always give the same result.
-/

namespace T01

def v1 (a b : Nat) : Nat := if a ≤ b then b else a

def v2 (a b : Nat) : Nat := if b < a then a else b

/-- The claim to prove. -/
def Statement : Prop := ∀ a b : Nat, v1 a b = v2 a b

end T01
