import Mathlib.Analysis.SpecialFunctions.Trigonometric.Sinc
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring

/-! Adversarial-spec obligations LA-02, LA-03, LA-05, LA-06, LA-07, LA-08.
Abstract statements about the investigation architecture. They do not show
that the Python runtime graph is complete or that its code refines them:
that gap is recorded in young/formal/LEDGER.md. -/
namespace Young.Independence

/-! ## LA-07 Falsification semantics, and LA-02 assumption separation -/

structure Conditional (Obs : Type) where
  premises : Obs → Prop
  predicted : Obs → Prop

/-- A universal conditional prediction. -/
def Universal {Obs : Type} (c : Conditional Obs) : Prop :=
  ∀ o, c.premises o → c.predicted o

/-- A counterexample whose premises hold contradicts the conditional prediction. -/
theorem counterexample_refutes {Obs : Type} (c : Conditional Obs) (o : Obs)
    (hp : c.premises o) (hn : ¬ c.predicted o) : ¬ Universal c :=
  fun h => hn (h o hp)

/-- A failed prediction without established premises refutes nothing. -/
theorem no_refutation_without_premises :
    ∃ (c : Conditional Bool) (o : Bool), ¬ c.predicted o ∧ ¬ c.premises o ∧ Universal c :=
  ⟨⟨fun o => o = true, fun o => o = true⟩, false, by simp, by simp, fun _ h => h⟩

/-- LA-02: background assumptions alone need not entail the prediction; the
target hypothesis carries content of its own. -/
theorem target_needed : ∃ (B T P : Prop), (B ∧ T → P) ∧ B ∧ ¬ P :=
  ⟨True, False, False, fun h => h.2, trivial, id⟩

/-! ## LA-06 Blind mutation non-interference -/

/-- A proposer with no world argument, lifted to one that ignores any world. -/
def blind {P R W Q : Type} (propose : P → R → Q) : P → R → W → Q :=
  fun p r _ => propose p r

theorem noninterference {P R W Q : Type} (propose : P → R → Q) (p : P) (r : R)
    (w₁ w₂ : W) : blind propose p r w₁ = blind propose p r w₂ := rfl

/-! ## LA-05 Dependency policy over a typed graph -/

inductive Kind
  | hidden | observation | evaluator | hypothesis | design | conclusion
  deriving DecidableEq, Repr

/-- Hidden state may feed observations and the post-run evaluator only;
evaluator labels may feed nothing. -/
def allowed (a b : Kind) : Bool :=
  match a with
  | .hidden => (b == .observation) || (b == .evaluator)
  | .evaluator => false
  | _ => true

def accept (g : List (Kind × Kind)) : Bool := g.all (fun e => allowed e.1 e.2)

/-- Walks that never enter an observation node. -/
inductive Walk (g : List (Kind × Kind)) : Kind → Kind → Prop
  | edge {a b : Kind} : (a, b) ∈ g → b ≠ .observation → Walk g a b
  | step {a b c : Kind} : (a, b) ∈ g → b ≠ .observation → Walk g b c → Walk g a c

def scientist : Kind → Prop
  | .hypothesis => True
  | .design => True
  | .conclusion => True
  | _ => False

theorem allowed_of_mem {g : List (Kind × Kind)} (h : accept g = true) {a b : Kind}
    (hm : (a, b) ∈ g) : allowed a b = true := by
  unfold accept at h
  rw [List.all_eq_true] at h
  exact h (a, b) hm

theorem no_walk_from_evaluator {g : List (Kind × Kind)} (h : accept g = true) {c : Kind} :
    ¬ Walk g .evaluator c := by
  intro w
  cases w with
  | edge hm _ =>
    have := allowed_of_mem h hm
    simp [allowed] at this
  | step hm _ _ =>
    have := allowed_of_mem h hm
    simp [allowed] at this

/-- An accepted graph has no path from hidden truth to the scientist except
through an observation (prohibited pattern A). -/
theorem no_blind_leak {g : List (Kind × Kind)} (h : accept g = true) {c : Kind}
    (w : Walk g .hidden c) : ¬ scientist c := by
  cases w with
  | edge hm hne =>
    have ha := allowed_of_mem h hm
    cases c <;> simp_all [allowed, scientist]
  | step hm hne w' =>
    rename_i b
    have ha := allowed_of_mem h hm
    cases b <;> simp_all [allowed] <;> exact absurd w' (no_walk_from_evaluator h)

/-! ## LA-03 Mutation well-formedness (grammar dimension typing) -/

structure Factor where
  m : ℕ
  ea : ℕ
  ed : ℕ
  ek : ℕ

def wellTyped (f : Factor) : Bool := f.ek == 1 && f.ea + f.ed == 1

theorem wellTyped_dimensionless (f : Factor) (h : wellTyped f = true) :
    ((f.ea : ℤ) + f.ed) - f.ek = 0 := by
  simp [wellTyped] at h
  omega

/-! ## LA-08 Distinguishability notions -/

def MathEquiv (f g : ℕ → ℝ) : Prop := f = g
def ObsEquiv (D : ℕ → Prop) (f g : ℕ → ℝ) : Prop := ∀ d, D d → f d = g d
def PracticallyEq (D : ℕ → Prop) (ε : ℝ) (f g : ℕ → ℝ) : Prop := ∀ d, D d → |f d - g d| ≤ ε
def SearchExhausted (S : List ℕ) (ε : ℝ) (f g : ℕ → ℝ) : Prop := ∀ d ∈ S, |f d - g d| ≤ ε

theorem math_obs {D : ℕ → Prop} {f g : ℕ → ℝ} (h : MathEquiv f g) : ObsEquiv D f g := by
  intro d _
  rw [h]

theorem obs_practical {D : ℕ → Prop} {ε : ℝ} {f g : ℕ → ℝ} (hε : 0 ≤ ε)
    (h : ObsEquiv D f g) : PracticallyEq D ε f g := by
  intro d hd
  rw [h d hd, sub_self, abs_zero]
  exact hε

theorem practical_search {D : ℕ → Prop} {S : List ℕ} {ε : ℝ} {f g : ℕ → ℝ}
    (hS : ∀ d ∈ S, D d) (h : PracticallyEq D ε f g) : SearchExhausted S ε f g :=
  fun d hd => h d (hS d hd)

/-- A failed finite search does not imply observational equivalence. -/
theorem search_not_equiv :
    ∃ f g : ℕ → ℝ, SearchExhausted [0] 0 f g ∧ ¬ ObsEquiv (fun _ => True) f g := by
  refine ⟨fun _ => 0, fun d => if d = 0 then 0 else 1, ?_, ?_⟩
  · intro d hd
    simp at hd
    subst hd
    simp
  · intro h
    have := h 1 trivial
    simp at this

#print axioms counterexample_refutes
#print axioms no_refutation_without_premises
#print axioms target_needed
#print axioms noninterference
#print axioms no_blind_leak
#print axioms wellTyped_dimensionless
#print axioms math_obs
#print axioms obs_practical
#print axioms practical_search
#print axioms search_not_equiv
end Young.Independence
