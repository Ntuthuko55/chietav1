"""Check the installed backend dependency tree against the project's licence policy."""

import json
import re
import sys
from importlib.metadata import distributions

from packaging.licenses import InvalidLicenseExpression, canonicalize_license_expression

APPROVED = {
    "0BSD",
    "Apache-2.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "CC0-1.0",
    "ISC",
    "MIT",
    "MIT-0",
    "MPL-2.0",
    "PSF-2.0",
    "Python-2.0",
    "Unlicense",
}
CLASSIFIERS = {
    "Apache Software License": "Apache-2.0",
    "ISC License (ISCL)": "ISC",
    "MIT License": "MIT",
    "Python Software Foundation License": "PSF-2.0",
    "The Unlicense (Unlicense)": "Unlicense",
}
ALIASES = {
    "Apache License 2.0": "Apache-2.0",
    "Apache Software License": "Apache-2.0",
    "BSD 3-Clause License": "BSD-3-Clause",
    "BSD-3-Clause License": "BSD-3-Clause",
    "MIT License": "MIT",
}
PACKAGE_EXCEPTIONS = {
    "colorama==0.4.6": "BSD-3-Clause",
    "itsdangerous==2.2.0": "BSD-3-Clause",
    "qrcode==8.2": "BSD-3-Clause",
}


def main() -> int:
    results = []
    for package in sorted(distributions(), key=lambda item: item.name.casefold()):
        metadata = package.metadata
        license_info = metadata.get("License-Expression") or metadata.get("License", "").strip()
        package_id = f"{package.name}=={package.version}"
        license_id = ALIASES.get(license_info) or PACKAGE_EXCEPTIONS.get(package_id) or license_info
        try:
            normalized = canonicalize_license_expression(license_id)
            approved = is_approved(normalized)
        except InvalidLicenseExpression:
            normalized = next(
                (
                    CLASSIFIERS[classifier.split(" :: ")[-1]]
                    for classifier in metadata.get_all("Classifier", [])
                    if classifier.startswith("License :: OSI Approved :: ")
                    and classifier.split(" :: ")[-1] in CLASSIFIERS
                ),
                "",
            )
            approved = normalized in APPROVED
        results.append({
            "id": package_id,
            "license": normalized or license_id.split("\n", 1)[0],
            "approved": approved,
        })

    if "--json" in sys.argv:
        print(json.dumps(results, indent=2))

    failures = [item for item in results if not item["approved"]]
    for item in failures:
        print(f"{item['id']} needs licence review ({item['license'] or 'missing'})", file=sys.stderr)
    if not failures:
        print(f"Licence policy passed for {len(results)} installed Python distributions.", file=sys.stderr)
    return int(bool(failures))


def is_approved(expression: str) -> bool:
    tokens = re.findall(r"\(|\)|[A-Za-z0-9.+-]+|AND|OR", expression)
    if not tokens:
        return False

    def parse_atom(position: int) -> tuple[bool, int]:
        if position >= len(tokens):
            raise ValueError("Incomplete licence expression")
        if tokens[position] != "(":
            return tokens[position] in APPROVED, position + 1
        value, position = parse_or(position + 1)
        if position >= len(tokens) or tokens[position] != ")":
            raise ValueError("Unbalanced licence expression")
        return value, position + 1

    def parse_and(position: int) -> tuple[bool, int]:
        value, position = parse_atom(position)
        while position < len(tokens) and tokens[position] == "AND":
            right, position = parse_atom(position + 1)
            value = value and right
        return value, position

    def parse_or(position: int) -> tuple[bool, int]:
        value, position = parse_and(position)
        while position < len(tokens) and tokens[position] == "OR":
            right, position = parse_and(position + 1)
            value = value or right
        return value, position

    try:
        result, position = parse_or(0)
    except ValueError:
        return False
    return result and position == len(tokens)


if __name__ == "__main__":
    sys.exit(main())
