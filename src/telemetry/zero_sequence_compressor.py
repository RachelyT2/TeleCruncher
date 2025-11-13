# class ZeroSequenceCompressor:
#     def __init__(self):
#         # Dictionary to track if a source is currently in a zero sequence
#         self.in_zero_sequence = {}      
        
#         # Store the first zero record for each source
#         self.first_zero_record = {}     
        
#         # Store the last zero record for each source
#         self.last_zero_record = {}      

#     def filter(self, source_id: str, record: dict) -> list:
#         # Get the value from the record, defaulting to 0
#         value = record.get("value_bits", 0)
        
#         # List to collect records to output
#         out = []
        
#         # Check if this source is already in a zero sequence
#         in_zero_seq = self.in_zero_sequence.get(source_id, False)

#         if value == 0:
#             # If entering a zero sequence for the first time
#             if not in_zero_seq:
#                 self.first_zero_record[source_id] = record  # Save the first zero
#                 self.in_zero_sequence[source_id] = True
#             # Always update the last zero
#             self.last_zero_record[source_id] = record
            
#         else:
#             #  Close all open zero sequences for all sources
#             for open_source in list(self.first_zero_record.keys()):
#                 first = self.first_zero_record.pop(open_source, None)
#                 last = self.last_zero_record.pop(open_source, None)
                
#                 # Append first zero record if exists
#                 if first:
#                     out.append(first)
                
#                 # Append last zero record if it's different from first
#                 if last and last is not first:
#                     out.append(last)
                
#                 # Mark the source as no longer in a zero sequence
#                 self.in_zero_sequence[open_source] = False

#             # Append the current non-zero record
#             out.append(record)

#         return out

#     def flush_all(self) -> list:
#         """
#         Close all open zero sequences – call at the end of a batch
#         """
#         out = []
        
#         # Iterate over all sources that still have open zero sequences
#         for source_id in list(self.first_zero_record.keys()):
#             first = self.first_zero_record.pop(source_id, None)
#             last = self.last_zero_record.pop(source_id, None)
            
#             # Append first zero record if exists
#             if first:
#                 out.append(first)
            
#             # Append last zero record if it's different from first
#             if last and last is not first:
#                 out.append(last)
        
#         # Clear all state
#         self.in_zero_sequence.clear()
        
#         return out




# class ZeroSequenceCompressor:
#     def __init__(self):
#         # State dictionaries
#         self.in_zero_sequence = {}      
#         self.first_zero_record = {}     
#         self.last_zero_record = {}      

#     def _get_value(self, record: dict):
#         """
#         מחזירה את הערך המרכזי מתוך הרשומה — לפי עדיפות.
#         אם אין שדה ספציפי, מחפשת כל שדה מספרי ראשון.
#         """
#         # בדיקה לפי שמות אפשריים
#         for key in ("VALUE_BITS", "value_bits", "value_float", "value", "val"):
#             if key in record:
#                 return record[key]
        
#         # fallback: מחפש ערך מספרי כלשהו
#         for v in record.values():
#             if isinstance(v, (int, float)):
#                 return v
#         return None

#     def _is_zero(self, record: dict) -> bool:
#         """
#         מחזירה True אם הרשומה נחשבת אפסית:
#         - אם יש ערך מרכזי — בודקת אם הוא אפס
#         - אחרת, בודקת שכל השדות המספריים הם אפס
#         """
#         value = self._get_value(record)
#         if value is not None:
#             return value == 0
        
#         # בודק שכל המספריים הם אפס
#         for v in record.values():
#             if isinstance(v, (int, float)) and v != 0:
#                 return False
#         return True

#     def filter(self, source_id: str, record: dict) -> list:
#         """
#         מקבלת רשומה ומחזירה רשימות לסינון.
#         אם נוצר רצף אפסים — שומר רק את הראשון והאחרון.
#         """
#         is_zero = self._is_zero(record)
#         out = []
#         in_zero_seq = self.in_zero_sequence.get(source_id, False)

#         if is_zero:
#             # התחלת רצף אפסים
#             if not in_zero_seq:
#                 self.first_zero_record[source_id] = record
#                 self.in_zero_sequence[source_id] = True
#             # מעדכן את האחרון
#             self.last_zero_record[source_id] = record
#         else:
#             # סיום רצף אפסים — פלט ראשון ואחרון
#             for open_source in list(self.first_zero_record.keys()):
#                 first = self.first_zero_record.pop(open_source, None)
#                 last = self.last_zero_record.pop(open_source, None)

#                 if first:
#                     out.append(first)
#                 if last and last is not first:
#                     out.append(last)

#                 self.in_zero_sequence[open_source] = False

