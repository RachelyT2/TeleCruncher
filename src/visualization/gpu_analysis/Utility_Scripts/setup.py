#!/usr/bin/env python3
"""
Setup script for GPU Performance Analysis Tool
==============================================

This script sets up the environment and installs dependencies.

Usage:
    python setup.py install_deps
    python setup.py check_system
    python setup.py create_config
"""

import os
import sys
import subprocess
import json
from pathlib import Path
import platform

def check_python_version():
    """Check if Python version is compatible"""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print(f"❌ Python 3.8+ required. Current version: {version.major}.{version.minor}.{version.micro}")
        return False
    
    print(f"✅ Python version: {version.major}.{version.minor}.{version.micro}")
    return True

def install_dependencies():
    """Install required dependencies"""
    print("📦 Installing dependencies...")
    
    # Core dependencies (always required)
    core_deps = [
        'pandas>=2.0.0',
        'numpy>=1.24.0',
        'scipy>=1.10.0',
        'scikit-learn>=1.3.0',
        'matplotlib>=3.7.0',
        'seaborn>=0.12.0',
        'plotly>=5.15.0',
        'kaleido>=0.2.1',
        'openpyxl>=3.1.0'
    ]
    
    # Optional dependencies
    optional_deps = [
        'influxdb-client>=1.38.0',  # Only needed for InfluxDB source
        'dash>=2.10.0',             # Only needed for advanced dashboards
        'pytest>=7.4.0',           # Only needed for testing
    ]
    
    try:
        # Install core dependencies
        print("Installing core dependencies...")
        for dep in core_deps:
            print(f"  📦 {dep}")
            subprocess.check_call([sys.executable, '-m', 'pip', 'install', dep])
        
        print("\n✅ Core dependencies installed successfully!")
        
        # Try to install optional dependencies
        print("\nInstalling optional dependencies...")
        for dep in optional_deps:
            try:
                print(f"  📦 {dep}")
                subprocess.check_call([sys.executable, '-m', 'pip', 'install', dep])
            except subprocess.CalledProcessError:
                print(f"  ⚠️ Failed to install {dep} (optional)")
        
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        return False

def check_system_requirements():
    """Check system requirements and compatibility"""
    print("🔍 Checking system requirements...")
    
    # Check Python version
    if not check_python_version():
        return False
    
    # Check platform
    system = platform.system()
    print(f"✅ Operating System: {system} {platform.release()}")
    
    # Check available memory
    try:
        import psutil
        memory_gb = psutil.virtual_memory().total / (1024**3)
        print(f"✅ Available Memory: {memory_gb:.1f} GB")
        
        if memory_gb < 4:
            print("⚠️ Warning: Less than 4GB RAM available. Large datasets may cause issues.")
    except ImportError:
        print("ℹ️ psutil not available - cannot check memory")
    
    # Check disk space
    try:
        disk_space = os.statvfs('.').f_frsize * os.statvfs('.').f_bavail / (1024**3)
        print(f"✅ Available Disk Space: {disk_space:.1f} GB")
        
        if disk_space < 1:
            print("⚠️ Warning: Less than 1GB disk space available.")
    except (AttributeError, OSError):
        # Windows doesn't have statvfs
        print("ℹ️ Cannot check disk space on this platform")
    
    return True

def create_sample_config():
    """Create sample configuration files"""
    print("📄 Creating sample configuration files...")
    
    # Create config_sample.json if it doesn't exist
    config_file = Path('config_sample.json')
    if not config_file.exists():
        sample_config = {
            "influx": {
                "url": "http://localhost:8086",
                "token": "your-influxdb-token-here",
                "org": "your-organization",
                "bucket": "gpu_metrics_bucket",
                "measurement": "gpu_metrics",
                "timeout": 30
            },
            "analysis": {
                "default_time_range": "-24h",
                "anomaly_z_threshold": 3.0,
                "correlation_threshold": 0.7,
                "max_records_per_query": 100000
            },
            "visualization": {
                "style": "dark_background",
                "figure_size": [20, 15],
                "dpi": 300,
                "output_dir": "analysis_outputs"
            },
            "output": {
                "enable_static_plots": True,
                "enable_interactive_dashboard": True,
                "enable_report": True
            }
        }
        
        with open(config_file, 'w') as f:
            json.dump(sample_config, f, indent=2)
        
        print(f"✅ Created {config_file}")
    else:
        print(f"ℹ️ {config_file} already exists")
    
    # Create .env file for environment variables
    env_file = Path('.env')
    if not env_file.exists():
        env_content = """# GPU Analysis Environment Variables
# Copy this file and update with your actual values

# InfluxDB Configuration (only needed for 'influx' data source)
INFLUX_URL=http://localhost:8086
INFLUX_TOKEN=your-influxdb-token-here
INFLUX_ORG=your-organization
INFLUX_BUCKET=gpu_metrics_bucket
INFLUX_MEASUREMENT=gpu_metrics

# Analysis Configuration
ANALYSIS_TIME_RANGE=-24h
ANOMALY_Z_THRESHOLD=3.0

# Output Configuration
OUTPUT_DIR=analysis_outputs
"""
        
        with open(env_file, 'w') as f:
            f.write(env_content)
        
        print(f"✅ Created {env_file}")
    else:
        print(f"ℹ️ {env_file} already exists")

