-- DAMAGED COPY of R06, must be rejected. Change: the candidate tag is set instead of prop.
-- The changed statement is false by an informal argument (not checked by Agda). Original header follows.
-- R06. The set truncation of the raw type with two points is not equivalent
-- to the propositional truncation of the raw type with two points.
module negative.R06 where

open import Cubical.Foundations.Prelude
open import Cubical.Foundations.Equiv
open import Cubical.Data.Bool using (Bool; true; false; isSetBool; true≢false)
open import Cubical.Data.Empty using (⊥)
open import Cubical.Data.Unit using (tt)
open import Cubical.HITs.SetTruncation as ST using (∥_∥₂; ∣_∣₂)
open import Cubical.HITs.PropositionalTruncation using (∥_∥₁; isPropPropTrunc)
open import Common

data Ref : Type where
  a b : Ref

data Cand : Type where
  a' b' : Cand

isA : Ref → Bool
isA a = true
isA b = false

refSeparated : ∣ a ∣₂ ≡ ∣ b ∣₂ → ⊥
refSeparated h = true≢false (cong (ST.rec isSetBool isA) h)

proof-R06 : N ∥ Ref ∥₂ ∥ Cand ∥₂ NoMarks mapNoMarks tt tt
proof-R06 (f , e , _) =
  refSeparated (equivInjective f e (isPropPropTrunc (f ∣ a ∣₂) (f ∣ b ∣₂)))
