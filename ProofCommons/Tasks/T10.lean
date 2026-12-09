/-!
# T10: Sum of a list

Two ways to add up a list of numbers: directly, and with a running total (`go`).

Task: prove `T10.Statement`, i.e. that the old version `v1` and the new
version `v2` always give the same result.
-/

namespace T10

def v1 : List Nat → Nat
  | [] => 0
  | x :: xs => x + v1 xs

/-- Helper for `v2`: carries the running total `acc`. -/
def go : Nat → List Nat → Nat
  | acc, [] => acc
  | acc, x :: xs => go (acc + x) xs

def v2 (l : List Nat) : Nat := go 0 l

/-- The claim to prove. -/
def Statement : Prop := ∀ l : List Nat, v1 l = v2 l

end T10
