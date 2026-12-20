import logging

from lxml import etree

logger = logging.getLogger(__name__)

NAMESPACES = {
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "ext": "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "efac": "http://data.europa.eu/p27/eforms-ubl-extension-aggregate-components/1",
    "efext": "http://data.europa.eu/p27/eforms-ubl-extensions/1",
    "efbc": "http://data.europa.eu/p27/eforms-ubl-extension-basic-components/1",
}


TOTAL_TENDERS_CODE = "tenders"


def _total_tenders_count(lot_result: etree._Element) -> list[str]:
    """Return the BT-759 value that counts all tenders (BT-760 code "tenders").

    A LotResult lists one ReceivedSubmissionsStatistics per BT-760 type
    (t-sme, t-esubm, t-oth-eea, ...). Only the "tenders" type is the total
    number of tenders, so the other types must never become "bids". A
    statistic without any type code is kept for older notices. Without
    either, the lot gets no "bids" statistic instead of a wrong one.
    """
    stats = lot_result.xpath(
        "efac:ReceivedSubmissionsStatistics", namespaces=NAMESPACES
    )
    untyped: list[str] = []
    for stat in stats:
        codes = [
            code.strip()
            for code in stat.xpath(
                "efbc:StatisticsCode/text()", namespaces=NAMESPACES
            )
        ]
        value = stat.xpath("efbc:StatisticsNumeric/text()", namespaces=NAMESPACES)
        if not value:
            continue
        if TOTAL_TENDERS_CODE in codes:
            return value[:1]
        if not codes and not untyped:
            untyped = value[:1]
    return untyped


def parse_received_submissions_count(xml_content: str | bytes) -> dict | None:
    """Parse BT-759: Number of received submissions for lots.

    Only the statistic typed "tenders" (BT-760) is the number of tenders
    received; other types (SME, electronic, foreign, requests to participate)
    are handled by BT-760 under their own measures. Variants or multiple tenders
    from the same tenderer are counted as one.

    Args:
        xml_content: XML content to parse, either as string or bytes

    Returns:
        Optional[Dict]: Parsed data in format:
            {
                "bids": {
                    "statistics": [
                        {
                            "id": str,
                            "value": int,
                            "measure": "bids",
                            "relatedLot": str
                        }
                    ]
                }
            }
        Returns None if no relevant data found or on error

    """
    try:
        if isinstance(xml_content, str):
            xml_content = xml_content.encode("utf-8")
        root = etree.fromstring(xml_content)
        result = {"bids": {"statistics": []}}

        # Try both the extended path and a simpler direct path
        lot_results = root.xpath(
            "//efac:NoticeResult/efac:LotResult",
            namespaces=NAMESPACES,
        )

        if not lot_results:
            # Try original complex path if simple path didn't work
            lot_results = root.xpath(
                "/*/ext:UBLExtensions/ext:UBLExtension/ext:ExtensionContent"
                "/efext:EformsExtension/efac:NoticeResult/efac:LotResult",
                namespaces=NAMESPACES,
            )

        for lot_result in lot_results:
            lot_id = lot_result.xpath(
                "efac:TenderLot/cbc:ID[@schemeName='Lot' or (not(@schemeName) and not(../cbc:ID[@schemeName='Lot']))]/text()", namespaces=NAMESPACES
            )
            count = _total_tenders_count(lot_result)

            if lot_id and count:
                try:
                    submissions = int(count[0])
                    result["bids"]["statistics"].append(
                        {
                            "id": f"bids-{lot_id[0]}",
                            "value": submissions,
                            "measure": "bids",
                            "relatedLot": lot_id[0],
                        }
                    )
                    logger.info(
                        "Found %d submissions for lot %s", submissions, lot_id[0]
                    )
                except ValueError:
                    logger.warning("Invalid submission count: %s", count[0])

        return result if result["bids"]["statistics"] else None

    except Exception:
        logger.exception("Error processing submission counts")
        return None


def merge_received_submissions_count(
    release_json: dict, submissions_data: dict | None
) -> None:
    """Merge received submissions count data into the release JSON.

    Updates or adds submission statistics to bids.statistics array.

    Args:
        release_json: Main OCDS release JSON to update
        submissions_data: Submissions count data to merge, can be None

    Note:
        - Updates release_json in-place
        - Creates bids.statistics array if needed
        - Updates existing statistics by measure and relatedLot

    """
    if not submissions_data:
        logger.warning("No submission count data to merge")
        return

    bids = release_json.setdefault("bids", {})
    statistics = bids.setdefault("statistics", [])

    next_id = 1
    if statistics:
        existing_ids = [int(stat["id"]) for stat in statistics if stat["id"].isdigit()]
        if existing_ids:
            next_id = max(existing_ids) + 1

    for new_stat in submissions_data["bids"]["statistics"]:
        new_stat["id"] = str(next_id)
        # Ensure the measure field is set to "bids" per eForms guidance
        new_stat["measure"] = "bids"
        next_id += 1
        statistics.append(new_stat)

    logger.info(
        "Merged submission count data for %d lots",
        len(submissions_data["bids"]["statistics"]),
    )
