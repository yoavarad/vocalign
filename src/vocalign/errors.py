"""Errors, exit codes and file helpers for every command.

Follows ydk:crosscut:cli/conventions.
"""

import traceback
from pathlib import Path
from typing import TextIO

EXIT_OK = 0
EXIT_INTERNAL = 1
EXIT_INVALID_INPUT = 2
EXIT_TOOL_UNAVAILABLE = 3
EXIT_MODEL_UNAVAILABLE = 4


class VocalignError(Exception):
    """Base of every expected error: a code, a message, problems and an exit code.

    Each problem is one "pointer: message" string.
    """

    def __init__(
        self, code: str, message: str, problems: list[str], exit_code: int
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.problems = problems
        self.exit_code = exit_code

    def render(self) -> str:
        """Return the stderr text: "error: CODE: message", then one line per problem."""
        return f"error: {self.code}: {self.message}\n" + "".join(
            f"  {problem}\n" for problem in self.problems
        )


class InputFileUnreadable(VocalignError):
    """ydk:exception:cli/InputFileUnreadable"""

    def __init__(self, path: str | Path, reason: str) -> None:
        super().__init__(
            "INPUT_FILE_UNREADABLE",
            f"cannot read {path}: {reason}",
            [],
            EXIT_INVALID_INPUT,
        )
        self.path = path
        self.reason = reason


class OutputFileUnwritable(VocalignError):
    """ydk:exception:cli/OutputFileUnwritable"""

    def __init__(self, path: str | Path, reason: str) -> None:
        super().__init__(
            "OUTPUT_FILE_UNWRITABLE",
            f"cannot write {path}: {reason}",
            [],
            EXIT_INVALID_INPUT,
        )
        self.path = path
        self.reason = reason


class OutputDirNotEmpty(VocalignError):
    """ydk:exception:cli/OutputDirNotEmpty: also raised when it cannot be created."""

    def __init__(self, path: str | Path, reason: str | None = None) -> None:
        super().__init__(
            "OUTPUT_DIR_NOT_EMPTY",
            f"{path} is not empty; choose a new folder"
            if reason is None
            else f"cannot create {path}: {reason}",
            [],
            EXIT_INVALID_INPUT,
        )
        self.path = path
        self.reason = reason


class ModelUnavailable(VocalignError):
    """ydk:exception:models/ModelUnavailable"""

    def __init__(self, reason: str, hint: str, free_mib: int | None = None) -> None:
        super().__init__(
            "MODEL_UNAVAILABLE",
            f"language model unavailable: {reason}. {hint}",
            [],
            EXIT_MODEL_UNAVAILABLE,
        )
        self.reason = reason
        self.hint = hint
        self.free_mib = free_mib


def report_error(exc: Exception, debug: bool, stderr: TextIO) -> int:
    """Print an error to stderr in the shared format and return the exit code."""
    if isinstance(exc, VocalignError):
        stderr.write(exc.render())
        return exc.exit_code
    if debug:
        stderr.write("".join(traceback.format_exception(exc)))
    stderr.write(
        VocalignError(
            "INTERNAL", str(exc) or type(exc).__name__, [], EXIT_INTERNAL
        ).render()
    )
    return EXIT_INTERNAL


def read_text(path: str | Path) -> str:
    """Read a UTF-8 input file, or raise InputFileUnreadable."""
    try:
        return Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        raise InputFileUnreadable(path, "not found") from None
    except PermissionError:
        raise InputFileUnreadable(path, "permission denied") from None
    except UnicodeDecodeError:
        raise InputFileUnreadable(path, "not UTF-8") from None
    except OSError as exc:
        raise InputFileUnreadable(path, _reason(exc)) from None


def write_text(path: str | Path, text: str) -> None:
    """Write a UTF-8 output file with LF line ends, overwriting any file there.

    Raises OutputFileUnwritable if the path cannot be written.
    """
    try:
        with Path(path).open("w", encoding="utf-8", newline="\n") as file:
            file.write(text)
    except FileNotFoundError:
        raise OutputFileUnwritable(path, "parent folder missing") from None
    except PermissionError:
        raise OutputFileUnwritable(path, "permission denied") from None
    except OSError as exc:
        raise OutputFileUnwritable(path, _reason(exc)) from None


def _reason(exc: OSError) -> str:
    return exc.strerror or type(exc).__name__
