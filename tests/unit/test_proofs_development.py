# BEGIN FUNCTION INDEX
# tests.unit.test_proofs_development.problem(a: Diagram, b: Diagram) -> Problem | Undocumented
# tests.unit.test_proofs_development.points(tag: Tag, count: int, indices: tuple[int, ...]=()) -> Diagram | Undocumented
# tests.unit.test_proofs_development.test_cutoff_boundaries() -> None | Undocumented
# tests.unit.test_proofs_development.test_components_and_first_conflict() -> None | Undocumented
# tests.unit.test_proofs_development.test_finite_exhaustive_against_enumerated_bijections() -> None | Undocumented
# tests.unit.test_proofs_development.test_finite_exhaustive_against_enumerated_bijections.<locals>.build(mask: int, marks: tuple[int, int]) -> Diagram | Undocumented
# tests.unit.test_proofs_development.test_finite_exhaustive_against_enumerated_bijections.<locals>.oracle_classes(mask: int) -> tuple[int, ...] | Undocumented
# tests.unit.test_proofs_development.test_frozen_graph_matrix() -> None | Undocumented
# tests.unit.test_proofs_development.test_rename_renderer_validates_mapping_and_emits_inverse_methods() -> None | Undocumented
# tests.unit.test_proofs_development.test_rename_proposal_uses_checked_development_expression() -> None | Undocumented
# tests.unit.test_proofs_development.test_raw_permutation_product_order(reversed_dimensions: tuple[int, ...], attempts: int) -> None | P14: faces vary fastest, then edges, then points.
# tests.unit.test_proofs_development.test_singleton_mixed_tags_returns_proposal() -> None | Undocumented
# tests.unit.test_proofs_development.test_unmarked_prop_finite_proposal() -> None | Undocumented
# tests.unit.test_proofs_development.test_separation_guards_and_precedence() -> None | Undocumented
# tests.unit.test_proofs_development.test_cardinality_precedes_mark_conflicts() -> None | Undocumented
# tests.unit.test_proofs_development.test_set_prop_finite_cardinality_proposal_both_directions() -> None | Undocumented
# END FUNCTION INDEX
"""Independent controls for diagnostic selection, not formal proof checking."""

import pytest

from hit_verifier.proofs import propose_certificate, select_recipe
from hit_verifier.types import Diagram, Failure, Mark, Problem, Specification, Tag


def problem(a: Diagram, b: Diagram) -> Problem:
    return Problem(Specification(a, ""), b)


def points(tag: Tag, count: int, indices: tuple[int, ...] = ()) -> Diagram:
    return Diagram(tag, count, (), (), tuple(Mark(f"x{i}", 0, j) for i, j in enumerate(indices)))


def test_cutoff_boundaries() -> None:
    reference = points("raw", 7, tuple(range(7)))
    last = points("raw", 7, (5, 4, 0, 3, 2, 6, 1))
    next_one = points("raw", 7, (5, 4, 0, 3, 6, 1, 2))
    result = select_recipe(problem(reference, last))
    assert result is not None and result.recipe == "rename" and result.attempts == 4096
    assert select_recipe(problem(reference, next_one)) is None


def test_components_and_first_conflict() -> None:
    a = Diagram("set", 4, ((0, 1), (1, 2)), (), (Mark("x", 0, 0), Mark("y", 0, 3)))
    b = Diagram("set", 2, (), (), (Mark("x", 0, 0), Mark("y", 0, 0)))
    result = select_recipe(problem(a, b))
    assert result is not None and result.polarity == "negative"
    assert result.classes == ((0, 0, 0, 1), (0, 1))
    assert result.conflict == ("x", "y")
    proposal = propose_certificate(problem(a, b))
    assert proposal is not None and proposal.polarity == "negative"


def test_finite_exhaustive_against_enumerated_bijections() -> None:
    from itertools import permutations, product

    checked = 0
    # All partitions induced by subsets of a three-vertex path, with all
    # possible target assignments for two fixed public point slots.
    for mask_a, mask_b in product(range(4), repeat=2):

        def build(mask: int, marks: tuple[int, int]) -> Diagram:
            edges = tuple(edge for bit, edge in enumerate(((0, 1), (1, 2))) if mask & (1 << bit))
            return Diagram("set", 3, edges, (), (Mark("x", 0, marks[0]), Mark("y", 0, marks[1])))

        def oracle_classes(mask: int) -> tuple[int, ...]:
            return (
                0,
                0 if mask & 1 else 1,
                (0 if mask & 1 else 1) if mask & 2 else (1 if mask & 1 else 2),
            )

        ac, bc = oracle_classes(mask_a), oracle_classes(mask_b)
        for x, y in product(range(3), repeat=2):
            a, b = build(mask_a, (0, 2)), build(mask_b, (x, y))
            expected = any(
                perm[ac[0]] == bc[x] and perm[ac[2]] == bc[y]
                for perm in permutations(range(max(bc) + 1))
                if len(perm) == max(ac) + 1
            )
            result = select_recipe(problem(a, b))
            assert result is not None
            assert (result.polarity == "positive") == expected
            if expected:
                assert sorted(result.class_map) == list(range(max(bc) + 1))
                assert result.class_map[ac[0]] == bc[x]
                assert result.class_map[ac[2]] == bc[y]
            checked += 1
    assert checked == 144


