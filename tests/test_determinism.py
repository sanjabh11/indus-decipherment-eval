import hashlib
import json

from indus_eval.audit import write_audit_bundle


def test_repeated_runs_are_byte_reproducible_across_output_dirs(tmp_path) -> None:
    one = tmp_path / "one"
    two = tmp_path / "two"
    manifest_one = write_audit_bundle(one, seed=42)
    manifest_two = write_audit_bundle(two, seed=42)

    assert manifest_one["bundle_sha256"] == manifest_two["bundle_sha256"]
    assert manifest_one["bundle_sha256"] == (
        "686d1aa20e6ddd26be53f572cdcf466bf74cc0bb2dde15b161b8fce6ef66d679"
    )
    assert manifest_one["file_sha256"] == {
        "audit_card.md": "f86466bd59cba4ff45105335c95450c27cc8b5383c6044227df281c502ca9339",
        "audit_card.html": "5096621b2b5392cb18da04df8f719afe7c9e72e68282b65bac330f6fa1432f8e",
        "audit_card.json": "0e0f2d34f431df80e6dcf9472ff771e5e94769ee1da1f6ad7a2692beff02d440",
    }
    for name in ("audit_card.md", "audit_card.html", "audit_card.json", "manifest.json"):
        assert (one / name).read_bytes() == (two / name).read_bytes()
    assert hashlib.sha256((one / "manifest.json").read_bytes()).hexdigest() == (
        "96993d685ff7b277e8f645535fa6a8c17e2bdb9fa8b2be3a282c9510c021304f"
    )

    parsed = json.loads((one / "audit_card.json").read_text())
    assert len(parsed["cases"]) == 4
    assert "artifacts/" not in (one / "audit_card.json").read_text()
