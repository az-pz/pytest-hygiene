# pytest-hygiene
A pytest plugin that audits test isolation: detects and reports the global state each test leaks (env vars, cwd, sys.modules, threads, logging, warnings, random seed, and more). Cross-platform.
