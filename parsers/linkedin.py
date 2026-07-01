import re
from bs4 import BeautifulSoup, NavigableString, Tag
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

from parsers.base import BaseParser, VacancyData


class LinkedInParser(BaseParser):
    def can_handle(self, url: str) -> bool:
        return "linkedin.com" in url

    def parse(self, url: str) -> VacancyData:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                locale="en-US",
            )
            page = ctx.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=30000)

            try:
                page.wait_for_selector(".modal__dismiss", timeout=4000)
                page.click(".modal__dismiss")
            except PWTimeout:
                pass

            # expand truncated content (jobs and posts both may have "show more")
            for btn_sel in [
                "button.show-more-less-html__button--more",
                "button[aria-label*='more']",
                "button.attributed-text-segment-list__show-more-less-toggle",
            ]:
                try:
                    page.click(btn_sel, timeout=3000)
                    break
                except PWTimeout:
                    pass

            page.wait_for_timeout(1000)
            html = page.content()
            browser.close()

        return self._extract(url, html)

    # ------------------------------------------------------------------
    def _extract(self, url: str, html: str) -> VacancyData:
        if "/posts/" in url or "/feed/" in url:
            return self._extract_post(url, html)
        return self._extract_job(url, html)

    # ------------------------------------------------------------------
    def _extract_job(self, url: str, html: str) -> VacancyData:
        soup = BeautifulSoup(html, "html.parser")

        job_title = self._text(soup, [
            "h1.top-card-layout__title",
            "h1.topcard__title",
            ".job-details-jobs-unified-top-card__job-title h1",
            "h1",
        ])

        company_name = self._text(soup, [
            "a.topcard__org-name-link",
            ".job-details-jobs-unified-top-card__company-name a",
            ".job-details-jobs-unified-top-card__company-name",
        ])

        desc_el = self._find(soup, [
            ".show-more-less-html__markup",
            ".description__text",
            ".jobs-description-content__text",
            ".jobs-description__content",
        ])

        sections = self._parse_job_sections(desc_el) if desc_el else {}

        return VacancyData(
            url=url,
            job_title=job_title or "Unknown",
            company_name=company_name or "Unknown",
            sections=sections,
        )

    # ------------------------------------------------------------------
    def _extract_post(self, url: str, html: str) -> VacancyData:
        soup = BeautifulSoup(html, "html.parser")

        author = self._text(soup, [
            'a[data-tracking-control-name="public_post_feed-actor-name"]',
            ".base-main-card__title",
        ])

        subtitle = self._text(soup, [
            ".base-main-card__subtitle",
            ".top-card-layout__first-subline",
            ".actor-description",
        ])

        post_el = soup.select_one(".attributed-text-segment-list__content")
        raw_text = post_el.get_text("\n", strip=True) if post_el else ""
        post_body = self._format_post_body(raw_text)

        job_title = self._first_meaningful_line(raw_text)

        company = (
            self._company_from_subtitle(subtitle)
            or self._company_from_title(job_title)
            or "Unknown"
        )

        return VacancyData(
            url=url,
            job_title=job_title or "Post",
            company_name=company,
            body=post_body or None,
        )

    # ------------------------------------------------------------------
    def _format_post_body(self, text: str) -> str:
        """Ensure blank lines between every non-empty line for correct Markdown rendering."""
        lines = [l.rstrip() for l in text.splitlines()]
        result: list[str] = []
        for line in lines:
            if line and result and result[-1]:
                result.append("")
            result.append(line)
        return "\n".join(result)

    def _company_from_subtitle(self, subtitle: str | None) -> str | None:
        if not subtitle:
            return None
        for sep in (" at ", " | ", " — ", " - ", ", "):
            if sep in subtitle:
                return subtitle.split(sep, 1)[1].strip()
        return None

    def _company_from_title(self, title: str | None) -> str | None:
        if not title:
            return None
        m = re.search(r"(?<!\w)в\s+(\S+(?:\s+\S+)?)$", title)
        if m:
            return m.group(1).strip()
        m = re.search(r"\bat\s+(.+)$", title, re.IGNORECASE)
        if m:
            return m.group(1).strip()
        return None

    # ------------------------------------------------------------------
    def _first_meaningful_line(self, text: str) -> str:
        emoji_re = re.compile(
            "[\U00010000-\U0010ffff"
            "\U0001F600-\U0001F64F"
            "\U0001F300-\U0001F5FF"
            "\U0001F680-\U0001F6FF"
            "\U0001F1E0-\U0001F1FF"
            "]+",
            flags=re.UNICODE,
        )
        for line in text.splitlines():
            clean = emoji_re.sub("", line).strip()
            if len(clean) > 5:
                return clean[:120]
        return ""

    # ------------------------------------------------------------------
    def _find(self, soup: BeautifulSoup, selectors: list[str]):
        for sel in selectors:
            el = soup.select_one(sel)
            if el:
                return el
        return None

    def _text(self, soup: BeautifulSoup, selectors: list[str]) -> str | None:
        el = self._find(soup, selectors)
        return el.get_text(strip=True) if el else None

    # ------------------------------------------------------------------
    def _parse_job_sections(self, container: Tag) -> dict:
        """
        LinkedIn job description: flat sequence inside .show-more-less-html__markup.
        Section headers = <strong> tags that contain a <br/> child.
        Paragraphs separated by <br/><br/>. Lists via <ul>/<ol>.
        """
        sections: dict[str, list[str]] = {}
        current_header = ""
        sections[current_header] = []

        para_buf: list[str] = []
        prev_was_br = False

        def flush_para():
            text = " ".join(para_buf).strip()
            para_buf.clear()
            if text:
                sections[current_header].append(text)

        for node in container.children:
            if isinstance(node, NavigableString):
                text = str(node).strip()
                if text:
                    para_buf.append(text)
                    prev_was_br = False
                continue

            if not isinstance(node, Tag):
                continue

            tag = node.name.lower()

            if tag == "br":
                if prev_was_br:
                    flush_para()
                prev_was_br = True
                continue

            prev_was_br = False

            if tag in ("h1", "h2", "h3", "h4"):
                flush_para()
                current_header = node.get_text(strip=True)
                sections.setdefault(current_header, [])
                continue

            if tag == "strong" and node.find("br"):
                flush_para()
                current_header = node.get_text(" ", strip=True)
                sections.setdefault(current_header, [])
                continue

            if tag in ("ul", "ol"):
                flush_para()
                items = [
                    f"- {li.get_text(' ', strip=True)}"
                    for li in node.find_all("li", recursive=False)
                ]
                if items:
                    sections[current_header].append("\n".join(items))
                continue

            if tag == "p":
                flush_para()
                text = node.get_text(" ", strip=True)
                if text:
                    sections[current_header].append(text)
                continue

            text = node.get_text(" ", strip=True)
            if text:
                para_buf.append(text)

        flush_para()

        if "" in sections and not sections[""]:
            del sections[""]

        return {
            h: "\n\n".join(lines)
            for h, lines in sections.items()
            if any(l.strip() for l in lines)
        }
