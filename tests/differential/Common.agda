-- Shared definitions: the marked target P, its negation N, the empty mark
-- record, and a few small lemmas used only inside proofs.
module Common where

open import Cubical.Foundations.Prelude
open import Cubical.Foundations.Equiv
open import Cubical.Foundations.Univalence
open import Cubical.Data.Empty using (⊥)
open import Cubical.Data.Unit using (Unit; tt)
open import Cubical.Data.Bool using (Bool; true; false; notEquiv; true≢false)

------------------------------------------------------------------------
-- Statements

-- P A B Marks mapMarks a b : there is an equivalence f from the reference A
-- to the candidate B carrying the whole mark record a to b, by one path.
P : (A B : Type)
    (Marks : Type → Type)
    (mapMarks : {X Y : Type} → (X → Y) → Marks X → Marks Y)
    (a : Marks A) (b : Marks B) → Type
P A B Marks mapMarks a b =
  Σ[ f ∈ (A → B) ] Σ[ _ ∈ isEquiv f ] (mapMarks f a ≡ b)

-- N : there is no such marked equivalence.
N : (A B : Type)
    (Marks : Type → Type)
    (mapMarks : {X Y : Type} → (X → Y) → Marks X → Marks Y)
    (a : Marks A) (b : Marks B) → Type
N A B Marks mapMarks a b = P A B Marks mapMarks a b → ⊥

-- The mark record when no cell is marked: the unit type.
NoMarks : Type → Type
NoMarks X = Unit

mapNoMarks : {X Y : Type} → (X → Y) → NoMarks X → NoMarks Y
mapNoMarks f _ = tt

------------------------------------------------------------------------
-- Proof lemmas

-- An equivalence is injective.
equivInjective : {A B : Type} (f : A → B) → isEquiv f
  → {x y : A} → f x ≡ f y → x ≡ y
equivInjective f e {x} {y} p =
  sym (retEq (f , e) x) ∙∙ cong (invEq (f , e)) p ∙∙ retEq (f , e) y

-- The path of types given by boolean negation is not constant.
notPathNontrivial : ua notEquiv ≡ refl → ⊥
notPathNontrivial h = true≢false (sym (cong (λ p → transport p true) h))
