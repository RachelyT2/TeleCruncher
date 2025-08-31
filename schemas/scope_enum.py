from enum import Enum, auto

class ScopeEnum(Enum):
    DEVICE = auto()
    BLOCK = auto()
    THREAD = auto()
