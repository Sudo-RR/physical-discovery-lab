import Envelope
import Mathlib.Analysis.SpecialFunctions.Trigonometric.Sinc
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring

/-! Relative profiles for fixed positive λL, paraxial x.
k = πx/(λL), so a*k and 2*d*k are dimensionless. -/
namespace Young.Models
noncomputable section
open Filter Topology

/-- H0: ballistic propagation from an aperture centre with given transverse slope. -/
def landing (centre L slope : ℝ) := centre + L * slope

def particles (density : ℝ → ℝ) (d L x : ℝ) :=
  (density ((x - d/2)/L) + density ((x + d/2)/L)) / (2*L)

def point (d k : ℝ) := (1 + Real.cos (2*d*k))/2
def incoherent (a k : ℝ) := Real.sinc (a*k)^2 / 2
def partialWave (a d k v : ℝ) :=
  incoherent a k * (1 + v * Real.cos (2*d*k))
def finiteWave (a d k : ℝ) := partialWave a d k 1

theorem narrow (d k : ℝ) :
    Tendsto (fun a => finiteWave a d k) (𝓝 0) (𝓝 (point d k)) := by
  have h : Continuous (fun a => finiteWave a d k) := by
    unfold finiteWave partialWave incoherent
    exact (((Real.continuous_sinc.comp (continuous_id.mul continuous_const)).pow 2).div_const 2).mul
      continuous_const
  have eq : finiteWave 0 d k = point d k := by
    simp [finiteWave, partialWave, incoherent, point, Real.sinc_zero]
    ring
  rw [← eq]
  exact h.tendsto 0

theorem visibility_zero (a d k : ℝ) :
    Tendsto (partialWave a d k) (𝓝 0) (𝓝 (incoherent a k)) := by
  have h : Continuous (partialWave a d k) := by
    unfold partialWave
    exact continuous_const.mul (continuous_const.add (continuous_id.mul continuous_const))
  simpa [partialWave] using h.tendsto 0

theorem even (a d k v : ℝ) : partialWave a d (-k) v = partialWave a d k v := by
  simp [partialWave, incoherent, mul_neg, Real.sinc_neg, Real.cos_neg]

theorem positive_profile (a d k v : ℝ) (hv : 0 ≤ v) (hu : v ≤ 1) :
    0 ≤ partialWave a d k v := by
  apply mul_nonneg (div_nonneg (sq_nonneg _) (by norm_num : (0:ℝ) ≤ 2))
  have h := mul_le_mul_of_nonneg_left (Real.neg_one_le_cos (2*d*k)) hv
  linarith

/-- Coherent phasor sum, with an incoherent fraction. -/
def paths (n : ℕ) (a k v : ℝ) (phase : Fin n → ℝ) :=
  Real.sinc (a*k)^2 * ((1-v)*n + v *
    ((∑ i, Real.cos (phase i))^2 + (∑ i, Real.sin (phase i))^2)) / (n:ℝ)^2

theorem one_path (a k v : ℝ) (phase : Fin 1 → ℝ) :
    paths 1 a k v phase = Real.sinc (a*k)^2 := by
  simp [paths, Real.cos_sq_add_sin_sq]

/-- Ideal linear Jones projection onto a unit axis. -/
def project (axis field : ℝ × ℝ) :=
  axis.1 * field.1 + axis.2 * field.2

def channel (u w phase : ℝ) := u^2 + w^2 + 2*u*w*Real.cos phase

theorem crossed (phase : ℝ) : channel 1 0 phase + channel 0 1 phase = 2 := by
  unfold channel
  ring

theorem diagonal (s phase : ℝ) :
    channel (project (s,s) (1,0)) (project (s,s) (0,1)) phase =
    2*s^2*(1 + Real.cos phase) := by
  simp [channel, project]
  ring

/-- Conditional single-event law over a finite set of bins. -/
def eventProbability {n : ℕ} (w : Fin n → ℝ) (i : Fin n) :=
  w i / ∑ j, w j

theorem normalised {n : ℕ} (w : Fin n → ℝ) (h : (∑ j, w j) ≠ 0) :
    (∑ i, eventProbability w i) = 1 := by
  unfold eventProbability
  simp only [div_eq_mul_inv, ← Finset.sum_mul]
  exact mul_inv_cancel₀ h

/-! LA-04 limiting cases and the W3 admissibility bound. -/

theorem zero_cross_term (a d k : ℝ) : partialWave a d k 0 = incoherent a k := by
  simp [partialWave]

theorem perfect_coherence (a d k : ℝ) : partialWave a d k 1 = finiteWave a d k := rfl

theorem equal_intensity (u phase : ℝ) :
    channel u u phase = 2*u^2*(1 + Real.cos phase) := by
  unfold channel
  ring

/-- Generalised two-beam response with |c| ≤ 1 (c = κ cos(δ + φ)) is non-negative:
a² + b² + 2cab ≥ 0 for amplitudes a = √I₁, b = √I₂. -/
theorem response_nonneg (a b c : ℝ) (h : |c| ≤ 1) : 0 ≤ a^2 + b^2 + 2*c*a*b := by
  have hc := abs_le.mp h
  nlinarith [mul_nonneg (by linarith : (0:ℝ) ≤ 1 + c) (sq_nonneg (a + b)),
             mul_nonneg (by linarith : (0:ℝ) ≤ 1 - c) (sq_nonneg (a - b))]

#print axioms zero_cross_term
#print axioms perfect_coherence
#print axioms equal_intensity
#print axioms response_nonneg
#print axioms narrow
#print axioms visibility_zero
#print axioms even
#print axioms positive_profile
#print axioms one_path
#print axioms crossed
#print axioms diagonal
#print axioms normalised
end
end Young.Models
