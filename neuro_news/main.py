"""CLI: fetch recent neuro/brain papers from PubMed and post to Telegram."""

from __future__ import annotations

import argparse
import sys
import time

import requests

from neuro_news.config import Settings
from neuro_news.pubmed_client import PubMedClient
from neuro_news.state import load_published, save_published
from neuro_news.summarizer import summarize_paper
from neuro_news.telegram_bot import TelegramPublisher


def run(*, dry_run: bool = False) -> int:
    settings = Settings.from_env(require_telegram=not dry_run)
    client = PubMedClient(email=settings.ncbi_email)
    publisher = TelegramPublisher(
        settings.telegram_bot_token,
        settings.telegram_chat_id,
    )

    published = load_published(settings.state_file)
    pmids = client.search_recent(
        days_back=settings.pubmed_days_back,
        max_results=settings.pubmed_max_results,
    )
    new_pmids = [p for p in pmids if p not in published]
    if not new_pmids:
        print("No new papers to publish.")
        return 0

    papers = client.fetch_papers(new_pmids)
    posted = 0

    for paper in papers:
        if paper.pmid in published:
            continue
        if not paper.abstract.strip():
            print(f"Skipping PMID {paper.pmid} (no abstract)")
            continue

        main_idea, short_explanation = summarize_paper(
            paper,
            openai_api_key=settings.openai_api_key,
            openai_model=settings.openai_model,
        )

        if dry_run:
            print(f"\n--- PMID {paper.pmid} ---")
            print(f"Title: {paper.title}")
            print(f"Main idea: {main_idea}")
            print(f"Summary: {short_explanation}")
            print(f"DOI: {paper.doi}")
            print(f"Citation: {paper.citation()}")
        else:
            publisher.send_paper(
                paper,
                main_idea=main_idea,
                short_explanation=short_explanation,
            )
            published.add(paper.pmid)
            save_published(settings.state_file, published)
            posted += 1
            time.sleep(1.0)

    if dry_run:
        print(f"\nDry run: would publish {len(papers)} paper(s).")
    else:
        print(f"Published {posted} paper(s) to Telegram.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Publish recent neuroscience papers from PubMed to Telegram"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print summaries without sending to Telegram",
    )
    args = parser.parse_args()
    try:
        raise SystemExit(run(dry_run=args.dry_run))
    except ValueError as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        raise SystemExit(1) from e
    except requests.HTTPError as e:
        print(f"HTTP error: {e}", file=sys.stderr)
        raise SystemExit(1) from e


if __name__ == "__main__":
    main()
