/-!
# T05: Logic: not both

Two ways to say that two conditions do not both hold.

Task: prove `T05.Statement`, i.e. that the old version `v1` and the new
version `v2` always give the same result.
-/

namespace T05

def v1 (a b : Bool) : Bool := !(a && b)

def v2 (a b : Bool) : Bool := !a || !b

/-- The claim to prove. -/
def Statement : Prop := ∀ a b : Bool, v1 a b = v2 a b

end T05
