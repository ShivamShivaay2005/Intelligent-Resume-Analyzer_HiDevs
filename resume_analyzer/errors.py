"""Custom errors so problems can be reported in a friendly way."""


class ResumeAnalyzerError(Exception):
    """Base class for all errors raised by this project."""


class ResumeReadError(ResumeAnalyzerError):
    """A resume file is missing, empty, unreadable or unsupported."""


class JobFormatError(ResumeAnalyzerError):
    """The job description file is missing required information."""


class JSONStorageError(ResumeAnalyzerError):
    """A JSON or report file could not be saved or loaded."""


class AiUnavailableError(ResumeAnalyzerError):
    """An AI feature cannot be used right now (model, key or network)."""
