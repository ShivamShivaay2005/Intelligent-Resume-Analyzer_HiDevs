"""Resume parsing: read a file, then pull out name, email, phone, skills,
experience and education."""

import math
import re
import unicodedata
import zipfile
from datetime import date
from html import unescape
from pathlib import Path

from .errors import ResumeReadError
from .skills_db import ALIAS_TO_SKILL, AMBIGUOUS_WORDS, normalize_skill

SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx"}

# --------------------------------------------------------------------------
# Step 1: reading files
# --------------------------------------------------------------------------


def _read_pdf(path):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ResumeReadError(
            "Reading PDF files needs the 'pypdf' package. "
            "Run: pip install pypdf"
        ) from exc
    try:
        reader = PdfReader(str(path))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as exc:  # pypdf raises many different error types
        raise ResumeReadError(
            f"Could not read PDF '{path.name}': {exc}"
        ) from exc


def _read_docx(path):
    try:
        with zipfile.ZipFile(path) as archive:
            xml = archive.read("word/document.xml").decode(
                "utf-8", errors="ignore"
            )
    except (zipfile.BadZipFile, KeyError, OSError) as exc:
        raise ResumeReadError(
            f"'{path.name}' is not a valid .docx file."
        ) from exc
    xml = re.sub(r"</w:p>|<w:br\s*/>", "\n", xml)  # line ends -> new line
    xml = re.sub(r"<w:tab\s*/>", "\t", xml)
    return unescape(re.sub(r"<[^>]+>", "", xml))  # drop all other tags


def _read_plain_text(path):
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ResumeReadError(f"Could not read '{path.name}': {exc}") from exc
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="ignore")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:  # older Windows text files
        return data.decode("cp1252", errors="ignore")


