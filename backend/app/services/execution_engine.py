"""Shared Nexuss Lab Execution Engine.

There is exactly one engine. Native API Plugin adapters and MCP adapters both
dispatch through it. Provider-specific handlers are referenced by the Tool
Registry; the engine itself knows nothing about Google, Microsoft, or any
other provider.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from .tool_registry import ToolDefinition


@dataclass(frozen=True)
class ExecutionContext:
    """Safe context passed to a registered tool handler."""

    db: Session
    user_id: str
    workspace_id: str
    tool: ToolDefinition
    execution_id: str


def _safe_metadata(value: Any) -> dict[str, Any]:
    """Describe a result without storing raw content or credentials."""
    if isinstance(value, dict):
        return {
            "type": "dict",
            "keys": sorted(str(k) for k in value.keys()),
            "value_types": {str(k): type(v).__name__ for k, v in value.items()},
        }
    if isinstance(value, (list, tuple)):
        return {"type": type(value).__name__, "length": len(value)}
    return {"type": type(value).__name__}


def execute_tool(
    ctx: ExecutionContext, validated_input: dict[str, Any]
) -> tuple[bool, dict[str, Any] | None, str | None, str | None]:
    """Invoke a registered handler and return a safe, normalized result."""
    try:
        result = ctx.tool.handler(ctx, **validated_input)
        return True, _safe_metadata(result), None, None
    except Exception as exc:
        # Sanitized: a stable provider error code or the exception class name.
        # Never the exception message, response body, token, or file content.
        error_code = getattr(exc, "code", None)
        if not isinstance(error_code, str) or not error_code:
            error_code = type(exc).__name__
        return False, None, error_code[:80], None
