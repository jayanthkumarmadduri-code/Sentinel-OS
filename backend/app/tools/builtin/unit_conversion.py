from app.tools.base import Tool, ToolParameter, ToolResult, ToolPermission


class UnitConversionTool:
    """Tool for safe unit conversions for common measurements."""
    
    name = "unit_conversion"
    description = "Performs safe unit conversions for length, mass, and temperature"
    parameters: list[ToolParameter] = [
        {
            "name": "category",
            "type": "string",
            "description": "Conversion category: length, mass, temperature",
            "required": True,
        },
        {
            "name": "value",
            "type": "number",
            "description": "Value to convert",
            "required": True,
        },
        {
            "name": "from_unit",
            "type": "string",
            "description": "Source unit (e.g., km, m, kg, g, C, F, K)",
            "required": True,
        },
        {
            "name": "to_unit",
            "type": "string",
            "description": "Target unit (e.g., km, m, kg, g, C, F, K)",
            "required": True,
        },
    ]
    permission = ToolPermission.SAFE_COMPUTATION
    
    # Supported categories and units
    SUPPORTED_CATEGORIES = {
        "length": {
            "meter": 1.0,
            "m": 1.0,
            "kilometer": 1000.0,
            "km": 1000.0,
            "centimeter": 0.01,
            "cm": 0.01,
            "millimeter": 0.001,
            "mm": 0.001,
            "mile": 1609.344,
            "mi": 1609.344,
            "foot": 0.3048,
            "ft": 0.3048,
            "inch": 0.0254,
            "in": 0.0254,
        },
        "mass": {
            "kilogram": 1.0,
            "kg": 1.0,
            "gram": 0.001,
            "g": 0.001,
            "pound": 0.453592,
            "lb": 0.453592,
        },
        "temperature": {
            "celsius": "C",
            "C": "C",
            "fahrenheit": "F",
            "F": "F",
            "kelvin": "K",
            "K": "K",
        },
    }
    
    # Numeric bounds to prevent pathological input
    MAX_ABS_VALUE = 1_000_000_000  # 1 billion
    MIN_ABS_VALUE = 0.000000001     # 1 nanometer
    
    def execute(self, **kwargs) -> ToolResult:
        """Execute the unit conversion tool with safe conversions."""
        try:
            # Extract and validate parameters
            category = kwargs.get("category")
            value = kwargs.get("value")
            from_unit = kwargs.get("from_unit")
            to_unit = kwargs.get("to_unit")
            
            # Validate category
            if not category or category not in self.SUPPORTED_CATEGORIES:
                return ToolResult(
                    success=False,
                    error=f"Invalid category '{category}'. Supported categories: {', '.join(sorted(self.SUPPORTED_CATEGORIES.keys()))}",
                )
            
            # Validate value
            if value is None:
                return ToolResult(
                    success=False,
                    error="Value is required",
                )
            
            if not isinstance(value, (int, float)):
                return ToolResult(
                    success=False,
                    error=f"Value must be a number, got {type(value).__name__}",
                )
            
            # Check bounds for value
            if abs(value) > self.MAX_ABS_VALUE:
                return ToolResult(
                    success=False,
                    error=f"Value exceeds maximum allowed value of {self.MAX_ABS_VALUE}",
                )
            
            if abs(value) < self.MIN_ABS_VALUE and value != 0:
                return ToolResult(
                    success=False,
                    error=f"Value is below minimum allowed value of {self.MIN_ABS_VALUE}",
                )
            
            # Validate units
            if not from_unit or from_unit not in self.SUPPORTED_CATEGORIES[category]:
                return ToolResult(
                    success=False,
                    error=f"Invalid from_unit '{from_unit}' for category '{category}'",
                )
            
            if not to_unit or to_unit not in self.SUPPORTED_CATEGORIES[category]:
                return ToolResult(
                    success=False,
                    error=f"Invalid to_unit '{to_unit}' for category '{category}'",
                )
            
            # Perform the conversion
            result = self._convert(category, value, from_unit, to_unit)
            
            return ToolResult(
                success=True,
                data={
                    "category": category,
                    "value": value,
                    "from_unit": from_unit,
                    "to_unit": to_unit,
                    "result": result,
                },
            )
            
        except Exception as exc:
            return ToolResult(
                success=False,
                error=f"Unit conversion failed: {str(exc)}",
            )
    
    def _convert(self, category: str, value: float, from_unit: str, to_unit: str) -> float:
        """Perform the actual unit conversion."""
        if category == "temperature":
            return self._convert_temperature(value, from_unit, to_unit)
        
        # For length and mass, convert through base unit
        base_unit_value = self.SUPPORTED_CATEGORIES[category][from_unit]
        target_unit_value = self.SUPPORTED_CATEGORIES[category][to_unit]
        
        # Convert to base unit, then to target unit
        if isinstance(base_unit_value, str):
            raise ValueError(f"Invalid conversion for category '{category}'")
        
        value_in_base = value * base_unit_value
        result = value_in_base / target_unit_value
        
        # Check for overflow
        if abs(result) > self.MAX_ABS_VALUE:
            raise ValueError("Conversion result exceeds maximum allowed value")
        
        return result
    
    def _convert_temperature(self, value: float, from_unit: str, to_unit: str) -> float:
        """Convert temperature units."""
        # First convert to Celsius
        if from_unit == "C" or from_unit == "celsius":
            celsius = value
        elif from_unit == "F" or from_unit == "fahrenheit":
            celsius = (value - 32) * 5 / 9
        elif from_unit == "K" or from_unit == "kelvin":
            celsius = value - 273.15
        else:
            raise ValueError(f"Unsupported temperature unit: {from_unit}")
        
        # Then convert from Celsius to target
        if to_unit == "C" or to_unit == "celsius":
            return celsius
        elif to_unit == "F" or to_unit == "fahrenheit":
            return celsius * 9 / 5 + 32
        elif to_unit == "K" or to_unit == "kelvin":
            return celsius + 273.15
        else:
            raise ValueError(f"Unsupported temperature unit: {to_unit}")
