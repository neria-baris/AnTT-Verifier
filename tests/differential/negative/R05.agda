-- DAMAGED COPY of R05, must be rejected. Change: the candidate tag is raw instead of set.
-- The changed statement is false by an informal argument (not checked by Agda). Original header follows.
-- R05. The raw type with point p and edge a : p → p is not equivalent to the
-- set truncation of the raw type with a point and one edge from it to itself.
module negative.R05 where

open import Cubical.Foundations.Prelude
open import Cubical.Foundations.Equiv
open import Cubical.Foundations.HLevels
open import Cubical.Foundations.Univalence
open import Cubical.Data.Bool using (Bool; notEquiv)
open import Cubical.Data.Empty using (⊥)
open import Cubical.Data.Unit using (tt)
open import Cubical.HITs.SetTruncation using (∥_∥₂; isSetSetTrunc)
open import Common

data Ref : Type where
  p : Ref
  a : p ≡ p

data Cand : Type where
  p' : Cand
  a' : p' ≡ p'

Cover : Ref → Type
Cover p     = Bool
Cover (a i) = ua notEquiv i

refNotSet : isSet Ref → ⊥
refNotSet h = notPathNontrivial (cong (cong Cover) (h p p a refl))

proof-R05 : N Ref Cand NoMarks mapNoMarks tt tt
proof-R05 (f , e , _) =
  refNotSet (isOfHLevelRespectEquiv 2 (invEquiv (f , e)) isSetSetTrunc)
