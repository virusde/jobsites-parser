# Jobsites Parser

An extensible, agent-based job vacancy scraper. Paste URLs into a plain-text input file, run one command, get structured Markdown files — one per vacancy, organized by date.

## Features

- **Plugin parser model** — adding a new job board is one file
- **LinkedIn** — job listings (`/jobs/`) and posts (`/posts/`, `/feed/`)
- **HeadHunter** — `hh.ru` vacancy pages
- Structured Markdown output with original section names preserved
- Success log and error log (with full tracebacks) written automatically
- Unicode-safe, slugified filenames with collision deduplication

## Requirements

- Python 3.10+
- [Playwright](https://playwright.dev/python/) + Chromium
- [BeautifulSoup4](https://pypi.org/project/beautifulsoup4/)

```bash
pip install playwright beautifulsoup4
python -m playwright install chromium
```

## Quick start

1. Add URLs to `input/vacancy_links.md` — one per line
2. Run:

```bash
python main.py
```

3. Find results in `output/YYYYMMDD/`

Processed URLs are automatically removed from the input file after each run.

## Input format

`input/vacancy_links.md` supports plain URLs and Markdown hyperlinks. Lines starting with `#` are skipped.

```
https://hh.ru/vacancy/134703512
https://www.linkedin.com/jobs/view/4413805918/
[Senior Python Dev](https://hh.ru/vacancy/999999999)
# this line is a comment
```

## Output

### File location

```
output/YYYYMMDD/{company-name}-{job-title}.md
```

### File format

```markdown
# Job Title

**Company:** Acme Corp  
**Source:** https://...

## О компании

Company intro paragraph...

## Responsibilities

- Item 1
- Item 2

## Requirements

...
```

LinkedIn posts render without section headers — the full post text is placed directly after the metadata.

### Logs

| File | Content |
|------|---------|
| `processed/parsed_links.md` | Table of successfully parsed URLs with timestamps and output paths |
| `errors/log.txt` | Failed URLs with parser name, error message, and full traceback |

Both files are created automatically on first run.

## Supported job boards

| Board | Domain | URL types |
|-------|--------|-----------|
| LinkedIn | `linkedin.com` | `/jobs/view/` — listings; `/posts/`, `/feed/` — posts |
| HeadHunter | `hh.ru` | `/vacancy/` — vacancy pages |

## Adding a new job board

**1.** Create `parsers/{boardname}.py`:

```python
from parsers.base import BaseParser, VacancyData

class MyBoardParser(BaseParser):
    def can_handle(self, url: str) -> bool:
        return "myboard.com" in url

    def parse(self, url: str) -> VacancyData:
        # scrape with Playwright, return VacancyData
        ...
```

**2.** Register it in `core/agent.py`:

```python
from parsers.myboard import MyBoardParser

PARSERS = [
    LinkedInParser(),
    HeadHunterParser(),
    MyBoardParser(),  # ← add here
]
```

## Project structure

```
main.py               # entry point
core/
  agent.py            # reads input, dispatches to parsers, writes logs
  output.py           # slugifies filenames, renders Markdown, writes files
parsers/
  base.py             # BaseParser ABC + VacancyData dataclass
  linkedin.py         # LinkedIn parser (job listings + posts)
  headhunter.py       # HeadHunter (hh.ru) parser
input/
  vacancy_links.md    # drop URLs here; cleared after each successful run
output/               # generated files, gitignored
processed/            # success log, gitignored
errors/               # error log, gitignored
```

## Notes

- All scraping uses **headless Chromium via Playwright** — no APIs, no authentication required for public pages.
- LinkedIn public pages currently load without login. Rate-limiting may eventually require passing session cookies.
- HeadHunter pages load fully on `domcontentloaded` with a short wait — no JavaScript-triggered "show more" needed.
