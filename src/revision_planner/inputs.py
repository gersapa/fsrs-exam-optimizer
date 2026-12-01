"""Resolve application inputs independently of the host app and its database."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class DeckWeights:
    """Resolved deck ID/factor pairs and missing first-level branch IDs."""

    factors: tuple[tuple[str, float], ...]
    missing_branches: tuple[str, ...]


def resolve_deck_weights(root, eligible_decks, parents, configured_weights, *, unweighted=False):
    """Use app weights on its 0–10 scale. Missing keys represent unset values."""
    factors = {}
    missing = set()
    for deck in sorted(set(eligible_decks)):
        branch = deck
        visited = set()
        while branch != root and parents.get(branch) != root:
            if branch in visited or parents.get(branch) is None:
                raise ValueError(f"deck {deck!r} is outside the selected branch")
            visited.add(branch)
            branch = parents[branch]
        if unweighted or branch == root:
            factors[deck] = 1.0
        elif branch not in configured_weights:
            missing.add(branch)
        else:
            weight = configured_weights[branch]
            if not 0 <= weight <= 10:
                raise ValueError(f"invalid deck importance for {branch!r}")
            factors[deck] = weight / 5.0
    return DeckWeights(tuple(factors.items()) if not missing else (), tuple(sorted(missing)))


@dataclass(frozen=True)
class CommittedReview:
    review_id: str
    card_id: str
    day: date
    tier: int
    seconds: int
    first_start: bool = False

    def __post_init__(self):
        if not self.review_id or not self.card_id or self.tier not in (1, 2, 3):
            raise ValueError("committed reviews require stable IDs and a valid tier")
        if type(self.seconds) is not int or self.seconds < 0:
            raise ValueError("review duration must be a nonnegative integer")
