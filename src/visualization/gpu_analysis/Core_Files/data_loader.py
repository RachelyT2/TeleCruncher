#!/usr/bin/env python3
"""
Enhanced Data Loading for GPU Performance Analysis
==================================================

This module handles data loading from multiple sources:
1. InfluxDB (original functionality)
2. Synthetic data generation (for testing/demo)
3. CSV/Parquet files
4. Direct DataFrame input

Author: GPU Analysis Tool
Version: 1.0
"""

import click
import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Union
import warnings
from pathlib import Path
import time

# InfluxDB imports (optional)
try:
    from influxdb_client import InfluxDBClient
    from influxdb_client.client.query_api import QueryApi
    from influxdb_client.client.exceptions import InfluxDBError
    INFLUX_AVAILABLE = True
except ImportError:
    INFLUX_AVAILABLE = False
    InfluxDBClient = None
    QueryApi = None
    InfluxDBError = Exception

from .config import InfluxConfig, AnalysisConfig
from .data_generator import SyntheticDataGenerator, DataGenerationConfig, create_demo_data

# Configure warnings
warnings.filterwarnings('ignore')
logger = logging.getLogger(__name__)

class EnhancedDataLoader:
    """
    Enhanced data loader supporting multiple data sources
    
    Supports loading from:
    - InfluxDB (if available)
    - Synthetic data generation
    - CSV/Parquet files
    - Direct DataFrame input
    """
    
    def __init__(self, influx_config: Optional[InfluxConfig] = None, 
                 analysis_config: Optional[AnalysisConfig] = None,
                 data_source: str = 'synthetic'):
        """
        Initialize enhanced data loader
        
        Args:
            influx_config: InfluxDB connection configuration (optional)
            analysis_config: Analysis configuration parameters
            data_source: Data source type ('influx', 'synthetic', 'file', 'dataframe')
        """
        self.influx_config = influx_config
        self.analysis_config = analysis_config or AnalysisConfig()
        self.data_source = data_source.lower()
        
        # InfluxDB components (if available and needed)
        self.client = None
        self.query_api = None
        self.is_connected = False
        self.last_connection_time = None
        
        # Data storage
        self.data = None
        self.data_stats = {}
        
        # Cache for queries (if enabled)
        self.query_cache = {} if self.analysis_config.enable_caching else None
        
        # Validate data source
        self._validate_data_source()
        
        logger.info(f"📊 Enhanced data loader initialized with source: {self.data_source}")
    
    def _validate_data_source(self):
        """Validate the selected data source"""
        valid_sources = ['influx', 'synthetic', 'file', 'dataframe']
        
        if self.data_source not in valid_sources:
            logger.error(f"❌ Invalid data source: {self.data_source}")
            logger.info(f"Valid sources: {valid_sources}")
            raise ValueError(f"Invalid data source: {self.data_source}")
        
        if self.data_source == 'influx' and not INFLUX_AVAILABLE:
            logger.error("❌ InfluxDB client not available but 'influx' source selected")
            raise ImportError("InfluxDB client required for 'influx' data source")
        
        if self.data_source == 'influx' and not self.influx_config:
            logger.error("❌ InfluxDB configuration required for 'influx' data source")
            raise ValueError("InfluxConfig required for 'influx' data source")
    
    def connect(self) -> bool:
        """
        Establish connection (only needed for InfluxDB)
        
        Returns:
            bool: True if connection successful or not needed
        """
        if self.data_source != 'influx':
            logger.info(f"🔗 Connection not needed for '{self.data_source}' data source")
            return True
        
        if not INFLUX_AVAILABLE:
            logger.error("❌ InfluxDB client not available")
            return False
        
        try:
            logger.info("🔄 Connecting to InfluxDB...")
            
            self.client = InfluxDBClient(
                url=self.influx_config.url,
                token=self.influx_config.token,
                org=self.influx_config.org,
                timeout=self.influx_config.timeout * 1000
            )
            
            self.query_api = self.client.query_api()
            
            # Test connection
            test_query = f"""
            from(bucket: "{self.influx_config.bucket}")
              |> range(start: -1m)
              |> limit(n: 1)
            """
            
            self.query_api.query(test_query)
            
            self.is_connected = True
            self.last_connection_time = datetime.now()
            
            logger.info("✅ Connected to InfluxDB successfully")
            logger.info(f"   URL: {self.influx_config.url}")
            logger.info(f"   Organization: {self.influx_config.org}")
            logger.info(f"   Bucket: {self.influx_config.bucket}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ InfluxDB connection failed: {e}")
            return False
    
    def disconnect(self):
        """Close InfluxDB connection if exists"""
        if self.client:
            self.client.close()
            self.is_connected = False
            logger.info("🔌 Disconnected from InfluxDB")
    
    def load_data(self, time_range: str = None, 
                  file_path: str = None,
                  dataframe: pd.DataFrame = None,
                  generation_config: DataGenerationConfig = None) -> pd.DataFrame:
        """
        Load data from the configured source
        
        Args:
            time_range: Time range for InfluxDB queries (e.g., "-24h")
            file_path: Path to CSV/Parquet file
            dataframe: Direct DataFrame input
            generation_config: Configuration for synthetic data generation
        
        Returns:
            DataFrame with GPU metrics data
        """
        logger.info(f"📊 Loading data from source: {self.data_source}")
        
        if self.data_source == 'influx':
            return self._load_from_influx(time_range)
        elif self.data_source == 'synthetic':
            return self._load_synthetic_data(generation_config)
        elif self.data_source == 'file':
            return self._load_from_file(file_path)
        elif self.data_source == 'dataframe':
            return self._load_from_dataframe(dataframe)
        else:
            logger.error(f"❌ Unsupported data source: {self.data_source}")
            return pd.DataFrame()
    
    def _load_from_influx(self, time_range: str = None) -> pd.DataFrame:
        """Load data from InfluxDB (original functionality)"""
        if not self.is_connected:
            logger.error("❌ Not connected to InfluxDB. Call connect() first.")
            return pd.DataFrame()
        
        time_range = time_range or self.analysis_config.default_time_range
        
        # Check cache
        cache_key = f"influx_{time_range}"
        if self.query_cache and cache_key in self.query_cache:
            logger.info("📋 Loading data from cache")
            return self.query_cache[cache_key].copy()
        
        query = f"""
        from(bucket: "{self.influx_config.bucket}")
          |> range(start: {time_range})
          |> filter(fn: (r) => r._measurement == "{self.influx_config.measurement}")
          |> pivot(rowKey:["_time"], columnKey: ["_field"], valueColumn: "_value")
        """
        
        if self.analysis_config.max_records_per_query:
            query += f"\n  |> limit(n: {self.analysis_config.max_records_per_query})"
        
        try:
            logger.info(f"🔄 Querying InfluxDB for time range: {time_range}")
            
            start_time = time.time()
            tables = self.query_api.query(query)
            
            # Convert to DataFrame
            records = []
            for table in tables:
                for record in table.records:
                    row = {
                        'time': record.get_time(),
                        'device_id_ascii': record.values.get('device_id_ascii'),
                        'gpu_index': record.values.get('gpu_index'),
                        'scope': record.values.get('scope'),
                        'block_id': record.values.get('block_id'),
                        'thread_id': record.values.get('thread_id'),
                        'metric_id': record.values.get('metric_id'),
                        'timestamp_ns': record.values.get('timestamp_ns'),
                        'value_bits': record.values.get('value_bits'),
                        'unit_code': record.values.get('unit_code'),
                        'scale_1eN': record.values.get('scale_1eN'),
                        'crc32c': record.values.get('crc32c')
                    }
                    records.append(row)
            self.data = pd.DataFrame(records)
            query_time = time.time() - start_time
            
            if self.data.empty:
                logger.warning("⚠️ No data found in InfluxDB")
                return self.data
            
            # Preprocess and cache
            self._preprocess_data()
            self._calculate_data_stats()
            
            if self.query_cache:
                self.query_cache[cache_key] = self.data.copy()
            
            logger.info(f"✅ Loaded {len(self.data):,} records from InfluxDB in {query_time:.2f}s")
            return self.data
            
        except Exception as e:
            logger.error(f"❌ Failed to load from InfluxDB: {e}")
            return pd.DataFrame()
    
    def _load_synthetic_data(self, generation_config: DataGenerationConfig = None) -> pd.DataFrame:
        """Generate and load synthetic data"""
        logger.info("🎭 Generating synthetic GPU performance data...")
        
        # Use provided config or create default
        if generation_config is None:
            generation_config = DataGenerationConfig(
                duration_hours=24.0,
                num_devices=3,
                gpus_per_device=2,
                sampling_interval_seconds=60,
                anomaly_rate=0.02,
                fault_injection_events=2
            )
        
        try:
            generator = SyntheticDataGenerator(generation_config)
            self.data = generator.create_dataframe()
            
            # Additional preprocessing
            self._preprocess_data()
            self._calculate_data_stats()
            
            logger.info(f"✅ Generated {len(self.data):,} synthetic records")
            return self.data
            
        except Exception as e:
            logger.error(f"❌ Failed to generate synthetic data: {e}")
            return pd.DataFrame()
    
    def _load_from_file(self, file_path: str = None) -> pd.DataFrame:
        """Load data from CSV or Parquet file"""
        if not file_path:
            logger.error("❌ File path required for file data source")
            return pd.DataFrame()
        
        file_path = Path(file_path)
        
        if not file_path.exists():
            logger.error(f"❌ File not found: {file_path}")
            return pd.DataFrame()
        
        try:
            logger.info(f"📂 Loading data from file: {file_path}")
            
            # Determine file format
            if file_path.suffix.lower() == '.csv':
                self.data = pd.read_csv(file_path)
            elif file_path.suffix.lower() in ['.parquet', '.pq']:
                self.data = pd.read_parquet(file_path)
            elif file_path.suffix.lower() == '.json':
                self.data = pd.read_json(file_path)
            else:
                logger.error(f"❌ Unsupported file format: {file_path.suffix}")
                return pd.DataFrame()
            
            if self.data.empty:
                logger.warning(f"⚠️ No data found in file: {file_path}")
                return self.data
            
            # Convert time column if it's string
            if 'time' in self.data.columns and self.data['time'].dtype == 'object':
                self.data['time'] = pd.to_datetime(self.data['time'])
            
            self._preprocess_data()
            self._calculate_data_stats()
            
            logger.info(f"✅ Loaded {len(self.data):,} records from file")
            return self.data
            
        except Exception as e:
            logger.error(f"❌ Failed to load from file: {e}")
            return pd.DataFrame()
    
    def _load_from_dataframe(self, dataframe: pd.DataFrame = None) -> pd.DataFrame:
        """Load data from provided DataFrame"""
        if dataframe is None:
            logger.error("❌ DataFrame required for dataframe data source")
            return pd.DataFrame()
        
        if dataframe.empty:
            logger.warning("⚠️ Provided DataFrame is empty")
            return dataframe
        
        try:
            logger.info(f"📊 Loading data from provided DataFrame")
            
            # Create a copy to avoid modifying original
            self.data = dataframe.copy()
            
            # Ensure time column is datetime
            if 'time' in self.data.columns and self.data['time'].dtype == 'object':
                self.data['time'] = pd.to_datetime(self.data['time'])
            
            self._preprocess_data()
            self._calculate_data_stats()
            
            logger.info(f"✅ Loaded {len(self.data):,} records from DataFrame")
            return self.data
            
        except Exception as e:
            logger.error(f"❌ Failed to load from DataFrame: {e}")
            return pd.DataFrame()
    
    def _preprocess_data(self):
        """Preprocess the loaded data"""
        if self.data.empty:
            return
        
        logger.info("🔄 Preprocessing data...")
        
        # Ensure time is datetime and sorted
        if 'time' in self.data.columns:
            self.data['time'] = pd.to_datetime(self.data['time'])
            self.data = self.data.sort_values('time')
        
        # Handle missing values
        if 'scale_1eN' in self.data.columns:
            self.data['scale_1eN'] = self.data['scale_1eN'].fillna(0)
        
        if 'crc32c' in self.data.columns:
            self.data['crc32c'] = self.data['crc32c'].fillna(1)  # Assume success if missing
        
        # Create scaled_value if not exists
        if 'scaled_value' not in self.data.columns and 'value_bits' in self.data.columns:
            scale_factor = 1
            if 'scale_1eN' in self.data.columns:
                scale_factor = 10 ** self.data['scale_1eN']
            self.data['scaled_value'] = self.data['value_bits'] * scale_factor
        
        # Calculate time differences for jitter analysis
        if 'time' in self.data.columns:
            self.data['time_diff_ms'] = self.data.groupby(['device_id_ascii', 'gpu_index'])['time'].diff().dt.total_seconds() * 1000
        
        # Create device_gpu_id for easier grouping
        if 'device_id_ascii' in self.data.columns and 'gpu_index' in self.data.columns:
            self.data['device_gpu_id'] = self.data['device_id_ascii'].astype(str) + '_' + self.data['gpu_index'].astype(str)
        
        # Add time-based columns for temporal analysis
        if 'time' in self.data.columns:
            self.data['hour'] = self.data['time'].dt.hour
            self.data['minute'] = self.data['time'].dt.minute
            self.data['day_of_week'] = self.data['time'].dt.dayofweek
        
        # Handle outliers in time differences
        if 'time_diff_ms' in self.data.columns:
            q99 = self.data['time_diff_ms'].quantile(0.99)
            if not pd.isna(q99):
                self.data.loc[self.data['time_diff_ms'] > q99, 'time_diff_ms'] = np.nan
        
        logger.info("✅ Data preprocessing completed")
    
    def _calculate_data_stats(self):
        """Calculate and store data statistics"""
        if self.data.empty:
            return
        
        self.data_stats = {
            'total_records': len(self.data),
            'unique_devices': self.data['device_id_ascii'].nunique() if 'device_id_ascii' in self.data.columns else 0,
            'unique_gpus': self.data['gpu_index'].nunique() if 'gpu_index' in self.data.columns else 0,
            'unique_metrics': self.data['metric_id'].nunique() if 'metric_id' in self.data.columns else 0,
            'data_source': self.data_source
        }
        
        if 'time' in self.data.columns:
            self.data_stats['time_range'] = {
                'start': self.data['time'].min(),
                'end': self.data['time'].max(),
                'duration_hours': (self.data['time'].max() - self.data['time'].min()).total_seconds() / 3600
            }
        
        if 'crc32c' in self.data.columns:
            self.data_stats['data_quality'] = {
                'crc_failures': (self.data['crc32c'] == 0).sum(),
                'crc_failure_rate': (self.data['crc32c'] == 0).sum() / len(self.data) * 100,
                'missing_values': self.data.isnull().sum().sum()
            }
        
        if 'scaled_value' in self.data.columns:
            self.data_stats['value_statistics'] = {
                'mean_value': self.data['scaled_value'].mean(),
                'std_value': self.data['scaled_value'].std(),
                'min_value': self.data['scaled_value'].min(),
                'max_value': self.data['scaled_value'].max()
            }
    
    def get_device_list(self) -> List[str]:
        """Get list of available devices"""
        if self.data is None or self.data.empty:
            return []
        return sorted(self.data['device_id_ascii'].unique().tolist())
    
    def get_gpu_list(self, device_id: Optional[str] = None) -> List[str]:
        """Get list of available GPU indices"""
        if self.data is None or self.data.empty:
            return []
        
        data_subset = self.data
        if device_id:
            data_subset = self.data[self.data['device_id_ascii'] == device_id]
        
        return sorted(data_subset['gpu_index'].unique().tolist())
    
    def get_metric_list(self, device_id: Optional[str] = None, gpu_index: Optional[str] = None) -> List[str]:
        """Get list of available metrics"""
        if self.data is None or self.data.empty:
            return []
        
        data_subset = self.data
        if device_id:
            data_subset = data_subset[data_subset['device_id_ascii'] == device_id]
        if gpu_index:
            data_subset = data_subset[data_subset['gpu_index'] == gpu_index]
        
        return sorted(data_subset['metric_id'].unique().tolist())
    
    def get_scope_list(self) -> List[str]:
        """Get list of available scopes"""
        if self.data is None or self.data.empty:
            return []
        return sorted(self.data['scope'].dropna().unique().tolist())
    
    def filter_data(self, device_id: Optional[str] = None, 
                   gpu_index: Optional[str] = None,
                   metric_id: Optional[str] = None,
                   scope: Optional[str] = None,
                   start_time: Optional[datetime] = None,
                   end_time: Optional[datetime] = None) -> pd.DataFrame:
        """Filter data based on criteria"""
        if self.data is None or self.data.empty:
            return pd.DataFrame()
        
        filtered_data = self.data.copy()
        
        if device_id:
            filtered_data = filtered_data[filtered_data['device_id_ascii'] == device_id]
        if gpu_index:
            filtered_data = filtered_data[filtered_data['gpu_index'] == gpu_index]
        if metric_id:
            filtered_data = filtered_data[filtered_data['metric_id'] == metric_id]
        if scope:
            filtered_data = filtered_data[filtered_data['scope'] == scope]
        if start_time:
            filtered_data = filtered_data[filtered_data['time'] >= start_time]
        if end_time:
            filtered_data = filtered_data[filtered_data['time'] <= end_time]
        
        logger.info(f"🔍 Filtered data: {len(filtered_data):,} records")
        return filtered_data
    
    def get_available_options(self) -> Dict[str, List]:
        """Get available options for filtering"""
        if self.data is None or self.data.empty:
            return {}
        
        options = {}
        if 'device_id_ascii' in self.data.columns:
            options['devices'] = sorted(self.data['device_id_ascii'].unique().tolist())
        if 'gpu_index' in self.data.columns:
            options['gpu_indices'] = sorted(self.data['gpu_index'].unique().tolist())
        if 'metric_id' in self.data.columns:
            options['metrics'] = sorted(self.data['metric_id'].unique().tolist())
        if 'scope' in self.data.columns:
            options['scopes'] = sorted(self.data['scope'].dropna().unique().tolist())
        
        return options
    
    def create_demo_dataset(self, save_to_file: bool = True) -> pd.DataFrame:
        """Create a demonstration dataset"""
        logger.info("🎭 Creating demonstration dataset...")
        
        # Temporarily switch to synthetic mode
        original_source = self.data_source
        self.data_source = 'synthetic'
        
        # Generate demo data
        demo_config = DataGenerationConfig(
            duration_hours=4.0,  # 4 hours of data
            num_devices=2,
            gpus_per_device=2,
            sampling_interval_seconds=120,  # 2 minutes
            anomaly_rate=0.03,  # 3% anomalies for demo
            fault_injection_events=1
        )
        
        self.data = self._load_synthetic_data(demo_config)
        
        if save_to_file:
            output_file = 'demo_gpu_data.csv'
            self.data.to_csv(output_file, index=False)
            logger.info(f"💾 Demo dataset saved to {output_file}")
        
        # Restore original source
        self.data_source = original_source
        
        return self.data
    
    def validate_data(self) -> Dict[str, bool]:
        """Validate data quality and completeness"""
        if self.data is None or self.data.empty:
            return {'has_data': False}
        
        validation_results = {
            'has_data': True,
            'has_required_columns': True,
            'has_valid_timestamps': True,
            'has_reasonable_values': True,
            'data_consistency': True
        }
        
        # Check required columns
        required_columns = ['device_id_ascii', 'gpu_index', 'metric_id', 'scaled_value']
        missing_columns = [col for col in required_columns if col not in self.data.columns]
        
        if missing_columns:
            logger.warning(f"⚠️ Missing required columns: {missing_columns}")
            validation_results['has_required_columns'] = False
        
        # Check timestamps if available
        if 'time' in self.data.columns:
            null_timestamps = self.data['time'].isnull().sum()
            if null_timestamps > 0:
                logger.warning(f"⚠️ Found {null_timestamps} null timestamps")
                validation_results['has_valid_timestamps'] = False
        
        # Check value reasonableness
        if 'scaled_value' in self.data.columns:
            extreme_values = self.data['scaled_value'].abs() > 1e10
            if extreme_values.sum() > 0:
                logger.warning(f"⚠️ Found {extreme_values.sum()} extreme values")
                validation_results['has_reasonable_values'] = False
        
        # Check data consistency
        if 'device_id_ascii' in self.data.columns and 'gpu_index' in self.data.columns:
            device_gpu_combos = self.data[['device_id_ascii', 'gpu_index']].drop_duplicates()
            expected_combos = self.data['device_id_ascii'].nunique() * self.data['gpu_index'].nunique()
            
            if len(device_gpu_combos) != expected_combos:
                logger.warning(f"⚠️ Inconsistent device-GPU combinations")
                validation_results['data_consistency'] = False
        
        # Log validation summary
        passed_checks = sum(validation_results.values())
        total_checks = len(validation_results)
        
        if passed_checks == total_checks:
            logger.info(f"✅ Data validation passed ({passed_checks}/{total_checks} checks)")
        else:
            logger.warning(f"⚠️ Data validation issues ({passed_checks}/{total_checks} checks passed)")
        
        return validation_results
    
    def get_data_summary(self) -> Dict:
        """Get comprehensive data summary"""
        if self.data is None or self.data.empty:
            return {'status': 'No data loaded', 'data_source': self.data_source}
        
        summary = {
            'status': 'Data loaded successfully',
            'data_source': self.data_source,
            'basic_stats': self.data_stats,
            'available_options': self.get_available_options(),
            'column_info': {
                'total_columns': len(self.data.columns),
                'columns': list(self.data.columns),
                'dtypes': self.data.dtypes.to_dict()
            }
        }
        
        return summary
    
    def export_data(self, filename: str, format: str = 'csv', filtered_data: Optional[pd.DataFrame] = None):
        """Export data to file"""
        export_data = filtered_data if filtered_data is not None else self.data
        
        if export_data is None or export_data.empty:
            logger.error("❌ No data to export")
            return
        
        try:
            if format.lower() == 'csv':
                export_data.to_csv(filename, index=False)
            elif format.lower() == 'parquet':
                export_data.to_parquet(filename, index=False)
            elif format.lower() == 'json':
                export_data.to_json(filename, orient='records', date_format='iso')
            else:
                logger.error(f"❌ Unsupported export format: {format}")
                return
            
            logger.info(f"✅ Data exported to {filename} ({len(export_data):,} records)")
            
        except Exception as e:
            logger.error(f"❌ Failed to export data: {e}")
    
    def clear_cache(self):
        """Clear query cache"""
        if self.query_cache:
            self.query_cache.clear()
            logger.info("🗑️ Query cache cleared")
    
    def __del__(self):
        """Cleanup when object is destroyed"""
        self.disconnect()

