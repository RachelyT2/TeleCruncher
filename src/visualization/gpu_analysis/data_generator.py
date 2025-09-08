#!/usr/bin/env python3
"""
Synthetic Data Generator for GPU Performance Analysis
=====================================================

This module generates realistic synthetic GPU performance data for testing,
demonstration, and development purposes. The generated data mimics real GPU
metrics with configurable patterns, anomalies, and failure scenarios.

Author: GPU Analysis Tool
Version: 1.0
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import random
from dataclasses import dataclass
import warnings

warnings.filterwarnings('ignore')
logger = logging.getLogger(__name__)

@dataclass
class DataGenerationConfig:
    """Configuration for synthetic data generation"""
    # Time parameters
    start_time: datetime = None
    duration_hours: float = 24.0
    sampling_interval_seconds: int = 60
    
    # System parameters
    num_devices: int = 3
    gpus_per_device: int = 2
    metrics: List[str] = None
    
    # Data characteristics
    base_values: Dict[str, float] = None
    noise_levels: Dict[str, float] = None
    seasonal_patterns: bool = True
    
    # Anomaly injection
    anomaly_rate: float = 0.02  # 2% of data points
    fault_injection_events: int = 2
    crc_failure_rate: float = 0.005  # 0.5% CRC failures
    
    # Advanced patterns
    device_performance_variation: float = 0.2  # 20% variation between devices
    gpu_correlation: float = 0.7  # Correlation between GPUs on same device
    
    def __post_init__(self):
        """Initialize default values"""
        if self.start_time is None:
            self.start_time = datetime.now() - timedelta(hours=self.duration_hours)
        
        if self.metrics is None:
            self.metrics = [
                'temperature', 'power_consumption', 'gpu_utilization', 
                'memory_usage', 'clock_speed', 'fan_speed'
            ]
        
        if self.base_values is None:
            self.base_values = {
                'temperature': 65.0,      # °C
                'power_consumption': 250.0,  # W
                'gpu_utilization': 75.0,   # %
                'memory_usage': 60.0,      # %
                'clock_speed': 1500.0,     # MHz
                'fan_speed': 2000.0        # RPM
            }
        
        if self.noise_levels is None:
            self.noise_levels = {
                'temperature': 5.0,
                'power_consumption': 25.0,
                'gpu_utilization': 15.0,
                'memory_usage': 10.0,
                'clock_speed': 50.0,
                'fan_speed': 200.0
            }

class SyntheticDataGenerator:
    """
    Generates realistic synthetic GPU performance data
    
    Creates DataFrame with the same structure as expected from InfluxDB,
    including realistic patterns, correlations, and anomalies.
    """
    
    def __init__(self, config: DataGenerationConfig):
        """
        Initialize data generator
        
        Args:
            config: Data generation configuration
        """
        self.config = config
        self.data = None
        
        # Set random seed for reproducibility
        np.random.seed(42)
        random.seed(42)
        
        # Calculate data dimensions
        self.total_points = int(
            self.config.duration_hours * 3600 / self.config.sampling_interval_seconds
        )
        
        # Generate time series
        self.timestamps = pd.date_range(
            start=self.config.start_time,
            periods=self.total_points,
            freq=f"{self.config.sampling_interval_seconds}s"
        )
        
        logger.info(f"📊 Data generator initialized:")
        logger.info(f"   Duration: {self.config.duration_hours} hours")
        logger.info(f"   Data points: {self.total_points:,}")
        logger.info(f"   Devices: {self.config.num_devices}")
        logger.info(f"   Total series: {len(self.config.metrics) * self.config.num_devices * self.config.gpus_per_device}")
    
    def generate_base_patterns(self) -> Dict[str, np.ndarray]:
        """
        Generate base patterns for each metric
        
        Returns:
            Dictionary of base patterns for each metric
        """
        patterns = {}
        
        for metric in self.config.metrics:
            base_value = self.config.base_values[metric]
            
            # Create base trend
            pattern = np.full(self.total_points, base_value)
            
            # Add seasonal patterns if enabled
            if self.config.seasonal_patterns:
                # Daily cycle (24-hour pattern)
                daily_cycle = np.sin(2 * np.pi * np.arange(self.total_points) / (24 * 3600 / self.config.sampling_interval_seconds))
                
                # Weekly cycle (7-day pattern) 
                weekly_cycle = np.sin(2 * np.pi * np.arange(self.total_points) / (7 * 24 * 3600 / self.config.sampling_interval_seconds))
                
                # Apply cycles based on metric type
                if metric in ['temperature', 'power_consumption', 'gpu_utilization']:
                    # These metrics typically higher during day, lower at night
                    pattern += daily_cycle * base_value * 0.1
                    pattern += weekly_cycle * base_value * 0.05
                
                elif metric == 'fan_speed':
                    # Fan speed correlates with temperature
                    pattern += daily_cycle * base_value * 0.15
            
            # Add gradual trend over time
            trend = np.linspace(0, base_value * 0.02, self.total_points)  # 2% drift over time
            pattern += trend
            
            patterns[metric] = pattern
        
        return patterns
    
    def add_device_variations(self, base_patterns: Dict[str, np.ndarray]) -> Dict[str, Dict[str, np.ndarray]]:
        """
        Add device-specific variations to base patterns
        
        Args:
            base_patterns: Base patterns for each metric
            
        Returns:
            Patterns per device per metric
        """
        device_patterns = {}
        
        for device_id in range(self.config.num_devices):
            device_name = f"device_{device_id + 1}"
            device_patterns[device_name] = {}
            
            # Generate device-specific multiplier
            device_multiplier = 1.0 + np.random.normal(0, self.config.device_performance_variation)
            
            for metric, base_pattern in base_patterns.items():
                # Apply device variation
                varied_pattern = base_pattern * device_multiplier
                
                # Add device-specific noise
                noise_level = self.config.noise_levels[metric]
                noise = np.random.normal(0, noise_level, self.total_points)
                
                device_patterns[device_name][metric] = varied_pattern + noise
        
        return device_patterns
    
    def add_gpu_correlations(self, device_patterns: Dict[str, Dict[str, np.ndarray]]) -> Dict[str, Dict[int, Dict[str, np.ndarray]]]:
        """
        Add GPU-specific patterns with correlations
        
        Args:
            device_patterns: Patterns per device
            
        Returns:
            Patterns per device per GPU per metric
        """
        gpu_patterns = {}
        
        for device_name, metrics_data in device_patterns.items():
            gpu_patterns[device_name] = {}
            
            for gpu_id in range(self.config.gpus_per_device):
                gpu_patterns[device_name][gpu_id] = {}
                
                # Generate GPU-specific multiplier
                gpu_multiplier = 1.0 + np.random.normal(0, 0.1)  # 10% GPU variation
                
                for metric, device_pattern in metrics_data.items():
                    # Start with device pattern
                    gpu_pattern = device_pattern * gpu_multiplier
                    
                    # Add correlation between GPUs on same device
                    if gpu_id > 0:
                        # Correlate with GPU 0
                        reference_gpu = gpu_patterns[device_name][0][metric]
                        correlation_noise = np.random.normal(0, self.config.noise_levels[metric] * 0.5, self.total_points)
                        
                        correlated_component = reference_gpu * self.config.gpu_correlation
                        independent_component = gpu_pattern * (1 - self.config.gpu_correlation)
                        
                        gpu_pattern = correlated_component + independent_component + correlation_noise
                    
                    # Ensure realistic bounds
                    gpu_pattern = self._apply_realistic_bounds(metric, gpu_pattern)
                    
                    gpu_patterns[device_name][gpu_id][metric] = gpu_pattern
        
        return gpu_patterns
    
    def _apply_realistic_bounds(self, metric: str, values: np.ndarray) -> np.ndarray:
        """Apply realistic bounds to metric values"""
        bounds = {
            'temperature': (20, 95),      # °C
            'power_consumption': (50, 400),  # W
            'gpu_utilization': (0, 100),   # %
            'memory_usage': (0, 100),      # %
            'clock_speed': (500, 2000),    # MHz
            'fan_speed': (800, 4000)       # RPM
        }
        
        if metric in bounds:
            min_val, max_val = bounds[metric]
            values = np.clip(values, min_val, max_val)
        
        return values
    
    def inject_anomalies(self, gpu_patterns: Dict[str, Dict[int, Dict[str, np.ndarray]]]) -> Dict[str, Dict[int, Dict[str, np.ndarray]]]:
        """
        Inject anomalies and fault scenarios
        
        Args:
            gpu_patterns: GPU patterns to modify
            
        Returns:
            Modified patterns with anomalies
        """
        total_data_points = self.total_points * self.config.num_devices * self.config.gpus_per_device * len(self.config.metrics)
        num_anomalies = int(total_data_points * self.config.anomaly_rate)
        
        logger.info(f"🚨 Injecting {num_anomalies} anomalies...")
        
        # Random anomalies
        for _ in range(num_anomalies):
            # Randomly select device, GPU, metric, and time
            device_name = f"device_{np.random.randint(1, self.config.num_devices + 1)}"
            gpu_id = np.random.randint(0, self.config.gpus_per_device)
            metric = np.random.choice(self.config.metrics)
            time_idx = np.random.randint(0, self.total_points)
            
            # Generate anomaly
            base_value = gpu_patterns[device_name][gpu_id][metric][time_idx]
            anomaly_types = ['spike', 'drop', 'shift']
            anomaly_type = np.random.choice(anomaly_types)
            
            if anomaly_type == 'spike':
                # Sudden spike
                anomaly_value = base_value * np.random.uniform(2.0, 5.0)
                duration = np.random.randint(1, 5)  # 1-5 data points
                
            elif anomaly_type == 'drop':
                # Sudden drop
                anomaly_value = base_value * np.random.uniform(0.1, 0.5)
                duration = np.random.randint(1, 5)
                
            else:  # shift
                # Level shift
                anomaly_value = base_value * np.random.uniform(1.5, 2.0)
                duration = np.random.randint(10, 50)  # Longer duration
            
            # Apply anomaly
            end_idx = min(time_idx + duration, self.total_points)
            gpu_patterns[device_name][gpu_id][metric][time_idx:end_idx] = anomaly_value
        
        # Inject fault scenarios
        for _ in range(self.config.fault_injection_events):
            self._inject_fault_scenario(gpu_patterns)
        
        return gpu_patterns
    
    def _inject_fault_scenario(self, gpu_patterns: Dict[str, Dict[int, Dict[str, np.ndarray]]]):
        """Inject realistic fault scenarios"""
        # Randomly select device and GPU for fault
        device_name = f"device_{np.random.randint(1, self.config.num_devices + 1)}"
        gpu_id = np.random.randint(0, self.config.gpus_per_device)
        
        # Select fault start time
        fault_start = np.random.randint(0, self.total_points - 100)
        fault_duration = np.random.randint(20, 100)  # 20-100 data points
        fault_end = min(fault_start + fault_duration, self.total_points)
        
        fault_types = ['thermal_throttling', 'power_limit', 'memory_error', 'clock_instability']
        fault_type = np.random.choice(fault_types)
        
        logger.info(f"💥 Injecting {fault_type} fault on {device_name} GPU {gpu_id} at time {fault_start}")
        
        if fault_type == 'thermal_throttling':
            # High temperature leads to performance reduction
            gpu_patterns[device_name][gpu_id]['temperature'][fault_start:fault_end] *= 1.3
            gpu_patterns[device_name][gpu_id]['gpu_utilization'][fault_start:fault_end] *= 0.6
            gpu_patterns[device_name][gpu_id]['clock_speed'][fault_start:fault_end] *= 0.7
            gpu_patterns[device_name][gpu_id]['fan_speed'][fault_start:fault_end] *= 1.5
        
        elif fault_type == 'power_limit':
            # Power consumption hits limit, performance drops
            gpu_patterns[device_name][gpu_id]['power_consumption'][fault_start:fault_end] *= 1.4
            gpu_patterns[device_name][gpu_id]['gpu_utilization'][fault_start:fault_end] *= 0.7
        
        elif fault_type == 'memory_error':
            # Memory usage spikes, performance becomes erratic
            gpu_patterns[device_name][gpu_id]['memory_usage'][fault_start:fault_end] *= 1.3
            # Add erratic behavior
            noise = np.random.normal(0, 20, fault_end - fault_start)
            gpu_patterns[device_name][gpu_id]['gpu_utilization'][fault_start:fault_end] += noise
        
        elif fault_type == 'clock_instability':
            # Clock speed becomes unstable
            instability = np.random.normal(0, 100, fault_end - fault_start)
            gpu_patterns[device_name][gpu_id]['clock_speed'][fault_start:fault_end] += instability
    
    def generate_scope_data(self) -> Tuple[List[str], List[str], List[str]]:
        """
        Generate scope, block_id, and thread_id data
        
        Returns:
            Tuple of (scope, block_id, thread_id) lists
        """
        # Define scope distribution
        scope_distribution = {
            'DEVICE': 0.3,
            'BLOCK': 0.4, 
            'THREAD': 0.3
        }
        
        scopes = []
        block_ids = []
        thread_ids = []
        
        total_records = self.total_points * self.config.num_devices * self.config.gpus_per_device * len(self.config.metrics)
        
        for _ in range(total_records):
            # Select scope based on distribution
            scope = np.random.choice(
                list(scope_distribution.keys()),
                p=list(scope_distribution.values())
            )
            scopes.append(scope)
            
            # Generate block_id and thread_id based on scope
            if scope == 'DEVICE':
                block_ids.append(None)
                thread_ids.append(None)
            elif scope == 'BLOCK':
                block_ids.append(f"block_{np.random.randint(0, 32)}")
                thread_ids.append(None)
            else:  # THREAD
                block_ids.append(f"block_{np.random.randint(0, 32)}")
                thread_ids.append(f"thread_{np.random.randint(0, 1024)}")
        
        return scopes, block_ids, thread_ids
    
    def generate_crc_data(self, total_records: int) -> List[int]:
        """
        Generate CRC32C validation data
        
        Args:
            total_records: Total number of records
            
        Returns:
            List of CRC values (0 = failure, 1 = success)
        """
        # Generate CRC failures based on failure rate
        crc_values = np.random.choice(
            [0, 1],
            size=total_records,
            p=[self.config.crc_failure_rate, 1 - self.config.crc_failure_rate]
        )
        
        return crc_values.tolist()
    
    def create_dataframe(self) -> pd.DataFrame:
        """
        Create the complete DataFrame with all synthetic data
        
        Returns:
            DataFrame with GPU performance data
        """
        logger.info("🔄 Generating synthetic GPU performance data...")
        
        # Generate base patterns
        base_patterns = self.generate_base_patterns()
        
        # Add device variations
        device_patterns = self.add_device_variations(base_patterns)
        
        # Add GPU correlations
        gpu_patterns = self.add_gpu_correlations(device_patterns)
        
        # Inject anomalies
        gpu_patterns = self.inject_anomalies(gpu_patterns)
        
        # Create DataFrame
        records = []
        
        for device_name, device_data in gpu_patterns.items():
            for gpu_id, gpu_data in device_data.items():
                for metric, values in gpu_data.items():
                    for time_idx, (timestamp, value) in enumerate(zip(self.timestamps, values)):
                        records.append({
                            'time': timestamp,
                            'device_id_ascii': device_name,
                            'gpu_index': gpu_id,
                            'metric_id': metric,
                            'value_bits': value,
                            'scaled_value': value,  # Same as value_bits for synthetic data
                            'timestamp_ns': int(timestamp.timestamp() * 1e9),
                            'unit_code': self._get_unit_code(metric),
                            'scale_1eN': 0,  # No scaling for synthetic data
                            'scope': None,   # Will be filled later
                            'block_id': None,
                            'thread_id': None,
                            'crc32c': 1      # Will be randomized later
                        })
        
        self.data = pd.DataFrame(records)
        
        # Add scope data
        scopes, block_ids, thread_ids = self.generate_scope_data()
        scope_indices = np.random.choice(len(self.data), len(scopes), replace=False)
        
        self.data.loc[scope_indices, 'scope'] = scopes
        self.data.loc[scope_indices, 'block_id'] = block_ids
        self.data.loc[scope_indices, 'thread_id'] = thread_ids
        
        # Fill remaining scope values
        self.data['scope'] = self.data['scope'].fillna('DEVICE')
        
        # Add CRC data
        crc_values = self.generate_crc_data(len(self.data))
        self.data['crc32c'] = crc_values
        
        # Add time differences for jitter analysis
        self.data['time_diff_ms'] = self.data.groupby(['device_id_ascii', 'gpu_index'])['time'].diff().dt.total_seconds() * 1000
        
        # Add hour and minute for temporal analysis
        self.data['hour'] = self.data['time'].dt.hour
        self.data['minute'] = self.data['time'].dt.minute
        
        # Sort by time
        self.data = self.data.sort_values('time').reset_index(drop=True)
        
        logger.info(f"✅ Generated {len(self.data):,} synthetic data records")
        logger.info(f"   Time range: {self.data['time'].min()} to {self.data['time'].max()}")
        logger.info(f"   Devices: {self.data['device_id_ascii'].nunique()}")
        logger.info(f"   Metrics: {self.data['metric_id'].nunique()}")
        logger.info(f"   CRC failures: {(self.data['crc32c'] == 0).sum()} ({(self.data['crc32c'] == 0).mean() * 100:.2f}%)")
        
        return self.data
    
    def _get_unit_code(self, metric: str) -> str:
        """Get unit code for metric"""
        unit_codes = {
            'temperature': 'celsius',
            'power_consumption': 'watts',
            'gpu_utilization': 'percent',
            'memory_usage': 'percent',
            'clock_speed': 'mhz',
            'fan_speed': 'rpm'
        }
        return unit_codes.get(metric, 'unknown')
    
    def save_data(self, filename: str, format: str = 'csv'):
        """
        Save generated data to file
        
        Args:
            filename: Output filename
            format: File format ('csv', 'parquet', 'json')
        """
        if self.data is None:
            logger.error("❌ No data to save. Generate data first.")
            return
        
        try:
            if format.lower() == 'csv':
                self.data.to_csv(filename, index=False)
            elif format.lower() == 'parquet':
                self.data.to_parquet(filename, index=False)
            elif format.lower() == 'json':
                self.data.to_json(filename, orient='records', date_format='iso')
            else:
                logger.error(f"❌ Unsupported format: {format}")
                return
            
            logger.info(f"✅ Data saved to {filename}")
            
        except Exception as e:
            logger.error(f"❌ Failed to save data: {e}")
    
    def get_data_summary(self) -> Dict:
        """Get summary of generated data"""
        if self.data is None:
            return {'status': 'No data generated'}
        
        return {
            'total_records': len(self.data),
            'devices': self.data['device_id_ascii'].nunique(),
            'gpus': self.data['gpu_index'].nunique(),
            'metrics': self.data['metric_id'].nunique(),
            'time_range': {
                'start': self.data['time'].min(),
                'end': self.data['time'].max(),
                'duration_hours': (self.data['time'].max() - self.data['time'].min()).total_seconds() / 3600
            },
            'data_quality': {
                'crc_failures': (self.data['crc32c'] == 0).sum(),
                'crc_failure_rate': (self.data['crc32c'] == 0).mean() * 100,
                'missing_values': self.data.isnull().sum().sum()
            },
            'metrics_list': sorted(self.data['metric_id'].unique().tolist()),
            'devices_list': sorted(self.data['device_id_ascii'].unique().tolist())
        }

def create_demo_data(duration_hours: float = 24.0, save_to_file: bool = True) -> pd.DataFrame:
    """
    Create demonstration data quickly
    
    Args:
        duration_hours: Duration of data to generate
        save_to_file: Whether to save data to CSV file
        
    Returns:
        Generated DataFrame
    """
    logger.info(f"🎭 Creating demo data for {duration_hours} hours...")
    
    config = DataGenerationConfig(
        duration_hours=duration_hours,
        num_devices=3,
        gpus_per_device=2,
        anomaly_rate=0.03,  # Slightly higher for demo
        fault_injection_events=2
    )
    
    generator = SyntheticDataGenerator(config)
    data = generator.create_dataframe()
    
    if save_to_file:
        generator.save_data('demo_gpu_data.csv', 'csv')
        logger.info("💾 Demo data saved to 'demo_gpu_data.csv'")
    
    return data

def test_data_generator():
    """Test the data generator"""
    logger.info("🧪 Testing synthetic data generator...")
    
    # Create small test dataset
    config = DataGenerationConfig(
        duration_hours=2.0,  # 2 hours only
        num_devices=2,
        gpus_per_device=1,
        sampling_interval_seconds=300,  # 5 minutes
        anomaly_rate=0.05,  # 5% for testing
        fault_injection_events=1
    )
    
    generator = SyntheticDataGenerator(config)
    data = generator.create_dataframe()
    
    # Verify data structure
    expected_columns = [
        'time', 'device_id_ascii', 'gpu_index', 'metric_id', 'value_bits',
        'scaled_value', 'timestamp_ns', 'unit_code', 'scale_1eN', 'scope',
        'block_id', 'thread_id', 'crc32c', 'time_diff_ms', 'hour', 'minute'
    ]
    
    missing_columns = set(expected_columns) - set(data.columns)
    if missing_columns:
        logger.error(f"❌ Missing columns: {missing_columns}")
        return False
    
    # Verify data content
    assert len(data) > 0, "No data generated"
    assert data['device_id_ascii'].nunique() == config.num_devices, "Wrong number of devices"
    assert data['gpu_index'].nunique() == config.gpus_per_device, "Wrong number of GPUs"
    assert len(data['metric_id'].unique()) == len(config.metrics), "Wrong number of metrics"
    
    # Check for anomalies
    anomaly_indicators = (data['crc32c'] == 0).sum()
    logger.info(f"📊 Test results:")
    logger.info(f"   Records: {len(data):,}")
    logger.info(f"   CRC failures: {anomaly_indicators}")
    logger.info(f"   Time span: {data['time'].max() - data['time'].min()}")
    
    logger.info("✅ Data generator test passed!")
    return True

if __name__ == "__main__":
    # Run test
    test_data_generator()
    
    # Create demo data
    demo_data = create_demo_data(duration_hours=1.0, save_to_file=True)
    print(f"\n🎉 Demo data created with {len(demo_data):,} records!")
