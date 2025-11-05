from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window
import os, sys
from dotenv import load_dotenv

load_dotenv()

# Set safe defaults for PySpark Python paths
os.environ["PYSPARK_PYTHON"] = os.environ.get("PYSPARK_PYTHON", sys.executable)
os.environ["PYSPARK_DRIVER_PYTHON"] = os.environ.get("PYSPARK_DRIVER_PYTHON", sys.executable)

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)
from src.visualization.aggregations.mig_aggregations import MigAggregations
from src.utils.decorators import measure_performance_streaming, auto_streaming_wrapper


class SparkAggregations(MigAggregations):
    """
    Spark-based aggregations equivalent to SimpleAggregations (Pandas/Polars).
    All compute_* functions accept a Spark DataFrame.
    """

    def __init__(self, spark: SparkSession = None):
        if spark is None:
            try:
                # Create SparkSession with optimized local configuration
                self.spark = (
                    SparkSession.builder
                    .appName("TeleCruncherAggregations")
                    .master("local[*]")  # Use all available cores
                    .config("spark.driver.memory", "4g")
                    .config("spark.executor.memory", "4g")
                    .config("spark.sql.shuffle.partitions", "8")
                    .config("spark.driver.host", "localhost")
                    .config("spark.ui.enabled", "false")  # Disable UI to avoid port conflicts
                    .config("spark.sql.execution.arrow.pyspark.enabled", "true")  # Enable Arrow optimization
                    .getOrCreate()
                )
            except Exception as e:
                raise RuntimeError(f"Failed to create SparkSession: {e}. "
                                 f"Ensure Java 8+ is installed and JAVA_HOME is set.")
        else:
            self.spark = spark

    def _is_spark(self, df):
        from pyspark.sql import DataFrame
        return isinstance(df, DataFrame)

    def _with_time_bucket(self, df, time_col="time", bucket="5s"):
        """Convert timestamps to floored buckets (Spark-style)"""
        import re
        match = re.match(r"(\d+)([smhd])", bucket)
        if not match:
            raise ValueError(f"Invalid bucket format: {bucket}")
        val, unit = int(match.group(1)), match.group(2)
        multiplier = {"s": 1, "m": 60, "h": 3600, "d": 86400}[unit]
        seconds = val * multiplier

        return df.withColumn(
            "time_bucket",
            (F.floor(F.unix_timestamp(F.col(time_col)) / seconds) * seconds).cast("timestamp")
        )

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab1_agg(self, df_local, metric, gpu, profile=None, time_bucket="5s"):
        df = self._with_time_bucket(df_local, "time", time_bucket)
        filt = df.filter(
            (F.col("metric_id") == metric) &
            (F.col("gpu_index") == float(gpu))
        )
        if profile:
            filt = filt.filter(F.col("gpu_i_profile") == profile)

        # Check if filtered result is empty
        if filt.head(1) == []:
            return None

        agg = (
            filt.groupBy("time_bucket", "instance_key")
            .agg(F.mean("value_numeric").alias("value_numeric"))
            .withColumnRenamed("time_bucket", "time")
        )
        return agg

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab2_efficiency(self, df_local, selected_gpu):
        if selected_gpu is not None:
            if isinstance(selected_gpu, (list, tuple, set)):
                df_local = df_local.filter(F.col("gpu_index").isin(list(selected_gpu)))
            else:
                df_local = df_local.filter(F.col("gpu_index") == float(selected_gpu))

        df_mean = (
            df_local.groupBy("gpu_i_profile", "gpu_i_id", "metric_id")
            .agg(F.mean("value_numeric").alias("value_numeric"))
        )

        df_eff = df_mean.groupBy("gpu_i_profile", "gpu_i_id").pivot("metric_id").agg(F.first("value_numeric"))

        cols = df_eff.columns
        if "GPU_UTILIZATION" not in cols or "POWER_USAGE" not in cols:
            return None

        df_eff = df_eff.withColumn("efficiency", F.col("GPU_UTILIZATION") / F.col("POWER_USAGE"))
        return df_eff

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab3_wide(self, df_local, selected_gpu, time_bucket="1s"):
        df = self._with_time_bucket(df_local, "time", time_bucket)
        df = df.filter(F.col("gpu_index") == float(selected_gpu))

        df_wide = (
            df.groupBy("time", "gpu_i_profile", "gpu_i_id")
            .pivot("metric_id")
            .agg(F.mean("value_numeric"))
        )

        cols = df_wide.columns
        if not {"GPU_UTILIZATION", "TEMPERATURE"}.issubset(cols):
            return None

        df_wide = df_wide.dropna(subset=["GPU_UTILIZATION", "TEMPERATURE"])
        return df_wide

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab5_wide(self, df_local, gpu_index, time_bucket="1s"):
        df = self._with_time_bucket(df_local, "time", time_bucket)
        df = df.filter(F.col("gpu_index") == float(gpu_index))

        df_wide = (
            df.groupBy("time", "gpu_i_profile", "gpu_i_id")
            .pivot("metric_id")
            .agg(F.mean("value_numeric"))
        )

        cols = df_wide.columns
        if not {"MEMORY_UTILIZATION", "POWER_USAGE"}.issubset(cols):
            return None

        df_wide = df_wide.dropna(subset=["MEMORY_UTILIZATION", "POWER_USAGE"])
        return df_wide

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab6_heatmap(self, df_local, metric):
        df = df_local.filter(F.col("metric_id") == metric)
        heatmap_df = (
            df.groupBy("gpu_index", "gpu_i_profile")
            .agg(F.mean("value_numeric").alias("value_numeric"))
        )
        return heatmap_df

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab7_radar(self, df_local, selected_gpu):
        df = df_local.filter(F.col("gpu_index") == float(selected_gpu))
        radar_df = (
            df.groupBy("gpu_i_profile", "metric_id")
            .agg(F.mean("value_numeric").alias("value_numeric"))
        )
        radar_wide = radar_df.groupBy("gpu_i_profile").pivot("metric_id").agg(F.first("value_numeric")).fillna(0)
        return radar_wide

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab8_box(self, df_local, metric, gpu):
        filt = df_local.filter(
            (F.col("metric_id") == metric) &
            (F.col("gpu_index") == float(gpu))
        )
        return filt