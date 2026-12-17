import pytest

from indus_eval.cli import main


@pytest.mark.parametrize(
    "probe",
    (
        "artifact-overlap",
        "mould-overlap",
        "exact-overlap",
        "out-of-range-fold",
        "mixed-fold",
    ),
)
def test_invalid_integrity_probes_fail_closed_before_output(tmp_path, capsys, probe) -> None:
    out = tmp_path / "invalid-probe-output"

    code = main(
        ["audit-calibration", "--out", str(out), "--seed", "42", "--integrity-probe", probe]
    )

    captured = capsys.readouterr()
    assert code == 2
    assert "LeakageError" in captured.err
    assert "scoring aborted before artifact generation" in captured.err
    assert not out.exists()


def test_invalid_probe_does_not_invoke_scoring(tmp_path, capsys, monkeypatch) -> None:
    out = tmp_path / "invalid-probe-output"

    def forbidden_scoring(*args, **kwargs) -> None:
        raise AssertionError("scoring was invoked before leak validation completed")

    monkeypatch.setattr("indus_eval.cli.write_calibration_audit_bundle", forbidden_scoring)

    code = main(
        [
            "audit-calibration",
            "--out",
            str(out),
            "--seed",
            "42",
            "--integrity-probe",
            "exact-overlap",
        ]
    )

    captured = capsys.readouterr()
    assert code == 2
    assert "LeakageError" in captured.err
    assert not out.exists()


def test_valid_transitive_grouped_integrity_probe_passes_without_scoring(tmp_path, capsys) -> None:
    out = tmp_path / "valid-probe-output"

    code = main(
        [
            "audit-calibration",
            "--out",
            str(out),
            "--seed",
            "42",
            "--integrity-probe",
            "transitive-valid",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert "integrity_probe=pass" in captured.out
    assert not out.exists()


def test_nonempty_output_directory_fails_closed_before_scoring(
    tmp_path, capsys, monkeypatch
) -> None:
    out = tmp_path / "occupied-output"
    out.mkdir()
    sentinel = out / "sentinel.txt"
    sentinel.write_text("do not overwrite", encoding="utf-8")

    def forbidden_scoring(*args, **kwargs) -> None:
        raise AssertionError("scoring was invoked despite a non-clean output directory")

    monkeypatch.setattr("indus_eval.audit.run_calibration_audit", forbidden_scoring)

    code = main(["audit-calibration", "--out", str(out), "--seed", "42"])

    captured = capsys.readouterr()
    assert code == 2
    assert "OutputDirectoryNotEmptyError" in captured.err
    assert sentinel.read_text(encoding="utf-8") == "do not overwrite"
    assert sorted(path.name for path in out.iterdir()) == ["sentinel.txt"]
