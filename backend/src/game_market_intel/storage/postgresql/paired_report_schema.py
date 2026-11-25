"""SC74. The one authorized Clockwork Orchard paired experiment."""

from importlib.resources import files

CONTRACT = "gml-security-v74-paired-report-trial"
CONTROL = "paired_report_control(uuid,text)"
CLAIM = "paired_report_claim(uuid,uuid,text,text,uuid)"
RECEIPT = "paired_report_receipt(uuid,uuid,jsonb,jsonb,text,text)"
CHARGE = "paired_report_charge(jsonb,integer)"


def statement(name: str) -> str:
    if name not in {"table", "control", "claim", "receipt", "charge"}:
        raise ValueError("Unknown paired study definition.")
    return (
        files(__package__)
        .joinpath("paired_ledger_sql", name + ".sql")
        .read_text(encoding="utf-8")
    )
