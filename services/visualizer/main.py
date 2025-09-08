# # === main.py ===
# import os
# import sys
# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
# from src.io.influx_reader import InfluxReader
# from src.visualization.timeseries_visualizer import TimeSeriesVisualizer

# def main():
#     reader = InfluxReader()

#     data = reader.query_histogram_per_device(
#         start="-1h", 
#         field="value_bits",
#         every="1m"
#     )

#     viz = TimeSeriesVisualizer(title="Telemetry Histogram per Device")
#     viz.plot_histogram(data, ylabel="Count per Minute")


# if __name__ == "__main__":
#     main()

import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from src.io.influx_reader import InfluxReader
from src.visualization.timeseries_visualizer import TimeSeriesVisualizer


def main():
    reader = InfluxReader()

    data = reader.query_grouped_by_scope(
        field="value_bits",
        start="-2h",
        every="1m"
    )

    viz = TimeSeriesVisualizer(title="Telemetry Data Grouped by Scope")
    viz.plot_grouped_by_scope(data, ylabel="Count per Minute")


if __name__ == "__main__":
    main()
