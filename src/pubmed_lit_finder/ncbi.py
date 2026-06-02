from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable
from typing import Optional

from pubmed_lit_finder.models import Article, SearchSettings


EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
USER_AGENT = "pubmed-literature-finder/0.1 (+https://github.com/)"


class PubMedError(RuntimeError):
    """Raised when PubMed cannot return usable data."""


class RateLimiter:
    def __init__(self, requests_per_second: float) -> None:
        self.interval = 1.0 / max(requests_per_second, 0.1)
        self._last_request = 0.0

    def wait(self) -> None:
        elapsed = time.monotonic() - self._last_request
        if elapsed < self.interval:
            time.sleep(self.interval - elapsed)
        self._last_request = time.monotonic()


class PubMedClient:
    def __init__(
        self,
        opener: Optional[Callable[[str], bytes]] = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._custom_opener = opener
        self._sleep = sleep
        self._limiters: dict[float, RateLimiter] = {}

    def search_and_fetch(
        self,
        settings: SearchSettings,
        progress: Optional[Callable[[int, int], None]] = None,
    ) -> list[Article]:
        pmids = self.search(settings)
        if not pmids:
            return []

        articles: list[Article] = []
        total = len(pmids)
        for offset in range(0, total, 100):
            batch = pmids[offset : offset + 100]
            articles.extend(self.fetch_details(batch, settings))
            if progress:
                progress(min(offset + len(batch), total), total)
        return articles

    def search(self, settings: SearchSettings) -> list[str]:
        params = self._base_params(settings)
        params.update(
            {
                "db": "pubmed",
                "term": build_query(settings),
                "retmode": "json",
                "retmax": str(settings.max_results),
                "sort": "relevance",
            }
        )
        payload = self._request_text(f"{EUTILS_BASE}/esearch.fcgi", params, settings)
        try:
            data = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise PubMedError("PubMed 搜索结果格式异常。") from exc
        return data.get("esearchresult", {}).get("idlist", [])

    def fetch_details(self, pmids: Iterable[str], settings: SearchSettings) -> list[Article]:
        ids = [pmid for pmid in pmids if pmid]
        if not ids:
            return []
        params = self._base_params(settings)
        params.update(
            {
                "db": "pubmed",
                "id": ",".join(ids),
                "retmode": "xml",
            }
        )
        xml_text = self._request_text(f"{EUTILS_BASE}/efetch.fcgi", params, settings)
        return parse_pubmed_xml(xml_text, settings.query)

    def _base_params(self, settings: SearchSettings) -> dict[str, str]:
        params = {"tool": settings.tool or "pubmed_literature_finder"}
        if settings.email:
            params["email"] = settings.email
        if settings.api_key:
            params["api_key"] = settings.api_key
        return params

    def _request_text(self, url: str, params: dict[str, str], settings: SearchSettings) -> str:
        rate_limit = 10.0 if settings.api_key else 3.0
        encoded_url = f"{url}?{urllib.parse.urlencode(params)}"
        last_error: Optional[Exception] = None
        for attempt in range(3):
            self._wait_for_rate_limit(rate_limit)
            try:
                return self._open(encoded_url).decode("utf-8", errors="replace")
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = exc
                if attempt < 2:
                    self._sleep(1.5 * (attempt + 1))
        raise PubMedError(f"网络请求失败：{last_error}") from last_error

    def _open(self, encoded_url: str) -> bytes:
        if self._custom_opener:
            return self._custom_opener(encoded_url)
        request = urllib.request.Request(encoded_url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read()

    def _wait_for_rate_limit(self, requests_per_second: float) -> None:
        limiter = self._limiters.get(requests_per_second)
        if limiter is None:
            limiter = RateLimiter(requests_per_second)
            self._limiters[requests_per_second] = limiter
        limiter.wait()


def build_query(settings: SearchSettings) -> str:
    query = settings.query.strip()
    if not query:
        raise PubMedError("请输入检索关键词或 PubMed 检索式。")

    year_parts: list[str] = []
    if settings.start_year:
        year_parts.append(str(settings.start_year))
    else:
        year_parts.append("1800")
    if settings.end_year:
        year_parts.append(str(settings.end_year))
    else:
        year_parts.append("3000")

    if settings.start_year or settings.end_year:
        return f"({query}) AND ({year_parts[0]}:{year_parts[1]}[dp])"
    return query


def parse_pubmed_xml(xml_text: str, query: str = "") -> list[Article]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise PubMedError("PubMed 详情结果 XML 格式异常。") from exc

    articles: list[Article] = []
    for article_node in root.findall(".//PubmedArticle"):
        pmid = text_or_empty(article_node.find(".//MedlineCitation/PMID"))
        article = article_node.find(".//MedlineCitation/Article")
        if article is None or not pmid:
            continue

        articles.append(
            Article(
                pmid=pmid,
                title=collect_text(article.find("./ArticleTitle")),
                authors=parse_authors(article),
                journal=collect_text(article.find("./Journal/Title")),
                publication_year=parse_year(article),
                doi=parse_doi(article_node),
                abstract=parse_abstract(article),
                query=query,
            )
        )
    return articles


def parse_authors(article: ET.Element) -> list[str]:
    authors: list[str] = []
    for author in article.findall("./AuthorList/Author"):
        collective = text_or_empty(author.find("./CollectiveName"))
        if collective:
            authors.append(collective)
            continue
        last = text_or_empty(author.find("./LastName"))
        initials = text_or_empty(author.find("./Initials"))
        fore = text_or_empty(author.find("./ForeName"))
        given = initials or fore
        name = " ".join(part for part in [last, given] if part)
        if name:
            authors.append(name)
    return authors


def parse_year(article: ET.Element) -> str:
    for path in (
        "./Journal/JournalIssue/PubDate/Year",
        "./Journal/JournalIssue/PubDate/MedlineDate",
        "./ArticleDate/Year",
    ):
        value = text_or_empty(article.find(path))
        if value:
            return value[:4]
    return ""


def parse_doi(article_node: ET.Element) -> str:
    for node in article_node.findall(".//ArticleId"):
        if node.attrib.get("IdType", "").lower() == "doi":
            return text_or_empty(node)
    for node in article_node.findall(".//ELocationID"):
        if node.attrib.get("EIdType", "").lower() == "doi":
            return text_or_empty(node)
    return ""


def parse_abstract(article: ET.Element) -> str:
    parts = []
    for abstract_text in article.findall("./Abstract/AbstractText"):
        label = abstract_text.attrib.get("Label")
        text = collect_text(abstract_text)
        if not text:
            continue
        parts.append(f"{label}: {text}" if label else text)
    return "\n".join(parts)


def collect_text(node: Optional[ET.Element]) -> str:
    if node is None:
        return ""
    return " ".join("".join(node.itertext()).split())


def text_or_empty(node: Optional[ET.Element]) -> str:
    if node is None or node.text is None:
        return ""
    return node.text.strip()
