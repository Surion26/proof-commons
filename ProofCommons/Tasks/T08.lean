/-!
# T08: Reversing twice

Reversing a list twice gives back the original list.

Task: prove `T08.Statement`, i.e. that the old version `v1` and the new
version `v2` always give the same result.
-/

namespace T08

def v1 (l : List Nat) : List Nat := l

def v2 (l : List Nat) : List Nat := l.reverse.reverse

/-- The claim to prove. -/
def Statement : Prop := ∀ l : List Nat, v1 l = v2 l

end T08
