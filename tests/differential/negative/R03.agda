-- DAMAGED COPY of R03, must be rejected. Change: the candidate also has the square (the reference itself).
-- The changed statement is false by an informal argument (not checked by Agda). Original header follows.
-- R03. The raw type with point p, edges a, b and square (b,b,a,a) is not
-- equivalent to the raw type with point p, edges a, b and no square by an
-- equivalence carrying the marks (p, a, b) to (p, a, b). The square is unmarked.
module negative.R03 where

open import Cubical.Foundations.Prelude
open import Cubical.Foundations.Equiv
open import Cubical.Foundations.Isomorphism
open import Cubical.Foundations.Path using (Square→compPath)
open import Cubical.Foundations.Univalence
open import Cubical.Data.Empty using (⊥)
open import Cubical.Data.Unit using (Unit; tt)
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

record Marks (X : Type) : Type where
  constructor marks
  field
    x : X
    u : x ≡ x
    v : x ≡ x
open Marks

mapMarks : {X Y : Type} → (X → Y) → Marks X → Marks Y
mapMarks f m .x = f (m .x)
mapMarks f m .u = λ i → f (m .u i)
mapMarks f m .v = λ i → f (m .v i)

refMarks : Marks Ref
refMarks = marks p a b

candMarks : Marks Cand
candMarks = marks p' a' b'

-- Two transpositions of a three element type do not commute.
data Three : Type where
  one two three : Three

swap12 swap23 : Three → Three
swap12 one   = two
swap12 two   = one
swap12 three = three
swap23 one   = one
swap23 two   = three
swap23 three = two

swap12-invol : ∀ y → swap12 (swap12 y) ≡ y
swap12-invol one   = refl
swap12-invol two   = refl
swap12-invol three = refl

swap23-invol : ∀ y → swap23 (swap23 y) ≡ y
swap23-invol one   = refl
swap23-invol two   = refl
swap23-invol three = refl

path12 path23 : Three ≡ Three
path12 = ua (isoToEquiv (iso swap12 swap12 swap12-invol swap12-invol))
path23 = ua (isoToEquiv (iso swap23 swap23 swap23-invol swap23-invol))

IsThree : Three → Type
IsThree one   = ⊥
IsThree two   = ⊥
IsThree three = Unit

three≢two : three ≡ two → ⊥
three≢two h = subst IsThree h tt

Cover : Cand → Type
Cover p'     = Three
Cover (a' i) = path12 i
Cover (b' i) = path23 i

-- Hence the two loops of the candidate do not commute. Following one along
-- a' then b' gives three; along b' then a' it gives two.
candNotCommute : Square b' b' a' a' → ⊥
candNotCommute sq =
  three≢two (cong (λ r → transport r one)
                  (Square→compPath (λ i j → Cover (sq i j))))

-- A property of marks: the two marked loops bound a commuting square.
Commute : {X : Type} → Marks X → Type
Commute m = Square (m .v) (m .v) (m .u) (m .u)

proof-R03 : N Ref Ref Marks mapMarks refMarks refMarks
proof-R03 (f , _ , m) = candNotCommute (subst Commute m (λ i j → f (q i j)))
