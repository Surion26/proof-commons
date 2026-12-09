/-!
# T00: Doubling (tutorial)

Two ways to double a number.

Task: prove `T00.Statement`, i.e. that the old version `v1` and the new
version `v2` always give the same result.
-/

namespace T00

def v1 (x : Nat) : Nat := x + x

def v2 (x : Nat) : Nat := 2 * x

/-- The claim to prove. -/
def Statement : Prop := ∀ x : Nat, v1 x = v2 x

end T00
