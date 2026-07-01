import re
from datetime import date
from pathlib import Path

from parsers.base import VacancyData


def _slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"-{2,}", "-", text)
    return text[:60].strip("-")


def _unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    stem, suffix = path.stem, path.suffix
    for i in range(2, 100):
        candidate = path.with_name(f"{stem}-{i}{suffix}")
        if not candidate.exists():
            return candidate
    return path


def build_markdown(data: VacancyData) -> str:
    lines = [
        f"# {data.job_title}",
        "",
        f"**Company:** {data.company_name}  ",
        f"**Source:** {data.url}",
        "",
    ]

    if data.company_description:
        lines += ["## О компании", "", data.company_description, ""]

    if data.body:
        lines += ["", data.body, ""]

    for header, content in data.sections.items():
        lines += [f"## {header}", "", content, ""]

    return "\n".join(lines)


def write_vacancy(data: VacancyData, base_dir: Path = Path("output")) -> Path:
    today = date.today().strftime("%Y%m%d")
    folder = base_dir / today
    folder.mkdir(parents=True, exist_ok=True)

    company_slug = _slugify(data.company_name)
    title_slug = _slugify(data.job_title)
    filename = f"{company_slug}-{title_slug}.md"
    path = _unique_path(folder / filename)

    path.write_text(build_markdown(data), encoding="utf-8")
    return path
