import random, string, struct
from typing import Dict, Any, List, Tuple, Optional

class GenericFieldGenerator:
    """Generic generator supporting enums, constraints and semantic GPU patterns"""

    _device_pool, _pool_size = None, 40

    @classmethod
    def _init_device_pool(cls):
        if cls._device_pool is None:
            chars = string.ascii_uppercase + string.digits
            cls._device_pool = {''.join(random.choices(chars, k=8)) for _ in range(cls._pool_size)}

    @classmethod
    def device_id(cls) -> str:
        cls._init_device_pool()
        return random.choice(list(cls._device_pool))

    @staticmethod
    def value_bits(vtype: int) -> int:
        if vtype == 0:  # float32
            return struct.unpack('I', struct.pack('f', random.uniform(-1e3, 1e3)))[0]
        if vtype == 1: return random.randint(0, (1 << 48) - 1)
        if vtype == 2: return random.randint(-(1 << 47), (1 << 47) - 1) & ((1 << 64) - 1)
        if vtype == 3: return random.randint(0, 1)
        return random.randint(0, 2**32 - 1)

    @staticmethod
    def typed_value(field: Dict[str, Any], ctx: Dict[str, Any]) -> Any:
        t, bits = field.get("type", "uint8"), field.get("bits", 8)
        vals, lo, hi = field.get("values"), field.get("min"), field.get("max")
        if vals: return random.randrange(len(vals))
        if lo is not None or hi is not None:
            if "float" in t: return random.uniform(lo or -1e3, hi or 1e3)
            return random.randint(lo or 0, hi or (1 << bits) - 1)
        if "uint" in t: return random.randint(0, (1 << bits) - 1)
        if "int" in t: return random.randint(-(1 << (bits - 1)), (1 << (bits - 1)) - 1)
        if "float" in t: return random.uniform(-1e3, 1e3)
        if "bytes" in t: return ''.join(random.choices(string.ascii_letters+string.digits, k=bits//8))
        return 0

    @classmethod
    def generate(cls, field: Dict[str, Any], ctx: Dict[str, Any]) -> Any:
        name, desc = field.get("name","").lower(), field.get("desc","").lower()
        if "const" in field: return field["const"]
        if "device_id" in name and "ascii" in desc: return cls.device_id()
        if "seq" in name: return ctx.get("_seq", 0)
        if "timestamp" in name: return ctx.get("_ts", 0)
        return cls.typed_value(field, ctx)


class GenericRecordPopulator:
    """Schema-agnostic record populator with optional fault injection"""

    def __init__(self, schema_processor, fault_injector=None):
        self.schema, self.fault_injector = schema_processor, fault_injector
        self.gen = GenericFieldGenerator

    def populate(self, seq: int, ts: int, inject_faults: bool=True) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        ctx = {"_seq": seq, "_ts": ts}
        data = {f["name"]: self.gen.generate(f, ctx) for f in self.schema.fields}
        faults = []
        if inject_faults and self.fault_injector:
            rec = self.fault_injector.wrap(data, seq, ts)
            data, faults = rec.data, rec.faults
        return data, faults