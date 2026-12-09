"""Deterministic parameter extraction for the calculator and unit conversion tools.

The orchestrator used to validate every tool selection with an empty parameter
mapping, so tools that declare required parameters could never execute. This
module derives those parameters from the user message with closed,
deterministic grammars:

    <number> <unit> (to|in|into|as) <unit>        # unit conversion
    <number> <operator> <number>                 # calculator

``extract_tool_parameters`` dispatches on the tool the planner selected; each
grammar lives in its own pure function (``extract_calculator_parameters`` and
the unit conversion extractor).

The unit conversion extractor resolves a request only when it produces exactly
one unambiguous conversion. Unknown units, cross-category pairs (``5 km to kg``), compound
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

The calculator grammar is equally closed: exactly two numeric operands and one
operator, written infix (``25 * 8``, ``25 times 8``) or with the operation first
(``add 5 and 3``). Chained or extra numbers, a trailing operator, percentages,
non-finite values, reversed phrasings (``subtract 3 from 10``) and arithmetic
carrying a unit anywhere in the message all return ``{}`` rather than a guess.

The module is pure: no AI, no I/O and no global state mutation. Unit aliases and
the calculator's operation vocabulary are read from the tools themselves, so an
extractor can never drift from the wire format its tool accepts.
"""

import math
import re

from app.tools.builtin.calculator import CalculatorTool
from app.tools.builtin.unit_conversion import UnitConversionTool

_UNIT_CONVERSION_TOOL = UnitConversionTool.name
_CALCULATOR_TOOL = CalculatorTool.name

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


# ---------------------------------------------------------------------------
# Calculator
# ---------------------------------------------------------------------------

_SYMBOL_OPERATORS: dict[str, str] = {
    "+": "add",
    "-": "subtract",
    "*": "multiply",
    "\u00d7": "multiply",  # MULTIPLICATION SIGN
    "/": "divide",
    "\u00f7": "divide",  # DIVISION SIGN
}

_WORD_OPERATORS: dict[str, str] = {
    "add": "add",
    "adds": "add",
    "added": "add",
    "adding": "add",
    "plus": "add",
    "subtract": "subtract",
    "subtracts": "subtract",
    "subtracted": "subtract",
    "subtracting": "subtract",
    "minus": "subtract",
    "multiply": "multiply",
    "multiplies": "multiply",
    "multiplied": "multiply",
    "multiplying": "multiply",
    "times": "multiply",
    "x": "multiply",
    "divide": "divide",
    "divides": "divide",
    "divided": "divide",
    "dividing": "divide",
    "power": "power",
}

# Connective and politeness words that carry no arithmetic meaning. Any word
# outside this set, the operator vocabulary and the unit aliases leaves the
# request ambiguous, so it is refused.
_CALCULATOR_FILLER = frozenset({
    "a",
    "an",
    "and",
    "answer",
    "are",
    "as",
    "by",
    "calc",
    "calculate",
    "calculated",
    "can",
    "compute",
    "equal",
    "equals",
    "find",
    "for",
    "give",
    "gives",
    "how",
    "is",
    "it",
    "just",
    "know",
    "me",
    "much",
    "my",
    "now",
    "of",
    "please",
    "quick",
    "quickly",
    "result",
    "s",
    "so",
    "tell",
    "thank",
    "thanks",
    "that",
    "the",
    "then",
    "this",
    "to",
    "total",
    "value",
    "what",
    "whats",
    "you",
})

# Percentage needs a different input shape; faking an operand from "25% of 80"
# would invent a value the user never wrote.
_PERCENTAGE_PATTERN = re.compile(r"%|\bpercent(?:age)?s?\b", re.IGNORECASE)

# Numeric literals this extractor cannot read exactly. As with conversions, a
# match refuses the whole request instead of executing a partial number.
_CALCULATOR_MALFORMED_NUMBER_PATTERNS = (
    # Thousands separators: "1,000".
    re.compile(r"\d\s*,\s*\d"),
    # Scientific notation: "1e3".
    re.compile(r"\d\s*[eE][+-]?\s*\d"),
    # A dash glued to the digits is a range or a hyphenated literal, never a
    # subtraction: "5-10".
    re.compile(r"\d[-–—]\d"),
    # En and em dashes always denote a range.
    re.compile(r"[–—]"),
    # Malformed decimals: "1.2.3", "1..2".
    re.compile(r"\d\.\.|\d\.\d*\."),
    # Leading-dot decimals: ".5" is a fragment of a literal.
    re.compile(r"(?<![\d])\.\d"),
    # A digit glued to a letter is a fragment too: "0x10", "10x", "8s".
    re.compile(r"[A-Za-z]\d|\d[A-Za-z]"),
)

_CALCULATOR_TOKEN_RE = re.compile(
    r"(?P<number>-?\d+(?:\.\d+)?)"
    r"|(?P<op>[+\-*/\u00d7\u00f7])"
    r"|(?P<word>[A-Za-z]+)"
)


