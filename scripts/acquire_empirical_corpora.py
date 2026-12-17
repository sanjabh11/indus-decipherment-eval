"""Bounded, single-shot read-only acquisition of rights-cleared empirical corpora.

This script is NOT imported by indus_eval or pytest. It enforces a strict
fail-closed anti-NC license preflight before downloading any corpus files,
pins exact upstream commit SHAs, isolates each corpus in data/empirical/<id>/
with its upstream LICENSE file, and writes data/empirical/LICENSE_MANIFEST.json.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "empirical"
SCHEMAS_DIR = ROOT / "schemas"
NC_PATTERN = re.compile(r"\b(non-?commercial|by-nc)\b", re.IGNORECASE)
MAX_FILE_BYTES = 1_500_000  # Keep total vendored data/empirical/ < 5 MB


@dataclass(frozen=True)
class CorpusSpec:
    corpus_id: str
    repo: str
    typology: str
    attribution: str
    pinned_sha: str | None
    license_files: tuple[str, ...]
    data_globs: tuple[str, ...]
    require_explicit_license_file: bool = False
    fail_gracefully_if_no_license: bool = False


CORPORA: tuple[CorpusSpec, ...] = (
    CorpusSpec(
        corpus_id="ur3_mtaac_manual",
        repo="cdli-gh/mtaac_gold_corpus",
        typology="Bronze-Age logo-syllabic (Sumerian Ur III administrative)",
        attribution="CDLI / MTAAC Gold Corpus (CC0-1.0)",
        pinned_sha="66e0643efd230401210e27db353ebb6d7228b1bb",
        license_files=("LICENSE", "README.md"),
        data_globs=("morph/to_dict/",),
    ),
    CorpusSpec(
        corpus_id="ur3_mtaac_etcsri",
        repo="cdli-gh/mtaac_gold_corpus",
        typology="Bronze-Age logo-syllabic (Sumerian royal inscriptions, secondary)",
        attribution="CDLI / MTAAC Gold Corpus / ETCSRI (CC0-1.0)",
        pinned_sha="66e0643efd230401210e27db353ebb6d7228b1bb",
        license_files=("LICENSE", "README.md"),
        data_globs=("morph/external/",),
    ),
    CorpusSpec(
        corpus_id="egyptian_pc",
        repo="UniversalDependencies/UD_Egyptian-PC",
        typology="Afro-Asiatic hieroglyphic/consonantal (Pre-Coptic Egyptian)",
        attribution="Universal Dependencies UD_Egyptian-PC (CC BY-SA 4.0)",
        pinned_sha=None,
        license_files=("LICENSE.txt",),
        data_globs=(".conllu",),
    ),
    CorpusSpec(
        corpus_id="classical_chinese_kyoto",
        repo="UniversalDependencies/UD_Classical_Chinese-Kyoto",
        typology="Unspaced pure-logographic (Classical Chinese)",
        attribution="Universal Dependencies UD_Classical_Chinese-Kyoto (CC BY-SA 4.0)",
        pinned_sha=None,
        license_files=("LICENSE.txt",),
        data_globs=(".conllu",),
    ),
    CorpusSpec(
        corpus_id="japanese_pud",
        repo="UniversalDependencies/UD_Japanese-PUD",
        typology="Cross-language unrelated-language empirical decoy (Japanese)",
        attribution="Universal Dependencies UD_Japanese-PUD (CC BY-SA 3.0)",
        pinned_sha=None,
        license_files=("LICENSE.txt",),
        data_globs=(".conllu",),
    ),
    CorpusSpec(
        corpus_id="cattle_brands",
        repo="masonyoungblood/cattle_brand_data",
        typology="Real non-linguistic ownership stamps (Kansas cattle brands)",
        attribution="Youngblood et al., Kansas Cattle Brand Data",
        pinned_sha=None,
        license_files=("LICENSE", "LICENSE.txt", "LICENSE.md"),
        data_globs=(".csv",),
        require_explicit_license_file=True,
        fail_gracefully_if_no_license=True,
    ),
)


def _fetch_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "indus-decipherment-eval/3b"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return bytes(resp.read())


def _fetch_json(url: str) -> Any:
    return json.loads(_fetch_bytes(url).decode("utf-8"))


def _detect_spdx(text: str) -> str:
    upper = text.upper()
    if "CC0" in upper or "PUBLIC DOMAIN" in upper:
        return "CC0-1.0"
    if "SHAREALIKE 4.0" in upper or "BY-SA 4.0" in upper or "BY-SA/4.0" in upper:
        return "CC-BY-SA-4.0"
    if "SHAREALIKE 3.0" in upper or "BY-SA 3.0" in upper or "BY-SA/3.0" in upper:
        return "CC-BY-SA-3.0"
    if "ATTRIBUTION 4.0" in upper or "BY 4.0" in upper:
        return "CC-BY-4.0"
    if "MIT LICENSE" in upper or "PERMISSION IS HEREBY GRANTED, FREE OF CHARGE" in upper:
        return "MIT"
    return "UNKNOWN"


def _resolve_sha(spec: CorpusSpec) -> str:
    if spec.pinned_sha:
        return spec.pinned_sha
    info = _fetch_json(f"https://api.github.com/repos/{spec.repo}/commits/HEAD")
    return str(info["sha"])


def acquire_corpus(spec: CorpusSpec) -> dict[str, Any]:
    sha = _resolve_sha(spec)
    raw_base = f"https://raw.githubusercontent.com/{spec.repo}/{sha}"

    license_text = ""
    found_license_name = ""
    for fname in spec.license_files:
        try:
            license_text = _fetch_bytes(f"{raw_base}/{fname}").decode("utf-8", errors="replace")
            found_license_name = fname
            break
        except urllib.error.HTTPError:
            continue

    if not license_text:
        if spec.fail_gracefully_if_no_license:
            return {
                "corpus_id": spec.corpus_id,
                "repo": spec.repo,
                "pinned_sha": sha,
                "typology": spec.typology,
                "spdx": "MISSING",
                "status": "preflight_blocked",
                "reason": (
                    "No explicit commercial-safe LICENSE file in GitHub repository (fail-closed)."
                ),
                "files": {},
            }
        raise RuntimeError(f"{spec.corpus_id}: missing license file in {spec.repo}@{sha}")

    if NC_PATTERN.search(license_text):
        raise RuntimeError(f"{spec.corpus_id}: restricted NonCommercial (-NC) license detected!")

    spdx = _detect_spdx(license_text)
    if spdx == "UNKNOWN" and spec.require_explicit_license_file:
        if spec.fail_gracefully_if_no_license:
            return {
                "corpus_id": spec.corpus_id,
                "repo": spec.repo,
                "pinned_sha": sha,
                "typology": spec.typology,
                "spdx": "UNKNOWN",
                "status": "preflight_blocked",
                "reason": "Unrecognized license text in GitHub LICENSE file (fail-closed).",
                "files": {},
            }
        raise RuntimeError(f"{spec.corpus_id}: unrecognized license text")

    tree = _fetch_json(f"https://api.github.com/repos/{spec.repo}/git/trees/{sha}?recursive=1")
    candidates = [
        item
        for item in tree.get("tree", [])
        if item.get("type") == "blob"
        and any(
            (g in item["path"] if g.endswith("/") else item["path"].endswith(g))
            for g in spec.data_globs
        )
    ]
    candidates.sort(key=lambda item: item["path"])

    corpus_dir = DATA_DIR / spec.corpus_id
    corpus_dir.mkdir(parents=True, exist_ok=True)
    lic_path = corpus_dir / "LICENSE"
    lic_path.write_text(license_text, encoding="utf-8")

    files_manifest: dict[str, dict[str, Any]] = {
        "LICENSE": {
            "source_path": found_license_name,
            "sha256": hashlib.sha256(license_text.encode("utf-8")).hexdigest(),
            "bytes": len(license_text.encode("utf-8")),
        }
    }

    selected: list[dict[str, Any]] = []
    total_bytes = 0
    for item in candidates:
        size = int(item.get("size", 0))
        if total_bytes + size > MAX_FILE_BYTES and selected:
            continue
        selected.append(item)
        total_bytes += size

    def _download(item: dict[str, Any]) -> tuple[str, str, bytes]:
        rel_path = str(item["path"])
        return rel_path, Path(rel_path).name, _fetch_bytes(f"{raw_base}/{rel_path}")

    with ThreadPoolExecutor(max_workers=12) as pool:
        downloaded = list(pool.map(_download, selected))

    actual_bytes = 0
    for rel_path, out_name, content in downloaded:
        actual_bytes += len(content)
        (corpus_dir / out_name).write_bytes(content)
        files_manifest[out_name] = {
            "source_path": rel_path,
            "sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content),
        }

    return {
        "corpus_id": spec.corpus_id,
        "repo": spec.repo,
        "url": f"https://github.com/{spec.repo}/tree/{sha}",
        "pinned_sha": sha,
        "typology": spec.typology,
        "attribution": spec.attribution,
        "spdx": spdx,
        "license_source": found_license_name,
        "status": "ingested",
        "file_count": len(files_manifest) - 1,
        "total_data_bytes": actual_bytes,
        "files": files_manifest,
    }


def acquire_epidoc_schema() -> dict[str, Any]:
    url = "https://epidoc.stoa.org/schema/latest/tei-epidoc.rng"
    try:
        data = _fetch_bytes(url)
        if b"<grammar" not in data:
            return {"status": "not_verified", "url": url, "reason": "invalid RelaxNG payload"}
        SCHEMAS_DIR.mkdir(parents=True, exist_ok=True)
        out = SCHEMAS_DIR / "tei-epidoc.rng"
        out.write_bytes(data)
        return {
            "status": "pinned",
            "url": url,
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
        }
    except Exception as exc:
        return {"status": "not_verified", "url": url, "reason": str(exc)}


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    records = []
    for spec in CORPORA:
        try:
            rec = acquire_corpus(spec)
            records.append(rec)
            print(f"[{rec['status']}] {spec.corpus_id} ({rec['spdx']}) @ {rec['pinned_sha'][:12]}")
        except RuntimeError as exc:
            print(f"PREFLIGHT ABORT: {exc}", file=sys.stderr)
            return 2
    epidoc_schema = acquire_epidoc_schema()
    manifest = {
        "schema_version": "3b-license-manifest-1.0",
        "zero_nc_verified": True,
        "corpora": records,
        "epidoc_schema": epidoc_schema,
    }
    (DATA_DIR / "LICENSE_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
