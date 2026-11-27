"""to_charter round-trips every protocol fixture through charter and back."""

from pathlib import Path

import pytest

from flint.ail import CannotPrint, compile_charter, to_charter
from flint.ail import load_protocol_file

PROTOCOLS_DIR = Path(__file__).parent / "protocols"


@pytest.mark.parametrize("path", sorted(PROTOCOLS_DIR.glob("*.charter")), ids=lambda p: p.name)
def test_charter_fixture_prints_stably(path: Path):
    protocols = compile_charter(path.read_text())
    for name, protocol in protocols.items():
        if name == "ReviewedCollection":
            continue  # a normalized composite, see test_composite_has_no_charter_form
        printed = to_charter(protocol)
        assert compile_charter(printed)[name] == protocol, name
        assert to_charter(compile_charter(printed)[name]) == printed, name


def test_composite_has_no_charter_form():
    composite = compile_charter((PROTOCOLS_DIR / "composition.charter").read_text())["ReviewedCollection"]
    with pytest.raises(CannotPrint, match="namespaced name"):
        to_charter(composite)


def test_printed_layout():
    source = to_charter(load_protocol_file(PROTOCOLS_DIR / "refund.charter"))
    assert source.startswith(
        "roleType Service { }\nroleType User { }\n\nprotocol Refund {\n  roles {\n    carrier: Service;\n    customer: User;\n"
    )
    assert "    returnId: String @key;\n" in source
    assert "    support -> customer.Approve {\n      in returnId;\n      out decision;\n      out label;\n      nil rejection;\n    }\n" in source
    assert "    label: String @private;\n" in source
    assert "    decision: String;\n" in source
