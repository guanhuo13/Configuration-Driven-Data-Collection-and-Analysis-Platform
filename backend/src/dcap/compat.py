from enum import Enum

try:
    from enum import StrEnum as _StrEnum
except ImportError:
    class _StrEnum(str, Enum):
        pass

StrEnum = _StrEnum
