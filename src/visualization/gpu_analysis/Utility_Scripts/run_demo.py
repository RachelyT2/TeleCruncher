#!/usr/bin/env python3
"""
Quick Demo Runner for GPU Performance Analysis
==============================================

This script provides a simple way to run demos and tests without 
needing to remember complex command line arguments.

Usage:
    python run_demo.py
"""

import subprocess
import sys
import os
from pathlib import Path
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def run_command(cmd, description):
    """Run a command and handle errors"""
    print(f"\n{'='*60}")
    print(f"🚀 {description}")
    print(f"Command: {' '.join(cmd)}")
    print('='*60)
    
    try:
        result = subprocess.run(cmd, check=True, capture_output=False)
        print(f"✅ {description} completed successfully!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} failed with error code {e.returncode}")
        return False
    except FileNotFoundError:
        print(f"❌ Command not found: {cmd[0]}")
        return False

def check_dependencies():
    """Check if required dependencies are installed"""
    print("🔍 Checking dependencies...")
    
    required_packages = [
        'pandas', 'numpy', 'matplotlib', 'seaborn', 
        'plotly', 'scipy', 'sklearn'
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package)
            print(f"  ✅ {package}")
        except ImportError:
            print(f"  ❌ {package} - MISSING")
            missing_packages.append(package)
    
    if missing_packages:
        print(f"\n⚠️ Missing packages: {', '.join(missing_packages)}")
        print("Install with: pip install -r requirements.txt")
        return False
    
    print("\n✅ All dependencies are installed!")
    return True

def main():
    """Main demo runner"""
    print("""
    ╔══════════════════════════════════════════════════════════════╗
    ║              GPU Performance Analysis - Demo Runner           ║
    ║                    Quick Start & Testing                      ║
    ╚══════════════════════════════════════════════════════════════╝
    """)
    
    # Check if we're in the right directory
    # required_files = [
    #     'main.py', 'config.py', 'data_generator.py', 
    #     'data_loader.py', 'analyzers.py', 'visualizers.py'
    # ]
    
    # missing_files = [f for f in required_files if not Path(f).exists()]
    def find_file_in_subdirs(filename, base_dir='.'):
        for path in Path(base_dir).rglob(filename):
            return path
        return None

    missing_files = []
    for f in ['main.py', 'config.py', 'data_generator.py', 'data_loader.py', 'analyzers.py', 'visualizers.py']:
        if not find_file_in_subdirs(f):
            missing_files.append(f)
    if missing_files:
        print(f"❌ Missing required files: {missing_files}")
        print("Make sure you're in the gpu_analysis directory with all project files.")
        sys.exit(1)
    
    # Check dependencies
    if not check_dependencies():
        print("\n💡 Install missing dependencies first:")
        print("pip install pandas numpy matplotlib seaborn plotly scipy scikit-learn")
        sys.exit(1)
    
    # Menu system
    while True:
        print(f"\n{'='*60}")
        print("📋 Demo Options:")
        print("="*60)
        print("1. 🎭 Quick Demo (4 hours synthetic data)")
        print("2. 📊 Standard Analysis (24 hours synthetic data)")
        print("3. 📈 Extended Analysis (7 days synthetic data)")
        print("4. 🧪 Test All Components")
        print("5. 📁 Generate Sample Data Files")
        print("6. ❓ Help & Documentation")
        print("0. 🚪 Exit")
        
        choice = input("\nSelect option (0-6): ").strip()
        
        if choice == '0':
            print("👋 Goodbye!")
            break
            
        elif choice == '1':
            # Quick demo
            cmd = [
                sys.executable, 'main_updated.py',
                '--demo',
                '--output-dir', 'demo_results'
            ]
            run_command(cmd, "Quick Demo (4 hours)")
            
        elif choice == '2':
            # Standard analysis
            cmd = [
                sys.executable, 'main_updated.py',
                '--data-source', 'synthetic',
                '--time-range', '24h',
                '--output-dir', 'standard_analysis'
            ]
            run_command(cmd, "Standard Analysis (24 hours)")
            
        elif choice == '3':
            # Extended analysis
            print("⚠️ This will take several minutes to complete...")
            confirm = input("Continue? (y/n): ").strip().lower()
            if confirm == 'y':
                cmd = [
                    sys.executable, 'main_updated.py',
                    '--data-source', 'synthetic',
                    '--time-range', '7d',
                    '--verbose',
                    '--output-dir', 'extended_analysis'
                ]
                run_command(cmd, "Extended Analysis (7 days)")
            
        elif choice == '4':
            # Test all components
            print("🧪 Testing all components...")
            
            test_commands = [
                ([sys.executable, '-c', 'from config import test_config; test_config()'], "Configuration"),
                ([sys.executable, '-c', 'from data_generator import test_data_generator; test_data_generator()'], "Data Generator"),
                ([sys.executable, '-c', 'from data_loader_updated import test_enhanced_loader; test_enhanced_loader()'], "Data Loader"),
                ([sys.executable, '-c', 'from analyzers import test_analyzers; test_analyzers()'], "Analyzers"),
                ([sys.executable, '-c', 'from visualizers import test_visualizers; test_visualizers()'], "Visualizers")
            ]
            
            passed = 0
            for cmd, name in test_commands:
                if run_command(cmd, f"Testing {name}"):
                    passed += 1
            
            print(f"\n📊 Test Results: {passed}/{len(test_commands)} components passed")
            
        elif choice == '5':
            # Generate sample data files
            print("📁 Generating sample data files...")
            
            generation_options = [
                ('1h', 'sample_1h.csv', "1 hour sample"),
                ('6h', 'sample_6h.csv', "6 hours sample"), 
                ('24h', 'sample_24h.csv', "24 hours sample"),
                ('48h', 'sample_48h.parquet', "48 hours (Parquet format)")
            ]
            
            for time_range, filename, description in generation_options:
                cmd = [
                    sys.executable, '-c',
                    f"""
                    from data_generator import create_demo_data
                    data = create_demo_data({time_range.rstrip('h')}.0, save_to_file=False)
                    {'data.to_csv' if filename.endswith('.csv') else 'data.to_parquet'}('{filename}', index=False)
                    print(f'✅ Generated {filename} with {{len(data):,}} records')
                    """
                ]
                run_command(cmd, f"Generating {description}")
            
        elif choice == '6':
            # Help and documentation
            print("\n📚 Help & Documentation:")
            print("="*60)
            print("📖 README.md - Complete documentation")
            print("🔧 config_sample.json - Configuration example")
            print("🎯 Command line options:")
            print("   --demo                    Quick 4-hour demo")
            print("   --data-source synthetic   Use synthetic data (default)")
            print("   --time-range 24h         Time range (1h, 6h, 24h, 7d, etc.)")
            print("   --output-dir DIR         Custom output directory")
            print("   --verbose                Detailed logging")
            print("   --no-interactive         Skip interactive dashboard")
            print("   --no-static              Skip static charts")
            print("   --help                   Full help")
            
            print("\n💡 Quick commands:")
            print(f"  python main_updated.py --demo")
            print(f"  python main_updated.py --time-range 48h")
            print(f"  python main_updated.py --help")
            
        else:
            print("❌ Invalid option. Please select 0-6.")
    
    print("\n🎉 Thanks for using GPU Performance Analysis Tool!")

if __name__ == "__main__":
    main()