#             # הרשומה הלא-אפסית עצמה תמיד תצא
#             out.append(record)

#         return out

#     def flush_all(self) -> list:
#         """
#         מסיים את כל רצפי האפסים הפתוחים ומחזיר את כל הרשומות הרלוונטיות.
#         """
#         out = []
#         for source_id in list(self.first_zero_record.keys()):
#             first = self.first_zero_record.pop(source_id, None)
#             last = self.last_zero_record.pop(source_id, None)

#             if first:
#                 out.append(first)
#             if last and last is not first:
#                 out.append(last)

#         self.in_zero_sequence.clear()
#         return out


# #כמעט על הכל
# class ZeroSequenceCompressor:
#     def __init__(self):
#         self.in_zero_sequence = False
#         self.first_zero_record = None
#         self.last_zero_record = None

#     def get_value(self, record: dict):
#         numeric_fields = [
#             "l1_hits", "l1_misses", "l1_evictions", "l1_bytes",
#             "l2_hits", "l2_misses", "l2_evictions", "l2_bytes",
#             "value_bits", "value_float", "error_count"
#         ]
#         for field in numeric_fields:
#             if field in record and record[field] != 0:
#                 return record[field]
#         return 0

#     def filter(self, record: dict) -> list:
#         value = self.get_value(record)
#         out = []

#         if value == 0:
#             if not self.in_zero_sequence:
#                 self.first_zero_record = record
#                 self.in_zero_sequence = True
#             self.last_zero_record = record
#         else:
#             if self.in_zero_sequence:
#                 if self.first_zero_record:
#                     out.append(self.first_zero_record)
#                 if self.last_zero_record:
#                     out.append(self.last_zero_record)
#                 self.in_zero_sequence = False
#                 self.first_zero_record = None
#                 self.last_zero_record = None
#             out.append(record)

#         return out

#     def flush_all(self) -> list:
#         out = []
#         if self.first_zero_record:
#             out.append(self.first_zero_record)
#         if self.last_zero_record:
#             out.append(self.last_zero_record)
#         self.in_zero_sequence = False
#         self.first_zero_record = None
#         self.last_zero_record = None
#         return out




# # #לא עובד על 2
# class ZeroSequenceCompressor:
#     def __init__(self):
#         self.in_zero_sequence = False
#         self.first_zero_record = None
#         self.last_zero_record = None

#     def is_zero_record(self, record: dict) -> bool:
#         """בודק אם כל השדות המספריים ברשומה הם אפס"""
#         for key, value in record.items():
#             if isinstance(value, (int, float)) and value != 0:
#                 return False
#         return True

#     def filter(self, record: dict) -> list:
#         out = []

#         if self.is_zero_record(record):
#             if not self.in_zero_sequence:
#                 self.first_zero_record = record
#                 self.in_zero_sequence = True
#             self.last_zero_record = record
#         else:
#             if self.in_zero_sequence:
#                 # שמירת ראשון ואחרון של רצף אפסים
#                 if self.first_zero_record:
#                     out.append(self.first_zero_record)
#                 if self.last_zero_record and self.last_zero_record is not self.first_zero_record:
#                     out.append(self.last_zero_record)
#                 # איפוס הרצף
#                 self.in_zero_sequence = False
#                 self.first_zero_record = None
#                 self.last_zero_record = None
#             out.append(record)

#         return out

#     def flush_all(self) -> list:
#         """מחזיר את כל רצפי האפסים שנותרו פתוחים"""
#         out = []
#         if self.first_zero_record:
#             out.append(self.first_zero_record)
#         if self.last_zero_record and self.last_zero_record is not self.first_zero_record:
#             out.append(self.last_zero_record)
#         self.in_zero_sequence = False
#         self.first_zero_record = None
#         self.last_zero_record = None
#         return out


#לא עובד
# class ZeroSequenceCompressor:
#     def __init__(self):
#         self.in_zero_sequence = {}
#         self.first_zero_record = {}
#         self.last_zero_record = {}

#     def is_zero_record(self, record):
#         numeric_fields = [
#             "l1_hits", "l1_misses", "l1_evictions", "l1_bytes",
#             "l2_hits", "l2_misses", "l2_evictions", "l2_bytes"
#         ]
#         return all(record.get(f, 0) == 0 for f in numeric_fields)

#     def filter(self, record):
#         key = (record["device_id_ascii"], record["gpu_index"], record["scope"])
#         out = []

