from datetime import datetime, timezone
from app.tools.base import Tool, ToolParameter, ToolResult, ToolPermission


class DateTimeTool:
    """Tool for providing current date and time information."""
    
    name = "datetime"
    description = "Provides current date and time information including UTC datetime, date, time, and timezone info"
    parameters: list[ToolParameter] = []
    permission = ToolPermission.READ_ONLY
    
    def execute(self, **kwargs) -> ToolResult:
        """Execute the datetime tool to provide current time information."""
        try:
            # Get current UTC time
            now_utc = datetime.now(timezone.utc)
            
            # Build structured datetime information
            datetime_info = {
                "utc_datetime": now_utc.isoformat(),
                "utc_date": now_utc.date().isoformat(),
                "utc_time": now_utc.time().isoformat(),
                "utc_timestamp": int(now_utc.timestamp()),
                "timezone": "UTC",
                "timezone_offset": "+00:00",
                "year": now_utc.year,
                "month": now_utc.month,
                "day": now_utc.day,
                "hour": now_utc.hour,
                "minute": now_utc.minute,
                "second": now_utc.second,
                "weekday": now_utc.strftime("%A"),
                "month_name": now_utc.strftime("%B"),
            }
            
            return ToolResult(
                success=True,
                data=datetime_info,
            )
            
        except Exception as exc:
            return ToolResult(
                success=False,
                error=f"Failed to retrieve datetime information: {str(exc)}",
            )
