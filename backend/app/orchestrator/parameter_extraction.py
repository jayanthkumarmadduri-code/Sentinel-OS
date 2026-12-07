"""Deterministic parameter extraction for the unit conversion tool.

The orchestrator used to validate every tool selection with an empty parameter
mapping, so tools that declare required parameters could never execute. This
module derives those parameters from the user message with a closed,
deterministic grammar:

    <number> <unit> (to|in|into|as) <unit>

Only requests that resolve to exactly one unambiguous conversion produce a
mapping. Unknown units, cross-category pairs (``5 km to kg``), compound
measures (``5 ft 2 in``) and any request that yields zero or several candidate
conversions return ``{}`` so the orchestrator's existing validation step fails
closed instead of guessing.

The extractor also refuses, rather than reinterpreting:

* numbers it cannot read exactly (thousands separators ``1,000``, scientific
  notation ``1e3``, malformed decimals ``1.2.3``, space-separated digits
  ``1 000``, leading-dot decimals ``.5``, digits glued to a letter ``0x10``)
  and ranges, whether written with a dash (``5-10 km``) or with words
  (``5 to 10 km``, ``between 5 and 10 km``);
* compound or rate units it cannot represent (``km/h``, ``per hour``,
  ``m^2``);
* messages carrying more than one conversion target
  (``5 km to meters in feet``).

A rejected number is never partially parsed: a fragment is never executed as
if it were the value the user wrote.

The module is pure: no AI, no I/O and no global state mutation. Unit aliases
are read from ``UnitConversionTool`` itself so the extractor can never drift
from the wire format the tool accepts.
"""

import re

from app.tools.builtin.unit_conversion import UnitConversionTool

_UNIT_CONVERSION_TOOL = UnitConversionTool.name

# Word aliases in these categories take a regular plural ("meters", "grams").
# Temperature names are mass nouns and are never pluralized.
_COUNTABLE_CATEGORIES = frozenset({"length", "mass"})

# Plural or colloquial surfaces that cannot be derived mechanically.
_EXTRA_SURFACES: dict[str, tuple[str, ...]] = {
    "foot": ("feet",),
    "lb": ("lbs",),
    "kg": ("kgs",),
    "km": ("kms",),
}

_CONNECTORS = frozenset({"to", "in", "into", "as"})

# Words that join two numbers into a range instead of a conversion.
_RANGE_WORDS = frozenset({"and", "or", "through", "thru", "until", "till"})

# Numeric literals this extractor cannot read exactly. Any match means the
# message contains a number we would otherwise read as a fragment, so the whole
# request is refused.
_MALFORMED_NUMBER_PATTERNS = (
    # Thousands separators: "1,000", "1,234" (any comma between digits).
    re.compile(r"\d\s*,\s*\d"),
    # Scientific notation: "1e3", "1E-3".
    re.compile(r"\d\s*[eE][+-]?\s*\d"),
    # Ranges and hyphen-joined numbers: "5-10", "5 – 10".
    re.compile(r"\d\s*[-–—]\s*\d"),
    # Malformed decimals: "1.2.3", "1..2", "1.".
    re.compile(r"\d\.\.|\d\.\d*\."),
    # Leading-dot decimals: ".5" is a fragment of a literal we would otherwise
    # read as "5", turning 0.5 km into 5 km. A decimal point preceded by a
    # digit ("2.5") is untouched.
    re.compile(r"(?<![\d])\.\d"),
    # A digit glued to a letter is a fragment too: "0x10" would be read as 10,
    # and "km2" is a squared unit this tool cannot represent.
    re.compile(r"[A-Za-z]\d"),
)

# Compound and rate unit syntax. The tool converts a single value between two
# units of one category, so these expressions must not be read as ordinary
# conversions ("100 km/h to m/s" is not "100 km to m").
_COMPOUND_UNIT_PATTERNS = (
    # Rate, power and other compound notation: "km/h", "m/s", "m^2", "m²".
    re.compile(r"[/^\u00b2\u00b3]"),
    # Spelled-out rates and powers: "kilometers per hour", "square meters".
    re.compile(r"\bper\b", re.IGNORECASE),
    re.compile(r"\b(?:square|squared|cubic|cubed|sq)\b", re.IGNORECASE),
)

