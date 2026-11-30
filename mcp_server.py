from mcp.server.fastmcp import FastMCP
from tools import search_jira

mcp = FastMCP("FX Jira Server")

@mcp.tool()
def find_jira(test_id: str) -> dict:
    """Find an existing Jira defect for a failed FX test."""
    return search_jira(test_id)

if __name__ == "__main__":
    mcp.run()