def test_enhanced_loader():
    """Test the enhanced data loader with different sources"""
    logger.info("🧪 Testing enhanced data loader...")
    
    # Test 1: Synthetic data
    logger.info("Testing synthetic data source...")
    loader = EnhancedDataLoader(data_source='synthetic')
    data = loader.load_data()
    
    if not data.empty:
        logger.info(f"✅ Synthetic data test passed: {len(data):,} records")
    else:
        logger.error("❌ Synthetic data test failed")
        return False
    
    # Test 2: DataFrame input
    logger.info("Testing DataFrame data source...")
    loader2 = EnhancedDataLoader(data_source='dataframe')
    data2 = loader2.load_data(dataframe=data)
    
    if not data2.empty and len(data2) == len(data):
        logger.info(f"✅ DataFrame data test passed: {len(data2):,} records")
    else:
        logger.error("❌ DataFrame data test failed")
        return False
    
    # Test 3: File operations
    logger.info("Testing file operations...")
    
    # Save data to file
    test_file = 'test_gpu_data.csv'
    loader.export_data(test_file, 'csv')
    
    # Load from file
    loader3 = EnhancedDataLoader(data_source='file')
    data3 = loader3.load_data(file_path=test_file)
    
    if not data3.empty:
        logger.info(f"✅ File data test passed: {len(data3):,} records")
        # Clean up test file
        Path(test_file).unlink(missing_ok=True)
    else:
        logger.error("❌ File data test failed")
        return False
    
    # Test 4: Data validation
    logger.info("Testing data validation...")
    validation_results = loader.validate_data()
    
    if validation_results.get('has_data', False):
        logger.info("✅ Data validation test passed")
    else:
        logger.error("❌ Data validation test failed")
        return False
    
    # Test 5: Data filtering
    logger.info("Testing data filtering...")
    device_list = loader.get_device_list()
    if device_list:
        filtered_data = loader.filter_data(device_id=device_list[0])
        if not filtered_data.empty:
            logger.info(f"✅ Data filtering test passed: {len(filtered_data):,} records")
        else:
            logger.error("❌ Data filtering test failed")
            return False
    
    # Test 6: Data summary
    logger.info("Testing data summary...")
    summary = loader.get_data_summary()
    if summary.get('status') == 'Data loaded successfully':
        logger.info("✅ Data summary test passed")
    else:
        logger.error("❌ Data summary test failed")
        return False
    
    logger.info("✅ All enhanced loader tests passed!")
    return True

