# tests/test_bt_751_lot.py

from src.ted_and_doffin_to_ocds.converters.eforms.bt_751_lot import (
    merge_guarantee_required,
    parse_guarantee_required,
)

XML = """<ContractNotice xmlns="urn:oasis:names:specification:ubl:schema:xsd:ContractNotice-2"
    xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
    xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
    <cac:ProcurementProjectLot>
        <cbc:ID schemeName="Lot">LOT-0001</cbc:ID>
        <cac:TenderingTerms><cac:RequiredFinancialGuarantee>
            <cbc:GuaranteeTypeCode listName="tender-guarantee-required">false</cbc:GuaranteeTypeCode>
        </cac:RequiredFinancialGuarantee></cac:TenderingTerms>
    </cac:ProcurementProjectLot>
    <cac:ProcurementProjectLot>
        <cbc:ID schemeName="Lot">LOT-0002</cbc:ID>
        <cac:TenderingTerms><cac:RequiredFinancialGuarantee>
            <cbc:GuaranteeTypeCode listName="tender-guarantee-required">true</cbc:GuaranteeTypeCode>
            <cbc:Description>Wadium 10 000 PLN</cbc:Description>
        </cac:RequiredFinancialGuarantee></cac:TenderingTerms>
    </cac:ProcurementProjectLot>
    <cac:ProcurementProjectLot>
        <cbc:ID schemeName="Lot">LOT-0003</cbc:ID>
    </cac:ProcurementProjectLot>
</ContractNotice>"""


def test_parse_guarantee_required() -> None:
    result = parse_guarantee_required(XML)
    assert result == {
        "tender": {
            "lots": [
                {"id": "LOT-0001", "submissionTerms": {"requiresTenderGuarantee": False}},
                {"id": "LOT-0002", "submissionTerms": {"requiresTenderGuarantee": True}},
            ]
        }
    }


def test_parse_guarantee_required_absent() -> None:
    xml = XML.replace('listName="tender-guarantee-required"', 'listName="other"')
    assert parse_guarantee_required(xml) is None


def test_merge_keeps_deposits_guarantees() -> None:
    release = {
        "tender": {
            "lots": [
                {"id": "LOT-0002", "submissionTerms": {"depositsGuarantees": "Wadium"}}
            ]
        }
    }
    merge_guarantee_required(release, parse_guarantee_required(XML))
    lots = {lot["id"]: lot for lot in release["tender"]["lots"]}
    assert lots["LOT-0002"]["submissionTerms"] == {
        "depositsGuarantees": "Wadium",
        "requiresTenderGuarantee": True,
    }
    assert lots["LOT-0001"]["submissionTerms"] == {"requiresTenderGuarantee": False}


def test_merge_none() -> None:
    release = {}
    merge_guarantee_required(release, None)
    assert release == {}
