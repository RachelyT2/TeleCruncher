# import os
# import sys
# from pyflink.datastream import StreamExecutionEnvironment
# from pyflink.table import StreamTableEnvironment, DataTypes, expressions as expr
# from pyflink.table.window import Tumble

# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
# sys.path.append(BASE_DIR)
# from src.visualization.aggregations.mig_aggregations import MigAggregations


# class FlinkAggregations(MigAggregations):
#     """
#     Aggregations on GPU metrics using PyFlink
#     Supports batch/stream processing with time buckets and wide/pivoted formats.
#     """
#     def __init__(self, env=None):
#         self.env = env or StreamExecutionEnvironment.get_execution_environment()
#         self.t_env = StreamTableEnvironment.create(self.env)
#         self.input_table_name = 'gpu_data'

#     def register_csv(self, path):
#         self.t_env.connect(
#             FileSystem().path(path)
#         ).with_format(
#             OldCsv()
#                 .field('time', DataTypes.STRING())
#                 .field('metric_id', DataTypes.STRING())
#                 .field('gpu_index', DataTypes.FLOAT())
#                 .field('gpu_i_profile', DataTypes.STRING())
#                 .field('gpu_i_id', DataTypes.STRING())
#                 .field('value_numeric', DataTypes.FLOAT())
#         ).with_schema(
#             Schema()
#                 .field('time', DataTypes.TIMESTAMP(3))
#                 .field('metric_id', DataTypes.STRING())
#                 .field('gpu_index', DataTypes.FLOAT())
#                 .field('gpu_i_profile', DataTypes.STRING())
#                 .field('gpu_i_id', DataTypes.STRING())
#                 .field('value_numeric', DataTypes.FLOAT())
#         ).create_temporary_table(self.input_table_name)

#     def compute_tab1_agg(self, metric, gpu, profile=None, time_bucket='5s'):
#         t = self.t_env.from_path(self.input_table_name)
#         t = t.filter(expr.col('metric_id') == metric).filter(expr.col('gpu_index') == float(gpu))
#         if profile:
#             t = t.filter(expr.col('gpu_i_profile') == profile)
        
#         agg = t.window(Tumble.over(expr.lit(time_bucket)).on(expr.col('time')).alias('time_bucket')) \
#                .group_by(expr.col('instance_key'), expr.col('time_bucket')) \
#                .select(expr.col('instance_key'),
#                        expr.col('time_bucket'),
#                        expr.col('value_numeric').avg.alias('avg_value'))
#         return agg

#     def compute_tab2_efficiency(self, selected_gpu):
#         t = self.t_env.from_path(self.input_table_name)
#         if selected_gpu is not None:
#             if isinstance(selected_gpu, (list, tuple, set)):
#                 t = t.filter(expr.col('gpu_index').isin(selected_gpu))
#             else:
#                 t = t.filter(expr.col('gpu_index') == selected_gpu)
        
#         pivoted = t.group_by(expr.col('gpu_i_profile'), expr.col('gpu_i_id'), expr.col('metric_id')) \
#                    .select(expr.col('gpu_i_profile'),
#                            expr.col('gpu_i_id'),
#                            expr.col('metric_id'),
#                            expr.col('value_numeric').avg.alias('value_avg'))
        
#         # Efficiency calculation would be done in Python after collect, or using UDFs
#         return pivoted

#     def compute_tab3_wide(self, selected_gpu, time_bucket='1s'):
#         t = self.t_env.from_path(self.input_table_name)
#         t = t.filter(expr.col('gpu_index') == float(selected_gpu))
#         t = t.window(Tumble.over(expr.lit(time_bucket)).on(expr.col('time')).alias('time_bucket')) \
#              .group_by(expr.col('time_bucket'), expr.col('gpu_i_profile'), expr.col('gpu_i_id'), expr.col('metric_id')) \
#              .select(expr.col('time_bucket'),
#                      expr.col('gpu_i_profile'),
#                      expr.col('gpu_i_id'),
#                      expr.col('metric_id'),
#                      expr.col('value_numeric').avg.alias('value_avg'))
#         return t

#     # Tab5 wide (memory/power) – דומה ל-tab3
#     def compute_tab5_wide(self, gpu_index, time_bucket='1s'):
#         return self.compute_tab3_wide(selected_gpu=gpu_index, time_bucket=time_bucket)

#     # Tab6 heatmap
#     def compute_tab6_heatmap(self, metric):
#         t = self.t_env.from_path(self.input_table_name)
#         t = t.filter(expr.col('metric_id') == metric)
#         agg = t.group_by(expr.col('gpu_index'), expr.col('gpu_i_profile')) \
#                .select(expr.col('gpu_index'),
#                        expr.col('gpu_i_profile'),
#                        expr.col('value_numeric').avg.alias('avg_value'))
#         return agg

#     # Tab7 radar chart
#     def compute_tab7_radar(self, selected_gpu):
#         t = self.t_env.from_path(self.input_table_name)
#         t = t.filter(expr.col('gpu_index') == float(selected_gpu))
#         agg = t.group_by(expr.col('gpu_i_profile'), expr.col('metric_id')) \
#                .select(expr.col('gpu_i_profile'),
#                        expr.col('metric_id'),
#                        expr.col('value_numeric').avg.alias('avg_value'))
#         return agg

#     # Tab8 box plot
#     def compute_tab8_box(self, metric, gpu):
#         t = self.t_env.from_path(self.input_table_name)
#         filt = t.filter(expr.col('metric_id') == metric).filter(expr.col('gpu_index') == float(gpu))
#         return filt
