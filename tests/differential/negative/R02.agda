-- DAMAGED COPY of R02, must be rejected. Change: the candidate mark v is constant instead of t, with the degenerate square on s as face.
-- The changed statement is false by an informal argument (not checked by Agda). Original header follows.
-- R02. The raw type with point p, edges a, b and square (b,b,a,a), with all
-- four cells marked, is equivalent to the raw type with point z, edges s, t
-- and square (t,t,s,s), with all four cells marked, preserving the marks.
module negative.R02 where

open import Cubical.Foundations.Prelude
open import Cubical.Foundations.Equiv
open import Cubical.Foundations.Isomorphism
open import Common

data Ref : Type where
  p : Ref
  a : p ≡ p
  b : p ≡ p
  q : Square b b a a        -- left, right, bottom, top

data Cand : Type where
  z : Cand
  s : z ≡ z
  t : z ≡ z
  f : Square t t s s        -- left, right, bottom, top

record Marks (X : Type) : Type where
  constructor marks
  field
    x    : X
    u    : x ≡ x
    v    : x ≡ x
    face : Square v v u u
open Marks

mapMarks : {X Y : Type} → (X → Y) → Marks X → Marks Y
mapMarks g m .x    = g (m .x)
mapMarks g m .u    = λ i → g (m .u i)
mapMarks g m .v    = λ i → g (m .v i)
mapMarks g m .face = λ i j → g (m .face i j)

refMarks : Marks Ref
refMarks = marks p a b q

candMarks : Marks Cand
candMarks = marks z s refl (λ i j → s i)

to : Ref → Cand
to p       = z
to (a i)   = s i
to (b i)   = t i
to (q i j) = f i j

from : Cand → Ref
from z       = p
from (s i)   = a i
from (t i)   = b i
from (f i j) = q i j

to-from : ∀ y → to (from y) ≡ y
to-from z       = refl
to-from (s i)   = refl
to-from (t i)   = refl
to-from (f i j) = refl

from-to : ∀ y → from (to y) ≡ y
from-to p       = refl
from-to (a i)   = refl
from-to (b i)   = refl
from-to (q i j) = refl

proof-R02 : P Ref Cand Marks mapMarks refMarks candMarks
proof-R02 = to , isoToIsEquiv (iso to from to-from from-to) , refl
