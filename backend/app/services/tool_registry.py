"""Shared Nexuss Lab Tool Registry.

One registry serves both Native API Plugins and MCP-discovered tools. The
registry stores metadata only; it never contains provider-specific execution
logic. Handlers are references resolved by the shared Execution Engine.

Native API Plugin adapters register tools here at application startup. An MCP
discovery adapter can register MCP tools through the same registry without
introducing a second runner or permission path.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable

from pydantic import BaseModel


class PermissionLevel(str, Enum):
    """Shared permission classification used by the Approval Layer."""

    READ = "read"
    WRITE = "write"
    CONSEQUENTIAL = "consequential"
    RESTRICTED = "restricted"


class ReadWrite(str, Enum):
    READ = "read"
    WRITE = "write"


class IntegrationMethod(str, Enum):
    NATIVE_API = "native_api"
    MCP = "mcp"


@dataclass(frozen=True)
class ToolDefinition:
    """Stable metadata for one tool. Never stores secrets or raw content."""

    tool_id: str
    provider: str
    name: str
    description: str
    input_schema: type[BaseModel] | dict[str, Any]
    output_contract: dict[str, Any] | str
    permission_level: PermissionLevel
    read_write: ReadWrite
    approval_required: bool
    handler: Callable[..., Any]
    enabled: bool = True
    owner: str = "nexuss"
    method: IntegrationMethod = IntegrationMethod.NATIVE_API
    scopes: tuple[str, ...] = ()
    requires_connection: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Serialize safe registry metadata for discovery endpoints."""
        schema: Any
        if isinstance(self.input_schema, dict):
            schema = self.input_schema
        else:
            schema = self.input_schema.model_json_schema()

        output: Any
        if isinstance(self.output_contract, dict):
            output = self.output_contract
        else:
            output = {"description": self.output_contract}

        return {
            "tool_id": self.tool_id,
            "provider": self.provider,
            "name": self.name,
            "description": self.description,
            "input_schema": schema,
            "output_contract": output,
            "permission_level": self.permission_level.value,
            "read_write": self.read_write.value,
            "approval_required": self.approval_required,
            "enabled": self.enabled,
            "owner": self.owner,
            "method": self.method.value,
            "scopes": list(self.scopes),
            "requires_connection": self.requires_connection,
        }


class ToolRegistryError(ValueError):
    """Raised when an invalid or duplicate tool definition is registered."""


class ToolRegistry:
    """In-memory shared registry. One instance is used process-wide."""

    # Dotted, namespaced IDs (for example ``google_drive.search_files``) are
    # required by provider plugins. Keep IDs strictly lowercase/alphanumeric
    # with dots or underscores as separators; no leading/trailing separator.
    _TOOL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_.]{1,118}[a-z0-9]$")

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> ToolDefinition:
        if not self._TOOL_ID_RE.match(tool.tool_id):
            raise ToolRegistryError("Invalid tool_id")
        if not tool.provider.strip():
            raise ToolRegistryError("provider is required")
        if not callable(tool.handler):
            raise ToolRegistryError("handler must be callable")
        if tool.tool_id in self._tools:
            raise ToolRegistryError(f"Tool already registered: {tool.tool_id}")
        self._tools[tool.tool_id] = tool
        return tool

    def register_or_replace(self, tool: ToolDefinition) -> ToolDefinition:
        """Idempotent registration for deterministic application bootstrap.

        Provider adapters are registered at startup; process restarts and test
        clients may import the application more than once. Re-registering the
        same stable tool ID replaces its metadata atomically instead of raising.
        """
        existing = self._tools.get(tool.tool_id)
        if existing is not None:
            del self._tools[tool.tool_id]
        try:
            return self.register(tool)
        except ToolRegistryError:
            if existing is not None:
                self._tools[tool.tool_id] = existing
            raise

    def get(self, tool_id: str) -> ToolDefinition | None:
        return self._tools.get(tool_id)

    def require(self, tool_id: str) -> ToolDefinition:
        tool = self.get(tool_id)
        if tool is None:
            raise ToolRegistryError(f"Unknown tool: {tool_id}")
        return tool

    def list(
        self,
        *,
        provider: str | None = None,
        method: IntegrationMethod | None = None,
        enabled_only: bool = True,
    ) -> list[ToolDefinition]:
        tools = list(self._tools.values())
        if provider is not None:
            tools = [t for t in tools if t.provider == provider]
        if method is not None:
            tools = [t for t in tools if t.method == method]
        if enabled_only:
            tools = [t for t in tools if t.enabled]
        return sorted(tools, key=lambda t: (t.provider, t.tool_id))

    def set_enabled(self, tool_id: str, enabled: bool) -> ToolDefinition:
        tool = self.require(tool_id)
        updated = ToolDefinition(
            tool_id=tool.tool_id,
            provider=tool.provider,
            name=tool.name,
            description=tool.description,
            input_schema=tool.input_schema,
            output_contract=tool.output_contract,
            permission_level=tool.permission_level,
            read_write=tool.read_write,
            approval_required=tool.approval_required,
            handler=tool.handler,
            enabled=enabled,
            owner=tool.owner,
            method=tool.method,
            scopes=tool.scopes,
            requires_connection=tool.requires_connection,
        )
        self._tools[tool_id] = updated
        return updated

    def unregister(self, tool_id: str) -> None:
        self.require(tool_id)
        del self._tools[tool_id]

    def clear(self) -> None:
        """Test helper. Production code must not call this."""
        self._tools.clear()


registry = ToolRegistry()
