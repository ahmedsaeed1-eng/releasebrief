<div align="center">
  <img src="assets/logo.svg" width="144" height="144" alt="ReleaseBrief logo" />
  <h1>ReleaseBrief</h1>
  <p><strong>Turn commit subjects into a clear, review-ready release draft.</strong></p>
  <p>
  <a href="https://img.shields.io/badge/version-0.1.0-2563eb"><img src="https://img.shields.io/badge/version-0.1.0-2563eb?style=flat-square" alt="Version 0.1.0" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-22c55e?style=flat-square" alt="MIT license" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776ab?style=flat-square&amp;logo=python&amp;logoColor=white" alt="Python 3.10+" /></a>
  <a href="https://github.com/ahmedsaeed1-eng/releasebrief/actions/workflows/ci.yml"><img src="https://github.com/ahmedsaeed1-eng/releasebrief/actions/workflows/ci.yml/badge.svg" alt="CI status" /></a>
  </p>
  <p><img src="https://img.shields.io/badge/runtime-dependency--free-0d9488?style=flat-square" alt="No third-party runtime dependencies" />
  <img src="https://img.shields.io/badge/output-Markdown%20%7C%20JSON-7c3aed?style=flat-square" alt="Markdown and JSON" />
  <img src="https://img.shields.io/badge/design-local%20first-111827?style=flat-square" alt="Local-first" /></p>
  <p><a href="#quick-start"><img src="https://img.shields.io/badge/QUICK_START-6d28d9?style=for-the-badge" alt="Quick start" /></a>
  <a href="#usage"><img src="https://img.shields.io/badge/USAGE-2563eb?style=for-the-badge" alt="Usage" /></a>
  <a href="#tests"><img src="https://img.shields.io/badge/TESTS-059669?style=for-the-badge" alt="Tests" /></a></p>
</div>

---

## What it does

ReleaseBrief is a local Python CLI for drafting release notes from commit subjects you provide. It groups conventional commits, notices breaking changes, removes duplicate subjects, and recommends a stable SemVer increment without applying it. It does not run Git, call external services, mutate project files, create tags, or publish releases.

| Feature | Details |
|---|---|
| Input | UTF-8 text or JSON array via local file/stdin |
| Grouping | Features, fixes, performance, maintenance and more |
| Breaking changes | `!`, `BREAKING CHANGE:` and `BREAKING-CHANGE:` |
| Duplicate handling | Exact type/scope/description matches; preserves breaking qualifiers |
| Output | Markdown, machine-readable JSON, human-readable console |
| Filters | Include or exclude types without changing bump recommendation |
| Version | Suggest next `MAJOR.MINOR.PATCH` only; no tag or release mutation |

## Quick start

Requires Python 3.10 or later. No package installation is required. Clone or download the source repository, then run from its root:

```sh
python -m releasebrief examples/commits.txt --current-version 1.2.3
```

The bundled example includes a breaking change, so the result begins `# 2.0.0`. It is a draft, not a published release.

## Usage

```sh
python -m releasebrief examples/commits.json --input-format json --format json --current-version 1.2.3
python -m releasebrief examples/commits.txt --format console --exclude docs,chore
python -m releasebrief examples/commits.txt --date 2026-11-27 --strict > CHANGELOG-draft.md
```

The final command redirects standard output to a new file through your shell; ReleaseBrief itself never writes to a project. Without an input path it reads standard input. Use `python -m releasebrief --help` for all options.

### Input formats

Text expects one subject per line; an immediately following breaking-change footer belongs to the previous subject. Blank lines are ignored. For full commit bodies, use JSON rather than plaintext:

```json
[
  "feat(ui): add settings",
  {"subject": "fix: correct exports"},
  {"subject": "feat(api): rename option", "body": "BREAKING CHANGE: old option removed"}
]
```

The JSON input is an array of strings or objects with a string `subject` and optional string `body`. Unknown object fields are ignored. Non-conventional subjects are counted and omitted; `--strict` makes any such record an error. Invalid input exits with code 2 and writes diagnostics to standard error.

### Recommendation policy

| Commit content | Recommended bump |
|---|---|
| Breaking change | major |
| `feat` | minor |
| `fix`, `perf`, `revert` | patch |
| Other types or no commits | none |

Recommendations use all parsed commits, including types omitted by display filters. Breaking changes are never hidden by filters. Only stable numeric input versions (`1.2.3` style) are accepted; pre-release/build metadata, special policies for pre-1.0 software, and historical commit ancestry are not interpreted. Review every draft and recommendation manually before release. A duplicate subject can represent distinct changes; use suitably descriptive commit subjects or separate inputs when that distinction matters.

Default sections include conventional common types. Custom types are supported through `--include custom-type`. Text and JSON remain local, and Markdown escaping neutralizes common markup in supplied descriptions.

## Tests

```sh
python -m unittest discover -s tests -v
```

Tests include CLI execution, UTF-8 input, malformed records, strict mode, filtering, breaking changes, deduplication, and SemVer precedence. CI is configured for Python 3.10/3.12 on Linux, Windows and macOS; see the actual workflow status for the tested environments.

## License and credits

MIT. See [LICENSE](LICENSE) and [THIRD_PARTY.md](THIRD_PARTY.md).
