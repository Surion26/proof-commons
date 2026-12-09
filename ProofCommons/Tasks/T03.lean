/-!
# T03: Remainder when dividing by 2

Two ways to compute the remainder of a number divided by 2.

Task: prove `T03.Statement`, i.e. that the old version `v1` and the new
version `v2` always give the same result.
-/

namespace T03

def v1 (n : Nat) : Nat := n % 2

def v2 (n : Nat) : Nat := n - 2 * (n / 2)

/-- The claim to prove. -/
def Statement : Prop := ∀ n : Nat, v1 n = v2 n

end T03
