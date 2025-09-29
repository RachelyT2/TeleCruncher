#!/usr/bin/env python3
"""
Configuration Management for GPU Performance Analysis
====================================================

This module handles all configuration settings for the GPU analysis tool.
Includes InfluxDB connection settings, analysis parameters, and visualization options.

Author: GPU Analysis Tool
Version: 1.0
"""

import logging
from dataclasses import dataclass
from typing import Dict, List, Optional
import os
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('gpu_analysis.log'),
        logging.StreamHandler()
    ]
)

@dataclass
class InfluxConfig:
    """
    Configuration for InfluxDB connection
    
    Attributes:
        url: InfluxDB server URL
        token: Authentication token
        org: Organization name
        bucket: Bucket name for GPU metrics
        measurement: Measurement name in InfluxDB
        timeout: Connection timeout in seconds
    """
    url: str = "http://localhost:8086"
    token: str = "your-token-here"
    org: str = "your-org"
    bucket: str = "gpu_metrics_bucket"
    measurement: str = "gpu_metrics"
    timeout: int = 30

    def validate(self) -> bool:
        """
        Validate configuration parameters
        
        Returns:
            bool: True if configuration is valid
        """
        if not self.url.startswith(('http://', 'https://')):
            logging.error("❌ Invalid InfluxDB URL format")
            return False
        
        if self.token == "your-token-here":
            logging.error("❌ Please update the InfluxDB token")
            return False
        
        if self.org == "your-org":
            logging.error("❌ Please update the organization name")
            return False
        
        return True

@dataclass
class AnalysisConfig:
    """
    Configuration for analysis parameters
    
    Attributes:
        default_time_range: Default time range for analysis
        anomaly_z_threshold: Z-score threshold for anomaly detection
        anomaly_iqr_multiplier: IQR multiplier for outlier detection
        correlation_threshold: Threshold for strong correlations
        max_records_per_query: Maximum records to fetch in single query
        enable_caching: Whether to cache intermediate results
    """
    default_time_range: str = "-24h"
    anomaly_z_threshold: float = 3.0
    anomaly_iqr_multiplier: float = 1.5
    correlation_threshold: float = 0.7
    max_records_per_query: int = 100000
    enable_caching: bool = True
    
    # Performance thresholds
    high_cv_threshold: float = 0.5  # High coefficient of variation
    high_crc_failure_rate: float = 1.0  # High CRC failure rate (%)
    high_jitter_threshold: float = 10.0  # High jitter (ms)
    packet_loss_threshold: float = 5.0  # Packet loss threshold (%)

@dataclass
class VisualizationConfig:
    """
    Configuration for visualization settings
    
    Attributes:
        style: Matplotlib style
        figure_size: Default figure size (width, height)
        dpi: DPI for saved figures
        color_palette: Color palette for plots
        save_format: Format for saving figures
        output_dir: Directory for saving outputs
    """
    style: str = "dark_background"
    figure_size: tuple = (20, 15)
    dpi: int = 300
    color_palette: str = "husl"
    save_format: str = "png"
    output_dir: str = "analysis_outputs"
    
    # Color scheme
    colors: Dict[str, str] = None
    
    def __post_init__(self):
        """Initialize color scheme"""
        if self.colors is None:
            self.colors = {
                'primary': '#FF6B6B',
                'secondary': '#4ECDC4', 
                'accent': '#45B7D1',
                'warning': '#FFA726',
                'danger': '#EF5350',
                'success': '#66BB6A',
                'info': '#42A5F5',
                'dark': '#263238',
                'light': '#ECEFF1'
            }

