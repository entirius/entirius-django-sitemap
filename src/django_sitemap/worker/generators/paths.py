# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from pathlib import Path


def domain_dir(root: str, idx: str) -> str:
    """The directory of one DomainSitemap idx under ``root``; raises ``ValueError`` when it is not inside ``root``."""
    resolved_root = Path(root).resolve()
    directory = (resolved_root / idx).resolve()
    if resolved_root not in directory.parents:
        raise ValueError(f"Sitemap idx {idx!r} does not name a directory inside {resolved_root}; generation refused")
    return str(directory)
