import pandas as pd
import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)

from src.utils.decorators import log_latency

class MigAggregations:
    def compute_tab1_agg(self, df_local, metric, gpu, profile=None, time_bucket='5s'):
        pass

    def compute_tab2_efficiency(self, df_local, selected_gpu):
        pass

    def compute_tab3_wide(self, df_local, selected_gpu, time_bucket='1s'):
        pass

    def compute_tab5_wide(self, df_local, gpu_index, time_bucket='1s'):
        pass

    def compute_tab6_heatmap(self, df_local, metric):
        pass

    def compute_tab7_radar(self, df_local, selected_gpu):
        pass

    def compute_tab8_box(self, df_local, metric, gpu):
        pass