def test_frozen_graph_matrix() -> None:
    from itertools import combinations, permutations, product

    graphs = []
    for n in range(1, 5):
        possible = tuple(combinations(range(n), 2))
        for mask in range(1 << len(possible)):
            edges = tuple(e for i, e in enumerate(possible) if mask & (1 << i))
            reach = [
                [i == j or (min(i, j), max(i, j)) in edges for j in range(n)] for i in range(n)
            ]
            for k, i, j in product(range(n), repeat=3):
                reach[i][j] |= reach[i][k] and reach[k][j]
            labels = tuple(next(j for j in range(n) if reach[i][j]) for i in range(n))
            graphs.append((n, edges, labels))
    counts = [0, 0, 0]
    positive = [0, 0, 0]
    joined_to_apart = apart_to_joined = 0
    for na, ea, ca in graphs:
        for nb, eb, cb in graphs:
            aa = [()] + [(i,) for i in range(na)] + list(permutations(range(na), 2))
            bb = [()] + [(i,) for i in range(nb)] + list(product(range(nb), repeat=2))
            size_a, size_b = len(set(ca)), len(set(cb))
            for left in aa:
                for right in bb:
                    if len(left) != len(right):
                        continue
                    dim = len(left)
                    ma = tuple(Mark(chr(120 + i), 0, v) for i, v in enumerate(left))
                    mb = tuple(Mark(chr(120 + i), 0, v) for i, v in enumerate(right))
                    result = select_recipe(
                        problem(Diagram("set", na, ea, (), ma), Diagram("set", nb, eb, (), mb))
                    )
                    assert result is not None
                    expected = size_a == size_b and all(
                        (ca[left[i]] == ca[left[j]]) == (cb[right[i]] == cb[right[j]])
                        for i, j in combinations(range(dim), 2)
                    )
                    assert (result.polarity == "positive") == expected
                    counts[dim] += 1
                    positive[dim] += expected
                    if dim == 2 and size_a == size_b:
                        joined = ca[left[0]] == ca[left[1]], cb[right[0]] == cb[right[1]]
                        joined_to_apart += joined == (True, False)
                        apart_to_joined += joined == (False, True)
    assert counts == [5625, 81225, 906100]
    assert positive == [2515, 36203, 358656]
    assert (joined_to_apart, apart_to_joined) == (16068, 29556)


def test_rename_renderer_validates_mapping_and_emits_inverse_methods() -> None:
    from hit_verifier.proofs import Selection, render_rename_diagnostic
    from hit_verifier.types import Side

    for diagram in (
        Diagram("raw", 1, ((0, 0),), (), ()),
        Diagram(
            "raw",
            1,
            ((0, 0), (0, 0)),
            ((Side("edge", 1), Side("edge", 1), Side("edge", 0), Side("edge", 0)),),
            (),
        ),
        Diagram(
            "raw",
            4,
            ((0, 2), (1, 3), (0, 1), (2, 3)),
            ((Side("edge", 0), Side("edge", 1), Side("edge", 2), Side("edge", 3)),),
            (),
        ),
    ):
        p = problem(diagram, diagram)
        selected = select_recipe(p)
        assert selected is not None
        source = render_rename_diagnostic(p, selected).decode()
        assert "let forward : RRaw → CRaw" in source
        assert "let backward : CRaw → RRaw" in source
        assert "let eta :" in source and "let eps :" in source
        assert "inverseToEquiv" in source
        with pytest.raises(Failure, match="invalid_rename_selection"):
            render_rename_diagnostic(p, Selection("rename", "positive", images=((999,), (), ())))


def test_rename_proposal_uses_checked_development_expression() -> None:
    from hit_verifier.proofs import render_rename_diagnostic

    d = Diagram("raw", 1, ((0, 0),), (), ())
    p = problem(d, d)
    selection = select_recipe(p)
    assert selection is not None
    proposal = propose_certificate(p)
    assert proposal is not None and proposal.recipe == "rename"
    assert proposal.body == render_rename_diagnostic(p, selection)


