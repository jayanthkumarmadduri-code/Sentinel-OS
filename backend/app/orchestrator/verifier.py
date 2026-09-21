from app.orchestrator.execution import ExecutionObservation


class ToolVerifier:
    """Verifies tool execution results for safety and correctness."""
    
    def verify(self, observation: ExecutionObservation) -> tuple[bool, str | None]:
        """Verify a tool execution observation.
        
        Returns:
            (is_valid, error_message)
        """
        if not observation.success:
            return False, "Tool execution failed"
        
        if observation.data is None:
            return False, "Tool returned no data"
        
        # Tool-specific verification
        if observation.tool_name == "system_info":
            return self._verify_system_info(observation)
        
        elif observation.tool_name == "calculator":
            return self._verify_calculator(observation)
        
        elif observation.tool_name == "datetime":
            return self._verify_datetime(observation)
        
        elif observation.tool_name == "unit_conversion":
            return self._verify_unit_conversion(observation)
        
        # For other tools, basic validation
        return self._verify_generic(observation)
    
    def _verify_system_info(self, observation: ExecutionObservation) -> tuple[bool, str | None]:
        """Verify SystemInfoTool results."""
        if not isinstance(observation.data, dict):
            return False, "SystemInfoTool result is not a dictionary"
        
        required_fields = ["operating_system", "python_version"]
        for field in required_fields:
            if field not in observation.data:
                return False, f"Missing required field: {field}"
        
        # Check for sensitive data leakage
        data_str = str(observation.data).lower()
        sensitive_keywords = ["password", "api_key", "secret", "token", "credential"]
        
        for keyword in sensitive_keywords:
            if keyword in data_str:
                return False, f"Potential sensitive data detected: {keyword}"
        
        return True, None
    
    def _verify_calculator(self, observation: ExecutionObservation) -> tuple[bool, str | None]:
        """Verify CalculatorTool results."""
        if not isinstance(observation.data, dict):
            return False, "CalculatorTool result is not a dictionary"
        
        required_fields = ["operation", "result"]
        for field in required_fields:
            if field not in observation.data:
                return False, f"Missing required field: {field}"
        
        # Verify result is numeric
        if not isinstance(observation.data["result"], (int, float)):
            return False, "Calculator result is not numeric"
        
        # Verify operation is valid
        valid_operations = {"add", "subtract", "multiply", "divide", "power", "percentage"}
        if observation.data["operation"] not in valid_operations:
            return False, f"Invalid operation: {observation.data['operation']}"
        
        return True, None
    
    def _verify_datetime(self, observation: ExecutionObservation) -> tuple[bool, str | None]:
        """Verify DateTimeTool results."""
        if not isinstance(observation.data, dict):
            return False, "DateTimeTool result is not a dictionary"
        
        required_fields = ["utc_datetime", "utc_date", "utc_time", "year", "month", "day"]
        for field in required_fields:
            if field not in observation.data:
                return False, f"Missing required field: {field}"
        
        # Verify basic datetime structure
        if not isinstance(observation.data["year"], int):
            return False, "Year is not an integer"
        
        if not isinstance(observation.data["month"], int):
            return False, "Month is not an integer"
        
        if not isinstance(observation.data["day"], int):
            return False, "Day is not an integer"
        
        # Basic validation of date ranges
        if not (1 <= observation.data["month"] <= 12):
            return False, "Month is out of valid range"
        
        if not (1 <= observation.data["day"] <= 31):
            return False, "Day is out of valid range"
        
        return True, None
    
    def _verify_unit_conversion(self, observation: ExecutionObservation) -> tuple[bool, str | None]:
        """Verify UnitConversionTool results."""
        if not isinstance(observation.data, dict):
            return False, "UnitConversionTool result is not a dictionary"
        
        required_fields = ["category", "value", "from_unit", "to_unit", "result"]
        for field in required_fields:
            if field not in observation.data:
                return False, f"Missing required field: {field}"
        
        # Verify result is numeric
        if not isinstance(observation.data["result"], (int, float)):
            return False, "Conversion result is not numeric"
        
        # Verify category is valid
        valid_categories = {"length", "mass", "temperature"}
        if observation.data["category"] not in valid_categories:
            return False, f"Invalid category: {observation.data['category']}"
        
        return True, None
    
    def _verify_generic(self, observation: ExecutionObservation) -> tuple[bool, str | None]:
        """Generic verification for other tools."""
        # Basic validation
        if observation.data is None or observation.data == "":
            return False, "Tool returned empty data"
        
        return True, None
