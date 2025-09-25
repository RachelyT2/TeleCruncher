#!/usr/bin/env python3
"""
GPU Performance Analysis - Updated Main Script
==============================================

Updated main script that supports multiple data sources:
- InfluxDB (original)
- Synthetic data generation (for testing/demo)
- CSV/Parquet files
- Direct DataFrame input

Usage:
    python main_updated.py --data-source synthetic --time-range 24h
    python main_updated.py --data-source file --file-path data.csv
    python main_updated.py --data-source influx --config config.json

Author: GPU Analysis Tool
Version: 1.0
"""

import argparse
import sys
import logging
from pathlib import Path
from datetime import datetime
import traceback

# Import our modules
from .config import ConfigManager, InfluxConfig, AnalysisConfig, VisualizationConfig, OutputConfig
from .data_loader import EnhancedDataLoader  # Updated data loader
from src.visualization.gpu_analysis.Core_Files.data_generator import DataGenerationConfig, create_demo_data
from src.visualization.gpu_analysis.Core_Files.analyzers import (
    PerformanceAnalyzer, ScopeAnalyzer, TimingAnalyzer, 
    CorrelationAnalyzer, DataIntegrityAnalyzer, AnomalyDetector
)
from src.visualization.gpu_analysis.Core_Files.visualizers import StaticVisualizer, InteractiveVisualizer, ReportGenerator
import os
os.environ['PYTHONIOENCODING'] = 'utf-8'
logger = logging.getLogger(__name__)
os.makedirs('demo_results', exist_ok=True)

