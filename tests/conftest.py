"""Shared test configuration for pytest-hygiene's own test suite.

Enables the ``pytester`` fixture so the integration tests can spin up isolated
sub-pytest runs with the plugin active.
"""

pytest_plugins = ["pytester"]
