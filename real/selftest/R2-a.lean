constructor
· rintro h a b rfl
  exact h ⟨(a : ℚ) / b, by simp⟩
· rintro h ⟨q, rfl⟩
  exact h q.num q.den (by rw [Int.cast_natCast]; exact Rat.cast_def q)