class GPUAnalysisOrchestrator:
    """
    Updated orchestrator supporting multiple data sources
    """
    
    def __init__(self, config_manager: ConfigManager, data_source: str = 'synthetic'):
        """
        Initialize the analysis orchestrator
        
        Args:
            config_manager: Configuration manager instance
            data_source: Data source type ('influx', 'synthetic', 'file', 'dataframe')
        """
        self.config = config_manager
        self.data_source = data_source
        self.data_loader = None
        self.data = None
        
        # Analysis results storage
        self.results = {
            'performance_results': {},
            'scope_results': {},
            'timing_results': {},
            'correlation_results': {},
            'integrity_results': {},
            'anomaly_results': {}
        }
        
        # Visualizers
        self.static_visualizer = None
        self.interactive_visualizer = None
        self.report_generator = None
        
        # Execution status
        self.execution_status = {
            'data_loaded': False,
            'analyses_completed': [],
            'visualizations_created': [],
            'reports_generated': []
        }
    
    def initialize_components(self):
        """Initialize all analysis components"""
        logger.info("🔧 Initializing analysis components...")
        
        try:
            # Initialize enhanced data loader
            influx_config = self.config.influx if self.data_source == 'influx' else None
            
            self.data_loader = EnhancedDataLoader(
                influx_config=influx_config,
                analysis_config=self.config.analysis,
                data_source=self.data_source
            )
            
            # Initialize visualizers
            if self.config.output.enable_static_plots:
                self.static_visualizer = StaticVisualizer(self.config.visualization)
            
            if self.config.output.enable_interactive_dashboard:
                self.interactive_visualizer = InteractiveVisualizer(self.config.visualization)
            
            if self.config.output.enable_report:
                self.report_generator = ReportGenerator(self.config.analysis)
            
            logger.info("✅ All components initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize components: {e}")
            logger.debug(traceback.format_exc())
            return False
    
    def load_data(self, **kwargs) -> bool:
        """
        Load data from the configured source
        
        Args:
            **kwargs: Source-specific parameters:
                - time_range: For InfluxDB
                - file_path: For file source
                - dataframe: For DataFrame source
                - generation_config: For synthetic data
        
        Returns:
            bool: True if data loaded successfully
        """
        if not self.data_loader:
            logger.error("❌ Data loader not initialized")
            return False
        
        logger.info(f"📊 Loading data from source: {self.data_source}")
        
        try:
            # Connect if needed (only for InfluxDB)
            if not self.data_loader.connect():
                return False
            
            # Load data based on source
            if self.data_source == 'synthetic':
                # Create generation config if not provided
                generation_config = kwargs.get('generation_config')
                if generation_config is None:
                    duration_hours = self._parse_time_range_to_hours(kwargs.get('time_range', '24h'))
                    generation_config = DataGenerationConfig(
                        duration_hours=duration_hours,
                        num_devices=3,
                        gpus_per_device=2,
                        sampling_interval_seconds=60,
                        anomaly_rate=0.02,
                        fault_injection_events=2
                    )
                    logger.info(f"🎭 Generating {duration_hours} hours of synthetic data...")
                
                self.data = self.data_loader.load_data(generation_config=generation_config)
                
            elif self.data_source == 'file':
                file_path = kwargs.get('file_path')
                if not file_path:
                    logger.error("❌ File path required for file data source")
                    return False
                self.data = self.data_loader.load_data(file_path=file_path)
                
            elif self.data_source == 'dataframe':
                dataframe = kwargs.get('dataframe')
                if dataframe is None:
                    logger.error("❌ DataFrame required for dataframe data source")
                    return False
                self.data = self.data_loader.load_data(dataframe=dataframe)
                
            elif self.data_source == 'influx':
                time_range = kwargs.get('time_range', self.config.analysis.default_time_range)
                self.data = self.data_loader.load_data(time_range=time_range)
            
            else:
                logger.error(f"❌ Unsupported data source: {self.data_source}")
                return False
            
            if self.data.empty:
                logger.error("❌ No data loaded")
                return False
            
            # Validate data
            validation_results = self.data_loader.validate_data()
            
            if not validation_results.get('has_data', False):
                logger.error("❌ Data validation failed")
                return False
            
            # Log data summary
            data_summary = self.data_loader.get_data_summary()
            logger.info(f"✅ Data loaded successfully:")
            logger.info(f"   Source: {self.data_source}")
            logger.info(f"   Records: {len(self.data):,}")
            
            if 'device_id_ascii' in self.data.columns:
                logger.info(f"   Devices: {self.data['device_id_ascii'].nunique()}")
            
            if 'time' in self.data.columns:
                time_span = (self.data['time'].max() - self.data['time'].min()).total_seconds() / 3600
                logger.info(f"   Time span: {time_span:.1f} hours")
            
            self.execution_status['data_loaded'] = True
            return True
            
        except Exception as e:
            logger.error(f"❌ Data loading failed: {e}")
            logger.debug(traceback.format_exc())
            return False
    
    def _parse_time_range_to_hours(self, time_range: str) -> float:
        """Parse time range string to hours"""
        try:
            if time_range.endswith('h'):
                return float(time_range[:-1])
            elif time_range.endswith('d'):
                return float(time_range[:-1]) * 24
            elif time_range.endswith('m'):
                return float(time_range[:-1]) / 60
            else:
                # Default to hours
                return float(time_range)
        except ValueError:
            logger.warning(f"⚠️ Could not parse time range '{time_range}', using 24 hours")
            return 24.0
    
    def run_performance_analysis(self) -> bool:
        """Run performance analysis"""
        logger.info("🔍 Running performance analysis...")
        
        try:
            analyzer = PerformanceAnalyzer(self.data, self.config.analysis)
            self.results['performance_results'] = analyzer.analyze()
            self.execution_status['analyses_completed'].append('performance')
            logger.info("✅ Performance analysis completed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Performance analysis failed: {e}")
            logger.debug(traceback.format_exc())
            return False
    
    def run_scope_analysis(self) -> bool:
        """Run scope analysis"""
        logger.info("🔍 Running scope analysis...")
        
        try:
            analyzer = ScopeAnalyzer(self.data, self.config.analysis)
            self.results['scope_results'] = analyzer.analyze()
            self.execution_status['analyses_completed'].append('scope')
            logger.info("✅ Scope analysis completed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Scope analysis failed: {e}")
            logger.debug(traceback.format_exc())
            return False
    
    def run_timing_analysis(self) -> bool:
        """Run timing analysis"""
        logger.info("🔍 Running timing analysis...")
        
        try:
            analyzer = TimingAnalyzer(self.data, self.config.analysis)
            self.results['timing_results'] = analyzer.analyze()
            self.execution_status['analyses_completed'].append('timing')
            logger.info("✅ Timing analysis completed")
            return True
            
        except Exception as e:
            logger.error(f"[error] Timing analysis failed: {e}")
            logger.debug(traceback.format_exc())
            return False
    
    def run_correlation_analysis(self) -> bool:
        """Run correlation analysis"""
        logger.info("[INFO] Running correlation analysis...")
        
        try:
            analyzer = CorrelationAnalyzer(self.data, self.config.analysis)
            self.results['correlation_results'] = analyzer.analyze()
            self.execution_status['analyses_completed'].append('correlation')
            logger.info("✅ Correlation analysis completed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Correlation analysis failed: {e}")
            logger.debug(traceback.format_exc())
            return False
    
    def run_integrity_analysis(self) -> bool:
        """Run data integrity analysis"""
        logger.info("🔍 Running data integrity analysis...")
        
        try:
            analyzer = DataIntegrityAnalyzer(self.data, self.config.analysis)
            self.results['integrity_results'] = analyzer.analyze()
            self.execution_status['analyses_completed'].append('integrity')
            logger.info("✅ Data integrity analysis completed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Data integrity analysis failed: {e}")
            logger.debug(traceback.format_exc())
            return False
    
    def run_anomaly_detection(self) -> bool:
        """Run anomaly detection"""
        logger.info("🔍 Running anomaly detection...")
        
        try:
            detector = AnomalyDetector(self.data, self.config.analysis)
            self.results['anomaly_results'] = detector.analyze()
            self.execution_status['analyses_completed'].append('anomaly')
            logger.info("✅ Anomaly detection completed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Anomaly detection failed: {e}")
            logger.debug(traceback.format_exc())
            return False
    
    def run_all_analyses(self) -> bool:
        """Run all analyses in sequence"""
        logger.info("🚀 Running complete analysis suite...")
        
        analyses = [
            ('Performance Analysis', self.run_performance_analysis),
            ('Scope Analysis', self.run_scope_analysis),
            ('Timing Analysis', self.run_timing_analysis),
            ('Correlation Analysis', self.run_correlation_analysis),
            ('Data Integrity Analysis', self.run_integrity_analysis),
            ('Anomaly Detection', self.run_anomaly_detection)
        ]
        
        successful_analyses = 0
        total_analyses = len(analyses)
        
        for analysis_name, analysis_func in analyses:
            logger.info(f"📊 Starting {analysis_name}...")
            
            try:
                if analysis_func():
                    successful_analyses += 1
                    logger.info(f"✅ {analysis_name} completed successfully")
                else:
                    logger.warning(f"⚠️ {analysis_name} failed")
                    
            except Exception as e:
                logger.error(f"❌ {analysis_name} crashed: {e}")
        
        success_rate = successful_analyses / total_analyses * 100
        logger.info(f"📈 Analysis suite completed: {successful_analyses}/{total_analyses} successful ({success_rate:.1f}%)")
        
        return successful_analyses > 0
    
    def create_visualizations(self) -> bool:
        """Create all visualizations"""
        logger.info("🎨 Creating visualizations...")
        
        visualization_success = True
        
        # Create static charts
        if self.static_visualizer and self.config.output.enable_static_plots:
            try:
                # Performance chart
                if 'performance' in self.execution_status['analyses_completed']:
                    output_path = self.config.get_output_path(self.config.output.performance_chart)
                    self.static_visualizer.create_performance_chart(
                        self.results['performance_results'], output_path
                    )
                    self.execution_status['visualizations_created'].append('performance_chart')
                
                # Scope chart
                if 'scope' in self.execution_status['analyses_completed']:
                    output_path = self.config.get_output_path(self.config.output.scope_chart)
                    self.static_visualizer.create_scope_chart(
                        self.results['scope_results'], output_path
                    )
                    self.execution_status['visualizations_created'].append('scope_chart')
                
                # Timing chart
                if 'timing' in self.execution_status['analyses_completed']:
                    output_path = self.config.get_output_path(self.config.output.timing_chart)
                    self.static_visualizer.create_timing_chart(
                        self.results['timing_results'], self.data, output_path
                    )
                    self.execution_status['visualizations_created'].append('timing_chart')
                
                # Correlation chart
                if 'correlation' in self.execution_status['analyses_completed']:
                    output_path = self.config.get_output_path(self.config.output.correlation_chart)
                    self.static_visualizer.create_correlation_chart(
                        self.results['correlation_results'], output_path
                    )
                    self.execution_status['visualizations_created'].append('correlation_chart')
                
                # Integrity chart
                if 'integrity' in self.execution_status['analyses_completed']:
                    output_path = self.config.get_output_path(self.config.output.integrity_chart)
                    self.static_visualizer.create_integrity_chart(
                        self.results['integrity_results'], output_path
                    )
                    self.execution_status['visualizations_created'].append('integrity_chart')
                
                # Anomaly chart
                if 'anomaly' in self.execution_status['analyses_completed']:
                    output_path = self.config.get_output_path(self.config.output.anomaly_chart)
                    self.static_visualizer.create_anomaly_chart(
                        self.results['anomaly_results'], self.data, output_path
                    )
                    self.execution_status['visualizations_created'].append('anomaly_chart')
                
                logger.info("✅ Static charts created successfully")
                
            except Exception as e:
                logger.error(f"❌ Static visualization creation failed: {e}")
                logger.debug(traceback.format_exc())
                visualization_success = False
        
        # Create interactive dashboard
        if self.interactive_visualizer and self.config.output.enable_interactive_dashboard:
            try:
                output_path = self.config.get_output_path(self.config.output.interactive_dashboard)
                self.interactive_visualizer.create_interactive_dashboard(
                    self.results, self.data, output_path
                )
                self.execution_status['visualizations_created'].append('interactive_dashboard')
                logger.info("✅ Interactive dashboard created successfully")
                
            except Exception as e:
                logger.error(f"❌ Interactive dashboard creation failed: {e}")
                logger.debug(traceback.format_exc())
                visualization_success = False
        
        return visualization_success
    
    def generate_reports(self) -> bool:
        """Generate analysis reports"""
        logger.info("📋 Generating reports...")
        
        if not self.report_generator or not self.config.output.enable_report:
            logger.info("⏭️ Report generation disabled")
            return True
        
        try:
            output_path = self.config.get_output_path(self.config.output.report_file)
            report_content = self.report_generator.generate_comprehensive_report(
                self.results, self.data, output_path
            )
            
            self.execution_status['reports_generated'].append('comprehensive_report')
            logger.info("✅ Comprehensive report generated successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Report generation failed: {e}")
            logger.debug(traceback.format_exc())
            return False
    
    def execute_complete_analysis(self, **kwargs) -> bool:
        """
        Execute the complete analysis workflow
        
        Args:
            **kwargs: Source-specific parameters for data loading
            
        Returns:
            bool: True if analysis completed successfully
        """
        logger.info("🚀 Starting complete GPU analysis workflow...")
        
        start_time = datetime.now()
        
        try:
            # Step 1: Initialize components
            if not self.initialize_components():
                return False
            
            # Step 2: Load data
            if not self.load_data(**kwargs):
                return False
            
            # Step 3: Run analyses
            if not self.run_all_analyses():
                logger.error("❌ All analyses failed")
                return False
            
            # Step 4: Create visualizations
            visualization_success = self.create_visualizations()
            
            # Step 5: Generate reports
            report_success = self.generate_reports()
            
            # Calculate execution time
            execution_time = datetime.now() - start_time
            
            # Print final summary
            self.print_execution_summary(execution_time, visualization_success, report_success)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Complete analysis workflow failed: {e}")
            logger.debug(traceback.format_exc())
            return False
        
        finally:
            # Cleanup
            if self.data_loader:
                self.data_loader.disconnect()
    
    def print_execution_summary(self, execution_time, visualization_success: bool, report_success: bool):
        """Print execution summary"""
        print("\n" + "="*80)
        print("🎉 GPU ANALYSIS COMPLETE!")
        print("="*80)
        
        print(f"📊 Data Source: {self.data_source.upper()}")
        print(f"⏱️  Execution Time: {execution_time}")
        print(f"📊 Data Records Processed: {len(self.data):,}")
        print(f"🔍 Analyses Completed: {len(self.execution_status['analyses_completed'])}/6")
        
        print("\n📈 Analysis Results:")
        for analysis in self.execution_status['analyses_completed']:
            print(f"  ✅ {analysis.title()} Analysis")
        
        if visualization_success:
            print(f"\n🎨 Visualizations Created: {len(self.execution_status['visualizations_created'])}")
            for viz in self.execution_status['visualizations_created']:
                print(f"  ✅ {viz.replace('_', ' ').title()}")
        
        if report_success:
            print(f"\n📋 Reports Generated: {len(self.execution_status['reports_generated'])}")
            for report in self.execution_status['reports_generated']:
                print(f"  ✅ {report.replace('_', ' ').title()}")
        
        print(f"\n📁 Output Directory: {self.config.visualization.output_dir}")
        print("="*80)

