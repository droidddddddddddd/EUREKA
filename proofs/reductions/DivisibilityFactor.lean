-- Known-result calibration: this conditional reduction is not a proof of Erdős #396.
-- The premise is precisely the pinned prefix restriction target.
-- The conclusion is precisely the pinned factor obstruction target.
theorem eureka_factor_reduction :
    (∀ a b c : Nat, a*b ∣ c → a ∣ c) →
    (∀ a b c : Nat, ¬ (a ∣ c) → ¬ (a*b ∣ c)) := by
  intro hprefix a b c hn hab
  exact hn (hprefix a b c hab)