@pytest.mark.parametrize(
    ("reversed_dimensions", "attempts"),
    [((), 1), ((2,), 2), ((1,), 3), ((0,), 5), ((0, 1, 2), 8)],
)
def test_raw_permutation_product_order(reversed_dimensions: tuple[int, ...], attempts: int) -> None:
    """P14: faces vary fastest, then edges, then points."""
    from hit_verifier.types import Side

    faces = ((Side("vertex", 0),) * 4,) * 2
    marks = (
        Mark("a", 0, 0),
        Mark("b", 0, 1),
        Mark("c", 1, 0),
        Mark("d", 1, 1),
        Mark("e", 2, 0),
        Mark("f", 2, 1),
    )
    a = Diagram("raw", 2, ((0, 0), (0, 0)), faces, marks)
    home = int(0 in reversed_dimensions)
    b = Diagram(
        "raw",
        2,
        ((home, home),) * 2,
        ((Side("vertex", home),) * 4,) * 2,
        tuple(
            Mark(
                m.name, m.dimension, 1 - m.index if m.dimension in reversed_dimensions else m.index
            )
            for m in marks
        ),
    )
    result = select_recipe(problem(a, b))
    assert result is not None and result.attempts == attempts
    assert result.images == tuple(
        (1, 0) if dimension in reversed_dimensions else (0, 1) for dimension in range(3)
    )


def test_singleton_mixed_tags_returns_proposal() -> None:
    for a, b in (("raw", "set"), ("set", "raw"), ("raw", "prop"), ("prop", "raw")):
        left = Diagram(a, 1, (), (), (Mark("x", 0, 0),))
        right = Diagram(b, 1, (), (), (Mark("x", 0, 0),))
        proposal = propose_certificate(problem(left, right))
        assert proposal is not None and proposal.recipe == "singleton"
        assert b"propPairEquiv" in proposal.body


def test_unmarked_prop_finite_proposal() -> None:
    a = Diagram("prop", 2, (), (), ())
    b = Diagram("prop", 2, ((0, 1),), (), ())
    proposal = propose_certificate(problem(a, b))
    assert proposal is not None and proposal.recipe == "finite"
    assert b"propTruncIsProp" in proposal.body


def test_separation_guards_and_precedence() -> None:
    from hit_verifier.types import Side

    circle = Diagram("raw", 1, ((0, 0),), (), ())
    sphere = Diagram("raw", 1, (), ((Side("vertex", 0),) * 4,), ())
    reflected = Diagram("set", 1, (), (), ())
    for a, b, recipe in (
        (circle, sphere, "circle-sphere"),
        (sphere, circle, "circle-sphere"),
        (circle, reflected, "circle-set"),
        (reflected, circle, "circle-set"),
    ):
        selected = select_recipe(problem(a, b))
        assert selected is not None and (selected.recipe, selected.polarity) == (recipe, "negative")
        proposal = propose_certificate(problem(a, b))
        assert proposal is not None and proposal.polarity == "negative"
    marks = (Mark("x", 0, 0), Mark("u", 1, 0), Mark("v", 1, 1))
    square = ((Side("edge", 1), Side("edge", 1), Side("edge", 0), Side("edge", 0)),)
    torus = Diagram("raw", 1, ((0, 0), (0, 0)), square, marks)
    bouquet = Diagram("raw", 1, ((0, 0), (0, 0)), (), marks)
    for a, b in ((torus, bouquet), (bouquet, torus)):
        selected = select_recipe(problem(a, b))
        assert selected is not None and selected.recipe == "torus-pair"
    unmarked_bouquet = Diagram("raw", 1, bouquet.edges, (), ())
    unmarked_torus = Diagram("raw", 1, torus.edges, square, ())
    assert select_recipe(problem(unmarked_bouquet, unmarked_torus)) is None


def test_cardinality_precedes_mark_conflicts() -> None:
    left = Diagram("set", 2, (), (), (Mark("x", 0, 0), Mark("y", 0, 1)))
    right = Diagram("set", 1, (), (), (Mark("x", 0, 0), Mark("y", 0, 0)))
    selected = select_recipe(problem(left, right))
    assert selected is not None and selected.polarity == "negative" and selected.conflict is None


def test_set_prop_finite_cardinality_proposal_both_directions() -> None:
    a = Diagram("set", 3, ((0, 1),), (), ())
    b = Diagram("prop", 1, (), (), ())
    for x, y in ((a, b), (b, a)):
        proposal = propose_certificate(problem(x, y))
        assert proposal is not None and (proposal.recipe, proposal.polarity) == (
            "finite",
            "negative",
        )
        assert b"equivalenceInjective" in proposal.body
