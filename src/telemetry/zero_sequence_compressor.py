class ZeroSequenceCompressor:
    def __init__(self):
        # Dictionary to track if a source is currently in a zero sequence
        self.in_zero_sequence = {}      
        
        # Store the first zero record for each source
        self.first_zero_record = {}     
        
        # Store the last zero record for each source
        self.last_zero_record = {}      

    def filter(self, source_id: str, record: dict) -> list:
        # Get the value from the record, defaulting to 0
        value = record.get("value_bits", 0)
        
        # List to collect records to output
        out = []
        
        # Check if this source is already in a zero sequence
        in_zero_seq = self.in_zero_sequence.get(source_id, False)

        if value == 0:
            # If entering a zero sequence for the first time
            if not in_zero_seq:
                self.first_zero_record[source_id] = record  # Save the first zero
                self.in_zero_sequence[source_id] = True
            # Always update the last zero
            self.last_zero_record[source_id] = record
            
        else:
            #  Close all open zero sequences for all sources
            for open_source in list(self.first_zero_record.keys()):
                first = self.first_zero_record.pop(open_source, None)
                last = self.last_zero_record.pop(open_source, None)
                
                # Append first zero record if exists
                if first:
                    out.append(first)
                
                # Append last zero record if it's different from first
                if last and last is not first:
                    out.append(last)
                
                # Mark the source as no longer in a zero sequence
                self.in_zero_sequence[open_source] = False

            # Append the current non-zero record
            out.append(record)

        return out

    def flush_all(self) -> list:
        """
        Close all open zero sequences – call at the end of a batch
        """
        out = []
        
        # Iterate over all sources that still have open zero sequences
        for source_id in list(self.first_zero_record.keys()):
            first = self.first_zero_record.pop(source_id, None)
            last = self.last_zero_record.pop(source_id, None)
            
            # Append first zero record if exists
            if first:
                out.append(first)
            
            # Append last zero record if it's different from first
            if last and last is not first:
                out.append(last)
        
        # Clear all state
        self.in_zero_sequence.clear()
        
        return out