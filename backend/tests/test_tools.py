import pytest

from app.tools import (
    CalculatorTool,
    DateTimeTool,
    SystemInfoTool,
    Tool,
    ToolExecutionError,
    ToolNotFoundError,
    ToolPermission,
    ToolRegistrationError,
    ToolRegistry,
    ToolResult,
    UnitConversionTool,
    get_default_tool_registry,
)


class TestToolResult:
    def test_tool_result_success(self):
        result = ToolResult(success=True, data={"key": "value"})
        assert result.success is True
        assert result.data == {"key": "value"}
        assert result.error is None

    def test_tool_result_failure(self):
        result = ToolResult(success=False, error="Something went wrong")
        assert result.success is False
        assert result.error == "Something went wrong"
        assert result.data is None

    def test_tool_result_to_dict(self):
        result = ToolResult(success=True, data={"key": "value"})
        result_dict = result.to_dict()
        assert result_dict == {"success": True, "data": {"key": "value"}}

    def test_tool_result_to_dict_with_error(self):
        result = ToolResult(success=False, error="Error")
        result_dict = result.to_dict()
        assert result_dict == {"success": False, "error": "Error"}


class TestToolRegistry:
    def test_registry_initialization(self):
        registry = ToolRegistry()
        assert registry is not None
        assert len(registry.list_tools()) == 0

    def test_register_tool(self):
        registry = ToolRegistry()
        tool = SystemInfoTool()
        registry.register(tool)
        
        tools = registry.list_tools()
        assert len(tools) == 1
        assert tools[0]["name"] == "system_info"

    def test_register_duplicate_tool_raises_error(self):
        registry = ToolRegistry()
        tool = SystemInfoTool()
        registry.register(tool)
        
        with pytest.raises(ToolRegistrationError, match="already registered"):
            registry.register(tool)

    def test_register_tool_with_empty_name_raises_error(self):
        registry = ToolRegistry()
        
        class EmptyNameTool:
            name = ""
            description = "Test"
            parameters = []
            
            def execute(self, **kwargs):
                return ToolResult(success=True)
        
        with pytest.raises(ToolRegistrationError, match="cannot be empty"):
            registry.register(EmptyNameTool())

    def test_get_tool(self):
        registry = ToolRegistry()
        tool = SystemInfoTool()
        registry.register(tool)
        
        retrieved_tool = registry.get("system_info")
        assert retrieved_tool.name == "system_info"

    def test_get_unknown_tool_raises_error(self):
        registry = ToolRegistry()
        
        with pytest.raises(ToolNotFoundError, match="not found"):
            registry.get("unknown_tool")

    def test_execute_tool(self):
        registry = ToolRegistry()
        tool = SystemInfoTool()
        registry.register(tool)
        
        result = registry.execute("system_info")
        assert result.success is True
        assert result.data is not None
        assert isinstance(result.data, dict)

    def test_execute_unknown_tool_returns_error_result(self):
        registry = ToolRegistry()
        
        result = registry.execute("unknown_tool")
        assert result.success is False
        assert "not found" in result.error.lower()

    def test_has_tool(self):
        registry = ToolRegistry()
        tool = SystemInfoTool()
        registry.register(tool)
        
        assert registry.has_tool("system_info") is True
        assert registry.has_tool("unknown_tool") is False

    def test_list_tools_returns_metadata(self):
        registry = ToolRegistry()
        tool = SystemInfoTool()
        registry.register(tool)
        
        tools = registry.list_tools()
        assert len(tools) == 1
        assert tools[0]["name"] == "system_info"
        assert "description" in tools[0]
        assert "parameters" in tools[0]


class TestSystemInfoTool:
    def test_system_info_tool_properties(self):
        tool = SystemInfoTool()
        assert tool.name == "system_info"
        assert tool.description is not None
        assert tool.parameters == []

    def test_system_info_tool_execute(self):
        tool = SystemInfoTool()
        result = tool.execute()
        
        assert result.success is True
        assert result.data is not None
        assert isinstance(result.data, dict)

    def test_system_info_tool_contains_expected_fields(self):
        tool = SystemInfoTool()
        result = tool.execute()
        
        assert "operating_system" in result.data
        assert "python_version" in result.data
        assert "cpu_count" in result.data

    def test_system_info_tool_does_not_expose_secrets(self):
        tool = SystemInfoTool()
        result = tool.execute()
        
        result_str = str(result.data).lower()
        # Should not contain sensitive data
        assert "password" not in result_str
        assert "api_key" not in result_str
        assert "secret" not in result_str