def create_sample_datasets():
    """Create sample datasets for testing and demonstration"""
    logger.info("📁 Creating sample datasets...")
    
    datasets = [
        {'name': 'small_demo', 'hours': 2, 'devices': 2, 'gpus': 1},
        {'name': 'medium_demo', 'hours': 12, 'devices': 3, 'gpus': 2},
        {'name': 'large_demo', 'hours': 48, 'devices': 5, 'gpus': 4}
    ]
    
    for dataset in datasets:
        try:
            config = DataGenerationConfig(
                duration_hours=dataset['hours'],
                num_devices=dataset['devices'],
                gpus_per_device=dataset['gpus'],
                sampling_interval_seconds=120,  # 2 minutes
                anomaly_rate=0.02,
                fault_injection_events=1
            )
            
            loader = EnhancedDataLoader(data_source='synthetic')
            data = loader.load_data(generation_config=config)
            
            # Save in multiple formats
            filename_base = f"sample_{dataset['name']}"
            loader.export_data(f"{filename_base}.csv", 'csv')
            loader.export_data(f"{filename_base}.parquet", 'parquet')
            
            logger.info(f"✅ Created {dataset['name']}: {len(data):,} records")
            
        except Exception as e:
            logger.error(f"❌ Failed to create {dataset['name']}: {e}")

