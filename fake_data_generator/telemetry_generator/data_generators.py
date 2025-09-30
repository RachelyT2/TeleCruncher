import random
import string
import struct
from typing import Dict, Any, List, Optional, Tuple

from .fault_injector import FaultInjector


class FieldGenerator:
    """Generic field generator for any telemetry schema"""

    _id_pools: Dict[str, List[str]] = {}
    _pool_size = 40

    @staticmethod
    def generate(field: Dict[str, Any], context: Dict[str, Any] = None) -> Any:
        """Generate a value for ANY field based on schema definition"""
        field_name = field.get("name", "").lower()
        field_type = field.get("type", "")
        bits = field.get("bits", 8)

        # 1. Const values
        if "const" in field:
            return field["const"]
        if "const" in field.get("original_info", {}):
            return field["original_info"]["const"]

        # 2. NA conditions
        if "na_conditions" in field and context:
            na_cond = field["na_conditions"]
            if na_cond and "field" in na_cond:
                cond_field = na_cond["field"]
                if cond_field in context and context[cond_field] in na_cond.get("values", []):
                    return field.get("na_value", 0xFFFF)

        # 3. Min/max constraints
        min_val, max_val = field.get("min"), field.get("max")
        if min_val is not None and max_val is not None:
            if "int" in field_type:
                return random.randint(min_val, max_val)
            elif "float" in field_type:
                return round(random.uniform(min_val, max_val), 2)

        # 4. Dependencies
        if "depends_on" in field.get("interpret", {}):
            depends_on = field["interpret"]["depends_on"]
            if context and depends_on in context:
                return FieldGenerator._generate_dependent(field, context[depends_on])

        # 5. Reserved fields
        if "reserved" in field_name:
            return 0

        # 6. Enums
        if field.get("values") or field.get("enum"):
            values = field.get("values", []) or list(field.get("enum", {}).values())
            return random.randint(0, len(values) - 1) if values else 0

        # 7. Bytes/ASCII fields
        if "bytes" in field_type:
            length = bits // 8
            return FieldGenerator._generate_id(field_name, length)

        # 8. Bitfield
        if field_type == "bitfield" or field.get("original_type") == "bitfield":
            max_val = (1 << bits) - 1
            return random.randint(0, min(max_val, 65535))

        # 9. CRC fields
        if "crc" in field_name:
            return 0

        # 10. Float types
        if "float" in field_type:
            return round(random.uniform(0, 100), 2)

        # 11. Integers
        if "uint" in field_type:
            max_constraint = (1 << bits) - 1
            return random.randint(0, min(max_constraint, 1000000))
        elif "int" in field_type:
            max_constraint = (1 << (bits - 1)) - 1
            return random.randint(-max_constraint, max_constraint)

        # 12. Default
        return random.randint(0, min(255, (1 << bits) - 1))

    @staticmethod
    def _generate_dependent(field: Dict[str, Any], dependency_value: Any) -> Any:
        """Generate values with dependencies"""
        fname = field.get("name", "").lower()
        if "value" in fname and "bits" in fname:
            if dependency_value == 0:  # FLOAT
                float_val = random.uniform(-1000, 1000)
                return struct.unpack('I', struct.pack('f', float_val))[0]
            elif dependency_value == 1:  # UINT
                return random.randint(0, 1000000)
            elif dependency_value == 2:  # INT
                return random.randint(-500000, 500000)
            elif dependency_value == 3:  # BOOL
                return random.randint(0, 1)
        return FieldGenerator.generate(field)

    @staticmethod
    def _generate_id(field_name: str, length: int) -> str:
        """Generate ID string with caching per field type"""
        if field_name not in FieldGenerator._id_pools:
            chars = string.ascii_uppercase + string.digits
            FieldGenerator._id_pools[field_name] = [
                ''.join(random.choices(chars, k=length))
                for _ in range(FieldGenerator._pool_size)
            ]
        return random.choice(FieldGenerator._id_pools[field_name])

    # ---- Backward compatibility helpers ----
    @staticmethod
    def generate_device_id() -> str:
        return FieldGenerator._generate_id("device_id", 8)

    @staticmethod
    def generate_enum_value(field: Dict[str, Any]) -> int:
        return FieldGenerator.generate(field)

    @staticmethod
    def generate_value_bits(value_type: int) -> int:
        return FieldGenerator._generate_dependent({"name": "value_bits"}, value_type)


class RecordDataPopulator:
    """Generic record populator with optional fault injection"""

    def __init__(self, schema_processor, fault_injector: Optional[FaultInjector] = None):
        self.schema_processor = schema_processor
        self.field_generator = FieldGenerator()
        self.fault_injector = fault_injector

    def populate(
        self,
        seq_id: int,
        timestamp: int,
        inject_faults: bool = False
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """Populate record data for schema"""
        data = self._generate_clean(seq_id, timestamp)
        fault_details: List[Dict[str, Any]] = []

        if inject_faults and self.fault_injector:
            from .types_and_enums import TelemetryRecord, RecordType
            temp_record = TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=timestamp,
                sequence_id=seq_id,
                data=data
            )
            faulty_record, fault_details = self.fault_injector.inject_faults(temp_record)
            data = faulty_record.data

        return data, fault_details

    def _generate_clean(self, seq_id: int, timestamp: int) -> Dict[str, Any]:
        """Generate clean (no-fault) record data"""
        data = {}
        for field in self.schema_processor.fields:
            data[field["name"]] = self.field_generator.generate(field, data)

        # Override sequence & timestamp
        for field in self.schema_processor.fields:
            fname = field["name"].lower()
            if "seq" in fname or "sequence" in fname:
                data[field["name"]] = seq_id
            elif "timestamp" in fname or "time" in fname:
                if "const" not in field:
                    data[field["name"]] = timestamp

        # Resolve dependencies
        for field in self.schema_processor.fields:
            if "depends_on" in field.get("interpret", {}):
                data[field["name"]] = self.field_generator.generate(field, data)

        return data

    # Fault injection controls
    def enable_fault_injection(self, fault_injector: FaultInjector):
        self.fault_injector = fault_injector

    def disable_fault_injection(self):
        self.fault_injector = None

    def get_fault_statistics(self) -> Optional[Dict[str, Any]]:
        return self.fault_injector.get_statistics() if self.fault_injector else None


# ---- Factory functions ----
def create_clean_populator(schema_processor):
    return RecordDataPopulator(schema_processor)

def create_development_populator(schema_processor, logger=None):
    from .fault_injector import create_development_fault_injector
    return RecordDataPopulator(schema_processor, create_development_fault_injector(schema_processor, logger))

def create_testing_populator(schema_processor, logger=None):
    from .fault_injector import create_testing_fault_injector
    return RecordDataPopulator(schema_processor, create_testing_fault_injector(schema_processor, logger))

def create_stress_populator(schema_processor, logger=None):
    from .fault_injector import create_stress_fault_injector
    return RecordDataPopulator(schema_processor, create_stress_fault_injector(schema_processor, logger))


# ---- Aliases for backward compatibility ----
FieldDataGenerator = FieldGenerator
FaultAwareRecordDataPopulator = RecordDataPopulator
