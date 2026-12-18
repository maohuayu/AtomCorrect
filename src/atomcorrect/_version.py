"""Single-source package version read from distribution metadata."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("atomcorrect")
except PackageNotFoundError:  # pragma: no cover
    __version__ = "0.4.0"
