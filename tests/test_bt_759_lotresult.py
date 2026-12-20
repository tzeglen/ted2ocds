from src.ted_and_doffin_to_ocds.converters.eforms.bt_759_lotresult import (
    merge_received_submissions_count,
    parse_received_submissions_count,
)


def test_parse_received_submissions_count() -> None:
    xml_content = """
    <root xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
          xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
          xmlns:efac="http://data.europa.eu/p27/eforms-ubl-extension-aggregate-components/1"
          xmlns:efbc="http://data.europa.eu/p27/eforms-ubl-extension-basic-components/1">
        <efac:NoticeResult>
            <efac:LotResult>
                <efac:TenderLot>
                    <cbc:ID schemeName="Lot">LOT-0001</cbc:ID>
                </efac:TenderLot>
                <efac:ReceivedSubmissionsStatistics>
                    <efbc:StatisticsNumeric>5</efbc:StatisticsNumeric>
                </efac:ReceivedSubmissionsStatistics>
            </efac:LotResult>
        </efac:NoticeResult>
    </root>
    """
    result = parse_received_submissions_count(xml_content)
    assert result is not None
    assert "bids" in result
    assert "statistics" in result["bids"]
    assert len(result["bids"]["statistics"]) == 1
    stat = result["bids"]["statistics"][0]
    assert stat["id"] == "bids-LOT-0001"
    assert stat["measure"] == "bids"
    assert stat["value"] == 5
    assert stat["relatedLot"] == "LOT-0001"


def test_merge_received_submissions_count() -> None:
    release_json = {"bids": {"statistics": []}}
    received_submissions_data = {
        "bids": {
            "statistics": [
                {
                    "id": "bids-LOT-0001",
                    "measure": "bids",
                    "value": 5,
                    "relatedLot": "LOT-0001",
                },
            ],
        },
    }
    merge_received_submissions_count(release_json, received_submissions_data)
    assert len(release_json["bids"]["statistics"]) == 1
    stat = release_json["bids"]["statistics"][0]
    assert stat["id"] == "1"
    assert stat["measure"] == "bids"
    assert stat["value"] == 5
    assert stat["relatedLot"] == "LOT-0001"


def _notice(*lot_results: str) -> str:
    return f"""
    <root xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
          xmlns:efac="http://data.europa.eu/p27/eforms-ubl-extension-aggregate-components/1"
          xmlns:efbc="http://data.europa.eu/p27/eforms-ubl-extension-basic-components/1">
        <efac:NoticeResult>{"".join(lot_results)}</efac:NoticeResult>
    </root>
    """


def _lot_result(lot_id: str, *stats: tuple[str, int]) -> str:
    body = "".join(
        "<efac:ReceivedSubmissionsStatistics>"
        f'<efbc:StatisticsCode listName="received-submission-type">{code}</efbc:StatisticsCode>'
        f"<efbc:StatisticsNumeric>{value}</efbc:StatisticsNumeric>"
        "</efac:ReceivedSubmissionsStatistics>"
        for code, value in stats
    )
    return (
        f"<efac:LotResult>{body}<efac:TenderLot>"
        f'<cbc:ID schemeName="Lot">{lot_id}</cbc:ID></efac:TenderLot></efac:LotResult>'
    )


def _bids(xml_content: str) -> dict[str, int]:
    result = parse_received_submissions_count(xml_content)
    if result is None:
        return {}
    return {s["relatedLot"]: s["value"] for s in result["bids"]["statistics"]}


def test_uses_tenders_code_when_not_first() -> None:
    xml_content = _notice(
        _lot_result("LOT-0001", ("t-oth-eea", 0), ("t-sme", 1), ("tenders", 3)),
        _lot_result("LOT-0002", ("t-esubm", 2), ("t-micro", 1), ("tenders", 2)),
    )
    assert _bids(xml_content) == {"LOT-0001": 3, "LOT-0002": 2}


def test_other_types_without_tenders_give_no_bids() -> None:
    # Before the fix t-oth-eea=0 became "0 tenders" and t-sme=1 "1 tender".
    xml_content = _notice(
        _lot_result("LOT-0001", ("t-oth-eea", 0), ("t-esubm", 4)),
        _lot_result("LOT-0002", ("t-sme", 1)),
        _lot_result("LOT-0003", ("t-esubm", 2)),
    )
    assert parse_received_submissions_count(xml_content) is None


def test_requests_to_participate_are_not_tenders() -> None:
    xml_content = _notice(
        _lot_result("LOT-0001", ("part-req", 5), ("tenders", 0)),
        _lot_result("LOT-0002", ("part-req", 4)),
    )
    assert _bids(xml_content) == {"LOT-0001": 0}


def test_lot_result_without_statistics_gives_no_bids() -> None:
    assert parse_received_submissions_count(_notice(_lot_result("LOT-0001"))) is None
