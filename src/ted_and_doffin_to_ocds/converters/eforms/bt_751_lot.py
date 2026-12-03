# converters/bt_751_lot.py

import logging

from lxml import etree

logger = logging.getLogger(__name__)

NAMESPACES = {
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
}

TRUE_VALUES = {"true", "1"}
FALSE_VALUES = {"false", "0"}


def parse_guarantee_required(xml_content: str | bytes) -> dict | None:
    """Parse whether a tender guarantee is required for each lot (BT-751-Lot).

    The OCDS for eForms profile discards BT-751; this converter keeps it in the
    extension field ``submissionTerms.requiresTenderGuarantee`` (bool), so that
    consumers can tell "no guarantee required" apart from "not stated".

    Returns:
        {"tender": {"lots": [{"id": str,
                              "submissionTerms": {"requiresTenderGuarantee": bool}}]}}
        or None when no lot states it.

    """
    if isinstance(xml_content, str):
        xml_content = xml_content.encode("utf-8")
    root = etree.fromstring(xml_content)

    result = {"tender": {"lots": []}}
    lots = root.xpath(
        "//cac:ProcurementProjectLot[cbc:ID/@schemeName='Lot']", namespaces=NAMESPACES
    )
    for lot in lots:
        lot_id = lot.xpath("cbc:ID/text()", namespaces=NAMESPACES)[0]
        codes = lot.xpath(
            "cac:TenderingTerms/cac:RequiredFinancialGuarantee/"
            "cbc:GuaranteeTypeCode[@listName='tender-guarantee-required']/text()",
            namespaces=NAMESPACES,
        )
        if not codes:
            continue
        value = codes[0].strip().lower()
        if value in TRUE_VALUES:
            required = True
        elif value in FALSE_VALUES:
            required = False
        else:
            logger.warning("Unknown BT-751 value %r for lot %s", codes[0], lot_id)
            continue
        result["tender"]["lots"].append(
            {"id": lot_id, "submissionTerms": {"requiresTenderGuarantee": required}}
        )

    return result if result["tender"]["lots"] else None


def merge_guarantee_required(release_json: dict, data: dict | None) -> None:
    """Merge BT-751 data into tender.lots[].submissionTerms (in place)."""
    if not data:
        logger.info("No guarantee required data to merge")
        return

    existing_lots = release_json.setdefault("tender", {}).setdefault("lots", [])
    for new_lot in data["tender"]["lots"]:
        existing_lot = next(
            (lot for lot in existing_lots if lot["id"] == new_lot["id"]), None
        )
        if existing_lot:
            existing_lot.setdefault("submissionTerms", {}).update(
                new_lot["submissionTerms"]
            )
        else:
            existing_lots.append(new_lot)

    logger.info("Merged guarantee required data for %d lots", len(data["tender"]["lots"]))