def analyze_data_source_performance():
    """Analyze performance of different data sources"""
    logger.info("⚡ Analyzing data source performance...")
    
    import time
    
    # Test synthetic data generation
    start_time = time.time()
    loader_synthetic = EnhancedDataLoader(data_source='synthetic')
    data_synthetic = loader_synthetic.load_data()
    synthetic_time = time.time() - start_time
    
    # Test CSV file loading
    loader_synthetic.export_data('performance_test.csv', 'csv')
    
    start_time = time.time()
    loader_file = EnhancedDataLoader(data_source='file')
    data_file = loader_file.load_data(file_path='performance_test.csv')
    file_time = time.time() - start_time
    
    # Test DataFrame loading
    start_time = time.time()
    loader_dataframe = EnhancedDataLoader(data_source='dataframe')
    data_dataframe = loader_dataframe.load_data(dataframe=data_synthetic)
    dataframe_time = time.time() - start_time
    
    # Performance summary
    performance_summary = {
        'synthetic': {
            'time_seconds': synthetic_time,
            'records': len(data_synthetic),
            'records_per_second': len(data_synthetic) / synthetic_time if synthetic_time > 0 else 0
        },
        'file_csv': {
            'time_seconds': file_time,
            'records': len(data_file),
            'records_per_second': len(data_file) / file_time if file_time > 0 else 0
        },
        'dataframe': {
            'time_seconds': dataframe_time,
            'records': len(data_dataframe),
            'records_per_second': len(data_dataframe) / dataframe_time if dataframe_time > 0 else 0
        }
    }
    
    logger.info("📊 Performance Analysis Results:")
    for source, metrics in performance_summary.items():
        logger.info(f"   {source}: {metrics['time_seconds']:.3f}s, {metrics['records_per_second']:.0f} records/sec")
    
    # Clean up
    Path('performance_test.csv').unlink(missing_ok=True)
    
    return performance_summary