class TestDefaultToolRegistry:
    def test_default_registry_includes_system_info(self):
        registry = get_default_tool_registry()
        tools = registry.list_tools()
        
        tool_names = [tool["name"] for tool in tools]
        assert "system_info" in tool_names

    def test_default_registry_can_execute_system_info(self):
        registry = get_default_tool_registry()
        result = registry.execute("system_info")
        
        assert result.success is True
        assert result.data is not None


class TestToolSecurity:
    def test_registry_only_executes_registered_tools(self):
        registry = ToolRegistry()
        tool = SystemInfoTool()
        registry.register(tool)
        
        # Should not be able to execute arbitrary code
        result = registry.execute("malicious_code")
        assert result.success is False
        assert "not found" in result.error.lower()

    def test_tool_result_does_not_expose_exceptions(self):
        registry = ToolRegistry()
        
        class FailingTool:
            name = "failing"
            description = "Fails"
            parameters = []
            
            def execute(self, **kwargs):
                raise Exception("Internal error")
        
        registry.register(FailingTool())
        result = registry.execute("failing")
        
        assert result.success is False
        assert "Internal error" not in result.error  # Exception message not exposed
        assert "failed" in result.error.lower()


class TestToolProtocol:
    def test_system_info_tool_implements_protocol(self):
        tool = SystemInfoTool()
        assert isinstance(tool, Tool)
        assert hasattr(tool, 'name')
        assert hasattr(tool, 'description')
        assert hasattr(tool, 'parameters')
        assert hasattr(tool, 'execute')


class TestToolValidation:
    def test_validate_tool_selection_with_valid_tool(self):
        registry = ToolRegistry()
        tool = SystemInfoTool()
        registry.register(tool)
        
        is_valid, error = registry.validate_tool_selection("system_info", {})
        assert is_valid is True
        assert error is None

    def test_validate_tool_selection_with_unknown_tool(self):
        registry = ToolRegistry()
        tool = SystemInfoTool()
        registry.register(tool)
        
        is_valid, error = registry.validate_tool_selection("unknown_tool", {})
        assert is_valid is False
        assert "not registered" in error.lower()

    def test_validate_tool_selection_with_empty_tool_name(self):
        registry = ToolRegistry()
        tool = SystemInfoTool()
        registry.register(tool)
        
        is_valid, error = registry.validate_tool_selection("", {})
        assert is_valid is False
        assert "required" in error.lower()

    def test_validate_tool_selection_with_none_tool_name(self):
        registry = ToolRegistry()
        tool = SystemInfoTool()
        registry.register(tool)
        
        is_valid, error = registry.validate_tool_selection(None, {})
        assert is_valid is False
        assert "required" in error.lower()

    def test_get_tool_metadata(self):
        registry = ToolRegistry()
        tool = SystemInfoTool()
        registry.register(tool)
        
        metadata = registry.get_tool_metadata("system_info")
        assert metadata is not None
        assert metadata["name"] == "system_info"
        assert "description" in metadata
        assert "parameters" in metadata

    def test_get_tool_metadata_for_unknown_tool(self):
        registry = ToolRegistry()
        
        metadata = registry.get_tool_metadata("unknown")
        assert metadata is None


class TestToolPermissions:
    def test_system_info_tool_permission(self):
        tool = SystemInfoTool()
        assert tool.permission == ToolPermission.READ_ONLY

    def test_calculator_tool_permission(self):
        tool = CalculatorTool()
        assert tool.permission == ToolPermission.SAFE_COMPUTATION

    def test_datetime_tool_permission(self):
        tool = DateTimeTool()
        assert tool.permission == ToolPermission.READ_ONLY

    def test_unit_conversion_tool_permission(self):
        tool = UnitConversionTool()
        assert tool.permission == ToolPermission.SAFE_COMPUTATION

    def test_tool_metadata_includes_permission(self):
        registry = ToolRegistry()
        registry.register(SystemInfoTool())
        registry.register(CalculatorTool())
        
        tools = registry.list_tools()
        assert len(tools) == 2
        assert all("permission" in tool for tool in tools)


