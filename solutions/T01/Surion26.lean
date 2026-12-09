import ProofCommons.Tasks.T01

-- Deliberately wrong: `rfl` cannot prove this claim.
theorem solution : T01.Statement := by
  intro a b
  rfl
