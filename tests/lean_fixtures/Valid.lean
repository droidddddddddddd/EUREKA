namespace Fixture
theorem add_zero_eq (n : Nat) : n + 0 = n := rfl
theorem em_fixture (p : Prop) : p ∨ ¬p := Classical.em p
end Fixture
