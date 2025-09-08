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

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Union
import warnings
from pathlib import Path

# InfluxDB imports (optional)
try:
    from influxdb_client import InfluxDBClient
    from influxdb_client.client.query_api import QueryApi
    from influxdb_client.client.exceptions import InfluxDBError
    INFLUX_AVAILABLE = True
except ImportError:
    INFLUX_AVAILABLE = False
    logger.warning("⚠️ InfluxDB client not available. Using DataFrame mode only.")

from config import InfluxConfig, AnalysisConfig
from data_generator import SyntheticDataGenerator, DataGenerationConfig, create_demo_data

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
        
        # Data storage
        self.data = None
        self.data_stats = {}
        
        # Cache for queries (if enabled)
        self.query_cache = {} if self.analysis_config.enable_caching else None
        
        # Validate data source
        self._validate_data_source()
        
        logger.info(f"📊 Enhanced data loader initialized with source: {self.data_source}")
    
    def _validate_data_