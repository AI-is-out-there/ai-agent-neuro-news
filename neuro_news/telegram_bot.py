"""Post paper summaries to a Telegram channel or chat."""

from __future__ import annotations

import html
import time

import requests

from neuro_news.pubmed_client import Paper

TELEGRAM_API = "https://api.telegram.org/bot{token}/{method}"
MAX_MESSAGE_LEN = 4096


class TelegramPublisher:
    def __init__(self, bot_token: str, chat_id: str, timeout: float = 30.0) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.timeout = timeout
        self.session = requests.Session()

    def send_paper(
        self,
        paper: Paper,
        *,
        main_idea: str,
        short_explanation: str,
    ) -> None:
        doi_line = ""
        if paper.doi:
            doi_url = f"https://doi.org/{paper.doi}"
            doi_line = f'\n<b>DOI:</b> <a href="{html.escape(doi_url)}">{html.escape(paper.doi)}</a>'

        pubmed_url = f"https://pubmed.ncbi.nlm.nih.gov/{paper.pmid}/"
        text = (
            f"🧠 <b>{html.escape(paper.title)}</b>\n\n"
            f"<b>Main idea:</b> {html.escape(main_idea)}\n\n"
            f"<b>Summary:</b> {html.escape(short_explanation)}\n\n"
            f"<b>Citation:</b> {html.escape(paper.citation())}"
            f"{doi_line}\n\n"
            f'<a href="{html.escape(pubmed_url)}">PubMed</a> · PMID {html.escape(paper.pmid)}'
        )
        if len(text) > MAX_MESSAGE_LEN:
            text = text[: MAX_MESSAGE_LEN - 20] + "\n…</b>"
        self._send_message(text)

    def _send_message(self, text: str) -> None:
        url = TELEGRAM_API.format(token=self.bot_token, method="sendMessage")
        resp = self.session.post(
            url,
            json={
                "chat_id": self.chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            },
            timeout=self.timeout,
        )
        if not resp.ok:
            raise RuntimeError(f"Telegram API error: {resp.status_code} {resp.text}")
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram API error: {data}")

    def send_text(self, text: str) -> None:
        self._send_message(html.escape(text))
