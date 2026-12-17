"""Splitting resume text into sections such as Experience or Skills."""

from __future__ import annotations

import re

SectionMap = dict[str, str]

_SECTION_PATTERNS = {
    "experience": (
        r"(?:(?:work|working|professional|relevant|industry|industrial|job"
        r"|employment|internship|career|practical|technical|teaching"
        r"|research|leadership|previous|past|other|additional|selected)\s+)*"
        r"(?:experiences?|employment|internships?|work history"
        r"|employment history|career history|history of employment)"
        r"(?:\s+(?:and|/)\s+[a-z ]+|\s+(?:details|summary|history))?"
    ),
    "education": (
        r"education(?:al)?(?:\s+(?:background|qualifications?|details"
        r"|history))?(?:\s+and\s+[a-z ]+)?"
        r"|academics?(?:\s+(?:background|qualifications?|details|history"
        r"|profile))?|qualifications?"
    ),
    "skills": (
        r"(?:(?:technical|key|core|professional|soft|design|computer|it"
        r"|relevant|other|additional)\s+)*"
        r"(?:skills?|competenc(?:y|ies)|skill set|skillset|tech stack)"
        r"(?:\s+and\s+[a-z ]+|\s+summary)?"
        r"|tools(?:\s+and\s+[a-z ]+)?|technologies|areas of expertise"
        r"|expertise"
    ),
    "projects": (
        r"(?:(?:personal|academic|key|major|selected|side|college|recent"
        r"|freelance|design)\s+)*projects?(?:\s+(?:work|details))?"
    ),
    "summary": (
        r"(?:(?:professional|career|executive|personal)\s+)?"
        r"(?:summary|profile|objective)|about(?:\s+me)?"
    ),
    "certifications": (
        r"(?:professional\s+)?(?:certifications?|certificates?|courses"
        r"|training|trainings|licenses?)(?:\s+and\s+[a-z ]+)?"
    ),
    "achievements": (
        r"(?:key\s+)?(?:achievements?|awards?|honou?rs|accomplishments?)"
        r"(?:\s+and\s+[a-z ]+)?"
    ),
    "volunteering": (
        r"volunteer(?:ing)?(?:\s+(?:work|experience))?"
        r"|(?:extra[- ]?curricular|co-curricular)(?:\s+activities)?"
        r"|activities|positions? of responsibility"
    ),
    "publications": r"publications?",
    "languages": r"languages?(?:\s+known)?",
    "interests": r"(?:hobbies|interests)(?:\s+and\s+[a-z ]+)?",
    "references": r"references?",
    "personal_details": r"personal\s+(?:details|information)|declaration",
}


class SectionSplitter:
    """Groups resume lines under the headings they appear below."""

    def __init__(self) -> None:
        self._patterns = {
            name: re.compile(pattern)
            for name, pattern in _SECTION_PATTERNS.items()
        }

    def section_for(self, line: str) -> str | None:
        """Return the section a heading starts, or None for normal text."""
        heading = re.sub(r"\([^)]*\)", "", line).lower().replace("&", " and ")
        heading = " ".join(heading.strip(" \t#*_:-–—•|=").split())
        if not heading or len(heading.split()) > 6:
            return None
        for name, pattern in self._patterns.items():
            if pattern.fullmatch(heading):
                return name
        return None

    def split(self, text: str) -> SectionMap:
        """Return the text found under each heading."""
        sections: dict[str, list[str]] = {"header": []}
        current = "header"
        colon_headings = False  # does this resume write "Experience:"?
        for line in text.splitlines():
            matched = self.section_for(line)
            has_colon = line.rstrip().endswith(":")
            if current == "experience" and has_colon and not colon_headings:
                matched = None  # "Key Achievements:" inside a job entry
            if matched:
                current = matched
                colon_headings = has_colon
                sections.setdefault(current, [])
            else:
                sections[current].append(line)
        return {name: "\n".join(lines) for name, lines in sections.items()}
