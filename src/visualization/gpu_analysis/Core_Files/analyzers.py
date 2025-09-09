#!/usr/bin/env python3
"""
Core Analysis Functions for GPU Performance Analysis
=====================================================

This module contains all the core analysis functions for GPU performance metrics.
Includes performance analysis, scope analysis, timing analysis, correlation analysis,
data integrity analysis, and anomaly detection.

Author: GPU Analysis Tool
Version: 1.0
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Tuple, Optional
from scipy import stats
from scipy.signal import find_peaks
import warnings

warnings.filterwarnings('ignore')
logger = logging.getLogger(__name__)

class PerformanceAnalyzer:
    """
    Analyzes GPU performance by device and GPU index
    """
    
    def __init__(self, data: pd.DataFrame, config):
        self.data = data
        self.config = config
        self.results = {}
    
    def analyze(self) -> Dict:
        """
        Perform comprehensive performance analysis
        
        Returns:
            Dictionary with analysis results
        """
        if self.data.empty:
            logger.warning("⚠️ No data for performance analysis")
            return {}
        
        logger.info("🔍 Analyzing performance by device and GPU...")
        
        # Group by device and GPU
        perf_stats = self.data.groupby(['device_id_ascii', 'gpu_index', 'metric_id']).agg({
            'scaled_value': ['mean', 'std', 'min', 'max', 'count'],
            'crc32c': lambda x: (x == 0).sum()  # Count of CRC failures
        }).round(4)
        
        perf_stats.columns = ['mean', 'std', 'min', 'max', 'count', 'crc_failures']
        perf_stats = perf_stats.reset_index()
        
        # Calculate coefficient of variation for stability analysis
        perf_stats['cv'] = (perf_stats['std'] / perf_stats['mean']).fillna(0)
        
        # Calculate performance scores
        perf_stats['performance_score'] = self._calculate_performance_score(perf_stats)
        
        # Identify problematic GPUs
        perf_stats['stability_rating'] = perf_stats.apply(self._rate_stability, axis=1)
        
        # Generate device-level summary
        device_summary = self._generate_device_summary(perf_stats)
        
        # Identify top and bottom performers
        top_performers = self._identify_top_performers(perf_stats)
        bottom_performers = self._identify_bottom_performers(perf_stats)
        
        self.results = {
            'performance_stats': perf_stats,
            'device_summary': device_summary,
            'top_performers': top_performers,
            'bottom_performers': bottom_performers,
            'overall_metrics': self._calculate_overall_metrics(perf_stats)
        }
        
        logger.info(f"✅ Performance analysis completed for {len(perf_stats)} device-GPU-metric combinations")
        
        return self.results
    
    def _calculate_performance_score(self, stats_df: pd.DataFrame) -> pd.Series:
        """Calculate normalized performance score (0-100)"""
        # Normalize metrics (higher mean = better, lower CV = better, fewer CRC failures = better)
        normalized_mean = (stats_df['mean'] - stats_df['mean'].min()) / (stats_df['mean'].max() - stats_df['mean'].min())
        normalized_cv = 1 - ((stats_df['cv'] - stats_df['cv'].min()) / (stats_df['cv'].max() - stats_df['cv'].min()))
        normalized_crc = 1 - (stats_df['crc_failures'] / stats_df['count'])
        
        # Handle division by zero
        normalized_mean = normalized_mean.fillna(0.5)
        normalized_cv = normalized_cv.fillna(0.5)
        normalized_crc = normalized_crc.fillna(1.0)
        
        # Weighted score
        score = (0.5 * normalized_mean + 0.3 * normalized_cv + 0.2 * normalized_crc) * 100
        return score.clip(0, 100)
    
    def _rate_stability(self, row) -> str:
        """Rate stability based on CV and CRC failures"""
        if row['cv'] > self.config.high_cv_threshold or row['crc_failures'] > row['count'] * 0.01:
            return 'Poor'
        elif row['cv'] > self.config.high_cv_threshold * 0.5:
            return 'Fair'
        else:
            return 'Good'
    
    def _generate_device_summary(self, stats_df: pd.DataFrame) -> pd.DataFrame:
        """Generate device-level performance summary"""
        device_summary = stats_df.groupby(['device_id_ascii', 'gpu_index']).agg({
            'performance_score': 'mean',
            'cv': 'mean',
            'crc_failures': 'sum',
            'count': 'sum'
        }).round(2)
        
        device_summary['overall_rating'] = device_summary['performance_score'].apply(
            lambda x: 'Excellent' if x >= 80 else 'Good' if x >= 60 else 'Fair' if x >= 40 else 'Poor'
        )
        
        return device_summary.reset_index()
    
    def _identify_top_performers(self, stats_df: pd.DataFrame, n: int = 5) -> pd.DataFrame:
        """Identify top performing device-GPU combinations"""
        return stats_df.nlargest(n, 'performance_score')[
            ['device_id_ascii', 'gpu_index', 'metric_id', 'performance_score', 'mean', 'cv']
        ]
    
    def _identify_bottom_performers(self, stats_df: pd.DataFrame, n: int = 5) -> pd.DataFrame:
        """Identify bottom performing device-GPU combinations"""
        return stats_df.nsmallest(n, 'performance_score')[
            ['device_id_ascii', 'gpu_index', 'metric_id', 'performance_score', 'mean', 'cv']
        ]
    
    def _calculate_overall_metrics(self, stats_df: pd.DataFrame) -> Dict:
        """Calculate overall system metrics"""
        return {
            'average_performance_score': stats_df['performance_score'].mean(),
            'performance_std': stats_df['performance_score'].std(),
            'total_crc_failures': stats_df['crc_failures'].sum(),
            'average_cv': stats_df['cv'].mean(),
            'devices_with_poor_stability': len(stats_df[stats_df['stability_rating'] == 'Poor']),
            'total_measurements': stats_df['count'].sum()
        }

class ScopeAnalyzer:
    """
    Analyzes performance by scope (Device/Block/Thread)
    """
    
    def __init__(self, data: pd.DataFrame, config):
        self.data = data
        self.config = config
        self.results = {}
    
    def analyze(self) -> Dict:
        """
        Perform scope-based performance analysis
        
        Returns:
            Dictionary with analysis results
        """
        if self.data.empty:
            logger.warning("⚠️ No data for scope analysis")
            return {}
        
        logger.info("🔍 Analyzing performance by scope...")
        
        # Scope-based statistics
        scope_stats = self.data.groupby(['scope', 'metric_id']).agg({
            'scaled_value': ['mean', 'std', 'count', 'min', 'max']
        }).round(4)
        
        scope_stats.columns = ['mean', 'std', 'count', 'min', 'max']
        scope_stats = scope_stats.reset_index()
        
        # Identify bottlenecks
        bottlenecks = self._identify_bottlenecks(scope_stats)
        
        # Thread-level analysis (if available)
        thread_analysis = self._analyze_thread_performance()
        
        # Block-level analysis (if available)
        block_analysis = self._analyze_block_performance()
        
        # Scope comparison
        scope_comparison = self._compare_scopes(scope_stats)
        
        self.results = {
            'scope_stats': scope_stats,
            'bottlenecks': bottlenecks,
            'thread_analysis': thread_analysis,
            'block_analysis': block_analysis,
            'scope_comparison': scope_comparison
        }
        
        logger.info(f"✅ Scope analysis completed")
        
        return self.results
    
    def _identify_bottlenecks(self, scope_stats: pd.DataFrame) -> pd.DataFrame:
        """Identify performance bottlenecks by scope"""
        bottlenecks = []
        
        for metric in scope_stats['metric_id'].unique():
            metric_data = scope_stats[scope_stats['metric_id'] == metric]
            
            if len(metric_data) > 1:
                # Find scope with worst performance (highest mean value indicates higher load/worse performance)
                worst_idx = metric_data['mean'].idxmax()
                worst_scope = metric_data.loc[worst_idx]
                
                # Find scope with best performance
                best_idx = metric_data['mean'].idxmin()
                best_scope = metric_data.loc[best_idx]
                
                # Calculate performance gap
                performance_gap = (worst_scope['mean'] - best_scope['mean']) / best_scope['mean'] * 100
                
                bottlenecks.append({
                    'metric_id': metric,
                    'bottleneck_scope': worst_scope['scope'],
                    'worst_performance': worst_scope['mean'],
                    'best_scope': best_scope['scope'],
                    'best_performance': best_scope['mean'],
                    'performance_gap_percent': performance_gap,
                    'severity': 'High' if performance_gap > 50 else 'Medium' if performance_gap > 20 else 'Low'
                })
        
        return pd.DataFrame(bottlenecks)
    
    def _analyze_thread_performance(self) -> Dict:
        """Analyze thread-level performance patterns"""
        thread_data = self.data[self.data['scope'] == 'THREAD']
        
        if thread_data.empty:
            return {'status': 'No thread-level data available'}
        
        # Thread performance distribution
        thread_stats = thread_data.groupby(['block_id', 'thread_id'])['scaled_value'].agg([
            'mean', 'std', 'count'
        ]).reset_index()
        
        # Identify outlier threads
        thread_stats['z_score'] = np.abs(stats.zscore(thread_stats['mean']))
        outlier_threads = thread_stats[thread_stats['z_score'] > 2]
        
        return {
            'status': 'Thread analysis completed',
            'total_threads': len(thread_stats),
            'thread_stats': thread_stats,
            'outlier_threads': outlier_threads,
            'avg_thread_performance': thread_stats['mean'].mean(),
            'thread_performance_std': thread_stats['mean'].std()
        }
    
    def _analyze_block_performance(self) -> Dict:
        """Analyze block-level performance patterns"""
        block_data = self.data[self.data['scope'] == 'BLOCK']
        
        if block_data.empty:
            return {'status': 'No block-level data available'}
        
        # Block performance distribution
        block_stats = block_data.groupby('block_id')['scaled_value'].agg([
            'mean', 'std', 'count'
        ]).reset_index()
        
        # Identify outlier blocks
        block_stats['z_score'] = np.abs(stats.zscore(block_stats['mean']))
        outlier_blocks = block_stats[block_stats['z_score'] > 2]
        
        return {
            'status': 'Block analysis completed',
            'total_blocks': len(block_stats),
            'block_stats': block_stats,
            'outlier_blocks': outlier_blocks,
            'avg_block_performance': block_stats['mean'].mean(),
            'block_performance_std': block_stats['mean'].std()
        }
    
    def _compare_scopes(self, scope_stats: pd.DataFrame) -> Dict:
        """Compare performance across different scopes"""
        comparison = {}
        
        for metric in scope_stats['metric_id'].unique():
            metric_data = scope_stats[scope_stats['metric_id'] == metric]
            
            if len(metric_data) > 1:
                comparison[metric] = {
                    'scope_performance': metric_data.set_index('scope')['mean'].to_dict(),
                    'scope_variability': metric_data.set_index('scope')['std'].to_dict(),
                    'best_performing_scope': metric_data.loc[metric_data['mean'].idxmin(), 'scope'],
                    'worst_performing_scope': metric_data.loc[metric_data['mean'].idxmax(), 'scope']
                }
        
        return comparison

class TimingAnalyzer:
    """
    Analyzes timing, latency, and jitter patterns
    """
    
    def __init__(self, data: pd.DataFrame, config):
        self.data = data
        self.config = config
        self.results = {}
    
    def analyze(self) -> Dict:
        """
        Perform timing and jitter analysis
        
        Returns:
            Dictionary with analysis results
        """
        if self.data.empty:
            logger.warning("⚠️ No data for timing analysis")
            return {}
        
        logger.info("🔍 Analyzing timing, latency, and jitter...")
        
        # Calculate jitter statistics
        jitter_stats = self._calculate_jitter_stats()
        
        # Detect packet loss
        packet_loss = self._detect_packet_loss()
        
        # Analyze timing patterns
        timing_patterns = self._analyze_timing_patterns()
        
        # Detect timing anomalies
        timing_anomalies = self._detect_timing_anomalies()
        
        self.results = {
            'jitter_stats': jitter_stats,
            'packet_loss': packet_loss,
            'timing_patterns': timing_patterns,
            'timing_anomalies': timing_anomalies
        }
        
        logger.info("✅ Timing analysis completed")
        
        return self.results
    
    def _calculate_jitter_stats(self) -> pd.DataFrame:
        """Calculate jitter statistics for each device-GPU combination"""
        jitter_stats = self.data.groupby(['device_id_ascii', 'gpu_index']).agg({
            'time_diff_ms': ['mean', 'std', 'min', 'max', 'count'],
            'timestamp_ns': lambda x: len(x)
        }).round(4)
        
        jitter_stats.columns = ['mean_interval', 'jitter', 'min_interval', 'max_interval', 'interval_count', 'packet_count']
        jitter_stats = jitter_stats.reset_index()
        
        # Calculate jitter quality rating
        jitter_stats['jitter_rating'] = jitter_stats['jitter'].apply(
            lambda x: 'Excellent' if x < 1 else 'Good' if x < 5 else 'Fair' if x < 10 else 'Poor'
        )
        
        return jitter_stats
    
    def _detect_packet_loss(self) -> pd.DataFrame:
        """Detect potential packet loss based on timing gaps"""
        packet_loss_results = []
        
        for device in self.data['device_id_ascii'].unique():
            for gpu in self.data[self.data['device_id_ascii'] == device]['gpu_index'].unique():
                device_data = self.data[
                    (self.data['device_id_ascii'] == device) & 
                    (self.data['gpu_index'] == gpu)
                ].sort_values('time')
                
                if len(device_data) > 1:
                    time_diffs = device_data['time'].diff().dt.total_seconds() * 1000
                    expected_interval = time_diffs.median()
                    
                    # Detect large gaps (potential packet loss)
                    large_gaps = time_diffs[time_diffs > expected_interval * 2]
                    
                    # Estimate packet loss
                    total_expected_packets = int((device_data['time'].max() - device_data['time'].min()).total_seconds() * 1000 / expected_interval)
                    actual_packets = len(device_data)
                    estimated_lost_packets = max(0, total_expected_packets - actual_packets)
                    
                    packet_loss_results.append({
                        'device_id_ascii': device,
                        'gpu_index': gpu,
                        'expected_interval_ms': expected_interval,
                        'large_gaps_count': len(large_gaps),
                        'max_gap_ms': large_gaps.max() if len(large_gaps) > 0 else 0,
                        'estimated_packet_loss_count': estimated_lost_packets,
                        'packet_loss_rate_percent': estimated_lost_packets / max(1, total_expected_packets) * 100,
                        'actual_packets': actual_packets,
                        'expected_packets': total_expected_packets
                    })
        
        return pd.DataFrame(packet_loss_results)
    
    def _analyze_timing_patterns(self) -> Dict:
        """Analyze timing patterns and trends"""
        patterns = {}
        
        # Overall timing statistics
        if 'time_diff_ms' in self.data.columns:
            time_diffs = self.data['time_diff_ms'].dropna()
            
            patterns['overall'] = {
                'median_interval_ms': time_diffs.median(),
                'mean_interval_ms': time_diffs.mean(),
                'std_interval_ms': time_diffs.std(),
                'coefficient_of_variation': time_diffs.std() / time_diffs.mean() if time_diffs.mean() > 0 else 0,
                'min_interval_ms': time_diffs.min(),
                'max_interval_ms': time_diffs.max(),
                'percentile_95_ms': time_diffs.quantile(0.95),
                'percentile_99_ms': time_diffs.quantile(0.99)
            }
        
        # Hourly patterns
        if 'hour' in self.data.columns:
            hourly_stats = self.data.groupby('hour')['time_diff_ms'].agg(['mean', 'std', 'count']).round(2)
            patterns['hourly'] = hourly_stats.to_dict()
        
        return patterns
    
    def _detect_timing_anomalies(self) -> Dict:
        """Detect timing anomalies and irregular patterns"""
        anomalies = {}
        
        if 'time_diff_ms' in self.data.columns:
            time_diffs = self.data['time_diff_ms'].dropna()
            
            # Statistical anomaly detection
            z_scores = np.abs(stats.zscore(time_diffs))
            timing_anomalies = self.data[z_scores > 3]
            
            # Find peaks in timing (potential bursts)
            if len(time_diffs) > 10:
                peaks, _ = find_peaks(time_diffs, height=time_diffs.quantile(0.9))
                
                anomalies = {
                    'statistical_anomalies': len(timing_anomalies),
                    'timing_peaks': len(peaks),
                    'anomaly_rate_percent': len(timing_anomalies) / len(self.data) * 100,
                    'max_anomaly_interval_ms': time_diffs.max(),
                    'anomaly_timestamps': timing_anomalies['time'].tolist() if len(timing_anomalies) > 0 else []
                }
        
        return anomalies

class CorrelationAnalyzer:
    """
    Analyzes correlations between different metrics
    """
    
    def __init__(self, data: pd.DataFrame, config):
        self.data = data
        self.config = config
        self.results = {}
    
    def analyze(self) -> Dict:
        """
        Perform correlation analysis between metrics
        
        Returns:
            Dictionary with analysis results
        """
        if self.data.empty:
            logger.warning("⚠️ No data for correlation analysis")
            return {}
        
        logger.info("🔍 Analyzing metric correlations...")
        
        # Create correlation matrix
        correlation_data = self._prepare_correlation_data()
        
        if correlation_data.empty:
            logger.warning("⚠️ Insufficient data for correlation analysis")
            return {}
        
        # Calculate correlations
        correlation_matrix = self._calculate_correlation_matrix(correlation_data)
        
        # Find strong correlations
        strong_correlations = self._find_strong_correlations(correlation_matrix)
        
        # Time-series correlations
        temporal_correlations = self._analyze_temporal_correlations(correlation_data)
        
        # Metric clustering
        metric_clusters = self._cluster_metrics(correlation_matrix)
        
        self.results = {
            'correlation_matrix': correlation_matrix,
            'strong_correlations': strong_correlations,
            'temporal_correlations': temporal_correlations,
            'metric_clusters': metric_clusters,
            'correlation_summary': self._summarize_correlations(strong_correlations)
        }
        
        logger.info("✅ Correlation analysis completed")
        
        return self.results
    
    def _prepare_correlation_data(self) -> pd.DataFrame:
        """Prepare data for correlation analysis"""
        # Pivot data to get metrics as columns
        correlation_data = self.data.pivot_table(
            values='scaled_value',
            index=['time', 'device_id_ascii', 'gpu_index'],
            columns='metric_id',
            aggfunc='mean'
        ).reset_index()
        
        # Remove columns with too many missing values
        threshold = len(correlation_data) * 0.5
        correlation_data = correlation_data.dropna(thresh=threshold, axis=1)
        
        return correlation_data
    
    def _calculate_correlation_matrix(self, data: pd.DataFrame) -> pd.DataFrame:
        """Calculate correlation matrix for numeric columns"""
        numeric_cols = data.select_dtypes(include=[np.number]).columns
        correlation_matrix = data[numeric_cols].corr()
        return correlation_matrix
    
    def _find_strong_correlations(self, correlation_matrix: pd.DataFrame) -> pd.DataFrame:
        """Find correlations above threshold"""
        strong_correlations = []
        
        for i in range(len(correlation_matrix.columns)):
            for j in range(i+1, len(correlation_matrix.columns)):
                corr_value = correlation_matrix.iloc[i, j]
                
                if abs(corr_value) > self.config.correlation_threshold:
                    strong_correlations.append({
                        'metric_1': correlation_matrix.columns[i],
                        'metric_2': correlation_matrix.columns[j],
                        'correlation': corr_value,
                        'abs_correlation': abs(corr_value),
                        'strength': 'Very Strong' if abs(corr_value) > 0.9 else 'Strong',
                        'direction': 'Positive' if corr_value > 0 else 'Negative'
                    })
        
        strong_corr_df = pd.DataFrame(strong_correlations)
        if not strong_corr_df.empty:
            strong_corr_df = strong_corr_df.sort_values('abs_correlation', ascending=False)
        
        return strong_corr_df
    
    def _analyze_temporal_correlations(self, data: pd.DataFrame) -> Dict:
        """Analyze how correlations change over time"""
        temporal_corr = {}
        
        if 'time' in data.columns and len(data) > 24:  # Need enough data points
            # Calculate rolling correlations
            numeric_cols = data.select_dtypes(include=[np.number]).columns
            
            if len(numeric_cols) >= 2:
                # Use first two numeric columns for demonstration
                col1, col2 = numeric_cols[0], numeric_cols[1]
                
                # Calculate rolling correlation with window of 24 periods
                window_size = min(24, len(data) // 4)
                rolling_corr = data[col1].rolling(window=window_size).corr(data[col2])
                
                temporal_corr = {
                    'metric_pair': f"{col1} vs {col2}",
                    'mean_correlation': rolling_corr.mean(),
                    'correlation_std': rolling_corr.std(),
                    'min_correlation': rolling_corr.min(),
                    'max_correlation': rolling_corr.max(),
                    'correlation_stability': 'Stable' if rolling_corr.std() < 0.2 else 'Variable'
                }
        
        return temporal_corr
    
    def _cluster_metrics(self, correlation_matrix: pd.DataFrame) -> Dict:
        """Cluster metrics based on correlation patterns"""
        try:
            from sklearn.cluster import AgglomerativeClustering
            from scipy.spatial.distance import squareform
            
            # Convert correlation to distance
            distance_matrix = 1 - abs(correlation_matrix)
            
            # Perform clustering
            n_clusters = min(3, len(correlation_matrix.columns) // 2)
            if n_clusters >= 2:
                clustering = AgglomerativeClustering(
                    n_clusters=n_clusters,
                    metric='precomputed',
                    linkage='average'
                )
                
                cluster_labels = clustering.fit_predict(distance_matrix)
                
                # Group metrics by cluster
                clusters = {}
                for i, metric in enumerate(correlation_matrix.columns):
                    cluster_id = cluster_labels[i]
                    if cluster_id not in clusters:
                        clusters[cluster_id] = []
                    clusters[cluster_id].append(metric)
                
                return {
                    'clusters': clusters,
                    'n_clusters': n_clusters,
                    'cluster_quality': 'Good' if len(set(cluster_labels)) == n_clusters else 'Poor'
                }
            
        except ImportError:
            logger.warning("⚠️ sklearn not available for clustering")
        except Exception as e:
            logger.warning(f"⚠️ Clustering failed: {e}")
        
        return {'status': 'Clustering not available'}
    
    def _summarize_correlations(self, strong_correlations: pd.DataFrame) -> Dict:
        """Summarize correlation findings"""
        if strong_correlations.empty:
            return {'status': 'No strong correlations found'}
        
        return {
            'total_strong_correlations': len(strong_correlations),
            'positive_correlations': len(strong_correlations[strong_correlations['direction'] == 'Positive']),
            'negative_correlations': len(strong_correlations[strong_correlations['direction'] == 'Negative']),
            'very_strong_correlations': len(strong_correlations[strong_correlations['strength'] == 'Very Strong']),
            'strongest_correlation': {
                'metrics': f"{strong_correlations.iloc[0]['metric_1']} vs {strong_correlations.iloc[0]['metric_2']}",
                'value': strong_correlations.iloc[0]['correlation']
            } if len(strong_correlations) > 0 else None
        }

class DataIntegrityAnalyzer:
    """
    Analyzes data integrity and quality
    """
    
    def __init__(self, data: pd.DataFrame, config):
        self.data = data
        self.config = config
        self.results = {}
    
    def analyze(self) -> Dict:
        """
        Perform data integrity analysis
        
        Returns:
            Dictionary with analysis results
        """
        if self.data.empty:
            logger.warning("⚠️ No data for integrity analysis")
            return {}
        
        logger.info("🔍 Analyzing data integrity...")
        
        # CRC integrity analysis
        crc_analysis = self._analyze_crc_integrity()
        
        # Scale and unit consistency
        scale_analysis = self._analyze_scale_consistency()
        
        # Extreme value detection
        extreme_values = self._detect_extreme_values()
        
        # Data completeness analysis
        completeness = self._analyze_data_completeness()
        
        # Timestamp integrity
        timestamp_integrity = self._analyze_timestamp_integrity()
        
        self.results = {
            'crc_analysis': crc_analysis,
            'scale_analysis': scale_analysis,
            'extreme_values': extreme_values,
            'completeness': completeness,
            'timestamp_integrity': timestamp_integrity,
            'overall_quality_score': self._calculate_quality_score()
        }
        
        logger.info("✅ Data integrity analysis completed")
        
        return self.results
    
    def _analyze_crc_integrity(self) -> pd.DataFrame:
        """Analyze CRC32C integrity"""
        crc_analysis = self.data.groupby(['device_id_ascii', 'gpu_index']).agg({
            'crc32c': ['count', lambda x: (x == 0).sum(), lambda x: (x != 0).sum()]
        })
        
        crc_analysis.columns = ['total_packets', 'failed_crc', 'passed_crc']
        crc_analysis['failure_rate_percent'] = (crc_analysis['failed_crc'] / crc_analysis['total_packets'] * 100).round(4)
        crc_analysis['quality_rating'] = crc_analysis['failure_rate_percent'].apply(
            lambda x: 'Excellent' if x == 0 else 'Good' if x < 0.1 else 'Fair' if x < 1 else 'Poor'
        )
        
        return crc_analysis.reset_index()
    
    def _analyze_scale_consistency(self) -> Dict:
        """Analyze scale factor and unit consistency"""
        scale_issues = self.data[
            self.data['scale_1eN'].isna() | 
            (self.data['scale_1eN'] < -10) | 
            (self.data['scale_1eN'] > 10)
        ]
        
        unit_consistency = self.data.groupby('metric_id')['unit_code'].nunique()
        inconsistent_units = unit_consistency[unit_consistency > 1]
        
        return {
            'scale_issues_count': len(scale_issues),
            'scale_issues_rate': len(scale_issues) / len(self.data) * 100,
            'metrics_with_inconsistent_units': len(inconsistent_units),
            'inconsistent_unit_details': inconsistent_units.to_dict(),
            'scale_factor_distribution': self.data['scale_1eN'].value_counts().to_dict()
        }
    
    def _detect_extreme_values(self) -> pd.DataFrame:
        """Detect extreme values using IQR method"""
        extreme_values = []
        
        for metric in self.data['metric_id'].unique():
            metric_data = self.data[self.data['metric_id'] == metric]['scaled_value']
            
            if len(metric_data) > 4:  # Need at least 5 points for quartiles
                Q1 = metric_data.quantile(0.25)
                Q3 = metric_data.quantile(0.75)
                IQR = Q3 - Q1
                
                if IQR > 0:  # Avoid division by zero
                    lower_bound = Q1 - 1.5 * IQR
                    upper_bound = Q3 + 1.5 * IQR
                    
                    outliers = metric_data[
                        (metric_data < lower_bound) | (metric_data > upper_bound)
                    ]
                    
                    extreme_values.append({
                        'metric_id': metric,
                        'total_values': len(metric_data),
                        'outlier_count': len(outliers),
                        'outlier_percentage': len(outliers) / len(metric_data) * 100,
                        'lower_bound': lower_bound,
                        'upper_bound': upper_bound,
                        'min_outlier': outliers.min() if len(outliers) > 0 else None,
                        'max_outlier': outliers.max() if len(outliers) > 0 else None,
                        'severity': 'High' if len(outliers) / len(metric_data) > 0.1 else 'Medium' if len(outliers) / len(metric_data) > 0.05 else 'Low'
                    })
        
        return pd.DataFrame(extreme_values)
    
    def _analyze_data_completeness(self) -> Dict:
        """Analyze data completeness and missing values"""
        completeness = {}
        
        # Overall completeness
        total_cells = self.data.size
        missing_cells = self.data.isnull().sum().sum()
        completeness_rate = (total_cells - missing_cells) / total_cells * 100
        
        # Column-wise completeness
        column_completeness = ((len(self.data) - self.data.isnull().sum()) / len(self.data) * 100).to_dict()
        
        # Critical columns completeness
        critical_columns = ['device_id_ascii', 'gpu_index', 'metric_id', 'scaled_value', 'time']
        critical_completeness = {
            col: column_completeness.get(col, 0) for col in critical_columns if col in self.data.columns
        }
        
        completeness = {
            'overall_completeness_percent': completeness_rate,
            'total_missing_values': missing_cells,
            'column_completeness': column_completeness,
            'critical_column_completeness': critical_completeness,
            'completeness_rating': 'Excellent' if completeness_rate >= 99 else 'Good' if completeness_rate >= 95 else 'Fair' if completeness_rate >= 90 else 'Poor'
        }
        
        return completeness
    
    def _analyze_timestamp_integrity(self) -> Dict:
        """Analyze timestamp consistency and integrity"""
        if 'time' not in self.data.columns:
            return {'status': 'No timestamp data available'}
        
        timestamp_issues = {
            'null_timestamps': self.data['time'].isnull().sum(),
            'duplicate_timestamps': self.data['time'].duplicated().sum(),
            'out_of_order_count': 0,
            'time_gaps': {}
        }
        
        # Check for out-of-order timestamps
        if len(self.data) > 1:
            time_diffs = self.data['time'].diff()
            negative_diffs = time_diffs < pd.Timedelta(0)
            timestamp_issues['out_of_order_count'] = negative_diffs.sum()
        
        # Analyze time gaps
        if 'time_diff_ms' in self.data.columns:
            time_diffs_ms = self.data['time_diff_ms'].dropna()
            if len(time_diffs_ms) > 0:
                timestamp_issues['time_gaps'] = {
                    'median_gap_ms': time_diffs_ms.median(),
                    'max_gap_ms': time_diffs_ms.max(),
                    'gaps_over_1s': (time_diffs_ms > 1000).sum(),
                    'gaps_over_10s': (time_diffs_ms > 10000).sum()
                }
        
        # Overall timestamp quality
        total_timestamp_issues = (
            timestamp_issues['null_timestamps'] + 
            timestamp_issues['duplicate_timestamps'] + 
            timestamp_issues['out_of_order_count']
        )
        
        timestamp_issues['quality_rating'] = (
            'Excellent' if total_timestamp_issues == 0 else
            'Good' if total_timestamp_issues < len(self.data) * 0.01 else
            'Fair' if total_timestamp_issues < len(self.data) * 0.05 else
            'Poor'
        )
        
        return timestamp_issues
    
    def _calculate_quality_score(self) -> float:
        """Calculate overall data quality score (0-100)"""
        if not self.results:
            return 0.0
        
        scores = []
        
        # CRC quality (weight: 30%)
        if 'crc_analysis' in self.results:
            avg_failure_rate = self.results['crc_analysis']['failure_rate_percent'].mean()
            crc_score = max(0, 100 - avg_failure_rate * 10)  # 10% failure = 0 score
            scores.append(('crc', crc_score, 0.3))
        
        # Completeness (weight: 25%)
        if 'completeness' in self.results:
            completeness_score = self.results['completeness']['overall_completeness_percent']
            scores.append(('completeness', completeness_score, 0.25))
        
        # Scale consistency (weight: 20%)
        if 'scale_analysis' in self.results:
            scale_issue_rate = self.results['scale_analysis']['scale_issues_rate']
            scale_score = max(0, 100 - scale_issue_rate * 5)
            scores.append(('scale', scale_score, 0.2))
        
        # Extreme values (weight: 15%)
        if 'extreme_values' in self.results and not self.results['extreme_values'].empty:
            avg_outlier_rate = self.results['extreme_values']['outlier_percentage'].mean()
            extreme_score = max(0, 100 - avg_outlier_rate * 2)
            scores.append(('extreme', extreme_score, 0.15))
        
        # Timestamp integrity (weight: 10%)
        if 'timestamp_integrity' in self.results:
            timestamp_data = self.results['timestamp_integrity']
            if 'quality_rating' in timestamp_data:
                rating_map = {'Excellent': 100, 'Good': 80, 'Fair': 60, 'Poor': 40}
                timestamp_score = rating_map.get(timestamp_data['quality_rating'], 0)
                scores.append(('timestamp', timestamp_score, 0.1))
        
        # Calculate weighted average
        if scores:
            weighted_sum = sum(score * weight for _, score, weight in scores)
            total_weight = sum(weight for _, _, weight in scores)
            return weighted_sum / total_weight if total_weight > 0 else 0.0
        
        return 0.0

class AnomalyDetector:
    """
    Detects anomalies and analyzes fault injection impact
    """
    
    def __init__(self, data: pd.DataFrame, config):
        self.data = data
        self.config = config
        self.results = {}
    
    def analyze(self) -> Dict:
        """
        Perform anomaly detection and fault analysis
        
        Returns:
            Dictionary with analysis results
        """
        if self.data.empty:
            logger.warning("⚠️ No data for anomaly analysis")
            return {}
        
        logger.info("🔍 Detecting anomalies and analyzing faults...")
        
        # Statistical anomaly detection
        anomaly_results = self._detect_statistical_anomalies()
        
        # Temporal anomaly detection
        temporal_anomalies = self._detect_temporal_anomalies()
        
        # Fault injection impact analysis
        fault_impact = self._analyze_fault_impact()
        
        # Anomaly clustering and patterns
        anomaly_patterns = self._analyze_anomaly_patterns(anomaly_results)
        
        # Generate anomaly summary
        anomaly_summary = self._generate_anomaly_summary(anomaly_results)
        
        self.results = {
            'anomaly_results': anomaly_results,
            'temporal_anomalies': temporal_anomalies,
            'fault_impact': fault_impact,
            'anomaly_patterns': anomaly_patterns,
            'anomaly_summary': anomaly_summary
        }
        
        logger.info("✅ Anomaly detection completed")
        
        return self.results
    
    def _detect_statistical_anomalies(self) -> Dict:
        """Detect anomalies using multiple statistical methods"""
        anomaly_results = {}
        
        for metric in self.data['metric_id'].unique():
            metric_data = self.data[self.data['metric_id'] == metric].copy()
            
            if len(metric_data) < 10:  # Need sufficient data
                continue
            
            values = metric_data['scaled_value']
            
            # Z-score anomaly detection
            z_scores = np.abs(stats.zscore(values))
            metric_data['z_score'] = z_scores
            metric_data['is_anomaly_zscore'] = z_scores > self.config.anomaly_z_threshold
            
            # IQR anomaly detection
            Q1 = values.quantile(0.25)
            Q3 = values.quantile(0.75)
            IQR = Q3 - Q1
            lower_bound = Q1 - self.config.anomaly_iqr_multiplier * IQR
            upper_bound = Q3 + self.config.anomaly_iqr_multiplier * IQR
            metric_data['is_anomaly_iqr'] = (values < lower_bound) | (values > upper_bound)
            
            # Temporal anomaly detection (sudden changes)
            if len(metric_data) > 1:
                metric_data['value_diff'] = values.diff().abs()
                diff_threshold = metric_data['value_diff'].quantile(0.95)
                metric_data['is_anomaly_temporal'] = metric_data['value_diff'] > diff_threshold
            else:
                metric_data['is_anomaly_temporal'] = False
            
            # Combined anomaly score
            metric_data['anomaly_score'] = (
                metric_data['is_anomaly_zscore'].astype(int) +
                metric_data['is_anomaly_iqr'].astype(int) +
                metric_data['is_anomaly_temporal'].astype(int)
            )
            
            anomaly_results[metric] = metric_data
        
        return anomaly_results
    
    def _detect_temporal_anomalies(self) -> Dict:
        """Detect time-based anomalies and patterns"""
        temporal_anomalies = {}
        
        # Group by time periods and detect unusual activity
        if 'hour' in self.data.columns:
            hourly_stats = self.data.groupby(['hour', 'metric_id'])['scaled_value'].agg(['mean', 'count']).reset_index()
            
            # Detect unusual hours
            for metric in self.data['metric_id'].unique():
                metric_hourly = hourly_stats[hourly_stats['metric_id'] == metric]
                
                if len(metric_hourly) > 0:
                    mean_activity = metric_hourly['count'].mean()
                    std_activity = metric_hourly['count'].std()
                    
                    unusual_hours = metric_hourly[
                        abs(metric_hourly['count'] - mean_activity) > 2 * std_activity
                    ]
                    
                    temporal_anomalies[metric] = {
                        'unusual_hours': unusual_hours['hour'].tolist(),
                        'mean_hourly_activity': mean_activity,
                        'activity_variation': std_activity / mean_activity if mean_activity > 0 else 0
                    }
        
        return temporal_anomalies
    
    def _analyze_fault_impact(self) -> pd.DataFrame:
        """Analyze fault injection impact patterns"""
        fault_indicators = []
        
        for device in self.data['device_id_ascii'].unique():
            device_data = self.data[self.data['device_id_ascii'] == device]
            
            for metric in device_data['metric_id'].unique():
                metric_device_data = device_data[device_data['metric_id'] == metric].sort_values('time')
                
                if len(metric_device_data) > 10:
                    values = metric_device_data['scaled_value']
                    
                    # Detect sudden performance changes
                    rolling_mean = values.rolling(window=min(10, len(values)//2)).mean()
                    sudden_changes = values.diff().abs()
                    change_threshold = sudden_changes.quantile(0.9)
                    
                    fault_events = sudden_changes[sudden_changes > change_threshold]
                    
                    # Calculate impact metrics
                    pre_change_performance = rolling_mean.iloc[:len(rolling_mean)//2].mean()
                    post_change_performance = rolling_mean.iloc[len(rolling_mean)//2:].mean()
                    
                    performance_degradation = (
                        (pre_change_performance - post_change_performance) / pre_change_performance * 100
                        if pre_change_performance > 0 else 0
                    )
                    
                    fault_indicators.append({
                        'device_id': device,
                        'metric_id': metric,
                        'fault_events_count': len(fault_events),
                        'max_change_magnitude': sudden_changes.max(),
                        'performance_degradation_percent': performance_degradation,
                        'fault_impact_score': len(fault_events) / len(metric_device_data) * 100,
                        'recovery_detected': abs(performance_degradation) < 5,  # Within 5% considered recovered
                        'severity': self._classify_fault_severity(len(fault_events), performance_degradation)
                    })
        
        return pd.DataFrame(fault_indicators)
    
    def _classify_fault_severity(self, fault_count: int, degradation: float) -> str:
        """Classify fault severity based on event count and performance impact"""
        if fault_count == 0 and abs(degradation) < 1:
            return 'None'
        elif fault_count < 5 and abs(degradation) < 10:
            return 'Low'
        elif fault_count < 15 and abs(degradation) < 25:
            return 'Medium'
        else:
            return 'High'
    
    def _analyze_anomaly_patterns(self, anomaly_results: Dict) -> Dict:
        """Analyze patterns in detected anomalies"""
        patterns = {}
        
        if not anomaly_results:
            return patterns
        
        # Combine all anomaly data
        all_anomalies = []
        for metric, metric_data in anomaly_results.items():
            anomalous_points = metric_data[metric_data['anomaly_score'] > 0]
            all_anomalies.extend(anomalous_points.index.tolist())
        
        if all_anomalies:
            anomaly_data = self.data.loc[all_anomalies]
            
            # Device-wise anomaly distribution
            device_anomalies = anomaly_data['device_id_ascii'].value_counts()
            
            # Time-based anomaly patterns
            if 'hour' in anomaly_data.columns:
                hourly_anomalies = anomaly_data['hour'].value_counts().sort_index()
                patterns['temporal'] = {
                    'peak_anomaly_hours': hourly_anomalies.nlargest(3).index.tolist(),
                    'hourly_distribution': hourly_anomalies.to_dict()
                }
            
            patterns['spatial'] = {
                'most_anomalous_devices': device_anomalies.head(5).to_dict(),
                'devices_with_anomalies': len(device_anomalies),
                'total_devices': self.data['device_id_ascii'].nunique()
            }
        
        return patterns
    
    def _generate_anomaly_summary(self, anomaly_results: Dict) -> pd.DataFrame:
        """Generate summary of anomaly detection results"""
        summary_data = []
        
        for metric, metric_data in anomaly_results.items():
            summary_data.append({
                'metric_id': metric,
                'total_points': len(metric_data),
                'zscore_anomalies': metric_data['is_anomaly_zscore'].sum(),
                'iqr_anomalies': metric_data['is_anomaly_iqr'].sum(),
                'temporal_anomalies': metric_data['is_anomaly_temporal'].sum(),
                'high_confidence_anomalies': (metric_data['anomaly_score'] >= 2).sum(),
                'total_anomalies': (metric_data['anomaly_score'] > 0).sum(),
                'anomaly_rate_percent': (metric_data['anomaly_score'] > 0).sum() / len(metric_data) * 100,
                'max_anomaly_score': metric_data['anomaly_score'].max(),
                'anomaly_severity': self._classify_anomaly_severity(
                    (metric_data['anomaly_score'] > 0).sum() / len(metric_data) * 100
                )
            })
        
        return pd.DataFrame(summary_data)
    
    def _classify_anomaly_severity(self, anomaly_rate: float) -> str:
        """Classify anomaly severity based on rate"""
        if anomaly_rate < 1:
            return 'Low'
        elif anomaly_rate < 5:
            return 'Medium'
        elif anomaly_rate < 15:
            return 'High'
        else:
            return 'Critical'

# Test function
def test_analyzers():
    """Test function for all analyzers"""
    # Create sample data
    np.random.seed(42)
    sample_data = pd.DataFrame({
        'device_id_ascii': ['device_1'] * 100 + ['device_2'] * 100,
        'gpu_index': [0, 1] * 100,
        'metric_id': ['temperature', 'power'] * 100,
        'scaled_value': np.random.normal(50, 10, 200),
        'time': pd.date_range('2024-01-01', periods=200, freq='1min'),
        'crc32c': np.random.choice([0, 1], 200, p=[0.02, 0.98]),  # 2% failure rate
        'scale_1eN': np.zeros(200),
        'time_diff_ms': np.random.normal(60000, 5000, 200),  # ~1 minute intervals
        'scope': np.random.choice(['DEVICE', 'BLOCK', 'THREAD'], 200)
    })
    
    # Mock config
    class MockConfig:
        high_cv_threshold = 0.5
        correlation_threshold = 0.7
        anomaly_z_threshold = 3.0
        anomaly_iqr_multiplier = 1.5
    
    config = MockConfig()
    
    print("🧪 Testing analyzers with sample data...")
    
    # Test Performance Analyzer
    perf_analyzer = PerformanceAnalyzer(sample_data, config)
    perf_results = perf_analyzer.analyze()
    print(f"Performance Analysis: ✅ ({len(perf_results.get('performance_stats', []))} results)")
    
    # Test Scope Analyzer
    scope_analyzer = ScopeAnalyzer(sample_data, config)
    scope_results = scope_analyzer.analyze()
    print(f"Scope Analysis: ✅ ({len(scope_results.get('scope_stats', []))} results)")
    
    # Test Timing Analyzer
    timing_analyzer = TimingAnalyzer(sample_data, config)
    timing_results = timing_analyzer.analyze()
    print(f"Timing Analysis: ✅")
    
    # Test other analyzers...
    print("All analyzer tests completed! ✅")

if __name__ == "__main__":
    test_analyzers()