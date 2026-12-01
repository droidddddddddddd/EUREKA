import Lean
namespace Eureka.Erdos396

-- Falling product of length k, with natural subtraction.
def block (n : Nat) : Nat → Nat
  | 0 => 1
  | k+1 => block n k * (n-k)

theorem block_zero (n : Nat) : block n 0 = 1 := rfl

theorem block_one (n : Nat) : block n 1 = n := by
  simp [block]

theorem block_two (n : Nat) : block n 2 = n * (n-1) := by
  simp [block]

theorem prefix_divides_next (n k : Nat) : block n k ∣ block n (k+1) :=
  ⟨n-k, rfl⟩

theorem last_factor_divides (n k : Nat) : n-k ∣ block n (k+1) := by
  exact ⟨block n k, Nat.mul_comm _ _⟩

theorem prefix_divides_block (n k j : Nat) : block n k ∣ block n (k+j) := by
  induction j with
  | zero => simp
  | succ j ih =>
    exact Nat.dvd_trans ih (prefix_divides_next n (k+j))

theorem witness_restrict (n k j C : Nat) (h : block n (k+j) ∣ C) :
    block n k ∣ C :=
  Nat.dvd_trans (prefix_divides_block n k j) h

theorem factor_obstruction (n k C : Nat) (h : ¬ (n-k ∣ C)) :
    ¬ (block n (k+1) ∣ C) := by
  intro hc
  exact h (Nat.dvd_trans (last_factor_divides n k) hc)

end Eureka.Erdos396
#print axioms Eureka.Erdos396.block_zero
#print axioms Eureka.Erdos396.block_one
#print axioms Eureka.Erdos396.block_two
#print axioms Eureka.Erdos396.prefix_divides_next
#print axioms Eureka.Erdos396.last_factor_divides
#print axioms Eureka.Erdos396.prefix_divides_block
#print axioms Eureka.Erdos396.witness_restrict
#print axioms Eureka.Erdos396.factor_obstruction
