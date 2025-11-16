
class ZeroSequenceCompressor:
    def __init__(self):
        # Tracks whether each source_id is currently in a zero sequence
        self.in_zero_sequence = {}
        # Stores the first zero record for each source_id
        self.first_zero_record = {}
        # Stores the last zero record for each source_id
        self.last_zero_record = {}

    def is_zero_record(self, record: dict) -> bool:
        """
        Determines if a record is considered "all zeros".
        Only checks specific numeric fields.
        Returns True if all numeric values are 0.
        Returns False if no numeric fields are present or any numeric value is non-zero.
        """
        numeric_fields = [
            "l1_hits", "l1_misses", "l1_evictions", "l1_bytes",
            "l2_hits", "l2_misses", "l2_evictions", "l2_bytes",
            "value_bits", "value_float", "error_count"
        ]
        numeric_values = []
        for key in numeric_fields:
            if key in record:
                v = record[key]
                try:
                    v = float(v)  # Convert to float to handle numeric strings or other numeric types
                except (ValueError, TypeError):
                    continue  # Skip non-numeric or invalid values
                numeric_values.append(v)
        if not numeric_values:
            return False  # If no numeric fields were found, treat record as non-zero
        return all(v == 0 for v in numeric_values)

    def filter(self, source_id: str, record: dict) -> list:
        """
        Processes a single record and returns a list of records for output.
        Implements zero-sequence compression:
        - Keeps the first and last zero record in a sequence.
        - Non-zero records terminate any open zero sequences.
        """
        out = []
        in_zero_seq = self.in_zero_sequence.get(source_id, False)

        if self.is_zero_record(record):
            if not in_zero_seq:
                # Start of a new zero sequence
                self.first_zero_record[source_id] = record
                self.in_zero_sequence[source_id] = True
            # Always update the last zero record
            self.last_zero_record[source_id] = record
        else:
            # End all open zero sequences for all sources
            for open_source in list(self.first_zero_record.keys()):
                first = self.first_zero_record.pop(open_source, None)
                last = self.last_zero_record.pop(open_source, None)
                if first:
                    out.append(first)
                if last and last is not first:
                    out.append(last)
                self.in_zero_sequence[open_source] = False

            # Add the current non-zero record to output
            out.append(record)

        return out

    def flush_all(self) -> list:
        """
        Flushes all remaining zero sequences at the end of processing.
        Returns a list of all first and last records of open zero sequences.
        Clears the internal state after flushing.
        """
        out = []
        for source_id in list(self.first_zero_record.keys()):
            first = self.first_zero_record.pop(source_id, None)
            last = self.last_zero_record.pop(source_id, None)
            if first:
                out.append(first)
            if last and last is not first:
                out.append(last)
        self.in_zero_sequence.clear()
        return out
