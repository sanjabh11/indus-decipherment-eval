import json

from indus_eval.audit import write_audit_bundle


def test_repeated_runs_are_byte_reproducible_across_output_dirs(tmp_path) -> None:
    one = tmp_path / "one"
    two = tmp_path / "two"
    manifest_one = write_audit_bundle(one, seed=42)
    manifest_two = write_audit_bundle(two, seed=42)

    assert manifest_one["bundle_sha256"] == manifest_two["bundle_sha256"]
    for name in ("audit_card.md", "audit_card.html", "audit_card.json", "manifest.json"):
        assert (one / name).read_bytes() == (two / name).read_bytes()

    parsed = json.loads((one / "audit_card.json").read_text())
    assert len(parsed["cases"]) == 4
    assert "artifacts/" not in (one / "audit_card.json").read_text()