#         if self.is_zero_record(record):
#             if not self.in_zero_sequence.get(key, False):
#                 self.first_zero_record[key] = record
#                 self.in_zero_sequence[key] = True
#             self.last_zero_record[key] = record
#         else:
#             if self.in_zero_sequence.get(key, False):
#                 out.append(self.first_zero_record[key])
#                 out.append(self.last_zero_record[key])
#                 self.in_zero_sequence[key] = False
#                 self.first_zero_record[key] = None
#                 self.last_zero_record[key] = None
#             out.append(record)

#         return out

#     def flush_all(self):
#         out = []
#         for key, active in self.in_zero_sequence.items():
#             if active:
#                 out.append(self.first_zero_record[key])
#                 out.append(self.last_zero_record[key])
#         self.in_zero_sequence.clear()
#         self.first_zero_record.clear()
#         self.last_zero_record.clear()
#         return out



# #עובד בהכל חוץ מקאש
# class ZeroSequenceCompressor:
#     def __init__(self):
#         self.in_zero_sequence = {}      # האם כרגע אנחנו בתוך רצף אפסים לכל מקור
#         self.first_zero_record = {}     # הרשומה הראשונה ברצף אפסים לכל מקור
#         self.last_zero_record = {}      # הרשומה האחרונה ברצף אפסים לכל מקור

#     def is_zero_record(self, record: dict) -> bool:
#         """
#         בודק אם כל השדות המספריים ברשומה הם אפס
#         (int, float בלבד)
#         """
#         for key, value in record.items():
#             if isinstance(value, (int, float)) and value != 0:
#                 return False
#         return True

#     def filter(self, source_id: str, record: dict) -> list:
#         """
#         מקבל רשומה אחת ומחזיר רשימה של רשומות לפלט
#         לפי חוקי שמירת רצף האפסים (שומר ראשון ואחרון)
#         """
#         out = []
#         in_zero_seq = self.in_zero_sequence.get(source_id, False)

#         if self.is_zero_record(record):
#             if not in_zero_seq:
#                 self.first_zero_record[source_id] = record
#                 self.in_zero_sequence[source_id] = True
#             self.last_zero_record[source_id] = record
#         else:
#             # סיום רצף אפסים קודם
#             for open_source in list(self.first_zero_record.keys()):
#                 first = self.first_zero_record.pop(open_source, None)
#                 last = self.last_zero_record.pop(open_source, None)
#                 if first:
#                     out.append(first)
#                 if last and last is not first:
#                     out.append(last)
#                 self.in_zero_sequence[open_source] = False

#             out.append(record)

#         return out

#     def flush_all(self) -> list:
#         """
#         בסיום: שולף את כל רצפי האפסים שעדיין פתוחים
#         """
#         out = []
#         for source_id in list(self.first_zero_record.keys()):
#             first = self.first_zero_record.pop(source_id, None)
#             last = self.last_zero_record.pop(source_id, None)
#             if first:
#                 out.append(first)
#             if last and last is not first:
#                 out.append(last)
#         self.in_zero_sequence.clear()
#         return out



# #חוץ מקאש
# class ZeroSequenceCompressor:
#     def __init__(self):
#         # מצב רצף אפסים לכל מקור
#         self.in_zero_sequence = {}
#         self.first_zero_record = {}
#         self.last_zero_record = {}


    
#     def is_zero_record(self, record: dict) -> bool:
#         """
#         מחזיר True אם כל השדות המספריים (int או float) ברשומה הם אפס
#         """
#         numeric_values = [v for v in record.values() if isinstance(v, (int, float))]
#         return all(v == 0 for v in numeric_values)

#     def filter(self, source_id: str, record: dict) -> list:
#         """
#         מקבל רשומה אחת ומחזיר רשימה של רשומות לפלט,
#         לפי חוקי שמירת רצף האפסים (שומר ראשון ואחרון)
#         """
#         out = []
#         in_zero_seq = self.in_zero_sequence.get(source_id, False)

#         if self.is_zero_record(record):
#             if not in_zero_seq:
#                 self.first_zero_record[source_id] = record
#                 self.in_zero_sequence[source_id] = True
#             self.last_zero_record[source_id] = record
#         else:
#             # סיום כל רצפי האפסים הפתוחים
#             for open_source in list(self.first_zero_record.keys()):
#                 first = self.first_zero_record.pop(open_source, None)
#                 last = self.last_zero_record.pop(open_source, None)
#                 if first:
#                     out.append(first)
#                 if last and last is not first:
#                     out.append(last)
#                 self.in_zero_sequence[open_source] = False

#             out.append(record)

#         return out

#     def flush_all(self) -> list:
#         """
#         בסיום: שולף את כל רצפי האפסים שעדיין פתוחים
#         """
#         out = []
#         for source_id in list(self.first_zero_record.keys()):
#             first = self.first_zero_record.pop(source_id, None)
#             last = self.last_zero_record.pop(source_id, None)
#             if first:
#                 out.append(first)
#             if last and last is not first:
#                 out.append(last)
#         self.in_zero_sequence.clear()
#         return out


