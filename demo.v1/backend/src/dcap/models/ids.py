from datetime import datetime, timezone
from secrets import token_hex

from dcap.compat import StrEnum


class IDPrefix(StrEnum):
    COLLECTION = "col"
    CALL = "call"
    EXTRACT = "ext"
    STORAGE = "sto"
    INGESTION = "ing"
    ANALYSIS = "ana"
    WORKFLOW = "flow"
    STORE_TARGET = "store"
    RUN = "run"
    EVENT = "evt"
    DATASET = "ds"


def generate_id(prefix: IDPrefix, now: datetime | None = None) -> str:
    ts = (now or datetime.now(timezone.utc)).strftime("%Y%m%d%H%M%S")
    rand = token_hex(3)
    return f"{prefix.value}_{ts}_{rand}"


class IDFactory:
    @staticmethod
    def collection_id() -> str:
        return generate_id(IDPrefix.COLLECTION)

    @staticmethod
    def call_id() -> str:
        return generate_id(IDPrefix.CALL)

    @staticmethod
    def extract_id() -> str:
        return generate_id(IDPrefix.EXTRACT)

    @staticmethod
    def storage_id() -> str:
        return generate_id(IDPrefix.STORAGE)

    @staticmethod
    def ingestion_id() -> str:
        return generate_id(IDPrefix.INGESTION)

    @staticmethod
    def analysis_id() -> str:
        return generate_id(IDPrefix.ANALYSIS)

    @staticmethod
    def workflow_id() -> str:
        return generate_id(IDPrefix.WORKFLOW)

    @staticmethod
    def store_target_id() -> str:
        return generate_id(IDPrefix.STORE_TARGET)

    @staticmethod
    def run_id() -> str:
        return generate_id(IDPrefix.RUN)

    @staticmethod
    def event_id() -> str:
        return generate_id(IDPrefix.EVENT)

    @staticmethod
    def dataset_id() -> str:
        return generate_id(IDPrefix.DATASET)