def read_resume_text(path):
    """Return the plain text of a resume file (.txt, .md, .pdf or .docx)."""
    path = Path(path)
    if not path.exists():
        raise ResumeReadError(f"File not found: {path}")
    if not path.is_file():
        raise ResumeReadError(f"Not a file: {path}")

    extension = path.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ResumeReadError(
            f"Unsupported file type '{extension}' for '{path.name}'. "
            f"Use one of: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    if extension == ".pdf":
        text = _read_pdf(path)
    elif extension == ".docx":
        text = _read_docx(path)
    else:
        text = _read_plain_text(path)

    if not text.strip():
        raise ResumeReadError(
            f"'{path.name}' is empty (or has no readable text)."
        )
    return text


# --------------------------------------------------------------------------
# Step 2: splitting into sections
# --------------------------------------------------------------------------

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
_SECTION_RES = {
    name: re.compile(pattern) for name, pattern in _SECTION_PATTERNS.items()
}


def _section_for(line):
    """Return the section a heading line starts, or None for normal text."""
    heading = re.sub(r"\([^)]*\)", "", line).lower().replace("&", " and ")
    heading = " ".join(heading.strip(" \t#*_:-–—•|=").split())
    if not heading or len(heading.split()) > 6:
        return None
    for name, pattern in _SECTION_RES.items():
        if pattern.fullmatch(heading):
            return name
    return None


def split_sections(text):
    """Group resume lines under headings like EXPERIENCE or EDUCATION."""
    sections = {"header": []}
    current = "header"
    colon_headings = False  # does this resume write "Experience:"?
    for line in text.splitlines():
        matched = _section_for(line)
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


# --------------------------------------------------------------------------
# Step 3a: contact details
# --------------------------------------------------------------------------

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)\+?\(?\d[\d \t().-]{8,}\d")
YEAR_RANGE_RE = re.compile(r"(?:19|20)\d{2}\s*-\s*(?:19|20)\d{2}")


def extract_email(text):
    """Return the first email address in lower case, or None."""
    match = EMAIL_RE.search(text)
    return match.group(0).lower() if match else None


def extract_phone(text):
    """Return the first phone number, or None."""
    for match in PHONE_RE.finditer(text):
        digits = re.sub(r"\D", "", match.group(0))
        if YEAR_RANGE_RE.search(match.group(0)):
            continue
        if 10 <= len(digits) <= 13:
            return match.group(0).strip()
    return None


# Words that show a line is a heading, job title, place or employer.
NOT_A_NAME_WORDS = set(
    "resume curriculum vitae cv biodata profile summary objective contact "
    "email phone mobile address experience education skills details portfolio "
    "linkedin github "
    "engineer engineering developer development designer design manager "
    "management analyst analytics scientist science architect consultant "
    "specialist executive officer assistant associate intern trainee student "
    "graduate undergraduate fresher lead head director administrator admin "
    "accountant teacher professor lecturer tester programmer coder writer "
    "editor marketer marketing recruiter coordinator supervisor technician "
    "nurse freelancer freelance founder strategist artist illustrator "
    "photographer professional expert senior junior software web data full "
    "stack frontend backend product project business sales "
    "university college institute school academy technologies solutions "
    "services limited ltd pvt inc llp company studio "
    "india delhi mumbai bengaluru bangalore hyderabad chennai kolkata pune "
    "bhopal indore jaipur lucknow chandigarh punjab gujarat maharashtra "
    "karnataka kerala bihar patna noida gurgaon gurugram ahmedabad nagar "
    "road street usa uk canada australia london york singapore dubai "
    "pradesh tamil nadu bengal".split()
)
CREDENTIALS = set(
    "mba phd md pmp cpa ca cfa mca bca msc bsc btech mtech bdes mdes".split()
)
_NAME_LABEL_RE = re.compile(
    r"^\s*(?:full\s+name|candidate\s+name|name)\s*[:\-–]\s*", re.IGNORECASE
)
_NAME_SPLIT_RE = re.compile(r"[|•·,;:\t]|\s[-–—/]\s|\s{3,}")


def _is_name_word(word):
    """True when a word has only letters (any language) and . ' or -."""
    return any(ch.isalpha() for ch in word) and all(
        ch in ".'’-" or unicodedata.category(ch)[0] in "LM" for ch in word
    )


def _tidy_word(word):
    """PRIYA -> Priya and O'BRIEN -> O'Brien; mixed case is kept."""
    if word.isupper() or word.islower():
        return re.sub(r"[^\W\d_]+", lambda m: m.group(0).capitalize(), word)
    return word


def _name_candidates(text, email):
    """Yield (name, matches_email) for each possible name near the top."""
    local = (email or "").split("@")[0]
    lines = [line for line in text.splitlines() if line.strip()][:8]
    for line in lines:
        if _section_for(line):
            break
        labelled = bool(_NAME_LABEL_RE.match(line))
        for piece in _NAME_SPLIT_RE.split(_NAME_LABEL_RE.sub("", line)):
            words = piece.strip(" #*_").split()
            while words and words[-1].lower().replace(".", "") in CREDENTIALS:
                words.pop()
            if not 1 <= len(words) <= 4 or not all(map(_is_name_word, words)):
                continue
            lowered = [word.lower().strip(".") for word in words]
            full_match = len(words) > 1 and all(w in local for w in lowered)
            if NOT_A_NAME_WORDS.intersection(lowered) and not full_match:
                continue
            if " ".join(lowered) in ALIAS_TO_SKILL:
                continue
            in_email = any(len(w) >= 3 and w in local for w in lowered)
            lower_case = any(word.islower() for word in words)
            if not (in_email or labelled) and (len(words) < 2 or lower_case):
                continue
            yield " ".join(map(_tidy_word, words)), in_email


def extract_name(text, email=None):
    """Find the name near the top, preferring one that fits the email."""
    candidates = list(_name_candidates(text, email))
    for name, in_email in candidates:
        if in_email:
            return name
    if candidates:
        return candidates[0][0]
    if email:  # fallback: priya.sharma@x.com -> "Priya Sharma"
        local = re.split(r"[\W\d_]+", email.split("@")[0])
        return " ".join(part.capitalize() for part in local if part) or None
    return None


# --------------------------------------------------------------------------
# Step 3b: skills
# --------------------------------------------------------------------------

_SKILL_LINE_RE = re.compile(
    r"^\W*(?:[\w&/ ]+\s)?(?:skills?|tools|technologies|languages|frameworks"
    r"|tech stack|software)\s*:\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)


def _skill_pattern(words, flags=re.IGNORECASE):
    """Whole-word pattern; spaces and hyphens are interchangeable."""
    body = r"[\s-]+".join(
        re.escape(part) for part in re.split(r"[\s-]+", words)
    )
    return re.compile(rf"(?<![\w+#.]){body}(?![\w+#])", flags)


def _build_alias_patterns():
    patterns = {}
    for alias, skill in ALIAS_TO_SKILL.items():
        if alias not in AMBIGUOUS_WORDS:
            patterns.setdefault(skill, []).append(_skill_pattern(alias))
            continue
        for form in AMBIGUOUS_WORDS[alias]:
            # "Excel at", "Rest of" and "React to" are ordinary English.
            pattern = _skill_pattern(form, 0).pattern
            patterns.setdefault(skill, []).append(
                re.compile(pattern + r"(?!\s+(?:at|of|to|in)\b)")
            )
    return patterns


_ALIAS_PATTERNS = _build_alias_patterns()


def _listed_items(text):
    """Separate entries from the skills section and 'Skills: ...' lines."""
    sections = split_sections(text)
    blocks = [sections.get("skills", ""), sections.get("languages", "")]
    blocks += _SKILL_LINE_RE.findall(text)
    items = set()
    for line in "\n".join(blocks).splitlines():
        line = line.split(":", 1)[-1]  # "Languages: C, Java" -> "C, Java"
        for item in re.split(r"[,;|/•·\t()]|\s+(?:and|&)\s+", line):
            items.add(item.strip(" .*-–▪").lower())
    return items


def count_skill_mentions(text, skill):
    """Count how often a known skill (or another spelling) is mentioned."""
    return sum(
        len(pattern.findall(text))
        for pattern in _ALIAS_PATTERNS.get(skill, [_skill_pattern(skill)])
    )


def extract_skills(text, extra_skills=()):
    """Find known skills, plus any extra ones (such as the job's skills)."""
    found = {s for s in _ALIAS_PATTERNS if count_skill_mentions(text, s)}
    listed = _listed_items(text)
    found.update(
        ALIAS_TO_SKILL[word] for word in AMBIGUOUS_WORDS if word in listed
    )
    for skill in map(normalize_skill, extra_skills):
        if skill and skill not in ALIAS_TO_SKILL:
            if _skill_pattern(skill).search(text):
                found.add(skill)
    return sorted(found)


# --------------------------------------------------------------------------
# Step 3c: experience
# --------------------------------------------------------------------------

_MONTH_NAMES = "jan feb mar apr may jun jul aug sep oct nov dec".split()
MONTHS = {name: number for number, name in enumerate(_MONTH_NAMES, 1)}
_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?"
    r"|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?"
    r"|dec(?:ember)?)"
)
_YEAR = r"(?:19|20)\d{2}"
# Jan 2021 | Jan '21 | 03/2021 | 01/03/2021 | 2021-03 | 2021
_DATE = (
    rf"(?:{_MONTH}\.?,?[\s-]*(?:{_YEAR}|['’]?\d{{2}}(?!\d))"
    rf"|(?:\d{{1,2}}[/.])?(?:0?[1-9]|1[0-2])[/.-]{_YEAR}"
    rf"|{_YEAR}[/.-](?:0[1-9]|1[0-2])(?!\d)"
    rf"|{_YEAR})"
)
_PRESENT = (
    r"(?:present|current(?:ly)?|now|today|ongoing|(?:till\s+|to\s+)?date"
    r"|till\s+now)"
)
RANGE_RE = re.compile(
    rf"(?<![\w/])(?P<start>{_DATE})"
    r"\s*(?:-|–|—|\bto\b|\buntil\b|\btill\b)\s*"
    rf"(?:(?P<present>{_PRESENT})\b|(?P<end>{_DATE}))",
    re.IGNORECASE,
)
_NUMBER_WORDS = {
    word: number
    for number, word in enumerate(
        "one two three four five six seven eight nine ten".split(), 1
    )
}
_NUMBER = rf"(\d+(?:\.\d+)?|{'|'.join(_NUMBER_WORDS)})"
_UNIT = r"(years?|yrs?|months?)"
STATED_RE = re.compile(
    rf"\b{_NUMBER}\s*\+?\s*{_UNIT}['’]?\s*(?:of\s+)?(?:[\w-]+\s+){{0,3}}?"
    r"experience"
    rf"|experience\s*(?:of|:)?\s*{_NUMBER}\s*\+?\s*{_UNIT}",
    re.IGNORECASE,
)
# "a company with 20 years of experience" is not about the candidate
_EMPLOYER_RE = re.compile(
    r"\b(?:company|firm|agency|organi[sz]ation|startup|business|team"
    r"|client)\b[^.\n]{0,30}$",
    re.IGNORECASE,
)
MAX_YEARS = 60


def _parse_date(text, default_month):
    """Turn one matched date into (year, month)."""
    lowered = text.lower()
    full_year = re.search(_YEAR, lowered)
    if full_year:
        year = int(full_year.group(0))
    else:  # Jan '21
        short = int(re.search(r"\d{2}$", lowered).group(0))
        century = 2000 if short <= date.today().year % 100 + 10 else 1900
        year = century + short
    if lowered[:3] in MONTHS:
        return year, MONTHS[lowered[:3]]
    rest = re.findall(r"\d+", lowered.replace(str(year), " ", 1))
    return year, int(rest[-1]) if rest else default_month


def years_from_date_ranges(experience_text, today=None):
    """Add up job date ranges ('Jan 2019 - Present'), ignoring overlaps."""
    today = today or date.today()
    this_month = today.year * 12 + today.month
    spans = []
    for match in RANGE_RE.finditer(experience_text):
        year, month = _parse_date(match.group("start"), default_month=1)
        start = end = year * 12 + month
        if match.group("present"):
            end = this_month
        else:
            year, month = _parse_date(match.group("end"), default_month=12)
            end = min(year * 12 + month, this_month)  # ignore future months
        if end >= start:
            spans.append((start, end))

    spans.sort()
    merged = []
    for start, end in spans:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    # +1 because both the first and the last month count
    return sum(end - start + 1 for start, end in merged) / 12


def _stated_years(text):
    """Every 'N years/months of experience' the candidate states."""
    stated = []
    for match in STATED_RE.finditer(text):
        if _EMPLOYER_RE.search(text[: match.start()]):
            continue
        number = (match.group(1) or match.group(3)).lower()
        unit = (match.group(2) or match.group(4)).lower()
        years = float(_NUMBER_WORDS.get(number, number))
        if unit.startswith("month"):
            years /= 12
        if math.isfinite(years) and years <= MAX_YEARS:
            stated.append(years)
    return stated


def extract_experience_years(text, sections=None, today=None):
    """Best guess of total years of experience (stated or from job dates)."""
    sections = sections or split_sections(text)
    computed = years_from_date_ranges(sections.get("experience", ""), today)
    return round(max([computed, *_stated_years(text)]), 1)


# --------------------------------------------------------------------------
# Step 3d: education
# --------------------------------------------------------------------------

EDUCATION_LEVELS = {
    "none": 0,
    "diploma": 1,
    "bachelor": 2,
    "master": 3,
    "phd": 4,
}


def _degrees(*names):
    """Match abbreviations with or without dots: B.Des, BDes, B. Des."""
    options = "|".join(
        r"\.?\s?".join(re.escape(part) for part in name.split())
        for name in names
    )
    return rf"\b(?:{options})\b"


_MS_PRODUCTS = (
    r"(?!\s*-?\s*(?:office|word|excel|power|sql|access|project|teams|azure"
    r"|paint|outlook|dos|visio|dynamics|windows))"
)
_EDU_PATTERNS = {
    "phd": re.compile(
        _degrees("ph d", "d phil") + r"|\bdoctorate\b|\bdoctor of\b",
        re.IGNORECASE,
    ),
    "master": re.compile(
        _degrees(
            "m tech",
            "m sc",
            "mba",
            "mca",
            "m com",
            "m des",
            "m ed",
            "m phil",
            "m arch",
            "m eng",
            "mfa",
            "m pharm",
            "pgdm",
        )
        + r"|\bm\.\s?[aes]\b|\bmaster['’]?s\b(?!\s+union)"
        r"|\bmaster\s+(?:of|in|degree)\b|\bpost[- ]?graduat(?:e|ion)\b",
        re.IGNORECASE,
    ),
    "bachelor": re.compile(
        _degrees(
            "b tech",
            "b sc",
            "bca",
            "b com",
            "b des",
            "b ed",
            "b arch",
            "b eng",
            "bba",
            "bfa",
            "bms",
            "b pharm",
            "mbbs",
            "ll b",
        )
        + r"|\bb\.\s?[aes]\b|\bbachelor",
        re.IGNORECASE,
    ),
    "diploma": re.compile(r"\bdiploma\b|\bpolytechnic\b", re.IGNORECASE),
}
# Short forms without dots need capitals, and must not be a US state or a
# Microsoft product ("Boston, MA" or "MS Office").
_SHORT_DEGREES = {
    "master": re.compile(rf"(?<!, )\b(?:MA|MS|ME)\b{_MS_PRODUCTS}"),
    "bachelor": re.compile(r"(?<!, )\b(?:BA|BS|BE)\b"),
}


def extract_education(text, sections=None):
    """Highest degree: none, diploma, bachelor, master or phd."""
    sections = sections or split_sections(text)
    education = sections.get("education", "")
    source = education or text
    found = ["none"]
    for level, pattern in _EDU_PATTERNS.items():
        if pattern.search(source):
            found.append(level)
    for level, pattern in _SHORT_DEGREES.items():
        if pattern.search(education):
            found.append(level)
    return max(found, key=EDUCATION_LEVELS.get)


# --------------------------------------------------------------------------
# Step 4: put it all together
# --------------------------------------------------------------------------


def parse_resume_text(text, source_name="resume", extra_skills=()):
    """Turn raw resume text into a dictionary of extracted details.

    Pass the job's skills as extra_skills so that skills missing from the
    built-in list are still found.
    """
    sections = split_sections(text)
    email = extract_email(text)
    parsed = {
        "file": source_name,
        "name": extract_name(text, email),
        "email": email,
        "phone": extract_phone(text),
        "skills": extract_skills(text, extra_skills),
        "experience_years": extract_experience_years(text, sections),
        "education": extract_education(text, sections),
        "warnings": [],
    }
    notes = parsed["warnings"]
    if not parsed["name"]:
        notes.append("Could not find the candidate's name.")
    elif not any(_name_candidates(text, email)):
        notes.append("The name was guessed from the email address.")
    if not parsed["email"]:
        notes.append("Could not find an email address.")
    if not parsed["skills"]:
        notes.append("No known skills were found.")
    if not parsed["experience_years"]:
        notes.append("No work experience dates were found.")
    if parsed["education"] == "none":
        notes.append("No degree or diploma was recognised.")
    return parsed


def parse_resume_file(path, extra_skills=()):
    """Read a resume file and return its extracted details."""
    path = Path(path)
    return parse_resume_text(read_resume_text(path), path.name, extra_skills)
