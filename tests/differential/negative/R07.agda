-- DAMAGED COPY of R07, must be rejected. Change: the candidate tag is raw instead of set.
-- The changed statement is false by an informal argument (not checked by Agda). Original header follows.
-- R07. The set truncation of the raw type with points a, b and one edge
-- a → b is equivalent to the set truncation of the raw type with points a, b
-- and two edges a → b. Both are contractible.
module negative.R07 where

open import Cubical.Foundations.Prelude
open import Cubical.Foundations.Equiv
open import Cubical.Foundations.HLevels
open import Cubical.Data.Unit using (tt)
open import Cubical.HITs.SetTruncation as ST using (∥_∥₂; ∣_∣₂; isSetSetTrunc)
open import Common

data Ref : Type where
  a b : Ref
  e   : a ≡ b

data Cand : Type where
  a' b' : Cand
  e'    : a' ≡ b'
  f'    : a' ≡ b'

refCenter : (y : Ref) → ∣ a ∣₂ ≡ ∣ y ∣₂
refCenter a     = refl
refCenter b     = cong ∣_∣₂ e
refCenter (e i) =
  isProp→PathP (λ i → isSetSetTrunc ∣ a ∣₂ ∣ e i ∣₂) refl (cong ∣_∣₂ e) i

candCenter : (y : Cand) → ∣ a' ∣₂ ≡ ∣ y ∣₂
candCenter a'     = refl
candCenter b'     = cong ∣_∣₂ e'
candCenter (e' i) =
  isProp→PathP (λ i → isSetSetTrunc ∣ a' ∣₂ ∣ e' i ∣₂) refl (cong ∣_∣₂ e') i
candCenter (f' i) =
  isProp→PathP (λ i → isSetSetTrunc ∣ a' ∣₂ ∣ f' i ∣₂) refl (cong ∣_∣₂ e') i

refContr : isContr ∥ Ref ∥₂
refContr = ∣ a ∣₂ , ST.elim (λ _ → isProp→isSet (isSetSetTrunc _ _)) refCenter

candContr : isContr ∥ Cand ∥₂
candContr = ∣ a' ∣₂ , ST.elim (λ _ → isProp→isSet (isSetSetTrunc _ _)) candCenter

proof-R07 : P ∥ Ref ∥₂ Cand NoMarks mapNoMarks tt tt
proof-R07 = equiv .fst , equiv .snd , refl
  where
  equiv : ∥ Ref ∥₂ ≃ ∥ Cand ∥₂
  equiv = isContr→Equiv refContr candContr