#קאש נכנס
# import numbers
# class ZeroSequenceCompressor:
#     def __init__(self):
#         # מצב רצף אפסים לכל מקור
#         self.in_zero_sequence = {}
#         self.first_zero_record = {}
#         self.last_zero_record = {}

#     def is_zero_record(record: dict) -> bool:
#         """
#         מחזיר True אם כל השדות המספריים ברשומה הם אפס
#         כולל int, float וגם numpy ints/floats
#         """
#         numeric_values = [v for v in record.values() if isinstance(v, numbers.Number)]
#         return all(v == 0 for v in numeric_values)
  
    
#     def filter(self, source_id: str, record: dict) -> list:
#         """
#         מקבל רשומה אחת ומחזיר רשימה של רשומות לפלט,
#         לפי חוקי שמירת רצף האפסים (שומר ראשון ואחרון)
#         """
#         out = []
#         in_zero_seq = self.in_zero_sequence.get(source_id, False)

#         if self.is_zero_record(record):
#             if not in_zero_seq:
#                 self.first_zero_record[source_id] = record
#                 self.in_zero_sequence[source_id] = True
#             self.last_zero_record[source_id] = record
#         else:
#             # סיום כל רצפי האפסים הפתוחים
#             for open_source in list(self.first_zero_record.keys()):
#                 first = self.first_zero_record.pop(open_source, None)
#                 last = self.last_zero_record.pop(open_source, None)
#                 if first:
#                     out.append(first)
#                 if last and last is not first:
#                     out.append(last)
#                 self.in_zero_sequence[open_source] = False

#             out.append(record)

#         return out

#     def flush_all(self) -> list:
#         """
#         בסיום: שולף את כל רצפי האפסים שעדיין פתוחים
#         """
#         out = []
#         for source_id in list(self.first_zero_record.keys()):
#             first = self.first_zero_record.pop(source_id, None)
#             last = self.last_zero_record.pop(source_id, None)
#             if first:
#                 out.append(first)
#             if last and last is not first:
#                 out.append(last)
#         self.in_zero_sequence.clear()
#         return out



#חוץ אש
# class ZeroSequenceCompressor:
#     def __init__(self):
#         # מצב רצף אפסים לכל מקור
#         self.in_zero_sequence = {}
#         self.first_zero_record = {}
#         self.last_zero_record = {}


    
#     def is_zero_record(self, record: dict) -> bool:
#         numeric_fields = [
#             "l1_hits", "l1_misses", "l1_evictions", "l1_bytes",
#             "l2_hits", "l2_misses", "l2_evictions", "l2_bytes",
#             "value_bits", "value_float", "error_count"
#         ]
#         numeric_values = []
#         for key in numeric_fields:
#             if key in record:
#                 v = record[key]
#                 try:
#                     v = float(v)
#                 except (ValueError, TypeError):
#                     continue
#                 numeric_values.append(v)
#         if not numeric_values:
#             return False  # אין בכלל שדות מספריים → לא נחשב אפס
#         return all(v == 0 for v in numeric_values)

#     def filter(self, source_id: str, record: dict) -> list:
#         """
#         מקבל רשומה אחת ומחזיר רשימה של רשומות לפלט,
#         לפי חוקי שמירת רצף האפסים (שומר ראשון ואחרון)
#         """
#         out = []
#         in_zero_seq = self.in_zero_sequence.get(source_id, False)

#         if self.is_zero_record(record):
#             if not in_zero_seq:
#                 self.first_zero_record[source_id] = record
#                 self.in_zero_sequence[source_id] = True
#             self.last_zero_record[source_id] = record
#         else:
#             # סיום כל רצפי האפסים הפתוחים
#             for open_source in list(self.first_zero_record.keys()):
#                 first = self.first_zero_record.pop(open_source, None)
#                 last = self.last_zero_record.pop(open_source, None)
#                 if first:
#                     out.append(first)
#                 if last and last is not first:
#                     out.append(last)
#                 self.in_zero_sequence[open_source] = False

#             out.append(record)

#         return out

#     def flush_all(self) -> list:
#         """
#         בסיום: שולף את כל רצפי האפסים שעדיין פתוחים
#         """
#         out = []
#         for source_id in list(self.first_zero_record.keys()):
#             first = self.first_zero_record.pop(source_id, None)
#             last = self.last_zero_record.pop(source_id, None)
#             if first:
#                 out.append(first)
#             if last and last is not first:
#                 out.append(last)
#         self.in_zero_sequence.clear()
#         return out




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
