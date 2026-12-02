-- Pilot batch: original publicly opted-in Lean source and pinned type assertions.
-- Known mathematical exercises only. No novelty or certification implied.

-- Artifact 16ad05d9e7624b4633c8ae7876a4779cabba37294fb4e368ba3490889ce48c77
-- Target digest e57dd758c1ac8d69d6a37891571638584deb599613012c9eae131e9abb8ac38f
theorem dvd_add_target : ∀ a b c : Nat, a ∣ b → a ∣ c → a ∣ b+c := by
  intro a b c ⟨k, hk⟩ ⟨l, hl⟩
  exact ⟨k + l, by rw [hk, hl, Nat.mul_add]⟩

theorem pinned_target_1 : ∀ a b c : Nat, a ∣ b → a ∣ c → a ∣ b+c := dvd_add_target

-- Artifact b238e2b68db32016897d7bba033afe8594aa39ef44c1172b20b9b2d7e776b1dc
-- Target digest aa180af6aadbbad65103b35409ac7e71569ba9b4bba02fdf3dafd00e2e7b2f91
theorem dvd_product : ∀ a b c d : Nat, a ∣ b → c ∣ d → a*c ∣ b*d := by
  intro a b c d h1 h2
  exact Nat.mul_dvd_mul h1 h2

theorem pinned_target_2 : ∀ a b c d : Nat, a ∣ b → c ∣ d → a*c ∣ b*d := dvd_product

-- Artifact f6ceb08b3d2fdc48cb36acb8b5dfbef9fda8cfc061574b2826b8d8b7c4ba9574
-- Target digest 613069f111e35474abc5347db8a18a8254b8daf98b4ce8d3a657e211b34ac8e4
theorem dvd_power : ∀ a b n : Nat, a ∣ b → a ∣ b^(n+1) := by
  intro a b n h
  rw [Nat.pow_succ]
  exact Nat.dvd_trans h (Nat.dvd_mul_left b (b ^ n))

theorem pinned_target_3 : ∀ a b n : Nat, a ∣ b → a ∣ b^(n+1) := dvd_power

-- Artifact 2fa683717ba61292315e359617fc394957fce41c06dc071bdfbfaf7b1a2d968e
-- Target digest 3a61581c9368b189f056744f0469c1825ee34af44c1e10ef4aec3edc037e5f9b
theorem dvd_prefix : ∀ a b c : Nat, a*b ∣ c → a ∣ c := by
  intro a b c h
  exact Nat.dvd_trans (Nat.dvd_mul_right a b) h

theorem pinned_target_4 : ∀ a b c : Nat, a*b ∣ c → a ∣ c := dvd_prefix

-- Artifact dfb8be9fab49bc1fab132219113f87a175a26da157318f87644735c663654a58
-- Target digest d179c8a244b33ce694b918ecb8463b4a0f855b9fb0b75db5665a719161081232
theorem dvd_square : ∀ a b : Nat, a ∣ b → a*a ∣ b*b := by
  intro a b h
  exact Nat.mul_dvd_mul h h

theorem pinned_target_5 : ∀ a b : Nat, a ∣ b → a*a ∣ b*b := dvd_square

