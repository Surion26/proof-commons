import ProofCommons.Tasks.T00

-- Worked example for the tutorial task (0 points).
-- `intro` names the number, `unfold` opens both definitions,
-- and `omega` finishes the arithmetic.
theorem solution : T00.Statement := by
  intro x
  unfold T00.v1 T00.v2
  omega
-- (Test line for the submission guard; this pull request will not be merged.)