def create_configuration_examples():
    """Create example configurations for different use cases"""
    logger.info("📝 Creating configuration examples...")
    
    configurations = {
        'quick_test': DataGenerationConfig(
            duration_hours=1.0,
            num_devices=2,
            gpus_per_device=1,
            sampling_interval_seconds=60,
            anomaly_rate=0.01,
            fault_injection_events=0
        ),
        'standard_demo': DataGenerationConfig(
            duration_hours=24.0,
            num_devices=3,
            gpus_per_device=2,
            sampling_interval_seconds=60,
            anomaly_rate=0.02,
            fault_injection_events=2
        ),
        'stress_test': DataGenerationConfig(
            duration_hours=168.0,  # 1 week
            num_devices=10,
            gpus_per_device=8,
            sampling_interval_seconds=30,
            anomaly_rate=0.05,
            fault_injection_events=10
        ),
        'high_frequency': DataGenerationConfig(
            duration_hours=6.0,
            num_devices=3,
            gpus_per_device=2,
            sampling_interval_seconds=5,  # Every 5 seconds
            anomaly_rate=0.03,
            fault_injection_events=3
        )
    }
    
    # Save configurations as JSON
    import json
    
    for name, config in configurations.items():
        config_dict = {
            'duration_hours': config.duration_hours,
            'num_devices': config.num_devices,
            'gpus_per_device': config.gpus_per_device,
            'sampling_interval_seconds': config.sampling_interval_seconds,
            'anomaly_rate': config.anomaly_rate,
            'fault_injection_events': config.fault_injection_events,
            'estimated_records': int(config.duration_hours * 3600 / config.sampling_interval_seconds * 
                                   config.num_devices * config.gpus_per_device * 6)  # 6 metrics
        }
        
        with open(f'config_{name}.json', 'w') as f:
            json.dump(config_dict, f, indent=2)
        
        logger.info(f"✅ Created configuration: config_{name}.json")
        logger.info(f"   Estimated records: {config_dict['estimated_records']:,}")

