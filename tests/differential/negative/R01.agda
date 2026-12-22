-- DAMAGED COPY of R01, must be rejected. Change: the candidate edge mark is the constant path instead of loop.
-- The changed statement is false by an informal argument (not checked by Agda). Original header follows.
-- R01. The raw type with point p and edge a : p → p, marked (p, a), is
-- equivalent to the raw type with point z and edge loop : z → z, marked
-- (z, loop), by an equivalence carrying marks to marks.
module negative.R01 where

open import Cubical.Foundations.Prelude
open import Cubical.Foundations.Equiv
open import Cubical.Foundations.Isomorphism
open import Common

data Ref : Type where
  p : Ref
  a : p ≡ p

data Cand : Type where
  z    : Cand
  loop : z ≡ z

record Marks (X : Type) : Type where
  constructor marks
  field
    x : X
    u : x ≡ x
open Marks

mapMarks : {X Y : Type} → (X → Y) → Marks X → Marks Y
mapMarks f m .x = f (m .x)
mapMarks f m .u = λ i → f (m .u i)

refMarks : Marks Ref
refMarks = marks p a

candMarks : Marks Cand
candMarks = marks z refl

to : Ref → Cand
to p     = z
to (a i) = loop i

from : Cand → Ref
from z        = p
from (loop i) = a i

to-from : ∀ y → to (from y) ≡ y
to-from z        = refl
to-from (loop i) = refl

from-to : ∀ y → from (to y) ≡ y
from-to p     = refl
from-to (a i) = refl

proof-R01 : P Ref Cand Marks mapMarks refMarks candMarks
proof-R01 = to , isoToIsEquiv (iso to from to-from from-to) , refl