_TOKEN_RE = re.compile(r"(?P<number>-?\d+(?:\.\d+)?)|(?P<word>[A-Za-z]+)")


def _surface_forms(category: str, alias: str) -> set[str]:
    """Return every lowercase surface form that should resolve to ``alias``."""
    forms = {alias.lower()}
    forms.update(_EXTRA_SURFACES.get(alias.lower(), ()))

    if category in _COUNTABLE_CATEGORIES and len(alias) >= 3 and alias.isalpha():
        lower = alias.lower()
        # "inches", not "inchs"; regular words just take an "s".
        forms.add(lower + "es" if lower.endswith(("ch", "sh", "s", "x", "z")) else lower + "s")

    return forms


def _build_unit_index() -> dict[str, frozenset[tuple[str, str]]]:
    """Map each surface form to the (category, canonical alias) entries it means.

    An alias may legitimately map to more than one entry; such a form is
    treated as ambiguous by ``_resolve`` rather than silently preferring one.
    """
    index: dict[str, set[tuple[str, str]]] = {}

    for category, units in UnitConversionTool.SUPPORTED_CATEGORIES.items():
        for alias in units:
            for form in _surface_forms(category, alias):
                index.setdefault(form, set()).add((category, alias))

    return {form: frozenset(entries) for form, entries in index.items()}


_UNIT_INDEX = _build_unit_index()


def _tokenize(message: str) -> list[tuple[str, str]]:
    """Split a message into ("number" | "word", lowercase text) tokens."""
    tokens: list[tuple[str, str]] = []

    for match in _TOKEN_RE.finditer(message):
        number = match.group("number")
        if number is not None:
            tokens.append(("number", number))
        else:
            tokens.append(("word", match.group("word").lower()))

    return tokens


def _units_at(
    tokens: list[tuple[str, str]], index: int
) -> frozenset[tuple[str, str]] | None:
    """Return the unit entries for the token at ``index``, if it is a unit."""
    if index < 0 or index >= len(tokens):
        return None

    kind, text = tokens[index]
    if kind != "word":
        return None

    return _UNIT_INDEX.get(text)


def _find_connector(tokens: list[tuple[str, str]], start: int) -> int | None:
    """Return the index of the first conversion connector at or after ``start``."""
    for index in range(start, len(tokens)):
        kind, text = tokens[index]
        if kind == "word" and text in _CONNECTORS:
            return index

    return None


def _alias_in_category(
    entries: frozenset[tuple[str, str]], category: str
) -> str | None:
    """Return the single canonical alias for ``category``, or None if unsure."""
    aliases = [alias for entry_category, alias in entries if entry_category == category]

    if len(aliases) != 1:
        return None

    return aliases[0]


def _is_compound_measure(tokens: list[tuple[str, str]]) -> bool:
    """Detect ``<number> <unit> <number> <unit>`` (e.g. ``5 ft 2 in``).

    The tool has no notion of compound measures, so such input is rejected
    outright instead of being read as a conversion of the trailing value.
    """
    for index in range(len(tokens) - 3):
        if tokens[index][0] != "number":
            continue
        if _units_at(tokens, index + 1) is None:
            continue
        if tokens[index + 2][0] != "number":
            continue
        if _units_at(tokens, index + 3) is None:
            continue
        return True

    return False


def _has_adjacent_numbers(tokens: list[tuple[str, str]]) -> bool:
    """Detect two number tokens with no unit between them (``1 000 kg``).

    Such input is a partially parsed number, never a single conversion value.
    """
    return any(
        tokens[index][0] == "number" and tokens[index + 1][0] == "number"
        for index in range(len(tokens) - 1)
    )


def _has_word_range(tokens: list[tuple[str, str]]) -> bool:
    """Detect a range written with words (``5 to 10 km``, ``5 and 10 km``).

    A range has no single value, so it must not be converted as if the second
    number were the requested amount. ``to`` is both a range word and a
    conversion connector, hence both sets are checked.
    """
    for index in range(len(tokens) - 2):
        if tokens[index][0] != "number":
            continue

        middle_kind, middle = tokens[index + 1]
        if middle_kind != "word" or tokens[index + 2][0] != "number":
            continue

        if middle in _RANGE_WORDS or middle in _CONNECTORS:
            return True

    return False


