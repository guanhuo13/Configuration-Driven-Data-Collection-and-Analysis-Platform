from dcap.compat import StrEnum


class NodeType(StrEnum):
    COLLECTION = "collection"
    STORAGE = "storage"
    ANALYSIS = "analysis"


class ArtifactType(StrEnum):
    RAW_HTTP = "raw_http"
    HTML = "html"
    JSON = "json"
    CSV = "csv"
    TABLE = "table"
    QUERY_RESULT = "query_result"
    EXCEL = "excel"


class NodeStatus(StrEnum):
    WAITING = "waiting"
    READY = "ready"
    RUNNING = "running"
    RETRYING = "retrying"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RunStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


class FailurePolicy(StrEnum):
    FAIL_FAST = "fail_fast"
    CONTINUE_ON_ERROR = "continue_on_error"
