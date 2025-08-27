# # Temporary decoder wrapper until real codec arrives
# # This simulates converting binary telemetry into a Python dict

# import time
# import random

# class CodecWrapper:
#     def decode(self, payload: bytes) -> dict:
#         """
#         Decode raw telemetry bytes into dict.
#         Currently returns fake data (stub) until the real codec is ready.
#         """
#         return {
#             "gpu_id": random.randint(0, 3),
#             "gpu_temp_c": random.uniform(40.0, 85.0),
#             "record_ts": int(time.time() * 1e9)  # nanoseconds timestamp
#         }


import os
import random
import json

class CodecWrapper:
    def __init__(self, file_path: str = None):
        """
        אתחל את המחלקה עם מיקום הקובץ.
        """
        if file_path is None:
            file_path = os.path.join(os.path.dirname(__file__), "telemetry.txt")

        self.file_path = file_path

        # נטען את כל השורות פעם אחת למזעור I/O
        if not os.path.exists(self.file_path):
            raise FileNotFoundError(f"Telemetry file not found: {self.file_path}")

        with open(self.file_path, "r") as f:
            self.lines = [line.strip() for line in f if line.strip()]

        if not self.lines:
            raise ValueError(f"No data found in telemetry file: {self.file_path}")

    def decode(self, payload: bytes = None) -> dict:
        """
        מחזיר שורה אקראית מהקובץ כ-dict.
        """
        line = random.choice(self.lines)

        try:
            # ננסה לפרסר JSON אם הקובץ בפורמט JSON
            data = json.loads(line)
        except json.JSONDecodeError:
            # אם הקובץ בפורמט key=value, נמיר ידנית ל-dict
            data = {}
            for pair in line.split(","):
                k, v = pair.split("=")
                try:
                    # ננסה להמיר מספרים ל-float או int
                    if "." in v:
                        v = float(v)
                    else:
                        v = int(v)
                except ValueError:
                    pass
                data[k.strip()] = v

        return data
