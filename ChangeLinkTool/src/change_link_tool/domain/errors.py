from __future__ import annotations


class ChangeLinkToolError(Exception):
    """Base class for expected application failures."""


class InputError(ChangeLinkToolError):
    """The selected input cannot be used."""


class ArchiveError(InputError):
    """A ZIP archive violates integrity or safety rules."""


class ArchivePathError(ArchiveError):
    """An archive entry has an unsafe or ambiguous path."""


class ArchiveLimitError(ArchiveError):
    """An archive exceeds a configured resource limit."""


class ArchiveIntegrityError(ArchiveError):
    """An archive is corrupt or fails CRC validation."""


class ExtractionError(ArchiveError):
    """A validated archive cannot be extracted safely."""


class ArtifactLocationError(InputError):
    """A network artifact does not match its packaging contract."""


class HtmlCodecError(InputError):
    """An HTML document cannot be decoded or encoded safely."""


class LunaConfigError(InputError):
    """The Luna package config is missing, ambiguous, or malformed."""


class LogoError(InputError):
    """The preloader logo is missing, ambiguous, invalid, or outside policy."""


class ScanCancelledError(ChangeLinkToolError):
    """A metadata scan was cancelled before completion."""


class EditValidationError(ChangeLinkToolError):
    """An edit request violates MVP business rules."""


class ExportError(ChangeLinkToolError):
    """A bundle cannot be rebuilt or committed."""


class VerificationError(ExportError):
    """A rebuilt bundle does not preserve the required contract."""


class ExportCancelledError(ExportError):
    """An export was cancelled before atomic commit."""


class BatchInputError(ChangeLinkToolError):
    """A batch directory request is unsafe or cannot be processed."""
