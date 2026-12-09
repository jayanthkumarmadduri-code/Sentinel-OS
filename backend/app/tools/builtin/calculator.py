import math

from app.tools.base import Tool, ToolParameter, ToolResult, ToolPermission


class CalculatorTool:
    """Tool for safe mathematical calculations with bounded operations."""
    
    name = "calculator"
    description = "Performs safe basic mathematical calculations: add, subtract, multiply, divide, power, percentage"
    parameters: list[ToolParameter] = [
        {
            "name": "operation",
            "type": "string",
            "description": "Operation to perform: add, subtract, multiply, divide, power, percentage",
            "required": True,
        },
        {
            "name": "a",
            "type": "number",
            "description": "First operand",
            "required": True,
        },
        {
            "name": "b",
            "type": "number",
            "description": "Second operand (not required for percentage)",
            "required": False,
        },
    ]
    permission = ToolPermission.SAFE_COMPUTATION
    
    # Supported operations
    SUPPORTED_OPERATIONS = {"add", "subtract", "multiply", "divide", "power", "percentage"}
    
    # Numeric bounds to prevent pathological input
    MAX_ABS_VALUE = 1_000_000_000  # 1 billion
    MIN_ABS_VALUE = 0.000000001     # 1 nanometer
    
    def execute(self, **kwargs) -> ToolResult:
        """Execute the calculator tool with safe operations."""
        try:
            # Extract and validate parameters
            operation = kwargs.get("operation")
            a = kwargs.get("a")
            b = kwargs.get("b")
            
            # Validate operation. The rejected value is caller-supplied text and
            # this error is persisted in the audit trail, so it is never echoed
            # back: only the fixed supported-operation list is reported.
            if not operation or operation not in self.SUPPORTED_OPERATIONS:
                return ToolResult(
                    success=False,
                    error=f"Invalid operation. Supported operations: {', '.join(sorted(self.SUPPORTED_OPERATIONS))}",
                )
            
            # Validate operand A
            if a is None:
                return ToolResult(
                    success=False,
                    error="Operand 'a' is required",
                )
            
            if not isinstance(a, (int, float)):
                return ToolResult(
                    success=False,
                    error=f"Operand 'a' must be a number, got {type(a).__name__}",
                )

            # Reject non-finite operands before any arithmetic. Comparisons
            # with NaN are always false, so the bounds checks below cannot see
            # a NaN operand; infinity would also pass every bound check.
            if not math.isfinite(a):
                return ToolResult(
                    success=False,
                    error="Operand 'a' must be a finite number",
                )

            # Check bounds for operand A
            if abs(a) > self.MAX_ABS_VALUE:
                return ToolResult(
                    success=False,
                    error=f"Operand 'a' exceeds maximum allowed value of {self.MAX_ABS_VALUE}",
                )
            
            if abs(a) < self.MIN_ABS_VALUE and a != 0:
                return ToolResult(
                    success=False,
                    error=f"Operand 'a' is below minimum allowed value of {self.MIN_ABS_VALUE}",
                )
            
            # Validate operand B for operations that require it
            if operation != "percentage":
                if b is None:
                    return ToolResult(
                        success=False,
                        error=f"Operand 'b' is required for operation '{operation}'",
                    )
                
                if not isinstance(b, (int, float)):
                    return ToolResult(
                        success=False,
                        error=f"Operand 'b' must be a number, got {type(b).__name__}",
                    )

                # Reject non-finite operands for the same reason as operand A.
                if not math.isfinite(b):
                    return ToolResult(
                        success=False,
                        error="Operand 'b' must be a finite number",
                    )

                # Check bounds for operand B
                if abs(b) > self.MAX_ABS_VALUE:
                    return ToolResult(
                        success=False,
                        error=f"Operand 'b' exceeds maximum allowed value of {self.MAX_ABS_VALUE}",
                    )
                
                if abs(b) < self.MIN_ABS_VALUE and b != 0:
                    return ToolResult(
                        success=False,
                        error=f"Operand 'b' is below minimum allowed value of {self.MIN_ABS_VALUE}",
                    )
            
            # Perform the calculation safely
            result = self._calculate(operation, a, b)
            
            return ToolResult(
                success=True,
                data={
                    "operation": operation,
                    "a": a,
                    "b": b if operation != "percentage" else None,
                    "result": result,
                },
            )
            
        except Exception as exc:
            return ToolResult(
                success=False,
                error=f"Calculation failed: {str(exc)}",
            )
    
    def _calculate(self, operation: str, a: float, b: float | None) -> float:
        """Perform the actual calculation with safety checks."""
        if operation == "add":
            result = a + b  # type: ignore
            # Check for overflow
            if abs(result) > self.MAX_ABS_VALUE:
                raise ValueError("Result exceeds maximum allowed value")
            return result
        
        elif operation == "subtract":
            result = a - b  # type: ignore
            # Check for overflow
            if abs(result) > self.MAX_ABS_VALUE:
                raise ValueError("Result exceeds maximum allowed value")
            return result
        
        elif operation == "multiply":
            result = a * b  # type: ignore
            # Check for overflow
            if abs(result) > self.MAX_ABS_VALUE:
                raise ValueError("Result exceeds maximum allowed value")
            return result
        
        elif operation == "divide":
            if b == 0:
                raise ValueError("Division by zero is not allowed")
            result = a / b  # type: ignore
            # Check for overflow
            if abs(result) > self.MAX_ABS_VALUE:
                raise ValueError("Result exceeds maximum allowed value")
            return result
        
        elif operation == "power":
            # Limit power operations to prevent exponential explosion
            if abs(b) > 10:
                raise ValueError("Power exponent exceeds maximum allowed value of 10")
            if abs(a) > 1000:
                raise ValueError("Power base exceeds maximum allowed value of 1000")
            # A negative base with a non-integer exponent has no real value in
            # this tool's arithmetic: Python returns a complex number instead,
            # which the float result and the verifier cannot handle. Real roots
            # such as (-8) ** (1/3) are mathematically real but are still
            # refused, because the exponent is non-integer.
            if a < 0 and not float(b).is_integer():
                raise ValueError(
                    "Power of a negative base with a non-integer exponent is not supported"
                )
            result = a ** b  # type: ignore
            # Check for overflow
            if abs(result) > self.MAX_ABS_VALUE:
                raise ValueError("Result exceeds maximum allowed value")
            return result
        
        elif operation == "percentage":
            # Calculate percentage of a
            return (a / 100)
        
        else:
            raise ValueError("Unsupported operation")