def _has_extra_unit(tokens: list[tuple[str, str]], allowed: set[int]) -> bool:
    """Report whether a unit appears outside the resolved conversion.

    A second target unit (``5 km to meters in feet``) makes the request
    ambiguous, so it is refused instead of converting to the first target.
    Connector words are skipped because ``in`` is also an inch alias.
    """
    for index, (kind, text) in enumerate(tokens):
        if kind != "word" or index in allowed or text in _CONNECTORS:
            continue
        if text in _UNIT_INDEX:
            return True

    return False


def _contains_unparseable_number(message: str) -> bool:
    """Report whether the message holds a number this extractor cannot read."""
    return any(pattern.search(message) for pattern in _MALFORMED_NUMBER_PATTERNS)


def _contains_compound_unit_syntax(message: str) -> bool:
    """Report whether the message uses unsupported compound or rate units."""
    return any(pattern.search(message) for pattern in _COMPOUND_UNIT_PATTERNS)


def _resolve(
    value_text: str,
    source_entries: frozenset[tuple[str, str]],
    target_entries: frozenset[tuple[str, str]],
) -> tuple[str, float, str, str] | None:
    """Resolve one candidate into (category, value, from_unit, to_unit)."""
    shared_categories = {category for category, _ in source_entries} & {
        category for category, _ in target_entries
    }

    # Cross-category ("5 km to kg") or aliases that span categories: fail closed.
    if len(shared_categories) != 1:
        return None

    category = next(iter(shared_categories))

    from_unit = _alias_in_category(source_entries, category)
    to_unit = _alias_in_category(target_entries, category)

    if not from_unit or not to_unit:
        return None

    try:
        value = float(value_text)
    except (TypeError, ValueError):
        return None

    if value != value or value in (float("inf"), float("-inf")):
        return None

    return (category, value, from_unit, to_unit)


def extract_tool_parameters(tool_name: str | None, message: str) -> dict:
    """Extract unit conversion parameters from a natural-language message.

    Args:
        tool_name: Tool selected by the planner. Anything other than
            ``unit_conversion`` returns an empty mapping.
        message: Raw user message.

    Returns:
        ``{"category", "value", "from_unit", "to_unit"}`` when exactly one
        unambiguous conversion is found, otherwise ``{}``.
    """
    if tool_name != _UNIT_CONVERSION_TOOL:
        return {}

    if not message or not isinstance(message, str):
        return {}

    if _contains_unparseable_number(message) or _contains_compound_unit_syntax(message):
        return {}

    tokens = _tokenize(message)
    if not tokens or _is_compound_measure(tokens) or _has_adjacent_numbers(tokens):
        return {}

    # A range has no single value; refuse it rather than convert its upper bound.
    if _has_word_range(tokens):
        return {}

    # Each candidate keeps the token indexes of its source and target units so
    # a second conversion target elsewhere in the message can be detected.
    candidates: list[tuple[int, int, tuple[str, float, str, str]]] = []

    for index, (kind, text) in enumerate(tokens):
        if kind != "number":
            continue

        source_entries = _units_at(tokens, index + 1)
        if source_entries is None:
            continue

        connector = _find_connector(tokens, index + 2)
        if connector is None:
            continue

        target_entries = _units_at(tokens, connector + 1)
        if target_entries is None:
            continue

        # A second number between the source unit and the connector means the
        # message carries more than one measure ("5 km 20 to meters").
        if any(token_kind == "number" for token_kind, _ in tokens[index + 2 : connector]):
            continue

        resolved = _resolve(text, source_entries, target_entries)
        if resolved is not None:
            candidates.append((index + 1, connector + 1, resolved))

    # Zero candidates: nothing understood. Several: ambiguous instruction.
    if len(candidates) != 1:
        return {}

    source_index, target_index, resolved = candidates[0]

    # A further unit outside this conversion ("5 km to meters in feet") means
    # the message asks for more than one target; refuse rather than pick one.
    if _has_extra_unit(tokens, {source_index, target_index}):
        return {}

    category, value, from_unit, to_unit = resolved

    return {
        "category": category,
        "value": value,
        "from_unit": from_unit,
        "to_unit": to_unit,
    }
