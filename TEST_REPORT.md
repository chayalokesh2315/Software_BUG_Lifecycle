# SBL System – Test Report

Date: 2026-12-06
Artifact tested: `sbl_system-production-upgrade-complete.zip`

## Executed checks

| Check | Result | Notes |
|---|---|---|
| ZIP archive integrity | PASS | `ZipFile.testzip()` returned no corrupt member. |
| Python syntax compilation | PASS | `python -m compileall -q app tests *.py`. |
| SQLite schema initialization | PASS | Executed the `SCHEMA_SQLITE` constant against a fresh temporary SQLite database. |
| SQLite foreign-key schema check | PASS | `PRAGMA foreign_key_check` returned no violations on the fresh schema. |
| Legacy SQLite database readability | PASS | Original database opened; observed 11 users, 4 projects, 12 bugs, 6 project scans and 12 notifications. |
| CSRF template audit | PASS | All 21 POST forms inspected contained a CSRF token call. |
| ZIP-slip scanner check | PASS | Malicious `../outside.txt` archive entry rejected. |
| Scanner syntax-error detection | PASS | Invalid Python source produced a Critical syntax-error finding. |
| Scanner finding grouping | PASS | Findings grouped by rule/file and line numbers retained. |
| Similarity checks | PASS | Identical text, empty query and stopword/stemming checks passed. |

## Blocked checks

| Check | Result | Reason |
|---|---|---|
| Flask application test suite | BLOCKED | Flask and Werkzeug are not installed in the execution environment. Network access to install dependencies is unavailable. |
| Pytest execution | BLOCKED | Collection fails because Flask is missing. |
| MySQL schema execution and adapter integration | NOT RUN | No MySQL server/client is available in the environment. |
| SQLite-to-MySQL migration | NOT RUN | Requires a live MySQL target and PyMySQL. |
| Docker image/Compose deployment | NOT RUN | Docker is unavailable. |
| Browser end-to-end tests | NOT RUN | No browser automation/runtime configured. |
| Gemini API integration | NOT RUN | Requires a valid API key and outbound network access. |
| Backup/restore drill | NOT RUN | Requires live MySQL and a separate restore target. |

## Issues found and corrections made during this test pass

1. `test_gemini.py` is a manual connectivity utility at the repository root. Pytest's default discovery would treat it as a test module and execute its top-level API-key/network check. Added `pytest.ini` with `testpaths = tests` so CI only collects the automated test suite.
2. Docker Compose defaulted `SBL_COOKIE_SECURE` to `0`, which is unsafe as a production default. Changed the default to `1`. Local HTTP development must explicitly set `SBL_COOKIE_SECURE=0` as documented.

## Release decision

**NOT APPROVED FOR PRODUCTION.** Offline checks passed, but the Flask test suite, live MySQL integration, migration, Docker deployment, browser workflows, external AI integration, and backup/restore have not been verified. A successful syntax/schema check is not production certification.
