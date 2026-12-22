-- DAMAGED COPY of R21, must be rejected. Change: the candidate tag is raw instead of set.
-- The changed statement is false by an informal argument (not checked by Agda). Original header follows.
-- R21. The set truncation of the raw type with point p, edges a, b and
-- square (b,b,a,a) is equivalent to the set truncation of the raw type with
-- point p and edges a, b. Both are contractible.
module negative.R21 where

open import Cubical.Foundations.Prelude
open import Cubical.Foundations.Equiv
open import Cubical.Foundations.HLevels
open import Cubical.Data.Unit using (tt)
open import Cubical.HITs.SetTruncation as ST using (∥_∥₂; ∣_∣₂; isSetSetTrunc)
open import Common

data Ref : Type where
  p : Ref
  a : p ≡ p
  b : p ≡ p
  q : Square b b a a        -- left, right, bottom, top

data Cand : Type where
  p' : Cand
  a' : p' ≡ p'
  b' : p' ≡ p'

refCenter : (y : Ref) → ∣ p ∣₂ ≡ ∣ y ∣₂
refCenter p       = refl
refCenter (a i)   = isProp→PathP (λ i → isSetSetTrunc ∣ p ∣₂ ∣ a i ∣₂) refl refl i
refCenter (b i)   = isProp→PathP (λ i → isSetSetTrunc ∣ p ∣₂ ∣ b i ∣₂) refl refl i
refCenter (q i j) =
  isSet→SquareP (λ i j → isProp→isSet (isSetSetTrunc ∣ p ∣₂ ∣ q i j ∣₂))
    (λ j → refCenter (b j)) (λ j → refCenter (b j))
    (λ i → refCenter (a i)) (λ i → refCenter (a i)) i j

candCenter : (y : Cand) → ∣ p' ∣₂ ≡ ∣ y ∣₂
candCenter p'     = refl
candCenter (a' i) = isProp→PathP (λ i → isSetSetTrunc ∣ p' ∣₂ ∣ a' i ∣₂) refl refl i
candCenter (b' i) = isProp→PathP (λ i → isSetSetTrunc ∣ p' ∣₂ ∣ b' i ∣₂) refl refl i

refContr : isContr ∥ Ref ∥₂
refContr = ∣ p ∣₂ , ST.elim (λ _ → isProp→isSet (isSetSetTrunc _ _)) refCenter

candContr : isContr ∥ Cand ∥₂
candContr = ∣ p' ∣₂ , ST.elim (λ _ → isProp→isSet (isSetSetTrunc _ _)) candCenter

proof-R21 : P ∥ Ref ∥₂ Cand NoMarks mapNoMarks tt tt
proof-R21 = equiv .fst , equiv .snd , refl
  where
  equiv : ∥ Ref ∥₂ ≃ ∥ Cand ∥₂
  equiv = isContr→Equiv refContr candContr
