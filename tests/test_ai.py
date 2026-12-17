import json

import httpx
import pytest

from resume_analyzer.ai.assistant import RecruiterAssistant
from resume_analyzer.ai.chunking import ResumeChunker
from resume_analyzer.ai.embeddings import MiniLmEmbedder
from resume_analyzer.ai.index import ResumeIndex
from resume_analyzer.ai.llm import DEFAULT_MODEL, GroqModel
from resume_analyzer.ai.privacy import Anonymizer
from resume_analyzer.ai.semantic import SemanticMatcher
from resume_analyzer.ai.vector_store import ChromaStore
from resume_analyzer.errors import AiUnavailableError
from resume_analyzer.models import Job, Resume
from resume_analyzer.parser import ResumeParser
from resume_analyzer.service import ScreeningOutcome, ScreeningService

from .fakes import FakeEmbedder, FakeModel

ASHA = b"""Asha Rao
asha@x.com
EXPERIENCE
- Trained classifiers that predict which customers leave
EDUCATION
B.Sc Physics"""
RAVI = b"""Ravi Nair
ravi@x.com
EXPERIENCE
- Wrote database queries and Asha Rao reviewed them"""


@pytest.fixture
def outcome() -> ScreeningOutcome:
    job = Job.from_dict(
        {
            "title": "Data Scientist",
            "required_skills": ["machine learning", "docker"],
        }
    )
    files = [("asha.txt", ASHA), ("bad.pdf", b"x"), ("ravi.txt", RAVI)]
    return ScreeningService().screen_uploads(files, job)


@pytest.fixture
def index(outcome: ScreeningOutcome) -> ResumeIndex:
    index = ResumeIndex(FakeEmbedder())
    index.add(outcome.candidates)
    return index


def test_chunks_keep_sections_apart_and_drop_contact_details() -> None:
    text = ASHA.decode()
    resume = ResumeParser().parse_text(text)
    passages = ResumeChunker().split("7", resume, text)
    assert [p.section for p in passages] == ["Experience", "Education"]
    assert all(p.candidate_id == "7" for p in passages)
    assert "asha@x.com" not in " ".join(p.text for p in passages)


def test_long_lines_are_cut_with_overlap() -> None:
    text = " ".join(str(number) for number in range(20))
    chunker = ResumeChunker(max_words=10, overlap_words=2)
    passages = chunker.split("0", Resume("a.txt"), text)
    assert passages[0].text.split()[-2:] == passages[1].text.split()[:2]
    assert passages[-1].text.split()[-1] == "19"
    with pytest.raises(ValueError, match="overlap_words"):
        ResumeChunker(max_words=5, overlap_words=5)


def test_search_finds_meaning_and_can_be_limited(index: ResumeIndex) -> None:
    best = index.search("machine learning", limit=1)[0]
    assert best.passage.candidate == "Asha Rao"
    assert best.similarity == pytest.approx(1.0, abs=0.01)
    only_ravi = index.search("machine learning", candidate_id="2")
    assert {e.passage.candidate for e in only_ravi} == {"Ravi Nair"}
    assert index.search("anything", candidate_id="99") == []


def test_empty_index_has_no_results() -> None:
    index = ResumeIndex(FakeEmbedder())
    index.add([])
    assert index.search("python") == []


def test_related_skills_do_not_change_the_score(
    outcome: ScreeningOutcome, index: ResumeIndex
) -> None:
    asha, ravi = outcome.candidates
    before = asha.result.score
    related = SemanticMatcher(index).related(asha)
    assert [item.skill for item in related] == ["machine learning"]
    assert "classifiers" in related[0].evidence.passage.text
    assert SemanticMatcher(index).related(ravi) == []
    assert asha.result.score == before
    assert "machine learning" in asha.result.missing


def test_answer_without_a_model_is_only_evidence(index: ResumeIndex) -> None:
    answer = RecruiterAssistant(index, []).ask("Who knows SQL?", limit=2)
    assert answer.text is None
    assert len(answer.evidence) == 2
    assert RecruiterAssistant(index, []).ask("  ").evidence == ()