def _tokenize_calculator(message: str) -> list[tuple[str, str]]:
    """Split a message into ("number" | "op" | "word", text) tokens."""
    tokens: list[tuple[str, str]] = []

    for match in _CALCULATOR_TOKEN_RE.finditer(message):
        number = match.group("number")
        operator = match.group("op")

        if number is not None:
            tokens.append(("number", number))
        elif operator is not None:
            tokens.append(("op", operator))
        else:
            tokens.append(("word", match.group("word").lower()))

    return tokens


# Words that are both a conversion connector and a unit alias: ``in`` is the
# inch alias as well as a connector. In an arithmetic request such a word is
# connective text unless it is actually used as a measure.
_AMBIGUOUS_UNIT_WORDS = frozenset(_CONNECTORS) & frozenset(_UNIT_INDEX)


def _reads_as_connective(tokens: list[tuple[str, str]], index: int) -> bool:
    """Report whether a connector word reads as plain connective text.

    ``in`` is both a conversion connector and the inch alias, so testing it as
    a unit alone would reject ``Calculate 25 * 8 in total``. It reads as
    connective text only when a non-unit word follows it: a trailing ``in``
    (``25 * 8 in``) or one followed by a unit or a number still means a
    measure, so those requests stay refused.
    """
    next_index = index + 1

    if next_index >= len(tokens):
        return False

    kind, text = tokens[next_index]
    return kind == "word" and text not in _UNIT_INDEX


def extract_calculator_parameters(message: str) -> dict:
    """Extract calculator parameters from a natural-language message.

    The grammar is deliberately tiny: exactly two numeric operands and exactly
    one operator, written infix (``25 * 8``, ``25 times 8``) or with the
    operation first (``add 5 and 3``, ``divide 100 by 4``). Operands keep the
    order in which they appear, so ``subtract 3 from 10`` is refused rather
    than silently computed as ``3 - 10``. A unit anywhere in the message makes
    it a conversion request, so it is refused instead of being calculated with
    the unit dropped.

    Args:
        message: Raw user message.

    Returns:
        ``{"operation", "a", "b"}`` for exactly one unambiguous arithmetic
        expression, otherwise ``{}``.
    """
    if not message or not isinstance(message, str):
        return {}

    if _PERCENTAGE_PATTERN.search(message):
        return {}

    if any(
        pattern.search(message) for pattern in _CALCULATOR_MALFORMED_NUMBER_PATTERNS
    ):
        return {}

    tokens = _tokenize_calculator(message)
    numbers: list[int] = []
    operators: list[int] = []
    operation: str | None = None

    for index, (kind, text) in enumerate(tokens):
        if kind == "number":
            numbers.append(index)
            continue

        if kind == "op":
            operators.append(index)
            operation = _SYMBOL_OPERATORS[text]
            continue

        mapped = _WORD_OPERATORS.get(text)
        if mapped is not None:
            operators.append(index)
            operation = mapped
        elif text in _CALCULATOR_FILLER:
            continue
        elif text in _UNIT_INDEX:
            # A measure anywhere in an arithmetic request (``25 * 8 km``) means
            # the user asked for a conversion; ignoring the unit would silently
            # change the request, so it is refused instead.
            if text in _AMBIGUOUS_UNIT_WORDS and _reads_as_connective(tokens, index):
                continue
            return {}
        else:
            # An unrecognised word makes the arithmetic intent unclear.
            return {}

    # Exactly two operands and one operator: extra numbers (chained
    # expressions, a stated answer) and extra operators are both refused.
    if len(numbers) != 2 or len(operators) != 1:
        return {}

    first, second = numbers[0], numbers[1]

    # Two numbers with nothing between them ("1 000") are a partially parsed
    # literal, not two operands.
    if second - first < 2:
        return {}

    # An operator after both operands ("25 * 8 +") has no second operand.
    if operators[0] > second:
        return {}

    if operation is None or operation not in CalculatorTool.SUPPORTED_OPERATIONS:
        return {}

    try:
        operand_a = float(tokens[first][1])
        operand_b = float(tokens[second][1])
    except (TypeError, ValueError):
        return {}

    if not (math.isfinite(operand_a) and math.isfinite(operand_b)):
        return {}

    return {"operation": operation, "a": operand_a, "b": operand_b}


# ---------------------------------------------------------------------------
# Unit conversion
# ---------------------------------------------------------------------------


def _extract_unit_conversion_parameters(message: str) -> dict:
    """Extract unit conversion parameters from a natural-language message.

    Args:
        message: Raw user message.

    Returns:
        ``{"category", "value", "from_unit", "to_unit"}`` when exactly one
        unambiguous conversion is found, otherwise ``{}``.
    """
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


def extract_tool_parameters(tool_name: str | None, message: str) -> dict:
    """Extract the required parameters for the planner's selected tool.

    Args:
        tool_name: Tool selected by the planner. Tools without an extractor
            always return an empty mapping.
        message: Raw user message.

    Returns:
        The selected tool's parameters when the message resolves
        unambiguously, otherwise ``{}`` so validation fails closed.
    """
    if tool_name == _UNIT_CONVERSION_TOOL:
        return _extract_unit_conversion_parameters(message)

    if tool_name == _CALCULATOR_TOOL:
        return extract_calculator_parameters(message)

    return {}