def parse_arguments():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(
        description="GPU Performance Analysis Tool - Multi-Source Edition",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Data Sources:
  synthetic    Generate realistic synthetic data (default)
  influx       Load from InfluxDB
  file         Load from CSV/Parquet file
  dataframe    Load from provided DataFrame (programmatic use)

Examples:
  python main_updated.py                                    # Synthetic data, 24h
  python main_updated.py --data-source synthetic --time-range 48h
  python main_updated.py --data-source file --file-path my_data.csv
  python main_updated.py --data-source influx --config config.json --time-range -7d
  
Quick Demo:
  python main_updated.py --demo                            # Quick 4-hour demo
        """
    )
    
    # Data source options
    parser.add_argument(
        '--data-source', '-s',
        type=str,
        choices=['synthetic', 'influx', 'file', 'dataframe'],
        default='synthetic',
        help='Data source type [default: synthetic]'
    )
    
    # File source options
    parser.add_argument(
        '--file-path', '-f',
        type=str,
        help='Path to data file (for file data source)'
    )
    
    # InfluxDB options
    parser.add_argument(
        '--config', '-c',
        type=str,
        help='Path to configuration file (JSON format)'
    )
    
    # Time range options
    parser.add_argument(
        '--time-range', '-t',
        type=str,
        default='24h',
        help='Time range: 24h, 7d, etc. [default: 24h]'
    )
    
    # Quick demo option
    parser.add_argument(
        '--demo',
        action='store_true',
        help='Run quick 4-hour demo with synthetic data'
    )
    
    # Output options
    parser.add_argument(
        '--output-dir', '-o',
        type=str,
        help='Output directory for results'
    )
    
    # Logging options
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose logging'
    )
    
    parser.add_argument(
        '--quiet', '-q',
        action='store_true',
        help='Suppress most output (errors only)'
    )
    
    # Feature toggles
    parser.add_argument(
        '--no-interactive',
        action='store_true',
        help='Disable interactive dashboard creation'
    )
    
    parser.add_argument(
        '--no-static',
        action='store_true',
        help='Disable static chart creation'
    )
    
    parser.add_argument(
        '--no-report',
        action='store_true',
        help='Disable report generation'
    )
    
    return parser.parse_args()

def setup_logging(verbose: bool = False, quiet: bool = False):
    """Setup logging configuration"""
    if quiet:
        level = logging.ERROR
    elif verbose:
        level = logging.DEBUG
    else:
        level = logging.INFO
    
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('gpu_analysis.log'),
            logging.StreamHandler(sys.stdout)
        ]
    )

def main():
    """Main execution function"""
    print("""
    ╔══════════════════════════════════════════════════════════════╗
    ║              GPU Performance Analysis Tool v1.0              ║
    ║                Multi-Source Advanced Analytics                ║
    ╚══════════════════════════════════════════════════════════════╝
    """)
    
    # Parse command line arguments
    args = parse_arguments()
    
    # Setup logging
    setup_logging(args.verbose, args.quiet)
    
    # Handle demo mode
    if args.demo:
        logger.info("🎭 Running in demo mode...")
        args.data_source = 'synthetic'
        args.time_range = '4h'
        if not args.output_dir:
            args.output_dir = 'demo_results'
    
    # Load configuration
    config_manager = ConfigManager(args.config)
    
    # Load environment variables if needed
    config_manager.load_from_environment()
    
    # Apply command line overrides
    if args.output_dir:
        config_manager.visualization.output_dir = args.output_dir
    
    if args.no_interactive:
        config_manager.output.enable_interactive_dashboard = False
    
    if args.no_static:
        config_manager.output.enable_static_plots = False
    
    if args.no_report:
        config_manager.output.enable_report = False
    
    # Validate configuration for InfluxDB
    if args.data_source == 'influx':
        if not config_manager.validate_all():
            logger.error("❌ InfluxDB configuration validation failed")
            sys.exit(1)
    
    # Print configuration summary
    if not args.quiet:
        config_manager.print_summary()
        print(f"\n🔗 Data Source: {args.data_source.upper()}")
        if args.data_source == 'file' and args.file_path:
            print(f"📁 File Path: {args.file_path}")
        print(f"⏰ Time Range: {args.time_range}")
    
    # Create and run analysis orchestrator
    orchestrator = GPUAnalysisOrchestrator(config_manager, args.data_source)
    
    try:
        # Prepare data loading parameters
        load_params = {}
        
        if args.data_source in ['synthetic', 'influx']:
            load_params['time_range'] = args.time_range
        elif args.data_source == 'file':
            if not args.file_path:
                logger.error("❌ File path required for file data source")
                sys.exit(1)
            load_params['file_path'] = args.file_path
        
        # Execute analysis
        success = orchestrator.execute_complete_analysis(**load_params)
        
        if success:
            print("\n🎉 Analysis completed successfully!")
            if args.demo:
                print("\n🎭 Demo complete! Check the demo_results directory for outputs.")
                print("💡 Try different time ranges and data sources for more exploration!")
            sys.exit(0)
        else:
            print("\n❌ Analysis failed!")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n⚠️ Analysis interrupted by user")
        sys.exit(130)
    except Exception as e:
        logger.error(f"❌ Unexpected error: {e}")
        logger.debug(traceback.format_exc())
        sys.exit(1)

if __name__ == "__main__":
    main()
                