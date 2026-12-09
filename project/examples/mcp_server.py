"""Week 3, Day 5. Two of Sahayak's read-only tools, served over the Model Context Protocol.

    pip install "mcp>=2"
    SAHAYAK_CUSTOMER=C-101 python examples/mcp_server.py      # speaks MCP over stdin and stdout

Any MCP client (Claude Code, Cursor, the MCP Inspector, your own harness) can now use these tools.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server.mcpserver import MCPServer   # in mcp 1.x: from mcp.server.fastmcp import FastMCP

from sahayak import HarnessConfig, Session, Store
from sahayak.registry import ToolError
from sahayak.retrieval import KnowledgeBase
from sahayak.tools import ToolContext, registry

KB_DIR = Path(__file__).resolve().parent.parent / "kb"
kb = KnowledgeBase(KB_DIR)
server = MCPServer("tarang-support", instructions="Read-only access to the signed-in customer's own Tarang Audio "
                                                  "orders, and to Tarang's policy documents.")


def context() -> ToolContext:
    # Who is signed in comes from the server's own configuration, never from a tool argument.
    customer = os.environ.get("SAHAYAK_CUSTOMER", "C-101")
    # A fresh database connection per call: the server runs tools on worker threads, and a SQLite
    # connection must stay on the thread that opened it.
    return ToolContext(Store(), customer, Session(id="mcp", customer_id=customer), HarnessConfig(), kb=kb)


def run(name: str, **args) -> dict:
    """Call one of Sahayak's existing tools. Errors come back as readable payloads, as they do in the harness."""
    try:
        return registry.tools[name].fn(context(), **args)
    except ToolError as error:
        return error.payload()


@server.tool(description=registry.tools["lookup_order"].description)
def lookup_order(order_id: str) -> dict:
    return run("lookup_order", order_id=order_id)


@server.tool(description=registry.tools["search_policy"].description)
def search_policy(query: str) -> dict:
    return run("search_policy", query=query)


@server.resource("policy://{doc}", description="One policy document in full, for example policy://returns")
def policy(doc: str) -> str:
    known = {path.stem: path for path in KB_DIR.glob("*.md")}
    if doc not in known:     # the name is looked up in a fixed set, so it can never be a path
        return f"No such document. Available: {', '.join(sorted(known))}"
    return known[doc].read_text()


if __name__ == "__main__":
    server.run()   # stdio transport by default
