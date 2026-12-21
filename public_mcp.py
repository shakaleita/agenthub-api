"""Public MCP tool server: isolated, stateless simulations only.

Run: python public_mcp.py. No private database, provider keys or write tools.
Deploy behind TLS and an explicit Host/Origin allowlist and request limits.
"""
import os
from typing import Literal
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from mcp.server.transport_security import TransportSecuritySettings
from agenthub_lab import simulate, benchmark

allowed_hosts = os.getenv("MCP_ALLOWED_HOSTS", "127.0.0.1:8001,localhost:8001").split(",")
allowed_origins = os.getenv("MCP_ALLOWED_ORIGINS", "http://127.0.0.1:8001,http://localhost:8001").split(",")
mcp = FastMCP("AgentHub Governance Lab", stateless_http=True, json_response=True,
              host="127.0.0.1", port=8001,
              transport_security=TransportSecuritySettings(
                  enable_dns_rebinding_protection=True,
                  allowed_hosts=allowed_hosts, allowed_origins=allowed_origins))

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                            idempotentHint=True, openWorldHint=False)


@mcp.tool(annotations=READ_ONLY)
def assess_agent_action(tool: str, action: Literal["read","draft","write","publish","delete","transfer"],
                        policy: Literal["allow","review","deny"] = "review",
                        external: bool = False, sensitive: bool = False) -> dict:
    """Simulate a hypothetical action against a declared policy. Never executes or authorizes an action. Do not supply private data."""
    return simulate(tool, action, policy, external, sensitive)


@mcp.tool(annotations=READ_ONLY)
def run_policy_benchmark() -> dict:
    """Run fixed synthetic policy regression cases, not live model benchmarks or a security audit."""
    return benchmark()


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
