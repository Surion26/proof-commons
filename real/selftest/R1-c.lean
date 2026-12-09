have hs : Summable (fun n : ℕ => x ^ n / (n.factorial : ℝ)) :=
  Real.summable_pow_div_factorial x
have hc : Filter.Tendsto (fun n : ℕ => ∑ m ∈ Finset.range n, (x : ℂ) ^ m / (m.factorial : ℂ))
    Filter.atTop (nhds (Complex.exp (x : ℂ))) := by
  rw [Complex.exp, Metric.tendsto_atTop]
  intro ε hε
  obtain ⟨N, hN⟩ := Setoid.symm (CauSeq.equiv_lim (Complex.exp' (x : ℂ))) ε hε
  refine ⟨N, fun n hn => ?_⟩
  rw [dist_comm, dist_eq_norm]
  exact hN n hn
have hr : Filter.Tendsto (fun n : ℕ => ∑ m ∈ Finset.range n, x ^ m / (m.factorial : ℝ))
    Filter.atTop (nhds (Real.exp x)) := by
  have h := (Complex.continuous_re.tendsto (Complex.exp (x : ℂ))).comp hc
  refine h.congr fun n => ?_
  simp only [Function.comp_apply, Complex.re_sum]
  refine Finset.sum_congr rfl fun m _ => ?_
  rw [← Complex.ofReal_natCast, ← Complex.ofReal_pow, ← Complex.ofReal_div, Complex.ofReal_re]
have hu := tendsto_nhds_unique hs.hasSum.tendsto_sum_nat hr
rw [← hu]
exact hs.hasSum
