"""The printer round-trips every protocol fixture through charter and back."""

from pathlib import Path

import pytest

from charter.ail import CannotPrint, Charters, Printer
from charter.ail import Charters

PROTOCOLS_DIR = Path(__file__).parent / "protocols"


@pytest.mark.parametrize("path", sorted(PROTOCOLS_DIR.glob("*.charter")), ids=lambda p: p.name)
def test_charter_fixture_prints_stably(path: Path):
    protocols = Charters().compile(path.read_text())
    for name, protocol in protocols.items():
        if name == "ReviewedCollection":
            continue  # a normalized composite, see test_composite_has_no_charter_form
        printed = Printer(protocol).text()
        assert Charters().compile(printed)[name] == protocol, name
        assert Printer(Charters().compile(printed)[name]).text() == printed, name


def test_composite_has_no_charter_form():
    composite = Charters().compile((PROTOCOLS_DIR / "composition.charter").read_text())["ReviewedCollection"]
    with pytest.raises(CannotPrint, match="namespaced name"):
        Printer(composite).text()


def test_printed_layout():
    source = Printer(Charters().read_file(PROTOCOLS_DIR / "refund.charter")).text()
    assert source.startswith(
        "roleType Service { }\nroleType User { }\n\nprotocol Refund {\n  roles {\n    carrier: Service;\n    customer: User;\n"
    )
    assert "    returnId: String @key;\n" in source
    assert "    support -> customer.Approve {\n      in returnId;\n      out decision;\n      out label;\n      nil rejection;\n    }\n" in source
    assert "    label: String @private;\n" in source
    assert "    decision: String;\n" in source
