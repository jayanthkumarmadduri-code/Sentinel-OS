import os
import platform
from app.tools.base import Tool, ToolParameter, ToolResult, ToolPermission


class SystemInfoTool:
    """Tool for providing safe, non-sensitive system information."""
    
    name = "system_info"
    description = "Provides basic system information including OS, Python version, and CPU count"
    parameters: list[ToolParameter] = []
    permission = ToolPermission.READ_ONLY
    
    def execute(self, **kwargs) -> ToolResult:
        """Execute the system info tool."""
        try:
            # Collect safe, non-sensitive system information
            info = {
                "operating_system": platform.system(),
                "os_version": platform.version(),
                "os_release": platform.release(),
                "python_version": platform.python_version(),
                "python_implementation": platform.python_implementation(),
                "cpu_count": str(os.cpu_count()) if hasattr(os, 'cpu_count') else "unknown",
                "machine": platform.machine(),
                "processor": platform.processor(),
            }
            
            return ToolResult(
                success=True,
                data=info,
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                error=f"Failed to retrieve system information: {str(exc)}",
            )
