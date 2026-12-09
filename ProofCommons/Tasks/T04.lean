/-!
# T04: Expanding a product

A price `p` times a quantity `m` plus three extra items, written with and without brackets.

Task: prove `T04.Statement`, i.e. that the old version `v1` and the new
version `v2` always give the same result.
-/

namespace T04

def v1 (p m : Nat) : Nat := p * (m + 3)

def v2 (p m : Nat) : Nat := p * m + p * 3

/-- The claim to prove. -/
def Statement : Prop := ∀ p m : Nat, v1 p m = v2 p m

end T04
