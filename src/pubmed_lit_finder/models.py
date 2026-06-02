from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class SearchSettings:
    query: str
    max_results: int = 100
    start_year: Optional[int] = None
    end_year: Optional[int] = None
    email: str = ""
    tool: str = "pubmed_literature_finder"
    api_key: str = ""


@dataclass
class Article:
    pmid: str
    title: str = ""
    authors: list[str] = field(default_factory=list)
    journal: str = ""
    publication_year: str = ""
    doi: str = ""
    abstract: str = ""
    query: str = ""

    @property
    def pubmed_url(self) -> str:
        return f"https://pubmed.ncbi.nlm.nih.gov/{self.pmid}/" if self.pmid else ""

    def as_row(self) -> dict[str, str]:
        return {
            "PMID": self.pmid,
            "Title": self.title,
            "Authors": "; ".join(self.authors),
            "Journal": self.journal,
            "Year": self.publication_year,
            "DOI": self.doi,
            "Abstract": self.abstract,
            "Query": self.query,
            "PubMed Link": self.pubmed_url,
        }
