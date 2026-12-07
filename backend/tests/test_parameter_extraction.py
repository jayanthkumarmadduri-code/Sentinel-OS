"""Tests for deterministic unit conversion parameter extraction.

Covers the additive ``OrchestrationDecision.parameters`` field and the pure
extractor that feeds it. Every ambiguous, unknown or cross-category request is
expected to return ``{}`` so the orchestrator fails closed.
"""

import pytest

from app.orchestrator.models import OrchestrationDecision, TaskIntent
from app.orchestrator.parameter_extraction import extract_tool_parameters


class TestOrchestrationDecisionParameters:
    def test_parameters_default_to_empty_mapping(self):
        decision = OrchestrationDecision(
            intent=TaskIntent.QUESTION,
            requires_tool=True,
            tool_name="unit_conversion",
        )

        assert decision.parameters == {}

    def test_parameters_are_copied_not_aliased(self):
        supplied = {"category": "length", "value": 5.0}
        decision = OrchestrationDecision(
            intent=TaskIntent.QUESTION,
            requires_tool=True,
            tool_name="unit_conversion",
            parameters=supplied,
        )

        assert decision.parameters == supplied
        assert decision.parameters is not supplied

        supplied["category"] = "mass"
        assert decision.parameters["category"] == "length"

    def test_none_parameters_become_empty_mapping(self):
        decision = OrchestrationDecision(
            intent=TaskIntent.CONVERSATION,
            requires_tool=False,
            parameters=None,
        )

        assert decision.parameters == {}


class TestExtractSupportedConversions:
    def test_length_km_to_meters(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert 5 km to meters"
        ) == {
            "category": "length",
            "value": 5.0,
            "from_unit": "km",
            "to_unit": "meter",
        }

    def test_mass_kg_to_grams(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert 100 kg to grams"
        ) == {
            "category": "mass",
            "value": 100.0,
            "from_unit": "kg",
            "to_unit": "gram",
        }

    def test_temperature_fahrenheit_to_celsius(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert 32 Fahrenheit to Celsius"
        ) == {
            "category": "temperature",
            "value": 32.0,
            "from_unit": "fahrenheit",
            "to_unit": "celsius",
        }

    def test_temperature_short_aliases(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert 100 c to f"
        ) == {
            "category": "temperature",
            "value": 100.0,
            "from_unit": "C",
            "to_unit": "F",
        }


class TestExtractAliasForms:
    def test_plural_aliases(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert 3 feet to inches"
        ) == {
            "category": "length",
            "value": 3.0,
            "from_unit": "foot",
            "to_unit": "inch",
        }

    def test_plural_aliases_for_mass(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert 500 grams to pounds"
        ) == {
            "category": "mass",
            "value": 500.0,
            "from_unit": "gram",
            "to_unit": "pound",
        }

    def test_decimal_value(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert 2.5 kilometers to miles"
        ) == {
            "category": "length",
            "value": 2.5,
            "from_unit": "kilometer",
            "to_unit": "mile",
        }

    def test_negative_value(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert -40 celsius to fahrenheit"
        ) == {
            "category": "temperature",
            "value": -40.0,
            "from_unit": "celsius",
            "to_unit": "fahrenheit",
        }

    def test_in_unit_is_not_confused_with_preposition(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert 12 inches in feet"
        ) == {
            "category": "length",
            "value": 12.0,
            "from_unit": "inch",
            "to_unit": "foot",
        }


class TestExtractFailsClosed:
    @pytest.mark.parametrize(
        "message",
        [
            "Convert 5 km to kg",          # cross-category
            "Convert 5 furlongs to meters",  # unknown unit
            "Convert 5 ft 2 in to cm",     # compound measure (ambiguous)
            "Convert 5 km to meters and 3 kg to grams",  # two conversions
            "Convert the temperature",     # no number
            "Convert 5 km",                # no target unit
            "Convert 5 to meters",         # no source unit
            "",                            # empty message
        ],
    )
    def test_ambiguous_or_unknown_returns_empty(self, message):
        assert extract_tool_parameters("unit_conversion", message) == {}

    @pytest.mark.parametrize("tool_name", [None, "", "calculator", "system_info"])
    def test_other_tools_return_empty(self, tool_name):
        assert extract_tool_parameters(tool_name, "Convert 5 km to meters") == {}