class TestCalculatorTool:
    def test_calculator_tool_properties(self):
        tool = CalculatorTool()
        assert tool.name == "calculator"
        assert tool.description is not None
        assert len(tool.parameters) == 3
        assert tool.permission == ToolPermission.SAFE_COMPUTATION

    def test_calculator_add(self):
        tool = CalculatorTool()
        result = tool.execute(operation="add", a=10, b=5)
        
        assert result.success is True
        assert result.data["result"] == 15
        assert result.data["operation"] == "add"

    def test_calculator_subtract(self):
        tool = CalculatorTool()
        result = tool.execute(operation="subtract", a=10, b=5)
        
        assert result.success is True
        assert result.data["result"] == 5

    def test_calculator_multiply(self):
        tool = CalculatorTool()
        result = tool.execute(operation="multiply", a=10, b=5)
        
        assert result.success is True
        assert result.data["result"] == 50

    def test_calculator_divide(self):
        tool = CalculatorTool()
        result = tool.execute(operation="divide", a=10, b=5)
        
        assert result.success is True
        assert result.data["result"] == 2.0

    def test_calculator_power(self):
        tool = CalculatorTool()
        result = tool.execute(operation="power", a=2, b=3)
        
        assert result.success is True
        assert result.data["result"] == 8

    def test_calculator_power_negative_base_integer_exponent(self):
        tool = CalculatorTool()
        result = tool.execute(operation="power", a=-2, b=3)

        assert result.success is True
        assert result.data["result"] == -8

    def test_calculator_power_negative_base_fractional_exponent_rejected(self):
        tool = CalculatorTool()
        result = tool.execute(operation="power", a=-8, b=0.5)

        assert result.success is False
        assert "non-integer exponent" in result.error.lower()
        assert "not supported" in result.error.lower()

    def test_calculator_percentage(self):
        tool = CalculatorTool()
        result = tool.execute(operation="percentage", a=25)
        
        assert result.success is True
        assert result.data["result"] == 0.25

    def test_calculator_division_by_zero(self):
        tool = CalculatorTool()
        result = tool.execute(operation="divide", a=10, b=0)
        
        assert result.success is False
        assert "division by zero" in result.error.lower()

    def test_calculator_invalid_operation(self):
        tool = CalculatorTool()
        result = tool.execute(operation="invalid", a=10, b=5)
        
        assert result.success is False
        assert "invalid operation" in result.error.lower()

    def test_calculator_missing_required_parameter(self):
        tool = CalculatorTool()
        result = tool.execute(operation="add", b=5)
        
        assert result.success is False
        assert "required" in result.error.lower()

    def test_calculator_invalid_parameter_type(self):
        tool = CalculatorTool()
        result = tool.execute(operation="add", a="not_a_number", b=5)
        
        assert result.success is False
        assert "must be a number" in result.error.lower()

    def test_calculator_numeric_bounds(self):
        tool = CalculatorTool()
        result = tool.execute(operation="add", a=2_000_000_000, b=5)
        
        assert result.success is False
        assert "exceeds maximum" in result.error.lower()

    def test_calculator_add_result_bound(self):
        tool = CalculatorTool()
        result = tool.execute(operation="add", a=1_000_000_000, b=1_000_000_000)

        assert result.success is False
        assert "exceeds maximum" in result.error.lower()

    def test_calculator_subtract_result_bound(self):
        tool = CalculatorTool()
        result = tool.execute(operation="subtract", a=-1_000_000_000, b=1_000_000_000)

        assert result.success is False
        assert "exceeds maximum" in result.error.lower()

    def test_calculator_add_at_bound_still_succeeds(self):
        tool = CalculatorTool()
        result = tool.execute(operation="add", a=999_999_999, b=1)

        assert result.success is True
        assert result.data["result"] == 1_000_000_000

    @pytest.mark.parametrize(
        "operand",
        [float("nan"), float("inf"), float("-inf")],
        ids=["nan", "positive_infinity", "negative_infinity"],
    )
    def test_calculator_rejects_non_finite_operand_a(self, operand):
        tool = CalculatorTool()
        result = tool.execute(operation="add", a=operand, b=5)

        assert result.success is False
        assert result.data is None
        assert result.error == "Operand 'a' must be a finite number"

    @pytest.mark.parametrize(
        "operand",
        [float("nan"), float("inf"), float("-inf")],
        ids=["nan", "positive_infinity", "negative_infinity"],
    )
    def test_calculator_rejects_non_finite_operand_b(self, operand):
        tool = CalculatorTool()
        result = tool.execute(operation="add", a=5, b=operand)

        assert result.success is False
        assert result.data is None
        assert result.error == "Operand 'b' must be a finite number"

    def test_calculator_rejects_non_finite_operand_for_every_operation(self):
        tool = CalculatorTool()
        for operation in sorted(CalculatorTool.SUPPORTED_OPERATIONS):
            result = tool.execute(operation=operation, a=float("nan"), b=2)
            assert result.success is False, operation
            assert "finite" in result.error.lower(), operation

    def test_calculator_percentage_rejects_non_finite_operand(self):
        tool = CalculatorTool()
        result = tool.execute(operation="percentage", a=float("inf"))

        assert result.success is False
        assert result.error == "Operand 'a' must be a finite number"

    def test_calculator_still_accepts_large_finite_values(self):
        tool = CalculatorTool()
        result = tool.execute(operation="multiply", a=1_000_000_000.0, b=0.5)

        assert result.success is True
        assert result.data["result"] == 500_000_000.0

    def test_calculator_no_eval(self):
        tool = CalculatorTool()
        # Attempt to execute malicious code should fail
        result = tool.execute(operation="add", a="__import__('os').system('ls')", b=5)
        
        assert result.success is False
        assert "must be a number" in result.error.lower()

    def test_calculator_no_exec(self):
        tool = CalculatorTool()
        # Attempt to execute malicious code should fail
        result = tool.execute(operation="add", a="exec('print(1)')", b=5)
        
        assert result.success is False
        assert "must be a number" in result.error.lower()


