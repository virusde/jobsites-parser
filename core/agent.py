import traceback
from datetime import datetime
from pathlib import Path

from parsers.linkedin import LinkedInParser
from parsers.headhunter import HeadHunterParser
from core.output import write_vacancy

PARSERS = [
    LinkedInParser(),
    HeadHunterParser(),
]


def _get_parser(url: str):
    for p in PARSERS:
        if p.can_handle(url):
            return p
    return None


def _read_links(path: Path) -> list[str]:
    urls = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and "](" in line:
            line = line[line.index("](") + 2 : line.rindex(")")]
        urls.append(line)
    return urls


_TABLE_HEADER = "| Ссылка | Таймстемп | Путь к результату |\n|---|---|---|\n"


def _append_processed(url: str, out_path: Path) -> None:
    log = Path("processed/parsed_links.md")
    log.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    needs_header = not log.exists() or log.stat().st_size == 0
    with log.open("a", encoding="utf-8") as f:
        if needs_header:
            f.write(_TABLE_HEADER)
        f.write(f"| {url} | {ts} | {out_path} |\n")


def _append_error(url: str, parser_name: str, error: Exception) -> None:
    log = Path("errors/log.txt")
    log.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    tb = traceback.format_exc().strip()
    with log.open("a", encoding="utf-8") as f:
        f.write(
            f"[{ts}]\n"
            f"URL:    {url}\n"
            f"Parser: {parser_name}\n"
            f"Error:  {error}\n"
            f"Trace:\n{tb}\n"
            f"{'─' * 60}\n"
        )


def _remove_from_input(path: Path, processed_urls: set[str]) -> None:
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    remaining = []
    for line in lines:
        stripped = line.strip()
        # extract url from markdown link if needed
        url = stripped
        if url.startswith("[") and "](" in url:
            url = url[url.index("](") + 2 : url.rindex(")")]
        if url not in processed_urls:
            remaining.append(line)
    path.write_text("".join(remaining), encoding="utf-8")


def run(input_file: str = "input/vacancy_links.md"):
    links_path = Path(input_file)
    if not links_path.exists():
        print(f"Input file not found: {links_path}")
        return

    urls = _read_links(links_path)
    print(f"Found {len(urls)} URL(s)")

    done: set[str] = set()

    for url in urls:
        parser = _get_parser(url)
        if not parser:
            print(f"  [SKIP] No parser for: {url}")
            _append_error(url, "none", ValueError("No parser registered for this URL"))
            done.add(url)
            continue

        print(f"  [PARSE] {url}")
        try:
            data = parser.parse(url)
            out_path = write_vacancy(data)
            _append_processed(url, out_path)
            done.add(url)
            print(f"  [OK] Saved → {out_path}")
        except Exception as e:
            _append_error(url, type(parser).__name__, e)
            done.add(url)
            print(f"  [ERROR] {url}: {e}")

    _remove_from_input(links_path, done)


if __name__ == "__main__":
    run()
