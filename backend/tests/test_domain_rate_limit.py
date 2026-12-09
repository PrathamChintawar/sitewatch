import pytest

from app.workers.domain_rate_limit import normalize_hostname


def test_normalize_hostname_is_lowercase_idna_without_terminal_dot() -> None:
    assert normalize_hostname("BÜCHER.Example.") == "xn--bcher-kva.example"


@pytest.mark.parametrize("hostname", ["", ".", "x" * 254])
def test_normalize_hostname_rejects_empty_or_oversized_names(
    hostname: str,
) -> None:
    with pytest.raises(ValueError, match="valid hostname"):
        normalize_hostname(hostname)