class TestDateTimeTool:
    def test_datetime_tool_properties(self):
        tool = DateTimeTool()
        assert tool.name == "datetime"
        assert tool.description is not None
        assert tool.parameters == []
        assert tool.permission == ToolPermission.READ_ONLY

    def test_datetime_tool_execute(self):
        tool = DateTimeTool()
        result = tool.execute()
        
        assert result.success is True
        assert result.data is not None
        assert isinstance(result.data, dict)

    def test_datetime_tool_has_required_fields(self):
        tool = DateTimeTool()
        result = tool.execute()
        
        assert "utc_datetime" in result.data
        assert "utc_date" in result.data
        assert "utc_time" in result.data
        assert "year" in result.data
        assert "month" in result.data
        assert "day" in result.data

    def test_datetime_tool_utc_datetime_format(self):
        tool = DateTimeTool()
        result = tool.execute()
        
        assert "T" in result.data["utc_datetime"]  # ISO format
        assert "+" in result.data["utc_datetime"] or "Z" in result.data["utc_datetime"]

    def test_datetime_tool_year_is_current(self):
        from datetime import datetime
        tool = DateTimeTool()
        result = tool.execute()
        
        current_year = datetime.now().year
        assert result.data["year"] == current_year

    def test_datetime_tool_serialization(self):
        tool = DateTimeTool()
        result = tool.execute()
        
        # All values should be serializable
        import json
        json.dumps(result.data)  # Should not raise


