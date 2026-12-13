"""FurniFlow pipeline: runs the agents in order.

ingestion -> extraction -> review -> posting
"""
from __future__ import annotations


def run_pipeline(chat_export_path: str) -> None:
    """Run the full FurniFlow pipeline on a WhatsApp chat export.

    Stub: each stage is added as its agent is built.
    """
    raise NotImplementedError("Pipeline stages are not wired up yet.")
