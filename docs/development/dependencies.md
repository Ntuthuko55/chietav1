# Dependencies and licences

Frontend direct dependencies use exact versions in `frontend/package.json`. The npm lockfile records the transitive tree for `npm ci`. Backend runtime and development pins are in `backend/requirements.txt` and `backend/requirements-dev.txt`.

Review any new package, font and icon set against the project licence policy before adding it. Check both the direct and transitive dependencies. Record the SPDX identifier and preserve the notices required by the distributed packages. A version change can also change a package’s licence or dependency tree.

## Run the licence gates

Install the frontend and backend development dependencies first. Run the following commands from the repository root.

```powershell
node scripts/check-js-licenses.mjs
.\backend\.venv\Scripts\python.exe scripts/check-python-licenses.py
```

On macOS or Linux, use `backend/.venv/bin/python scripts/check-python-licenses.py` for the Python gate. Add `--json` to either command for a machine-readable dependency and licence report.

## Update a dependency

1. Confirm the intended version is compatible with the pinned React, Storybook, tooling or Python version.
2. Update the pin and lockfile or Python requirements using the relevant package manager.
3. Run the licence gate in a fresh project environment and check the relevant build and tests.
4. Inspect any missing or ambiguous licence against the exact package release and its distributed licence file. Submit the evidence for technical review before changing an approved exception or policy.

Inter and JetBrains Mono are supplied through locally bundled Fontsource packages under OFL-1.1. Lucide React's package metadata declares ISC. Its distributed notice also credits Feather portions under MIT. When packaging a release, use the notices in the exact installed packages for font and icon attribution.

The licence gates check dependency metadata against the repository policy. CI also audits the packages for known vulnerabilities using npm audit and pip-audit.

## Backend Python dependency review

- `pg8000==1.31.7` uses BSD-3-Clause and is SQLAlchemy's supported pure-Python PostgreSQL DBAPI. Remote database connections use Python's verified default TLS context; loopback local PostgreSQL can use plaintext.
- `cffi==2.1.1` declares MIT-0. MIT-0 is permitted by the frontend licence gate and is added to the backend allowlist for this transitive cryptography dependency.
- `qrcode==8.2` declares BSD-3-Clause in the upstream project metadata, while its package distribution reports the ambiguous legacy string `BSD`; the checker pins that exact release to the upstream SPDX declaration.
- `itsdangerous==2.2.0` has no licence field in its distribution metadata; the upstream release carries BSD-3-Clause in `LICENSE.txt`, so the checker records an exact-version exception.

Evidence: [SQLAlchemy PostgreSQL dialect](https://docs.sqlalchemy.org/en/21/dialects/postgresql.html), [pg8000 on PyPI](https://pypi.org/project/pg8000/1.31.7/), [qrcode upstream metadata](https://github.com/lincolnloop/python-qrcode/blob/main/pyproject.toml), and [itsdangerous upstream licence](https://github.com/pallets/itsdangerous/blob/main/LICENSE.txt).
