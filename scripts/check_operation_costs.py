"""Fail when an operation of a client's manifest is over the default API limits.

Requirement 0045 (ADR 0016 section 1): every operation a client build registers must
pass the depth, page, alias and cost limits with their default values, so a build never
ships an operation the backend refuses. The measure is the backend's own
(`app.modules.operations.costs`), so run it with the backend's interpreter:

    backend/.venv/bin/python scripts/check_operation_costs.py

A manifest that does not exist yet (a client that has not generated it) is skipped.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.modules.operations.costs import over_limits  # noqa: E402

MANIFESTS = (
    ROOT / "web/src/generated/graphql/persisted-documents.json",
    ROOT / "android/app/build/generated/manifest/operations.json",
    ROOT / "ios/Packages/API/operations.json",
)


def main() -> int:
    """Check every client manifest found.

    Returns:
        0 when every operation is within the limits, 1 otherwise.
    """
    status = 0
    for manifest in MANIFESTS:
        if not manifest.exists():
            continue
        for name, reason in over_limits(manifest):
            print(f"{manifest.relative_to(ROOT)}: {name} is {reason}")
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
