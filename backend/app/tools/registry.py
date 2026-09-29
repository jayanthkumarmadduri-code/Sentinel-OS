from app.audit.service import EVENT_TOOL_EXECUTION, AuditService
from app.tools.base import Tool, ToolExecutionError, ToolNotFoundError, ToolRegistrationError, ToolResult, ToolPermission


class ToolRegistry:
    """Registry for managing and executing Sentinel tools."""
    
    def __init__(self):
        self._tools: dict[str, Tool] = {}
    
    def register(self, tool: Tool) -> None:
        """Register a tool in the registry."""
        if not tool.name or not tool.name.strip():
            raise ToolRegistrationError("Tool name cannot be empty")
        
        tool_name = tool.name.strip()
        
        if tool_name in self._tools:
            raise ToolRegistrationError(f"Tool '{tool_name}' is already registered")
        
        self._tools[tool_name] = tool
    
    def get(self, name: str) -> Tool:
        """Get a tool by name."""
        tool_name = name.strip() if name else ""
        
        if tool_name not in self._tools:
            raise ToolNotFoundError(f"Tool '{name}' not found in registry")
        
        return self._tools[tool_name]
    
    def list_tools(self) -> list[dict]:
        """List all registered tools with their metadata."""
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
                "permission": tool.permission.value if hasattr(tool, 'permission') else "read_only",
            }
            for tool in self._tools.values()
        ]
    
    def get_tool_metadata(self, name: str) -> dict | None:
        """Get metadata for a specific tool."""
        tool_name = name.strip() if name else ""
        
        if tool_name not in self._tools:
            return None
        
        tool = self._tools[tool_name]
        return {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters,
            "permission": tool.permission.value if hasattr(tool, 'permission') else "read_only",
        }
    
    def validate_tool_selection(self, tool_name: str | None, parameters: dict) -> tuple[bool, str | None]:
        """Validate a tool selection against registered tools."""
        if not tool_name or not tool_name.strip():
            return False, "Tool name is required"
        
        tool_name = tool_name.strip()
        
        if tool_name not in self._tools:
            return False, f"Tool '{tool_name}' is not registered"
        
        tool = self._tools[tool_name]
        
        # Validate tool permission
        if hasattr(tool, 'permission'):
            from app.tools.base import ToolPermission
            valid_permissions = {
                ToolPermission.READ_ONLY,
                ToolPermission.SAFE_COMPUTATION,
                ToolPermission.INTERACTIVE,
            }
            if tool.permission not in valid_permissions:
                return False, f"Tool '{tool_name}' has unsupported permission level"
        
        # Validate parameters against tool schema
        for param in tool.parameters:
            param_name = param.get("name")
            is_required = param.get("required", False)
            
            if is_required and param_name not in parameters:
                return False, f"Required parameter '{param_name}' is missing"
        
        # Validate parameter types if type information is available
        for param in tool.parameters:
            param_name = param.get("name")
            param_type = param.get("type")
            
            if param_name in parameters and param_type:
                value = parameters[param_name]
                
                if param_type == "number" and not isinstance(value, (int, float)):
                    return False, f"Parameter '{param_name}' must be a number"
                
                if param_type == "string" and not isinstance(value, str):
                    return False, f"Parameter '{param_name}' must be a string"
        
        return True, None
    
    def execute(self, name: str, **kwargs) -> ToolResult:
        """Execute a registered tool by name with given parameters.

        Args:
            name: Registered tool name
            _audit_user_id (popped from kwargs): optional acting user id for
                the audit trail; never forwarded to the tool
            **kwargs: Tool parameters
        """
        _audit_user_id = kwargs.pop("_audit_user_id", None)
        try:
            tool = self.get(name)
            result = tool.execute(**kwargs)
        except ToolNotFoundError:
            result = ToolResult(
                success=False,
                error=f"Tool '{name}' not found",
            )
        except ToolExecutionError as exc:
            result = ToolResult(
                success=False,
                error=str(exc),
            )
        except Exception:
            # Catch any unexpected errors to prevent exposing internal details
            result = ToolResult(
                success=False,
                error="Tool execution failed",
            )

        # Audit every execution outcome. Only parameter NAMES are recorded —
        # values may contain user content and are never persisted.
        AuditService.record_event_detached(
            EVENT_TOOL_EXECUTION,
            user_id=_audit_user_id,
            resource_type="tool",
            resource_id=name,
            success=result.success,
            error=result.error,
            details={"parameter_names": sorted(kwargs.keys())},
        )
        return result
    
    def has_tool(self, name: str) -> bool:
        """Check if a tool is registered."""
        tool_name = name.strip() if name else ""
        return tool_name in self._tools