@dataclass
class OutputConfig:
    """
    Configuration for output files and reports
    
    Attributes:
        enable_static_plots: Whether to generate static plots
        enable_interactive_dashboard: Whether to generate interactive dashboard
        enable_report: Whether to generate text report
        file_prefix: Prefix for output files
        timestamp_files: Whether to add timestamp to filenames
    """
    enable_static_plots: bool = True
    enable_interactive_dashboard: bool = True
    enable_report: bool = True
    file_prefix: str = "gpu_analysis"
    timestamp_files: bool = False
    
    # File names
    performance_chart: str = "gpu_performance_analysis.png"
    scope_chart: str = "scope_analysis.png"
    timing_chart: str = "timing_analysis.png"
    correlation_chart: str = "correlation_analysis.png"
    integrity_chart: str = "data_integrity_analysis.png"
    anomaly_chart: str = "anomaly_analysis.png"
    interactive_dashboard: str = "gpu_interactive_dashboard.html"
    report_file: str = "gpu_analysis_report.txt"

class ConfigManager:
    """
    Central configuration manager for the GPU analysis tool
    """
    
    def __init__(self, config_file: Optional[str] = None):
        """
        Initialize configuration manager
        
        Args:
            config_file: Optional path to configuration file
        """
        self.influx = InfluxConfig()
        self.analysis = AnalysisConfig()
        self.visualization = VisualizationConfig()
        self.output = OutputConfig()
        
        if config_file and os.path.exists(config_file):
            self.load_from_file(config_file)
        
        # Create output directory
        self._create_output_directory()
    
    def _create_output_directory(self):
        """Create output directory if it doesn't exist"""
        output_path = Path(self.visualization.output_dir)
        output_path.mkdir(exist_ok=True)
        logging.info(f"📁 Output directory: {output_path.absolute()}")
    
    def load_from_environment(self):
        """
        Load configuration from environment variables
        """
        # InfluxDB configuration
        self.influx.url = os.getenv('INFLUX_URL', self.influx.url)
        self.influx.token = os.getenv('INFLUX_TOKEN', self.influx.token)
        self.influx.org = os.getenv('INFLUX_ORG', self.influx.org)
        self.influx.bucket = os.getenv('INFLUX_BUCKET', self.influx.bucket)
        self.influx.measurement = os.getenv('INFLUX_MEASUREMENT', self.influx.measurement)
        
        # Analysis configuration
        self.analysis.default_time_range = os.getenv('ANALYSIS_TIME_RANGE', self.analysis.default_time_range)
        
        anomaly_threshold = os.getenv('ANOMALY_Z_THRESHOLD')
        if anomaly_threshold:
            self.analysis.anomaly_z_threshold = float(anomaly_threshold)
        
        logging.info("🔧 Configuration loaded from environment variables")
    
    def load_from_file(self, config_file: str):
        """
        Load configuration from file (JSON/YAML format)
        
        Args:
            config_file: Path to configuration file
        """
        try:
            import json
            with open(config_file, 'r') as f:
                config_data = json.load(f)
            
            # Update configurations
            if 'influx' in config_data:
                for key, value in config_data['influx'].items():
                    if hasattr(self.influx, key):
                        setattr(self.influx, key, value)
            
            if 'analysis' in config_data:
                for key, value in config_data['analysis'].items():
                    if hasattr(self.analysis, key):
                        setattr(self.analysis, key, value)
            
            if 'visualization' in config_data:
                for key, value in config_data['visualization'].items():
                    if hasattr(self.visualization, key):
                        setattr(self.visualization, key, value)
            
            if 'output' in config_data:
                for key, value in config_data['output'].items():
                    if hasattr(self.output, key):
                        setattr(self.output, key, value)
            
            logging.info(f"✅ Configuration loaded from {config_file}")
            
        except Exception as e:
            logging.error(f"❌ Failed to load configuration from {config_file}: {e}")
    
    def save_to_file(self, config_file: str):
        """
        Save current configuration to file
        
        Args:
            config_file: Path to save configuration
        """
        try:
            import json
            config_data = {
                'influx': {
                    'url': self.influx.url,
                    'org': self.influx.org,
                    'bucket': self.influx.bucket,
                    'measurement': self.influx.measurement,
                    'timeout': self.influx.timeout
                },
                'analysis': {
                    'default_time_range': self.analysis.default_time_range,
                    'anomaly_z_threshold': self.analysis.anomaly_z_threshold,
                    'anomaly_iqr_multiplier': self.analysis.anomaly_iqr_multiplier,
                    'correlation_threshold': self.analysis.correlation_threshold,
                    'max_records_per_query': self.analysis.max_records_per_query,
                    'enable_caching': self.analysis.enable_caching
                },
                'visualization': {
                    'style': self.visualization.style,
                    'figure_size': self.visualization.figure_size,
                    'dpi': self.visualization.dpi,
                    'color_palette': self.visualization.color_palette,
                    'save_format': self.visualization.save_format,
                    'output_dir': self.visualization.output_dir
                },
                'output': {
                    'enable_static_plots': self.output.enable_static_plots,
                    'enable_interactive_dashboard': self.output.enable_interactive_dashboard,
                    'enable_report': self.output.enable_report,
                    'file_prefix': self.output.file_prefix,
                    'timestamp_files': self.output.timestamp_files
                }
            }
            
            with open(config_file, 'w') as f:
                json.dump(config_data, f, indent=4)
            
            logging.info(f"✅ Configuration saved to {config_file}")
            
        except Exception as e:
            logging.error(f"❌ Failed to save configuration to {config_file}: {e}")
    
    def validate_all(self) -> bool:
        """
        Validate all configurations
        
        Returns:
            bool: True if all configurations are valid
        """
        return self.influx.validate()
    
    def get_output_path(self, filename: str) -> str:
        """
        Get full output path for a file
        
        Args:
            filename: Name of the file
            
        Returns:
            str: Full path to the output file
        """
        return os.path.join(self.visualization.output_dir, filename)
    
    def print_summary(self):
        """Print configuration summary"""
        print("\n" + "="*60)
        print("🔧 GPU ANALYSIS CONFIGURATION SUMMARY")
        print("="*60)
        
        print("\n📊 InfluxDB Settings:")
        print(f"   URL: {self.influx.url}")
        print(f"   Organization: {self.influx.org}")
        print(f"   Bucket: {self.influx.bucket}")
        print(f"   Measurement: {self.influx.measurement}")
        
        print("\n🔍 Analysis Settings:")
        print(f"   Time Range: {self.analysis.default_time_range}")
        print(f"   Anomaly Z-Threshold: {self.analysis.anomaly_z_threshold}")
        print(f"   Correlation Threshold: {self.analysis.correlation_threshold}")
        print(f"   Max Records: {self.analysis.max_records_per_query:,}")
        
        print("\n🎨 Visualization Settings:")
        print(f"   Style: {self.visualization.style}")
        print(f"   Figure Size: {self.visualization.figure_size}")
        print(f"   DPI: {self.visualization.dpi}")
        print(f"   Output Directory: {self.visualization.output_dir}")
        
        print("\n📁 Output Settings:")
        print(f"   Static Plots: {'✅' if self.output.enable_static_plots else '❌'}")
        print(f"   Interactive Dashboard: {'✅' if self.output.enable_interactive_dashboard else '❌'}")
        print(f"   Text Report: {'✅' if self.output.enable_report else '❌'}")
        
        print("="*60 + "\n")

def create_sample_config():
    """Create a sample configuration file"""
    config_manager = ConfigManager()
    
    # Update with sample values
    config_manager.influx.url = "http://localhost:8086"
    config_manager.influx.token = "your-influxdb-token-here"
    config_manager.influx.org = "your-organization"
    config_manager.influx.bucket = "gpu_metrics_bucket"
    
    config_manager.analysis.default_time_range = "-24h"
    config_manager.analysis.anomaly_z_threshold = 3.0
    
    config_manager.save_to_file("config_sample.json")
    print("✅ Sample configuration saved to 'config_sample.json'")
    print("📝 Edit this file with your actual settings")

if __name__ == "__main__":
    create_sample_config()