def test_names_are_hidden_from_the_model_and_restored(
    index: ResumeIndex,
) -> None:
    model = FakeModel("Candidate 2 wrote queries [1].")
    assistant = RecruiterAssistant(index, ["Asha Rao", "Ravi Nair"], model)
    answer = assistant.ask("Does ravi know databases? ravi@x.com")
    assert answer.text == "Ravi Nair wrote queries [1]."
    for private in ("ravi", "nair", "asha", "@"):
        assert private not in model.sent.lower()
    assert "<passages>" in model.sent


def test_anonymizer_handles_links_phones_and_shared_names() -> None:
    hidden = Anonymizer(["Asha Rao", "Vikram Rao"]).hide(
        "Asha Rao, Rao, +91 98765 43210, https://x.com/a, github.com/asha"
    )
    assert hidden == "Candidate 1, [name], [phone], [link], [link]"


@pytest.mark.usefixtures("broken_model")
def test_missing_embedding_model_is_explained() -> None:
    assert MiniLmEmbedder().embed([]) == []
    with pytest.raises(AiUnavailableError, match="could not be loaded"):
        MiniLmEmbedder().embed(["text"])


@pytest.fixture
def broken_model(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(folder: str | None) -> None:
        raise OSError("no internet")

    monkeypatch.setattr("resume_analyzer.ai.embeddings._load_minilm", fail)


def test_broken_packages_are_explained(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_: object, **__: object) -> None:
        raise RuntimeError("versions do not match")

    monkeypatch.setattr("chromadb.EphemeralClient", fail)
    with pytest.raises(AiUnavailableError, match="do not fit together"):
        ChromaStore()


def test_groq_needs_a_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert GroqModel.from_environment() is None
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    model = GroqModel.from_environment()
    assert model is not None
    assert model.model == DEFAULT_MODEL


def fake_groq(
    monkeypatch: pytest.MonkeyPatch, status: int, content: str = ""
) -> list[dict[str, object]]:
    """Answer Groq's web requests locally and record what was sent."""
    sent: list[dict[str, object]] = []

    def reply(
        self: httpx.Client, request: httpx.Request, **_: object
    ) -> httpx.Response:
        sent.append(json.loads(request.content))
        message = {"role": "assistant", "content": content}
        body = {
            "id": "1",
            "object": "chat.completion",
            "created": 1,
            "model": "m",
            "choices": [
                {"index": 0, "finish_reason": "stop", "message": message}
            ],
        }
        headers = {"x-should-retry": "false"}
        return httpx.Response(
            status, json=body, headers=headers, request=request
        )

    monkeypatch.setattr(httpx.Client, "send", reply)
    return sent


def test_groq_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = fake_groq(monkeypatch, 200, " Hello ")
    assert GroqModel("key", "some-model").complete("rules", "hi") == "Hello"
    assert sent[0]["model"] == "some-model"
    assert sent[0]["messages"] == [
        {"role": "system", "content": "rules"},
        {"role": "user", "content": "hi"},
    ]


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (200, "empty answer"),
        (401, "did not accept the key"),
        (404, "does not offer the model"),
        (429, "limit was reached"),
        (500, "could not answer"),
    ],
)
def test_groq_problems_are_explained(
    monkeypatch: pytest.MonkeyPatch, status: int, message: str
) -> None:
    fake_groq(monkeypatch, status)
    with pytest.raises(AiUnavailableError, match=message):
        GroqModel("key").complete("rules", "hi")


@pytest.mark.model
def test_real_model_understands_different_words() -> None:
    index = ResumeIndex()
    job = Job.from_dict({"title": "X", "required_skills": ["sql"]})
    files = [("asha.txt", ASHA), ("ravi.txt", RAVI)]
    index.add(ScreeningService().screen_uploads(files, job).candidates)
    best = index.search("Who has machine learning experience?", limit=1)
    assert best[0].passage.candidate == "Asha Rao"
