constructor
· intro h a b hab
  exact h ⟨(a : ℚ) / b, by simp [hab]⟩
· intro h hx
  obtain ⟨q, hq⟩ := hx
  exact h q.num q.den (by rw [← hq]; exact_mod_cast Rat.cast_def q)
