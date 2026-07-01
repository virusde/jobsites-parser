from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class VacancyData:
    url: str
    job_title: str
    company_name: str
    company_description: Optional[str] = None
    body: Optional[str] = None  # free-form post body, rendered without a section header
    sections: dict = field(default_factory=dict)  # {original_header: markdown_content}


class BaseParser(ABC):
    @abstractmethod
    def can_handle(self, url: str) -> bool:
        pass

    @abstractmethod
    def parse(self, url: str) -> VacancyData:
        pass