def create_directory_structure():
    """Create necessary directories"""
    print("📁 Creating directory structure...")
    
    directories = [
        'analysis_outputs',
        'data_samples',
        'logs',
        'tests'
    ]
    
    for directory in directories:
        Path(directory).mkdir(exist_ok=True)
        print(f"✅ Created directory: {directory}")

def run_basic_tests():
    """Run basic functionality tests"""
    print("🧪 Running basic tests...")
    
    try:
        # Test imports
        print("Testing imports...")
        import pandas as pd
        import numpy as np
        import matplotlib.pyplot as plt
        import seaborn as sns
        import plotly.graph_objects as go
        print("✅ All core imports successful")
        
        # Test data generation
        print("Testing data generation...")
        from data_generator import create_demo_data
        test_data = create_demo_data(duration_hours=0.1, save_to_file=False)  # 6 minutes of data
        print(f"✅ Generated {len(test_data)} test records")
        
        # Test basic analysis
        print("Testing basic analysis...")
        from analyzers import PerformanceAnalyzer
        from config import AnalysisConfig
        
        analyzer = PerformanceAnalyzer(test_data, AnalysisConfig())
        results = analyzer.analyze()
        print("✅ Basic analysis successful")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False

def main():
    """Main setup function"""
    print("""
    ╔══════════════════════════════════════════════════════════════╗
    ║              GPU Performance Analysis Tool                    ║
    ║                        Setup Script                          ║
    ╚══════════════════════════════════════════════════════════════╝
    """)
    
    if len(sys.argv) < 2:
        print("Usage: python setup.py [command]")
        print("\nAvailable commands:")
        print("  install_deps    - Install required dependencies")
        print("  check_system    - Check system requirements")
        print("  create_config   - Create sample configuration files")
        print("  full_setup      - Run complete setup process")
        print("  test           - Run basic functionality tests")
        sys.exit(1)
    
    command = sys.argv[1].lower()
    
    if command == 'install_deps':
        install_dependencies()
        
    elif command == 'check_system':
        check_system_requirements()
        
    elif command == 'create_config':
        create_sample_config()
        create_directory_structure()
        
    elif command == 'full_setup':
        print("🚀 Running full setup process...\n")
        
        steps = [
            ("Checking system requirements", check_system_requirements),
            ("Installing dependencies", install_dependencies),
            ("Creating configuration files", create_sample_config),
            ("Creating directories", create_directory_structure),
            ("Running basic tests", run_basic_tests)
        ]
        
        failed_steps = []
        
        for step_name, step_func in steps:
            print(f"\n{'='*60}")
            print(f"📋 {step_name}...")
            print('='*60)
            
            try:
                if step_func():
                    print(f"✅ {step_name} completed successfully!")
                else:
                    print(f"❌ {step_name} failed!")
                    failed_steps.append(step_name)
            except Exception as e:
                print(f"❌ {step_name} failed with error: {e}")
                failed_steps.append(step_name)
        
        print(f"\n{'='*60}")
        print("🎉 SETUP COMPLETE!")
        print('='*60)
        
        if failed_steps:
            print(f"⚠️ Some steps failed: {', '.join(failed_steps)}")
            print("You may need to address these issues manually.")
        else:
            print("✅ All setup steps completed successfully!")
            print("\n🚀 Ready to run analysis!")
            print("Try: python main_updated.py --demo")
        
    elif command == 'test':
        run_basic_tests()
        
    else:
        print(f"❌ Unknown command: {command}")
        sys.exit(1)

if __name__ == "__main__":
    main()