def demonstrate_all_features():
    """Demonstrate all features of the enhanced data loader"""
    logger.info("🎯 Demonstrating all Enhanced Data Loader features...")
    
    print("""
    ╔══════════════════════════════════════════════════════════════╗
    ║            Enhanced Data Loader Feature Demo                 ║
    ╚══════════════════════════════════════════════════════════════╝
    """)
    
    # 1. Synthetic Data Generation
    print("\n🎭 1. Synthetic Data Generation")
    print("-" * 40)
    
    config = DataGenerationConfig(
        duration_hours=2.0,
        num_devices=2,
        gpus_per_device=2,
        anomaly_rate=0.03
    )
    
    loader = EnhancedDataLoader(data_source='synthetic')
    data = loader.load_data(generation_config=config)
    
    print(f"   Generated: {len(data):,} records")
    print(f"   Devices: {data['device_id_ascii'].nunique()}")
    print(f"   Metrics: {data['metric_id'].nunique()}")
    
    # 2. Data Validation
    print("\n✅ 2. Data Validation")
    print("-" * 40)
    
    validation = loader.validate_data()
    for check, result in validation.items():
        status = "✅" if result else "❌"
        print(f"   {status} {check}")
    
    # 3. Data Filtering
    print("\n🔍 3. Data Filtering")
    print("-" * 40)
    
    devices = loader.get_device_list()
    metrics = loader.get_metric_list()
    
    filtered = loader.filter_data(
        device_id=devices[0], 
        metric_id=metrics[0]
    )
    
    print(f"   Original data: {len(data):,} records")
    print(f"   Filtered data: {len(filtered):,} records")
    print(f"   Filter: device={devices[0]}, metric={metrics[0]}")
    
    # 4. Export Capabilities
    print("\n💾 4. Export Capabilities")
    print("-" * 40)
    
    formats = ['csv', 'parquet', 'json']
    for fmt in formats:
        filename = f"demo_export.{fmt}"
        loader.export_data(filename, fmt, filtered)
        file_size = Path(filename).stat().st_size / 1024  # KB
        print(f"   Exported {fmt.upper()}: {filename} ({file_size:.1f} KB)")
        
        # Clean up
        Path(filename).unlink(missing_ok=True)
    
    # 5. Data Summary
    print("\n📊 5. Data Summary")
    print("-" * 40)
    
    summary = loader.get_data_summary()
    print(f"   Status: {summary['status']}")
    print(f"   Source: {summary['data_source']}")
    print(f"   Columns: {summary['column_info']['total_columns']}")
    
    stats = summary['basic_stats']
    print(f"   Records: {stats['total_records']:,}")
    print(f"   Devices: {stats['unique_devices']}")
    print(f"   Duration: {stats['time_range']['duration_hours']:.1f} hours")
    
    # 6. File Loading Demo
    print("\n📁 6. File Loading Demo")
    print("-" * 40)
    
    # Save and reload
    loader.export_data('demo_file.csv', 'csv')
    
    file_loader = EnhancedDataLoader(data_source='file')
    reloaded_data = file_loader.load_data(file_path='demo_file.csv')
    
    print(f"   Original: {len(data):,} records")
    print(f"   Reloaded: {len(reloaded_data):,} records")
    print(f"   Match: {'✅' if len(data) == len(reloaded_data) else '❌'}")
    
    # Clean up
    Path('demo_file.csv').unlink(missing_ok=True)
    
    # 7. DataFrame Loading Demo
    print("\n📊 7. DataFrame Loading Demo")
    print("-" * 40)
    
    df_loader = EnhancedDataLoader(data_source='dataframe')
    df_data = df_loader.load_data(dataframe=data)
    
    print(f"   DataFrame input: {len(data):,} records")
    print(f"   Loaded output: {len(df_data):,} records")
    print(f"   Processing: ✅ Completed")
    
    print("\n🎉 All features demonstrated successfully!")
    print("=" * 60)

