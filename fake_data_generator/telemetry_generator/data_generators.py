import random
import string
# import string_pool_size
import struct
from typing import Dict, Any, List, Optional, Tuple

from .fault_injector import FaultInjector


class FieldGenerator:
    """Generic field generator for any telemetry schema"""

    _id_pools: Dict[str, List[str]] = {}
    _pool_size = 10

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
        """Generate values with dependencies, honoring min/max if present"""
        fname = field.get("name", "").lower()
        dep_up = str(dependency_value).upper()

        # extract min/max from schema if defined
        min_val, max_val = field.get("min"), field.get("max")

        if "value" in fname and "bits" in fname:
            if dep_up in ("FLOAT", "FLOAT32", "FLOAT64"):
                low, high = (min_val, max_val) if min_val is not None and max_val is not None else (-1000, 1000)
                float_val = random.uniform(low, high)
                try:
                    return struct.unpack('I', struct.pack('f', float_val))[0]
                except struct.error:
                    return int(round(float_val))

            elif dep_up.startswith("UINT"):
                low, high = (min_val, max_val) if min_val is not None and max_val is not None else (0, 1000000)
                return random.randint(low, high)

            elif dep_up.startswith("INT"):
                low, high = (min_val, max_val) if min_val is not None and max_val is not None else (-500000, 500000)
                return random.randint(low, high)

            elif dep_up == "BOOL":
                return 1 if random.random() < 0.5 else 0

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
        # ts = data.get("timestamp", 0)
        # if not ts:
        #     ts = data.get("timestamp_ns", 0)
        # from datetime import datetime
        # readable = datetime.fromtimestamp(ts / 1e9)
        # print("Current time:", readable)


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
        data = {}
        fields_to_generate = list(self.schema_processor.fields)

        while fields_to_generate:
            progress = False 

            for field in fields_to_generate[:]:  
                fname = field["name"]
                depends_on = field.get("depends_on")
                rules = field.get("rules")

                if not depends_on or depends_on in data:
                    # check if rules and depends_on is satisfied
                    if depends_on and rules and isinstance(rules, dict) and depends_on in data:  # ⭐ הוסף isinstance
                        dep_value = data[depends_on]
                                                
                        # convet to enum if needed
                        dep_field = next((f for f in self.schema_processor.fields if f["name"] == depends_on), None)
                        if dep_field and dep_field.get("original_type", "").lower() == "enum":
                            dep_fvals = dep_field.get("values", [])
                            if isinstance(dep_value, int) and 0 <= dep_value < len(dep_fvals):
                                dep_value = dep_fvals[dep_value]
                        
                        # get allowed values
                        allowed_values = rules.get(dep_value, [])

                        if allowed_values:
                            data[fname] = random.choice(allowed_values)
                        else:
                            raise ValueError(f"No allowed values for {fname} when {depends_on}={dep_value}")

                    # only if no depends_on or no rules of dict type - generate normally
                    elif not (depends_on and isinstance(rules, dict)): 
                        data[fname] = self.field_generator.generate(field, data)
                    
                    fields_to_generate.remove(field)
                    progress = True

            if not progress:
                unresolved = [f["name"] for f in fields_to_generate if f.get("depends_on") not in data]
                raise ValueError(f"Unresolved dependencies: {unresolved}")
            
        if data.get("timestamp") is not None:
            data["timestamp"] = timestamp
        elif data.get("timestamp_ns") is not None:
            data["timestamp_ns"] = timestamp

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
