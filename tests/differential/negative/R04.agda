-- DAMAGED COPY of R04, must be rejected. Change: the candidate has a free loop instead of the square (the reference itself).
-- The changed statement is false by an informal argument (not checked by Agda). Original header follows.
-- R04. The raw type with point p and edge a : p → p is not equivalent to the
-- raw type with a point and one square whose four sides are constant.
module negative.R04 where

open import Cubical.Foundations.Prelude
open import Cubical.Foundations.Equiv
open import Cubical.Foundations.HLevels
open import Cubical.Foundations.Univalence
open import Cubical.Data.Bool using (Bool; isSetBool; notEquiv)
open import Cubical.Data.Empty using (⊥)
open import Cubical.Data.Sigma using (Σ≡Prop)
open import Cubical.Data.Unit using (tt)
open import Common

data Ref : Type where
  p : Ref
  a : p ≡ p

data Cand : Type where
  p' : Cand
  q  : Square (refl {x = p'}) refl refl refl   -- left, right, bottom, top

-- Every map from the candidate to a groupoid is constant.
candConstant : {G : Type₁} → isGroupoid G → (h : Cand → G)
  → ∀ y → h y ≡ h p'
candConstant gpd h p'      = refl
candConstant gpd h (q i j) =
  isSet→SquareP (λ i j → gpd (h (q i j)) (h p')) {a₀₀ = refl} refl refl refl refl i j

-- The double cover of the reference, valued in the groupoid of sets.
Cover : Ref → hSet ℓ-zero
Cover p     = Bool , isSetBool
Cover (a i) = Σ≡Prop (λ _ → isPropIsSet) {u = Bool , isSetBool} {v = Bool , isSetBool}
                     (ua notEquiv) i

-- A map out of the reference that is constant sends a to refl.
constantOnLoop : {G : Type₁} (h : Ref → G) (g : G)
  → (∀ y → h y ≡ g) → cong h a ≡ refl
constantOnLoop h g c =
  subst (λ k → cong k a ≡ refl) (sym (funExt c)) refl

coverNotConstant : (g : hSet ℓ-zero) → (∀ y → Cover y ≡ g) → ⊥
coverNotConstant g c = notPathNontrivial (cong (cong fst) (constantOnLoop Cover g c))

proof-R04 : N Ref Ref NoMarks mapNoMarks tt tt
proof-R04 (f , e , _) = coverNotConstant (Cover (back p')) λ y →
    cong Cover (sym (retEq (f , e) y))
  ∙ candConstant isGroupoidHSet (λ y' → Cover (back y')) (f y)
  where
  back : Cand → Ref
  back = invEq (f , e)