if __name__ == "__main__":
    # Run comprehensive tests and demonstrations
    print("""
    ╔══════════════════════════════════════════════════════════════╗
    ║              Enhanced Data Loader Test Suite                 ║
    ║                    Comprehensive Testing                     ║
    ╚══════════════════════════════════════════════════════════════╝
    """)
    
    try:
        # Test all functionality
        if test_enhanced_loader():
            print("✅ All tests passed!")
            
            # Demonstrate features
            demonstrate_all_features()
            
            # Create sample datasets
            print("\n📁 Creating sample datasets...")
            create_sample_datasets()
            
            # Analyze performance
            print("\n⚡ Analyzing performance...")
            performance_results = analyze_data_source_performance()
            
            # Create configuration examples
            print("\n📝 Creating configuration examples...")
            create_configuration_examples()
            
            print("""
    🎉 Enhanced Data Loader Test Complete!
    =====================================
    
    📁 Files created:
       • sample_*.csv/parquet - Sample datasets
       • config_*.json - Configuration examples
    
    ⚡ Performance results logged above
    
    🚀 Ready for production use!
            """)
        else:
            print("❌ Some tests failed. Check the logs above.")
            
    except Exception as e:
        logger.error(f"❌ Test suite failed: {e}")
        import traceback
        traceback.print_exc()