"""Version metadata tests."""

from importlib.metadata import version

from pytest_hygiene import __version__


def test_runtime_version_matches_package_metadata():
    assert __version__ == version("pytest-hygiene")
