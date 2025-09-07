# import matplotlib.pyplot as plt
# from typing import Dict, List, Tuple


# class TimeSeriesVisualizer:
#     """
#     תומך גם בגרפים רגילים וגם בהיסטוגרמות עם קיבוץ לפי device_id_ascii
#     """

#     def __init__(self, title: str = "Telemetry Visualization"):
#         self.title = title

#     def plot_histogram(self, data: Dict[str, List[Tuple[str, int]]], ylabel: str = "Count"):
#         """
#         מצייר היסטוגרמה של מספר הנקודות לכל דקה לכל device
#         """
#         if not data:
#             print("⚠️ No data to plot")
#             return

#         plt.figure(figsize=(14, 7))

#         for device_id, values in data.items():
#             timestamps, counts = zip(*values)
#             plt.plot(timestamps, counts, marker="o", linestyle="-", label=f"{device_id}")

#         plt.title(self.title)
#         plt.xlabel("Time")
#         plt.ylabel(ylabel)
#         plt.xticks(rotation=45)
#         plt.legend(title="Device ID")
#         plt.grid(True)
#         plt.tight_layout()
#         plt.show()

import matplotlib.pyplot as plt
from typing import Dict, List, Tuple


class TimeSeriesVisualizer:
    """
    Handles rendering of grouped time-series data by scope.
    """

    def __init__(self, title: str = "Telemetry Data by Scope"):
        self.title = title

    def plot_grouped_by_scope(self, data: Dict[str, List[Tuple[str, int]]], ylabel: str = "Count per Minute"):
        """
        Render grouped time-series data by scope as a line chart.
        Each scope has its own line.
        """
        if not data:
            print("⚠️ No data to plot")
            return

        plt.figure(figsize=(14, 7))

        for scope, points in data.items():
            timestamps, values = zip(*points)
            plt.plot(timestamps, values, marker="o", linestyle="-", label=f"Scope: {scope}")

        plt.title(self.title)
        plt.xlabel("Time")
        plt.ylabel(ylabel)
        plt.xticks(rotation=45)
        plt.legend()
        plt.grid(True)
        plt.tight_layout()
        plt.show()