class TestUnitConversionTool:
    def test_unit_conversion_tool_properties(self):
        tool = UnitConversionTool()
        assert tool.name == "unit_conversion"
        assert tool.description is not None
        assert len(tool.parameters) == 4
        assert tool.permission == ToolPermission.SAFE_COMPUTATION

    def test_unit_conversion_km_to_m(self):
        tool = UnitConversionTool()
        result = tool.execute(category="length", value=5, from_unit="km", to_unit="m")
        
        assert result.success is True
        assert result.data["result"] == 5000.0

    def test_unit_conversion_m_to_km(self):
        tool = UnitConversionTool()
        result = tool.execute(category="length", value=1000, from_unit="m", to_unit="km")
        
        assert result.success is True
        assert result.data["result"] == 1.0

    def test_unit_conversion_kg_to_g(self):
        tool = UnitConversionTool()
        result = tool.execute(category="mass", value=1, from_unit="kg", to_unit="g")
        
        assert result.success is True
        assert result.data["result"] == 1000.0

    def test_unit_conversion_g_to_kg(self):
        tool = UnitConversionTool()
        result = tool.execute(category="mass", value=1000, from_unit="g", to_unit="kg")
        
        assert result.success is True
        assert result.data["result"] == 1.0

    def test_unit_conversion_celsius_to_fahrenheit(self):
        tool = UnitConversionTool()
        result = tool.execute(category="temperature", value=0, from_unit="C", to_unit="F")
        
        assert result.success is True
        assert abs(result.data["result"] - 32.0) < 0.01

    def test_unit_conversion_fahrenheit_to_celsius(self):
        tool = UnitConversionTool()
        result = tool.execute(category="temperature", value=32, from_unit="F", to_unit="C")
        
        assert result.success is True
        assert abs(result.data["result"] - 0.0) < 0.01

    def test_unit_conversion_kelvin(self):
        tool = UnitConversionTool()
        result = tool.execute(category="temperature", value=0, from_unit="C", to_unit="K")
        
        assert result.success is True
        assert abs(result.data["result"] - 273.15) < 0.01

    def test_unit_conversion_unsupported_unit(self):
        tool = UnitConversionTool()
        result = tool.execute(category="length", value=5, from_unit="unsupported", to_unit="m")
        
        assert result.success is False
        assert "invalid from_unit" in result.error.lower()

    def test_unit_conversion_incompatible_categories(self):
        tool = UnitConversionTool()
        result = tool.execute(category="length", value=5, from_unit="km", to_unit="kg")
        
        assert result.success is False
        assert "invalid to_unit" in result.error.lower()

    def test_unit_conversion_invalid_category(self):
        tool = UnitConversionTool()
        result = tool.execute(category="invalid", value=5, from_unit="km", to_unit="m")
        
        assert result.success is False
        assert "invalid category" in result.error.lower()

    def test_unit_conversion_missing_required_parameters(self):
        tool = UnitConversionTool()
        result = tool.execute(category="length", value=5)
        
        assert result.success is False
        # The tool validates units before checking for required parameters
        assert "invalid" in result.error.lower()

    def test_unit_conversion_numeric_bounds(self):
        tool = UnitConversionTool()
        result = tool.execute(category="length", value=2_000_000_000, from_unit="km", to_unit="m")
        
        assert result.success is False
        assert "exceeds maximum" in result.error.lower()

    def test_unit_conversion_no_dynamic_execution(self):
        tool = UnitConversionTool()
        # Attempt to use malicious formula should fail
        result = tool.execute(
            category="length",
            value="__import__('os').system('ls')",
            from_unit="km",
            to_unit="m"
        )
        
        assert result.success is False
        assert "must be a number" in result.error.lower()


class TestPhase6ToolRegistry:
    def test_default_registry_includes_all_tools(self):
        registry = get_default_tool_registry()
        tools = registry.list_tools()
        
        tool_names = [tool["name"] for tool in tools]
        assert "system_info" in tool_names
        assert "calculator" in tool_names
        assert "datetime" in tool_names
        assert "unit_conversion" in tool_names
        assert len(tools) == 4

    def test_all_tools_have_permissions(self):
        registry = get_default_tool_registry()
        tools = registry.list_tools()
        
        for tool in tools:
            assert "permission" in tool
            assert tool["permission"] in ["read_only", "safe_computation"]

    def test_tool_permission_validation(self):
        registry = ToolRegistry()
        
        class InvalidPermissionTool:
            name = "invalid"
            description = "Test"
            parameters = []
            permission = "dangerous"  # Invalid permission
            
            def execute(self, **kwargs):
                return ToolResult(success=True)
        
        registry.register(InvalidPermissionTool())
        is_valid, error = registry.validate_tool_selection("invalid", {})
        
        assert is_valid is False
        assert "unsupported permission" in error.lower()

    def test_duplicate_registration_rejected(self):
        registry = get_default_tool_registry()
        
        # Try to register SystemInfoTool again
        with pytest.raises(ToolRegistrationError, match="already registered"):
            registry.register(SystemInfoTool())

    def test_unknown_tool_rejected(self):
        registry = get_default_tool_registry()
        
        is_valid, error = registry.validate_tool_selection("unknown_tool", {})
        assert is_valid is False
        assert "not registered" in error.lower()

    def test_tool_metadata_retrieval(self):
        registry = get_default_tool_registry()
        
        for tool_name in ["system_info", "calculator", "datetime", "unit_conversion"]:
            metadata = registry.get_tool_metadata(tool_name)
            assert metadata is not None
            assert metadata["name"] == tool_name
            assert "description" in metadata
            assert "parameters" in metadata
            assert "permission" in metadata
