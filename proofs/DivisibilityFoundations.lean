import Lean

namespace Eureka.Divisibility

-- Established mathematics; reusable foundations, not a solution to Erdős 396.
theorem divides_refl (a : Nat) : a ∣ a := ⟨1, by simp⟩

theorem divides_trans (a b c : Nat) (h : a ∣ b) (k : b ∣ c) : a ∣ c := by
  obtain ⟨x, hx⟩ := h
  obtain ⟨y, hy⟩ := k
  exact ⟨x * y, by rw [hy, hx, Nat.mul_assoc]⟩

theorem divides_add (a b c : Nat) (h : a ∣ b) (k : a ∣ c) : a ∣ b + c := by
  obtain ⟨x, hx⟩ := h
  obtain ⟨y, hy⟩ := k
  exact ⟨x + y, by rw [hx, hy, Nat.mul_add]⟩

theorem divides_mul_right (a b c : Nat) (h : a ∣ b) : a ∣ b * c := by
  obtain ⟨x, hx⟩ := h
  exact ⟨x * c, by rw [hx, Nat.mul_assoc]⟩

theorem divides_mul_left (a b c : Nat) (h : a ∣ b) : a ∣ c * b := by
  rw [Nat.mul_comm c b]
  exact divides_mul_right a b c h

theorem product_divides_product (a b c d : Nat) (h : a ∣ b) (k : c ∣ d) :
    a * c ∣ b * d := by
  obtain ⟨x, hx⟩ := h
  obtain ⟨y, hy⟩ := k
  refine ⟨x * y, ?_⟩
  rw [hx, hy]
  ac_rfl

theorem factor_of_multiple (a b c : Nat) (h : a * b ∣ c) : a ∣ c :=
  divides_trans a (a * b) c ⟨b, rfl⟩ h

theorem divides_power_succ (a b n : Nat) (h : a ∣ b) : a ∣ b ^ (n + 1) := by
  rw [Nat.pow_succ]
  exact divides_mul_left a b (b ^ n) h

end Eureka.Divisibility

#print axioms Eureka.Divisibility.divides_refl
#print axioms Eureka.Divisibility.divides_trans
#print axioms Eureka.Divisibility.divides_add
#print axioms Eureka.Divisibility.divides_mul_right
#print axioms Eureka.Divisibility.divides_mul_left
#print axioms Eureka.Divisibility.product_divides_product
#print axioms Eureka.Divisibility.factor_of_multiple
#print axioms Eureka.Divisibility.divides_power_succ
