import re
from bs4 import BeautifulSoup, Tag, NavigableString
from playwright.sync_api import sync_playwright

from parsers.base import BaseParser, VacancyData


class HeadHunterParser(BaseParser):
    def can_handle(self, url: str) -> bool:
        return "hh.ru" in url

    def parse(self, url: str) -> VacancyData:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                locale="ru-RU",
            )
            page = ctx.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(2000)
            html = page.content()
            browser.close()

        return self._extract(url, html)

    def _extract(self, url: str, html: str) -> VacancyData:
        soup = BeautifulSoup(html, "html.parser")

        title_el = soup.select_one('[data-qa="vacancy-title"]')
        job_title = title_el.get_text(strip=True) if title_el else "Unknown"

        company_el = soup.select_one('[data-qa="vacancy-company-name"]')
        company_name = company_el.get_text(strip=True) if company_el else "Unknown"

        desc_el = soup.select_one('[data-qa="vacancy-description"]')
        intro, sections = self._parse_description(desc_el) if desc_el else ("", {})

        return VacancyData(
            url=url,
            job_title=job_title,
            company_name=company_name,
            company_description=intro or None,
            sections=sections,
        )

    def _parse_description(self, container: Tag) -> tuple[str, dict]:
        blocks: dict[str, list[str]] = {"": []}
        current = ""

        for node in container.children:
            if not isinstance(node, Tag):
                continue

            tag = node.name.lower()

            if tag == "h2":
                current = self._clean(node.get_text(" "))
                blocks.setdefault(current, [])

            elif tag == "p":
                text = self._render_p(node)
                if text:
                    blocks[current].append(text)

            elif tag in ("ul", "ol"):
                items = [
                    f"- {self._clean(li.get_text(' '))}"
                    for li in node.find_all("li", recursive=False)
                    if self._clean(li.get_text(" "))
                ]
                if items:
                    blocks[current].append("\n".join(items))

        intro = "\n\n".join(blocks.pop("", []))
        sections = {
            h: "\n\n".join(bs)
            for h, bs in blocks.items()
            if any(b.strip() for b in bs)
        }
        return intro, sections

    def _render_p(self, p_tag: Tag) -> str:
        parts = []
        for child in p_tag.children:
            if isinstance(child, NavigableString):
                t = str(child).strip()
                if t:
                    parts.append(t)
            elif isinstance(child, Tag):
                t = self._clean(child.get_text(" "))
                if t:
                    parts.append(f"**{t}**" if child.name == "strong" else t)
        return self._clean(" ".join(parts))

    @staticmethod
    def _clean(text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()
