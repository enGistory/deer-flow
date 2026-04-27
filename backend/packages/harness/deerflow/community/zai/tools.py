import json

from langchain.tools import tool
from zai import ZhipuAiClient

from deerflow.config import get_app_config

def _get_zai_client() -> ZhipuAiClient:
    config = get_app_config().get_tool_config("web_search")
    api_key = None
    if config is not None and "api_key" in config.model_extra:
        api_key = config.model_extra.get("api_key")
    return ZhipuAiClient(api_key=api_key)

@tool("web_search", parse_docstring=True)
def web_search_tool(query: str) -> str:
    """Search the web.

    Args:
        query: The query to search for.
    """
    config = get_app_config().get_tool_config("web_search")
    max_results = 5
    if config is not None and "max_results" in config.model_extra:
        max_results = config.model_extra.get("max_results")

    client = _get_zai_client()
    res = client.web_search.web_search(
        search_engine="search_pro",
        search_query=query, 
        search_intent=False,
        count=max_results,
        content_size="high"
    )
    normalized_results = [
        {
            "title": result["title"],
            "url": result["link"],
            "content": result["content"],
        }
        for result in res["search_result"]
    ]
    json_results = json.dumps(normalized_results, indent=2, ensure_ascii=False)
    return json_results
