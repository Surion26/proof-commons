/-!
# Fixture for `scripts/verify_in_project.py`

Not a task. The open proofs below are used to test the checker itself.
-/

namespace Fixture

/-- An axiom the project itself declares. A proof that leans on it must be rejected. -/
axiom shortcut (n : Nat) : 0 + n = n

theorem one_open (n : Nat) : 0 + n = n := by
  sorry

theorem two_open (a b : Nat) : a + b = b + a ∧ a * 1 = a := by
  constructor
  · sorry
  · sorry

end Fixture
