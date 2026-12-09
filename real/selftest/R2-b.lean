constructor
· intro h a b hab
  exact h ⟨(a : ℚ) / b, by simp [hab]⟩
· intro h hx
  obtain ⟨q, hq⟩ := hx
  apply h q.num q.den
  rw [← hq, Int.cast_natCast]
  exact Rat.cast_def q
