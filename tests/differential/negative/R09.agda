-- DAMAGED COPY of R09, must be rejected. Change: the candidate mark last is b' instead of c'.
-- The changed statement is false by an informal argument (not checked by Agda). Original header follows.
-- R09. The set truncation of the raw type with points a, b, marked
-- first = a, last = b, is not equivalent, preserving marks, to the set
-- truncation of the raw type with points a, b, c and an edge a → c, marked
-- first = a, last = c.
module negative.R09 where

open import Cubical.Foundations.Prelude
open import Cubical.Foundations.Equiv
open import Cubical.Data.Bool using (Bool; true; false; isSetBool; true≢false)
open import Cubical.Data.Empty using (⊥)
open import Cubical.HITs.SetTruncation as ST using (∥_∥₂; ∣_∣₂)
open import Common

data Ref : Type where
  a b : Ref

data Cand : Type where
  a' b' c' : Cand
  e'       : a' ≡ c'

record Marks (X : Type) : Type where
  constructor marks
  field
    first : X
    last  : X
open Marks

mapMarks : {X Y : Type} → (X → Y) → Marks X → Marks Y
mapMarks f m .first = f (m .first)
mapMarks f m .last  = f (m .last)

refMarks : Marks ∥ Ref ∥₂
refMarks = marks ∣ a ∣₂ ∣ b ∣₂

candMarks : Marks ∥ Cand ∥₂
candMarks = marks ∣ a' ∣₂ ∣ b' ∣₂

isA : Ref → Bool
isA a = true
isA b = false

refSeparated : ∣ a ∣₂ ≡ ∣ b ∣₂ → ⊥
refSeparated h = true≢false (cong (ST.rec isSetBool isA) h)

proof-R09 : N ∥ Ref ∥₂ ∥ Cand ∥₂ Marks mapMarks refMarks candMarks
proof-R09 (f , e , m) = refSeparated (equivInjective f e
  (cong first m ∙∙ cong ∣_∣₂ e' ∙∙ sym (cong last m)))
