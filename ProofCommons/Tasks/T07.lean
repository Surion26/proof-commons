/-!
# T07: Length after appending

The length of a list after one element was appended, computed directly and by adding one.

Task: prove `T07.Statement`, i.e. that the old version `v1` and the new
version `v2` always give the same result.
-/

namespace T07

def v1 (l : List Nat) (x : Nat) : Nat := (l ++ [x]).length

def v2 (l : List Nat) (_x : Nat) : Nat := l.length + 1

/-- The claim to prove. -/
def Statement : Prop := ∀ (l : List Nat) (x : Nat), v1 l x = v2 l x

end T07
