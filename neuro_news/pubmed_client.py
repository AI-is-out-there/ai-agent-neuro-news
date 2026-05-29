"""PubMed E-utilities client for recent neuroscience / brain papers."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Iterable

import requests

EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

# Recent human neuroscience / brain research (adjust in code if needed)
DEFAULT_QUERY = (
    '("Brain"[MeSH Terms] OR brain[Title] OR neuroscience[MeSH Terms] '
    'OR "Neurosciences"[MeSH Terms] OR neuroimaging[Title/Abstract] '
    'OR "Brain Diseases"[MeSH Terms] OR "Nervous System Diseases"[MeSH Terms]) '
    'AND (humans[MeSH Terms] OR humans[Filter]) '
    'AND english[Language]'
)


@dataclass
class Paper:
    pmid: str
    title: str
    abstract: str
    authors: list[str]
    journal: str
    year: str
    volume: str
    issue: str
    pages: str
    doi: str | None

    def citation(self) -> str:
        author_part = "Unknown"
        if self.authors:
            if len(self.authors) == 1:
                author_part = self.authors[0]
            elif len(self.authors) == 2:
                author_part = f"{self.authors[0]} & {self.authors[1]}"
            else:
                author_part = f"{self.authors[0]} et al."

        journal_bits = [self.journal] if self.journal else []
        if self.year:
            journal_bits.append(self.year)
        vol_issue = ""
        if self.volume:
            vol_issue = self.volume
            if self.issue:
                vol_issue += f"({self.issue})"
        if self.pages:
            vol_issue += f":{self.pages}" if vol_issue else self.pages
        if vol_issue:
            journal_bits.append(vol_issue)

        title = self.title.rstrip(".")
        cite = f"{author_part}. {title}"
        if journal_bits:
            cite += ". " + ". ".join(journal_bits)
        if self.doi:
            cite += f". doi:{self.doi}"
        return cite


class PubMedClient:
    def __init__(self, email: str, timeout: float = 30.0) -> None:
        self.email = email
        self.timeout = timeout
        self.session = requests.Session()

    def search_recent(
        self,
        *,
        days_back: int = 7,
        max_results: int = 10,
        query: str = DEFAULT_QUERY,
    ) -> list[str]:
        params = {
            "db": "pubmed",
            "term": query,
            "retmax": max_results,
            "sort": "date",
            "reldate": days_back,
            "datetype": "pdat",
            "retmode": "json",
            "email": self.email,
        }
        resp = self.session.get(
            f"{EUTILS_BASE}/esearch.fcgi", params=params, timeout=self.timeout
        )
        resp.raise_for_status()
        data = resp.json()
        id_list = data.get("esearchresult", {}).get("idlist", [])
        return [str(pmid) for pmid in id_list]

    def fetch_papers(self, pmids: Iterable[str]) -> list[Paper]:
        pmid_list = list(pmids)
        if not pmid_list:
            return []

        params = {
            "db": "pubmed",
            "id": ",".join(pmid_list),
            "retmode": "xml",
            "email": self.email,
        }
        resp = self.session.get(
            f"{EUTILS_BASE}/efetch.fcgi", params=params, timeout=self.timeout
        )
        resp.raise_for_status()
        return _parse_pubmed_xml(resp.text)


def _parse_pubmed_xml(xml_text: str) -> list[Paper]:
    root = ET.fromstring(xml_text)
    papers: list[Paper] = []

    for article_el in root.findall(".//PubmedArticle"):
        medline = article_el.find("MedlineCitation")
        if medline is None:
            continue

        pmid_el = medline.find("PMID")
        pmid = pmid_el.text.strip() if pmid_el is not None and pmid_el.text else ""

        article = medline.find("Article")
        if article is None:
            continue

        title_el = article.find("ArticleTitle")
        title = _element_text(title_el) or "Untitled"

        abstract = _parse_abstract(article.find("Abstract"))
        authors = _parse_authors(article.find("AuthorList"))
        journal, year, volume, issue, pages = _parse_journal(article.find("Journal"))
        doi = _parse_doi(article_el)

        papers.append(
            Paper(
                pmid=pmid,
                title=title,
                abstract=abstract,
                authors=authors,
                journal=journal,
                year=year,
                volume=volume,
                issue=issue,
                pages=pages,
                doi=doi,
            )
        )

    return papers


def _element_text(el: ET.Element | None) -> str:
    if el is None:
        return ""
    parts: list[str] = []
    if el.text:
        parts.append(el.text.strip())
    for child in el:
        if child.text:
            parts.append(child.text.strip())
        if child.tail:
            parts.append(child.tail.strip())
    return " ".join(p for p in parts if p)


def _parse_abstract(abstract_el: ET.Element | None) -> str:
    if abstract_el is None:
        return ""

    structured = abstract_el.findall("AbstractText")
    if not structured:
        return _element_text(abstract_el)

    sections: list[str] = []
    for section in structured:
        label = section.get("Label") or section.get("NlmCategory") or ""
        text = _element_text(section)
        if not text:
            continue
        if label:
            sections.append(f"{label}: {text}")
        else:
            sections.append(text)
    return "\n\n".join(sections)


def _parse_authors(author_list_el: ET.Element | None) -> list[str]:
    if author_list_el is None:
        return []

    names: list[str] = []
    for author in author_list_el.findall("Author"):
        collective = author.find("CollectiveName")
        if collective is not None and collective.text:
            names.append(collective.text.strip())
            continue
        last = author.find("LastName")
        fore = author.find("ForeName") or author.find("Initials")
        if last is not None and last.text:
            if fore is not None and fore.text:
                names.append(f"{last.text.strip()} {fore.text.strip()}")
            else:
                names.append(last.text.strip())
    return names


def _parse_journal(journal_el: ET.Element | None) -> tuple[str, str, str, str, str]:
    if journal_el is None:
        return "", "", "", "", ""

    title_el = journal_el.find("Title")
    journal_title = title_el.text.strip() if title_el is not None and title_el.text else ""

    year = ""
    volume = ""
    issue = ""
    pages = ""

    issue_el = journal_el.find("JournalIssue")
    if issue_el is not None:
        pub_date = issue_el.find("PubDate")
        if pub_date is not None:
            year_el = pub_date.find("Year")
            if year_el is not None and year_el.text:
                year = year_el.text.strip()
            else:
                medline = pub_date.find("MedlineDate")
                if medline is not None and medline.text:
                    year = medline.text.strip()[:4]

        vol_el = issue_el.find("Volume")
        if vol_el is not None and vol_el.text:
            volume = vol_el.text.strip()
        iss_el = issue_el.find("Issue")
        if iss_el is not None and iss_el.text:
            issue = iss_el.text.strip()

    pagination = journal_el.find("Pagination")
    if pagination is not None:
        medline_pgn = pagination.find("MedlinePgn")
        if medline_pgn is not None and medline_pgn.text:
            pages = medline_pgn.text.strip()

    return journal_title, year, volume, issue, pages


def _parse_doi(article_el: ET.Element) -> str | None:
    for article_id in article_el.findall(".//ArticleId"):
        if article_id.get("IdType") == "doi" and article_id.text:
            return article_id.text.strip()
    return None
