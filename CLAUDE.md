# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project purpose

Agent-based job vacancy parser. Reads URLs from `/input/vacancy_links.md`, fetches each job posting, and saves structured content as Markdown files under `/output/{YYYYMMDD}/{company-name}-{vacancy-title}.md`.

## How to run

```bash
python main.py
```

Reads `input/vacancy_links.md`, dispatches each URL to the matching parser, writes output files. After each run, processed URLs are removed from the input file.

## Input format

`input/vacancy_links.md` — one URL per line. Lines starting with `#` are skipped. Markdown hyperlinks `[text](url)` are also supported.

## Output format

`output/YYYYMMDD/{company-name}-{vacancy-title}.md` — one file per vacancy, grouped by run date.

Each output file contains: job title, company name, source URL. Job listings have description sections as `##` headers. LinkedIn posts have the full post body rendered directly (no section header) with blank lines between every paragraph/bullet for correct Markdown rendering.

## Architecture

Parser plugin model: each job board is a separate module implementing `BaseParser` from `parsers/base.py`. The core agent reads the input file, finds the right parser by URL domain, and writes output via `core/output.py`.

```
main.py               # entry point
core/
  agent.py            # reads input, dispatches to parsers, calls output writer
  output.py           # slugifies filenames, renders markdown, writes files
parsers/
  base.py             # BaseParser ABC + VacancyData dataclass
  linkedin.py         # linkedin.com parser
input/
  vacancy_links.md    # one URL per line; processed URLs are removed after each run
processed/
  parsed_links.md     # log of successfully parsed URLs with timestamp and output path
errors/
  log.txt             # structured log of failed/skipped URLs with reason and traceback
output/               # generated, gitignore this
```

### Adding a new job board

1. Create `parsers/{boardname}.py` with a class implementing `BaseParser.can_handle()` and `BaseParser.parse()`.
2. Import and add it to the `PARSERS` list in `core/agent.py`.

## Supported job boards

| Board | Domain | Module |
|-------|--------|--------|
| LinkedIn | linkedin.com | `parsers/linkedin.py` |
| HeadHunter | hh.ru | `parsers/headhunter.py` |

## Key constraints

- All job boards use **HTML scraping via Playwright**, not APIs, unless explicitly instructed otherwise.
- **LinkedIn** handles two URL types, detected by path:
  - `/jobs/` → `_extract_job()`: sections from `div.show-more-less-html__markup`; headers are `<strong>` tags containing a `<br/>` child (not `<h2>`); paragraphs separated by `<br/><br/>`.
  - `/posts/` or `/feed/` → `_extract_post()`: author from `a[data-tracking-control-name="public_post_feed-actor-name"]`; full text from `.attributed-text-segment-list__content`; first meaningful non-emoji line becomes the job title. Company extracted from: (1) author subtitle (`.base-main-card__subtitle`) splitting on " at "/" | "/" — "; (2) title heuristic matching "в CompanyName" or "at Company" at end; (3) fallback: author name. Post body stored in `VacancyData.body` and rendered without a section header; each line separated by a blank line for proper Markdown paragraph breaks.
- Public LinkedIn pages load without login in headless Chromium currently; may need session cookies if rate-limited.
- **HeadHunter** (`hh.ru`): selectors — `[data-qa="vacancy-title"]` (h1), `[data-qa="vacancy-company-name"]` (a), `[data-qa="vacancy-description"]` (div). Description structure: `<h2>` = section headers; `<p>` = paragraphs (with `<strong>` rendered as `**bold**`); `<ul>/<ol>/<li>` = lists. Pre-header content (company intro paragraph) goes into `VacancyData.company_description` and renders under `## О компании`. Loads fully on `domcontentloaded` + 2s wait without any button clicks.
- Output filenames are slugified (lowercase, hyphens, Unicode-safe) and deduplicated with a numeric suffix on collision.
- `/output/` should be in `.gitignore`.

## Dependencies

- `playwright` + Chromium (`python -m playwright install chromium`)
- `beautifulsoup4`