class TestRejectUnparseableNumbers:
    """A number we cannot read exactly must never be converted as a fragment."""

    @pytest.mark.parametrize(
        "message",
        [
            "Convert 1,000 kg to lbs",       # thousands separator
            "Convert 1,234 km to miles",     # thousands separator
            "Convert 1e3 m to km",           # scientific notation
            "Convert 1E3 m to km",           # scientific notation, upper case
            "Convert 1.2.3 m to km",         # malformed decimal
            "Convert 1 000 kg to lbs",       # space-separated digits
            "Convert .5 km to meters",       # leading-dot decimal fragment
            "Convert -.5 km to meters",      # signed leading-dot fragment
            "Convert 0x10 km to miles",      # hex-looking fragment
        ],
    )
    def test_fragment_prone_numbers_return_empty(self, message):
        assert extract_tool_parameters("unit_conversion", message) == {}


class TestRejectCompoundAndRateUnits:
    """``100 km/h`` is not ``100 km``: rate syntax is not supported."""

    @pytest.mark.parametrize(
        "message",
        [
            "Convert 100 km/h to m/s",
            "Convert 5 m/s to km/h",
            "Convert 100 kilometers per hour to miles per hour",
            "Convert 5 m^2 to ft^2",
            "Convert 5 m\u00b2 to ft\u00b2",
        ],
    )
    def test_compound_units_return_empty(self, message):
        assert extract_tool_parameters("unit_conversion", message) == {}


class TestRejectRanges:
    @pytest.mark.parametrize(
        "message",
        [
            "Convert 5-10 km to miles",
            "Convert 5 \u2013 10 km to miles",
            "Convert 5 to 10 km to miles",
            "Convert between 5 and 10 km to miles",
            "Convert 5 and 10 km to miles",
            "Convert 5 or 10 km to miles",
            "Convert from 5 to 10 kilograms to pounds",
        ],
    )
    def test_ranges_return_empty(self, message):
        assert extract_tool_parameters("unit_conversion", message) == {}


class TestRejectMultipleTargets:
    """Several conversion targets are refused instead of using the first one."""

    @pytest.mark.parametrize(
        "message",
        [
            "Convert 5 km to meters in feet",
            "Convert 5 km to meters and feet",
            "Convert 5 km to meters to feet",
        ],
    )
    def test_multiple_targets_return_empty(self, message):
        assert extract_tool_parameters("unit_conversion", message) == {}


class TestValidConversionsStillWork:
    """The stricter rules must not disturb ordinary single conversions."""

    def test_plain_integer_mass_conversion(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert 1000 kg to lbs"
        ) == {
            "category": "mass",
            "value": 1000.0,
            "from_unit": "kg",
            "to_unit": "lb",
        }

    def test_in_is_still_both_preposition_and_unit(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert 12 inches in feet"
        ) == {
            "category": "length",
            "value": 12.0,
            "from_unit": "inch",
            "to_unit": "foot",
        }

    def test_length_conversion(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert 5 km to meters"
        ) == {
            "category": "length",
            "value": 5.0,
            "from_unit": "km",
            "to_unit": "meter",
        }

    def test_temperature_short_aliases(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert 100 C to F"
        ) == {
            "category": "temperature",
            "value": 100.0,
            "from_unit": "C",
            "to_unit": "F",
        }

    def test_decimal_value_survives_numeric_guards(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert 2.5 km to miles"
        ) == {
            "category": "length",
            "value": 2.5,
            "from_unit": "km",
            "to_unit": "mile",
        }

    def test_negative_value_survives_numeric_guards(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert -40 C to F"
        ) == {
            "category": "temperature",
            "value": -40.0,
            "from_unit": "C",
            "to_unit": "F",
        }

    def test_plain_integer_value_survives_numeric_guards(self):
        assert extract_tool_parameters(
            "unit_conversion", "Convert 5 km to meters"
        )["value"] == 5.0
