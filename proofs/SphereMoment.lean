import Mathlib

-- Conditional algebraic result, not a derivation of the sphere moment law.
theorem sphere_moment_gap (d : ℝ) (hd : 0 < d) :
    3 - 3*d/(d+2) = 6/(d+2) := by
  have h : d + 2 ≠ 0 := by positivity
  field_simp
  <;> ring

theorem sphere_moment_lt_normal (d : ℝ) (hd : 0 < d) :
    3*d/(d+2) < 3 := by
  have hp : 0 < d+2 := by positivity
  apply (div_lt_iff₀ hp).2
  linarith
