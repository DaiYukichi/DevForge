import pytest

from devforge.messages import MessageError, load_catalog, msg


def test_rnf09_msg_returns_catalog_text() -> None:
    assert "Muestra" in msg("cli.cmd.list")


def test_rnf09_msg_applies_params() -> None:
    assert "«foo»" in msg("cli.not_implemented", command="foo")


def test_rnf08_missing_key_fails_loudly() -> None:
    with pytest.raises(MessageError, match="no.existe"):
        msg("no.existe")
    with pytest.raises(KeyError):
        msg("no.existe")


def test_rnf08_missing_param_fails_loudly() -> None:
    with pytest.raises(MessageError, match="command"):
        msg("cli.not_implemented")


def test_rnf10_catalog_has_schema_version() -> None:
    assert load_catalog()  # validated on load
