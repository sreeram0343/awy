import logging
import re
from html.parser import HTMLParser
from typing import List, Optional
from urllib.parse import parse_qs, unquote, urlparse

import httpx
from pydantic import BaseModel, Field

from app.core.config import settings

logger = logging.getLogger(__name__)


class WebSearchResult(BaseModel):
    title: str
    snippet: str
    url: str
    source_name: str


class WebSearchResponse(BaseModel):
    query: str
    results: List[WebSearchResult] = Field(default_factory=list)
    provider: str
    error: Optional[str] = None


def _extract_source_name(url: str) -> str:
    """Extract a clean, readable website name from a URL."""
    try:
        hostname = urlparse(url).netloc.lower()
        if hostname.startswith("www."):
            hostname = hostname[4:]
        return hostname or "Web"
    except Exception:
        return "Web"


class _DuckDuckGoHTMLParser(HTMLParser):
    """Lightweight stdlib HTML parser for DuckDuckGo's HTML search results."""

    def __init__(self) -> None:
        super().__init__()
        self.results: List[WebSearchResult] = []
        self._in_title_link = False
        self._in_snippet = False
        self._current_title: List[str] = []
        self._current_snippet: List[str] = []
        self._current_url: str = ""

    def handle_starttag(self, tag: str, attrs: list) -> None:
        attr_dict = dict(attrs)
        cls = attr_dict.get("class", "")
        if tag == "a" and "result__a" in cls:
            self._in_title_link = True
            self._current_title = []
            raw_href = attr_dict.get("href", "")
            self._current_url = self._unwrap_ddg_url(raw_href)
        elif tag in ("a", "div", "span") and "result__snippet" in cls:
            self._in_snippet = True
            self._current_snippet = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._in_title_link:
            self._in_title_link = False
        elif tag in ("a", "div", "span") and self._in_snippet:
            self._in_snippet = False
            title = " ".join("".join(self._current_title).split()).strip()
            snippet = " ".join("".join(self._current_snippet).split()).strip()
            if title and self._current_url.startswith(("http://", "https://")):
                self.results.append(
                    WebSearchResult(
                        title=title,
                        snippet=snippet or "No summary available.",
                        url=self._current_url,
                        source_name=_extract_source_name(self._current_url),
                    )
                )
            self._current_url = ""

    def handle_data(self, data: str) -> None:
        if self._in_title_link:
            self._current_title.append(data)
        elif self._in_snippet:
            self._current_snippet.append(data)

    @staticmethod
    def _unwrap_ddg_url(href: str) -> str:
        if "duckduckgo.com/l/?" in href or href.startswith("/l/?"):
            parsed = urlparse(href)
            qs = parse_qs(parsed.query)
            if "uddg" in qs and qs["uddg"]:
                return unquote(qs["uddg"][0])
        if href.startswith("//"):
            return f"https:{href}"
        return href


class WebSearchService:
    """Unified web search service supporting Tavily, Serper, and DuckDuckGo fallback."""

    def _resolve_provider(self) -> str:
        configured = (settings.WEB_SEARCH_PROVIDER or "auto").strip().lower()
        if configured in ("tavily", "serper", "duckduckgo"):
            return configured
        if settings.TAVILY_API_KEY and settings.TAVILY_API_KEY.strip():
            return "tavily"
        if settings.SERPER_API_KEY and settings.SERPER_API_KEY.strip():
            return "serper"
        return "duckduckgo"

    async def search(self, query: str, max_results: Optional[int] = None) -> WebSearchResponse:
        clean_query = re.sub(r"\s+", " ", (query or "").strip())
        if not clean_query:
            return WebSearchResponse(
                query="",
                results=[],
                provider="none",
                error="Search query cannot be empty.",
            )

        limit = max_results or settings.WEB_SEARCH_MAX_RESULTS
        provider = self._resolve_provider()

        try:
            if provider == "tavily":
                results = await self._search_tavily(clean_query, limit)
            elif provider == "serper":
                results = await self._search_serper(clean_query, limit)
            else:
                results = await self._search_duckduckgo(clean_query, limit)

            return WebSearchResponse(
                query=clean_query,
                results=results[:limit],
                provider=provider,
                error=None,
            )
        except httpx.TimeoutException:
            logger.warning("Web search timed out for provider=%s query=%s", provider, clean_query)
            return WebSearchResponse(
                query=clean_query,
                results=[],
                provider=provider,
                error="Web search timed out. Please try again.",
            )
        except httpx.HTTPStatusError as exc:
            logger.warning("Web search HTTP error %s for provider=%s", exc.response.status_code, provider)
            return WebSearchResponse(
                query=clean_query,
                results=[],
                provider=provider,
                error=f"Web search provider returned HTTP {exc.response.status_code}.",
            )
        except Exception as exc:
            logger.exception("Web search failed for provider=%s: %s", provider, exc)
            return WebSearchResponse(
                query=clean_query,
                results=[],
                provider=provider,
                error="Unable to complete web search right now. Please try again later.",
            )

    async def _search_tavily(self, query: str, max_results: int) -> List[WebSearchResult]:
        api_key = (settings.TAVILY_API_KEY or "").strip()
        if not api_key:
            raise ValueError("TAVILY_API_KEY is not configured.")
        async with httpx.AsyncClient(timeout=settings.WEB_SEARCH_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": api_key,
                    "query": query,
                    "max_results": max_results,
                    "search_depth": "basic",
                    "include_answer": False,
                },
            )
            resp.raise_for_status()
            data = resp.json()

        results: List[WebSearchResult] = []
        for item in data.get("results", []):
            url = item.get("url", "")
            title = item.get("title", "") or _extract_source_name(url)
            snippet = item.get("content", "") or "No summary available."
            if url:
                results.append(
                    WebSearchResult(
                        title=title,
                        snippet=snippet,
                        url=url,
                        source_name=_extract_source_name(url),
                    )
                )
        return results

    async def _search_serper(self, query: str, max_results: int) -> List[WebSearchResult]:
        api_key = (settings.SERPER_API_KEY or "").strip()
        if not api_key:
            raise ValueError("SERPER_API_KEY is not configured.")
        async with httpx.AsyncClient(timeout=settings.WEB_SEARCH_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                "https://google.serper.dev/search",
                headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
                json={"q": query, "num": max_results},
            )
            resp.raise_for_status()
            data = resp.json()

        results: List[WebSearchResult] = []
        for item in data.get("organic", []):
            url = item.get("link", "")
            title = item.get("title", "") or _extract_source_name(url)
            snippet = item.get("snippet", "") or "No summary available."
            if url:
                results.append(
                    WebSearchResult(
                        title=title,
                        snippet=snippet,
                        url=url,
                        source_name=_extract_source_name(url),
                    )
                )
        return results

    async def _search_duckduckgo(self, query: str, max_results: int) -> List[WebSearchResult]:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            )
        }
        async with httpx.AsyncClient(
            timeout=settings.WEB_SEARCH_TIMEOUT_SECONDS,
            follow_redirects=True,
        ) as client:
            resp = await client.post(
                "https://html.duckduckgo.com/html/",
                data={"q": query},
                headers=headers,
            )
            resp.raise_for_status()

        parser = _DuckDuckGoHTMLParser()
        parser.feed(resp.text)
        return parser.results[:max_results]


web_search_service = WebSearchService()
