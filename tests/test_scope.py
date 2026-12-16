from pathlib import Path


def test_no_external_adapters_or_network_calls_in_synthetic_milestone() -> None:
    src = Path("src/indus_eval")
    assert not (src / "adapters").exists()
    forbidden = ("requests.", "httpx", "urllib.request", "socket.", "openai", "anthropic")
    offenders: list[str] = []
    for path in src.rglob("*.py"):
        text = path.read_text()
        for needle in forbidden:
            if needle in text:
                offenders.append(f"{path}:{needle}")
    assert offenders == []
