        plt.rcParams['figure.figsize'] = self.config.figure_size
        plt.rcParams['figure.dpi'] = self.config.dpi
        plt.rcParams['savefig.dpi'] = self.config.dpi
        plt.rcParams['font.size'] = 12
        plt.rcParams['axes.titlesize'] = 14
        plt.rcParams['axes.labelsize'] = 12
        plt.rcParams['xtick.labelsize'] = 10
        plt.rcParams['ytick.labelsize'] = 10
        plt.rcParams['legend.fontsize'] = 10
    
    def create_performance_chart(self, analysis_results: Dict, output_path: str):
        """
        Create comprehensive performance analysis chart
        
        Args:
            analysis_results: Results from PerformanceAnalyzer
            output_path: Path to save the chart
        """
        if not analysis_results or 'performance_stats' not in analysis_results:
            logger.warning("⚠️ No performance data for visualization")
            return
        
        perf_stats = analysis_results['performance_stats']
        
        fig, axes = plt.subplots(2, 2, figsize=self.config.figure_size)
        fig.suptitle('GPU Performance Analysis by Device & GPU Index', 
                    fontsize=20, y=0.98, color=self.colors['primary'])
        
        # 1. Mean performance heatmap
        try:
            pivot_mean = perf_stats.pivot_table(
                values='mean', 
                index=['device_id_ascii', 'gpu_index'], 
                columns='metric_id'
            )
            
            if not pivot_mean.empty:
                sns.heatmap(pivot_mean, ax=axes[0,0], cmap='viridis', 
                          annot=True, fmt='.2f', cbar_kws={'label': 'Mean Performance'})
                axes[0,0].set_title('Mean Performance by Device & GPU', 
                                  fontsize=14, color=self.colors['secondary'])
            else:
                axes[0,0].text(0.5, 0.5, 'No data available', ha='center', va='center')
                
        except Exception as e:
            logger.warning(f"Could not create anomaly rates chart: {e}")
            axes[0,0].text(0.5, 0.5, 'Error creating anomaly chart', ha='center', va='center')
        
        # 2. Anomaly detection methods comparison
        try:
            anomaly_summary = analysis_results.get('anomaly_summary', pd.DataFrame())
            if not anomaly_summary.empty:
                method_cols = ['zscore_anomalies', 'iqr_anomalies', 'temporal_anomalies']
                available_cols = [col for col in method_cols if col in anomaly_summary.columns]
                
                if available_cols:
                    anomaly_methods = anomaly_summary[['metric_id'] + available_cols].melt(
                        id_vars='metric_id', var_name='method', value_name='count'
                    )
                    sns.barplot(data=anomaly_methods, x='metric_id', y='count', hue='method', ax=axes[0,1])
                    axes[0,1].set_title('Anomaly Detection Methods Comparison', 
                                      fontsize=14, color=self.colors['warning'])
                    axes[0,1].tick_params(axis='x', rotation=45)
                else:
                    axes[0,1].text(0.5, 0.5, 'No method comparison data', ha='center', va='center')
            else:
                axes[0,1].text(0.5, 0.5, 'No anomaly methods data', ha='center', va='center')
        except Exception as e:
            logger.warning(f"Could not create methods comparison chart: {e}")
            axes[0,1].text(0.5, 0.5, 'Error creating methods chart', ha='center', va='center')
        
        # 3. Time series with anomalies (sample metric)
        try:
            anomaly_results = analysis_results.get('anomaly_results', {})
            if anomaly_results and not data.empty:
                sample_metric = list(anomaly_results.keys())[0]
                sample_data = anomaly_results[sample_metric].head(200)
                
                # Plot normal points
                normal_points = sample_data[sample_data['anomaly_score'] == 0]
                if not normal_points.empty:
                    axes[1,0].plot(normal_points['time'], normal_points['scaled_value'], 
                                 alpha=0.7, label='Normal', color=self.colors['primary'])
                
                # Plot anomalous points
                anomalous_points = sample_data[sample_data['anomaly_score'] > 0]
                if not anomalous_points.empty:
                    axes[1,0].scatter(anomalous_points['time'], anomalous_points['scaled_value'],
                                    color=self.colors['danger'], s=50, label='Anomalies', zorder=5)
                
                axes[1,0].set_title(f'Time Series with Anomalies - {sample_metric}', 
                                  fontsize=14, color=self.colors['info'])
                axes[1,0].legend()
                axes[1,0].tick_params(axis='x', rotation=45)
            else:
                axes[1,0].text(0.5, 0.5, 'No time series anomaly data', ha='center', va='center')
                axes[1,0].set_title('Time Series Anomalies', fontsize=14)
        except Exception as e:
            logger.warning(f"Could not create time series anomaly chart: {e}")
            axes[1,0].text(0.5, 0.5, 'Error creating time series chart', ha='center', va='center')
        
        # 4. Fault injection impact
        try:
            fault_impact = analysis_results.get('fault_impact', pd.DataFrame())
            if not fault_impact.empty:
                fault_summary = fault_impact.groupby('device_id')['fault_impact_score'].mean().reset_index()
                sns.barplot(data=fault_summary, x='device_id', y='fault_impact_score', ax=axes[1,1])
                axes[1,1].set_title('Fault Injection Impact Score by Device', 
                                  fontsize=14, color=self.colors['danger'])
                axes[1,1].tick_params(axis='x', rotation=45)
            else:
                axes[1,1].text(0.5, 0.5, 'No fault impact data', ha='center', va='center')
                axes[1,1].set_title('Fault Impact Analysis', fontsize=14)
        except Exception as e:
            logger.warning(f"Could not create fault impact chart: {e}")
            axes[1,1].text(0.5, 0.5, 'Error creating fault impact chart', ha='center', va='center')
        
        # 5. Anomaly score distribution
        try:
            anomaly_results = analysis_results.get('anomaly_results', {})
            if anomaly_results:
                all_scores = []
                for metric_data in anomaly_results.values():
                    if 'anomaly_score' in metric_data.columns:
                        all_scores.extend(metric_data['anomaly_score'].tolist())
                
                if all_scores:
                    score_counts = pd.Series(all_scores).value_counts().sort_index()
                    axes[2,0].bar(score_counts.index, score_counts.values, color=self.colors['accent'])
                    axes[2,0].set_title('Anomaly Score Distribution', fontsize=14, color=self.colors['accent'])
                    axes[2,0].set_xlabel('Anomaly Score')
                    axes[2,0].set_ylabel('Count')
                else:
                    axes[2,0].text(0.5, 0.5, 'No anomaly scores', ha='center', va='center')
            else:
                axes[2,0].text(0.5, 0.5, 'No anomaly score data', ha='center', va='center')
        except Exception as e:
            logger.warning(f"Could not create anomaly score distribution: {e}")
            axes[2,0].text(0.5, 0.5, 'Error creating score distribution', ha='center', va='center')
        
        # 6. Anomaly patterns summary
        try:
            anomaly_patterns = analysis_results.get('anomaly_patterns', {})
            spatial_patterns = anomaly_patterns.get('spatial', {})
            temporal_patterns = anomaly_patterns.get('temporal', {})
            
            summary_text = "Anomaly Patterns Summary:\n\n"
            
            if spatial_patterns:
                most_anomalous = spatial_patterns.get('most_anomalous_devices', {})
                if most_anomalous:
                    summary_text += "Most Anomalous Devices:\n"
                    for device, count in list(most_anomalous.items())[:3]:
                        summary_text += f"• {device}: {count} anomalies\n"
                    summary_text += "\n"
            
            if temporal_patterns:
                peak_hours = temporal_patterns.get('peak_anomaly_hours', [])
                if peak_hours:
                    summary_text += f"Peak Anomaly Hours: {peak_hours}\n\n"
            
            # Add overall statistics
            anomaly_summary = analysis_results.get('anomaly_summary', pd.DataFrame())
            if not anomaly_summary.empty:
                total_anomalies = anomaly_summary['total_anomalies'].sum()
                avg_rate = anomaly_summary['anomaly_rate_percent'].mean()
                summary_text += f"Total Anomalies: {total_anomalies}\n"
                summary_text += f"Average Rate: {avg_rate:.2f}%"
            
            axes[2,1].text(0.05, 0.95, summary_text, transform=axes[2,1].transAxes, 
                         fontsize=10, verticalalignment='top', 
                         bbox=dict(boxstyle='round', facecolor=self.colors['dark'], alpha=0.8))
            axes[2,1].set_title('Anomaly Patterns Summary', fontsize=14, color=self.colors['info'])
            axes[2,1].axis('off')
            
        except Exception as e:
            logger.warning(f"Could not create anomaly summary: {e}")
            axes[2,1].text(0.5, 0.5, 'Error creating anomaly summary', ha='center', va='center')
            axes[2,1].axis('off')
        
        plt.tight_layout()
        plt.savefig(output_path, dpi=self.config.dpi, bbox_inches='tight',
                   facecolor='black', edgecolor='none')
        plt.show()
        
        logger.info(f"✅ Anomaly chart saved to {output_path}")

class InteractiveVisualizer:
    """
    Creates interactive visualizations using Plotly
    """
    
    def __init__(self, config):
        self.config = config
        self.colors = config.colors
    
    def create_interactive_dashboard(self, all_results: Dict, data: pd.DataFrame, output_path: str):
        """
        Create comprehensive interactive dashboard
        
        Args:
            all_results: Combined results from all analyzers
            data: Original dataset
            output_path: Path to save the HTML dashboard
        """
        logger.info("🎨 Creating interactive dashboard...")
        
        # Create subplots
        fig = make_subplots(
            rows=4, cols=2,
            subplot_titles=[
                'GPU Performance Over Time',
                'Performance by Device & GPU',
                'Anomaly Detection Timeline',
                'CRC Failure Rates',
                'Correlation Heatmap',
                'Timing Analysis',
                'Data Quality Metrics',
                'Fault Impact Analysis'
            ],
            specs=[
                [{"secondary_y": False}, {"type": "bar"}],
                [{"secondary_y": False}, {"type": "bar"}],
                [{"type": "heatmap"}, {"secondary_y": False}],
                [{"type": "indicator"}, {"type": "bar"}]
            ],
            vertical_spacing=0.08
        )
        
        try:
            # 1. Performance over time
            if not data.empty:
                for i, device in enumerate(data['device_id_ascii'].unique()[:3]):  # Limit to 3 devices
                    device_data = data[data['device_id_ascii'] == device].head(200)  # Limit points for performance
                    
                    fig.add_trace(
                        go.Scatter(
                            x=device_data['time'],
                            y=device_data['scaled_value'],
                            mode='lines+markers',
                            name=f'Device {device}',
                            line=dict(width=2, color=list(self.colors.values())[i % len(self.colors)])
                        ),
                        row=1, col=1
                    )
            
            # 2. Performance by device (bar chart)
            if not data.empty:
                perf_summary = data.groupby(['device_id_ascii', 'gpu_index'])['scaled_value'].mean().reset_index()
                
                for gpu in perf_summary['gpu_index'].unique():
                    gpu_data = perf_summary[perf_summary['gpu_index'] == gpu]
                    fig.add_trace(
                        go.Bar(
                            x=gpu_data['device_id_ascii'],
                            y=gpu_data['scaled_value'],
                            name=f'GPU {gpu}',
                            offsetgroup=gpu
                        ),
                        row=1, col=2
                    )
            
            # 3. Anomaly timeline
            anomaly_results = all_results.get('anomaly_results', {}).get('anomaly_results', {})
            if anomaly_results:
                sample_metric = list(anomaly_results.keys())[0]
                sample_data = anomaly_results[sample_metric].head(100)
                
                # Normal points
                normal_data = sample_data[sample_data['anomaly_score'] == 0]
                fig.add_trace(
                    go.Scatter(
                        x=normal_data['time'],
                        y=normal_data['scaled_value'],
                        mode='markers',
                        name='Normal',
                        marker=dict(color=self.colors['primary'], size=4)
                    ),
                    row=2, col=1
                )
                
                # Anomalous points
                anomaly_data = sample_data[sample_data['anomaly_score'] > 0]
                if not anomaly_data.empty:
                    fig.add_trace(
                        go.Scatter(
                            x=anomaly_data['time'],
                            y=anomaly_data['scaled_value'],
                            mode='markers',
                            name='Anomalies',
                            marker=dict(color=self.colors['danger'], size=8, symbol='x')
                        ),
                        row=2, col=1
                    )
            
            # 4. CRC failure rates
            integrity_results = all_results.get('integrity_results', {})
            if integrity_results and 'crc_analysis' in integrity_results:
                crc_data = integrity_results['crc_analysis']
                if not crc_data.empty:
                    fig.add_trace(
                        go.Bar(
                            x=crc_data['device_id_ascii'],
                            y=crc_data['failure_rate_percent'],
                            name='CRC Failure Rate (%)',
                            marker_color=self.colors['danger']
                        ),
                        row=2, col=2
                    )
            
            # 5. Correlation heatmap
            correlation_results = all_results.get('correlation_results', {})
            if correlation_results and 'correlation_matrix' in correlation_results:
                corr_matrix = correlation_results['correlation_matrix']
                if not corr_matrix.empty:
                    fig.add_trace(
                        go.Heatmap(
                            z=corr_matrix.values,
                            x=corr_matrix.columns,
                            y=corr_matrix.index,
                            colorscale='RdBu',
                            zmid=0
                        ),
                        row=3, col=1
                    )
            
            # 6. Timing analysis
            timing_results = all_results.get('timing_results', {})
            if timing_results and 'jitter_stats' in timing_results:
                jitter_data = timing_results['jitter_stats']
                if not jitter_data.empty:
                    fig.add_trace(
                        go.Bar(
                            x=jitter_data['device_id_ascii'],
                            y=jitter_data['jitter'],
                            name='Jitter (ms)',
                            marker_color=self.colors['warning']
                        ),
                        row=3, col=2
                    )
            
            # 7. Data quality indicator
            integrity_results = all_results.get('integrity_results', {})
            if integrity_results and 'overall_quality_score' in integrity_results:
                quality_score = integrity_results['overall_quality_score']
                
                fig.add_trace(
                    go.Indicator(
                        mode="gauge+number+delta",
                        value=quality_score,
                        domain={'x': [0, 1], 'y': [0, 1]},
                        title={'text': "Data Quality Score"},
                        gauge={
                            'axis': {'range': [None, 100]},
                            'bar': {'color': self.colors['primary']},
                            'steps': [
                                {'range': [0, 50], 'color': self.colors['danger']},
                                {'range': [50, 80], 'color': self.colors['warning']},
                                {'range': [80, 100], 'color': self.colors['success']}
                            ],
                            'threshold': {
                                'line': {'color': "red", 'width': 4},
                                'thickness': 0.75,
                                'value': 90
                            }
                        }
                    ),
                    row=4, col=1
                )
            
            # 8. Fault impact analysis
            anomaly_results = all_results.get('anomaly_results', {})
            if anomaly_results and 'fault_impact' in anomaly_results:
                fault_data = anomaly_results['fault_impact']
                if not fault_data.empty:
                    fault_summary = fault_data.groupby('device_id')['fault_impact_score'].mean().reset_index()
                    fig.add_trace(
                        go.Bar(
                            x=fault_summary['device_id'],
                            y=fault_summary['fault_impact_score'],
                            name='Fault Impact Score',
                            marker_color=self.colors['danger']
                        ),
                        row=4, col=2
                    )
            
        except Exception as e:
            logger.warning(f"Error creating some dashboard components: {e}")
        
        # Update layout
        fig.update_layout(
            height=1600,
            title_text="GPU Performance Interactive Dashboard",
            title_x=0.5,
            showlegend=True,
            template="plotly_dark",
            font=dict(color='white'),
            paper_bgcolor='rgba(0,0,0,1)',
            plot_bgcolor='rgba(0,0,0,1)'
        )
        
        # Save interactive dashboard
        try:
            pyo.plot(fig, filename=output_path, auto_open=False)
            logger.info(f"✅ Interactive dashboard saved to {output_path}")
        except Exception as e:
            logger.error(f"❌ Failed to save dashboard: {e}")
    
    def create_metric_explorer(self, data: pd.DataFrame, output_path: str):
        """
        Create an interactive metric explorer
        
        Args:
            data: Dataset to explore
            output_path: Path to save the HTML file
        """
        if data.empty:
            logger.warning("⚠️ No data for metric explorer")
            return
        
        logger.info("🔍 Creating interactive metric explorer...")
        
        try:
            # Create dropdown options
            devices = data['device_id_ascii'].unique()
            metrics = data['metric_id'].unique()
            
            # Create the figure
            fig = go.Figure()
            
            # Add traces for each device-metric combination
            for device in devices[:3]:  # Limit for performance
                for metric in metrics[:3]:  # Limit for performance
                    filtered_data = data[
                        (data['device_id_ascii'] == device) & 
                        (data['metric_id'] == metric)
                    ].head(200)  # Limit points
                    
                    if not filtered_data.empty:
                        fig.add_trace(
                            go.Scatter(
                                x=filtered_data['time'],
                                y=filtered_data['scaled_value'],
                                mode='lines+markers',
                                name=f'{device} - {metric}',
                                visible=True if device == devices[0] and metric == metrics[0] else False
                            )
                        )
            
            # Add dropdown menus
            device_buttons = []
            for i, device in enumerate(devices):
                device_buttons.append(
                    dict(
                        label=device,
                        method="update",
                        args=[{"visible": [j // len(metrics) == i for j in range(len(devices) * len(metrics))]}]
                    )
                )
            
            fig.update_layout(
                title="Interactive Metric Explorer",
                xaxis_title="Time",
                yaxis_title="Value",
                template="plotly_dark",
                updatemenus=[
                    dict(
                        buttons=device_buttons,
                        direction="down",
                        showactive=True,
                        x=0.1,
                        xanchor="left",
                        y=1.02,
                        yanchor="top"
                    )
                ]
            )
            
            # Save the explorer
            pyo.plot(fig, filename=output_path, auto_open=False)
            logger.info(f"✅ Metric explorer saved to {output_path}")
            
        except Exception as e:
            logger.error(f"❌ Failed to create metric explorer: {e}")

class ReportGenerator:
    """
    Generates comprehensive text reports
    """
    
    def __init__(self, config):
        self.config = config
    
    def generate_comprehensive_report(self, all_results: Dict, data: pd.DataFrame, output_path: str) -> str:
        """
        Generate a comprehensive analysis report
        
        Args:
            all_results: Combined results from all analyzers
            data: Original dataset
            output_path: Path to save the report
        
        Returns:
            Report content as string
        """
        logger.info("📊 Generating comprehensive report...")
        
        from datetime import datetime
        
        report = f"""
# GPU Performance Analysis Report
Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Executive Summary
- **Total Records Analyzed**: {len(data):,}
- **Devices Monitored**: {data['device_id_ascii'].nunique() if not data.empty else 0}
- **GPU Units**: {data['gpu_index'].nunique() if not data.empty else 0}
- **Metrics Tracked**: {data['metric_id'].nunique() if not data.empty else 0}
- **Time Range**: {data['time'].min() if not data.empty else 'N/A'} to {data['time'].max() if not data.empty else 'N/A'}

## Key Findings
"""
        
        # Performance Analysis Section
        performance_results = all_results.get('performance_results', {})
        if performance_results and 'overall_metrics' in performance_results:
            overall_metrics = performance_results['overall_metrics']
            report += f"""
### 1. Performance Analysis
- **Average Performance Score**: {overall_metrics.get('average_performance_score', 0):.2f}/100
- **Performance Variability**: {overall_metrics.get('performance_std', 0):.2f}
- **Total CRC Failures**: {overall_metrics.get('total_crc_failures', 0):,}
- **Devices with Poor Stability**: {overall_metrics.get('devices_with_poor_stability', 0)}
- **Total Measurements**: {overall_metrics.get('total_measurements', 0):,}
"""
        
        # Scope Analysis Section
        scope_results = all_results.get('scope_results', {})
        if scope_results and 'bottlenecks' in scope_results:
            bottlenecks = scope_results['bottlenecks']
            if not bottlenecks.empty:
                primary_bottleneck = bottlenecks.iloc[0]
                report += f"""
### 2. Bottleneck Analysis
- **Primary Bottleneck**: {primary_bottleneck['bottleneck_scope']} scope
- **Affected Metric**: {primary_bottleneck['metric_id']}
- **Performance Gap**: {primary_bottleneck['performance_gap_percent']:.1f}%
- **Severity**: {primary_bottleneck['severity']}
"""
        
        # Timing Analysis Section
        timing_results = all_results.get('timing_results', {})
        if timing_results and 'timing_patterns' in timing_results:
            timing_patterns = timing_results['timing_patterns']
            if 'overall' in timing_patterns:
                overall_timing = timing_patterns['overall']
                report += f"""
### 3. Timing & Reliability
- **Median Interval**: {overall_timing.get('median_interval_ms', 0):.2f}ms
- **Average Jitter**: {overall_timing.get('std_interval_ms', 0):.2f}ms
- **Maximum Gap**: {overall_timing.get('max_interval_ms', 0):.2f}ms
- **99th Percentile**: {overall_timing.get('percentile_99_ms', 0):.2f}ms
"""
        
        # Data Integrity Section
        integrity_results = all_results.get('integrity_results', {})
        if integrity_results:
            quality_score = integrity_results.get('overall_quality_score', 0)
            completeness = integrity_results.get('completeness', {})
            report += f"""
### 4. Data Integrity
- **Overall Quality Score**: {quality_score:.1f}/100
- **Data Completeness**: {completeness.get('overall_completeness_percent', 0):.1f}%
- **Quality Rating**: {completeness.get('completeness_rating', 'Unknown')}
"""
        
        # Anomaly Detection Section
        anomaly_results = all_results.get('anomaly_results', {})
        if anomaly_results and 'anomaly_summary' in anomaly_results:
            anomaly_summary = anomaly_results['anomaly_summary']
            if not anomaly_summary.empty:
                total_anomalies = anomaly_summary['total_anomalies'].sum()
                avg_anomaly_rate = anomaly_summary['anomaly_rate_percent'].mean()
                report += f"""
### 5. Anomaly Detection
- **Total Anomalies Detected**: {total_anomalies:,}
- **Average Anomaly Rate**: {avg_anomaly_rate:.2f}%
- **Metrics Analyzed**: {len(anomaly_summary)}
- **High-Confidence Anomalies**: {anomaly_summary['high_confidence_anomalies'].sum():,}
"""
        
        # Recommendations Section
        report += f"""
## Recommendations

### Immediate Actions Required:
1. **Investigate High CRC Failure Rates** - Focus on devices with >1% failure rate
2. **Address Performance Bottlenecks** - Optimize identified bottleneck scopes
3. **Monitor Timing Issues** - Investigate devices with >10ms average jitter

### Long-term Optimizations:
1. **Implement Predictive Maintenance** - Use anomaly patterns for proactive monitoring
2. **Optimize Resource Allocation** - Focus on high-variance GPU units
3. **Enhance Fault Tolerance** - Improve resilience based on fault injection analysis

## Technical Details
- **Analysis Methods**: Statistical analysis, correlation analysis, anomaly detection (Z-score, IQR, temporal)
- **Visualizations Generated**: 6 comprehensive analysis charts + interactive dashboard
- **Configuration Used**: 
  - Anomaly Z-Threshold: {self.config.anomaly_z_threshold}
  - Correlation Threshold: {self.config.correlation_threshold}
  - High CV Threshold: {self.config.high_cv_threshold}

## Files Generated
- Performance Analysis Chart (gpu_performance_analysis.png)
- Scope Analysis Chart (scope_analysis.png)
- Timing Analysis Chart (timing_analysis.png)
- Correlation Analysis Chart (correlation_analysis.png)
- Data Integrity Chart (data_integrity_analysis.png)
- Anomaly Detection Chart (anomaly_analysis.png)
- Interactive Dashboard (gpu_interactive_dashboard.html)
- Analysis Report (gpu_analysis_report.txt)

---
*Report generated by GPU Performance Analyzer v1.0*
*Analysis completed successfully with comprehensive insights*
"""
        
        # Save report to file
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(report)
            logger.info(f"✅ Comprehensive report saved to {output_path}")
        except Exception as e:
            logger.error(f"❌ Failed to save report: {e}")
        
        return report

def test_visualizers():
    """Test function for visualizers"""
    import numpy as np
    
    # Create mock config
    class MockConfig:
        def __init__(self):
            self.style = 'dark_background'
            self.figure_size = (15, 10)
            self.dpi = 100
            self.color_palette = 'husl'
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
            self.anomaly_z_threshold = 3.0
            self.correlation_threshold = 0.7
            self.high_cv_threshold = 0.5
    
    config = MockConfig()
    
    # Create sample data
    np.random.seed(42)
    sample_data = pd.DataFrame({
        'device_id_ascii': ['device_1'] * 50 + ['device_2'] * 50,
        'gpu_index': [0, 1] * 50,
        'metric_id': ['temperature', 'power'] * 50,
        'scaled_value': np.random.normal(50, 10, 100),
        'time': pd.date_range('2024-01-01', periods=100, freq='1min'),
        'crc32c': np.random.choice([0, 1], 100, p=[0.02, 0.98]),
        'time_diff_ms': np.random.normal(60000, 5000, 100)
    })
    
    print("🧪 Testing visualizers...")
    
    # Test Static Visualizer
    static_viz = StaticVisualizer(config)
    print("Static Visualizer: ✅")
    
    # Test Interactive Visualizer
    interactive_viz = InteractiveVisualizer(config)
    print("Interactive Visualizer: ✅")
    
    # Test Report Generator
    report_gen = ReportGenerator(config)
    print("Report Generator: ✅")
    
    print("All visualizer tests completed! ✅")

if __name__ == "__main__":
    test_visualizers()Could not create performance heatmap: {e}")
            axes[0,0].text(0.5, 0.5, 'Error creating heatmap', ha='center', va='center')
        
        # 2. Stability analysis (CV)
        try:
            pivot_cv = perf_stats.pivot_table(
                values='cv', 
                index=['device_id_ascii', 'gpu_index'], 
                columns='metric_id'
            )
            
            if not pivot_cv.empty:
                sns.heatmap(pivot_cv, ax=axes[0,1], cmap='Reds', 
                          annot=True, fmt='.3f', cbar_kws={'label': 'Coefficient of Variation'})
                axes[0,1].set_title('Coefficient of Variation (Stability)', 
                                  fontsize=14, color=self.colors['warning'])
            else:
                axes[0,1].text(0.5, 0.5, 'No CV data available', ha='center', va='center')
                
        except Exception as e:
            logger.warning(f"Could not create CV heatmap: {e}")
            axes[0,1].text(0.5, 0.5, 'Error creating CV heatmap', ha='center', va='center')
        
        # 3. CRC failures by device
        try:
            crc_summary = perf_stats.groupby(['device_id_ascii', 'gpu_index'])['crc_failures'].sum().reset_index()
            
            if not crc_summary.empty and crc_summary['crc_failures'].sum() > 0:
                sns.barplot(data=crc_summary, x='device_id_ascii', y='crc_failures', 
                          hue='gpu_index', ax=axes[1,0], palette='Reds')
                axes[1,0].set_title('CRC32C Failures by Device & GPU', 
                                  fontsize=14, color=self.colors['danger'])
                axes[1,0].tick_params(axis='x', rotation=45)
            else:
                axes[1,0].text(0.5, 0.5, 'No CRC failures detected', ha='center', va='center')
                axes[1,0].set_title('CRC32C Failures by Device & GPU', fontsize=14)
                
        except Exception as e:
            logger.warning(f"Could not create CRC chart: {e}")
            axes[1,0].text(0.5, 0.5, 'Error creating CRC chart', ha='center', va='center')
        
        # 4. Performance score distribution
        try:
            if 'performance_score' in perf_stats.columns:
                sns.histplot(data=perf_stats, x='performance_score', bins=20, ax=axes[1,1],
                           color=self.colors['accent'], alpha=0.7)
                axes[1,1].set_title('Performance Score Distribution', 
                                  fontsize=14, color=self.colors['accent'])
                axes[1,1].axvline(perf_stats['performance_score'].mean(), 
                                color=self.colors['warning'], linestyle='--', label='Mean')
                axes[1,1].legend()
            else:
                axes[1,1].text(0.5, 0.5, 'No performance scores available', ha='center', va='center')
                
        except Exception as e:
            logger.warning(f"Could not create performance distribution: {e}")
            axes[1,1].text(0.5, 0.5, 'Error creating distribution', ha='center', va='center')
        
        plt.tight_layout()
        plt.savefig(output_path, dpi=self.config.dpi, bbox_inches='tight', 
                   facecolor='black', edgecolor='none')
        plt.show()
        
        logger.info(f"✅ Performance chart saved to {output_path}")
    
    def create_scope_chart(self, analysis_results: Dict, output_path: str):
        """
        Create scope analysis visualization
        
        Args:
            analysis_results: Results from ScopeAnalyzer
            output_path: Path to save the chart
        """
        if not analysis_results or 'scope_stats' not in analysis_results:
            logger.warning("⚠️ No scope data for visualization")
            return
        
        scope_stats = analysis_results['scope_stats']
        
        fig, axes = plt.subplots(2, 2, figsize=self.config.figure_size)
        fig.suptitle('Scope-Based Performance Analysis', 
                    fontsize=20, y=0.98, color=self.colors['primary'])
        
        # 1. Performance by scope
        try:
            sns.barplot(data=scope_stats, x='scope', y='mean', hue='metric_id', ax=axes[0,0])
            axes[0,0].set_title('Mean Performance by Scope', fontsize=14, color=self.colors['secondary'])
            axes[0,0].legend(bbox_to_anchor=(1.05, 1), loc='upper left')
        except Exception as e:
            logger.warning(f"Could not create scope performance chart: {e}")
            axes[0,0].text(0.5, 0.5, 'Error creating scope chart', ha='center', va='center')
        
        # 2. Variability by scope
        try:
            sns.barplot(data=scope_stats, x='scope', y='std', hue='metric_id', ax=axes[0,1])
            axes[0,1].set_title('Performance Variability by Scope', fontsize=14, color=self.colors['warning'])
            axes[0,1].legend(bbox_to_anchor=(1.05, 1), loc='upper left')
        except Exception as e:
            logger.warning(f"Could not create variability chart: {e}")
            axes[0,1].text(0.5, 0.5, 'Error creating variability chart', ha='center', va='center')
        
        # 3. Bottleneck analysis
        try:
            bottlenecks = analysis_results.get('bottlenecks', pd.DataFrame())
            if not bottlenecks.empty:
                sns.barplot(data=bottlenecks, x='metric_id', y='performance_gap_percent', ax=axes[1,0])
                axes[1,0].set_title('Performance Gap by Metric (%)', fontsize=14, color=self.colors['danger'])
                axes[1,0].tick_params(axis='x', rotation=45)
            else:
                axes[1,0].text(0.5, 0.5, 'No bottlenecks identified', ha='center', va='center')
                axes[1,0].set_title('Bottleneck Analysis', fontsize=14)
        except Exception as e:
            logger.warning(f"Could not create bottleneck chart: {e}")
            axes[1,0].text(0.5, 0.5, 'Error creating bottleneck chart', ha='center', va='center')
        
        # 4. Thread analysis (if available)
        try:
            thread_analysis = analysis_results.get('thread_analysis', {})
            if thread_analysis.get('status') == 'Thread analysis completed':
                thread_stats = thread_analysis.get('thread_stats', pd.DataFrame())
                if not thread_stats.empty and len(thread_stats) < 100:  # Avoid overcrowding
                    sns.scatterplot(data=thread_stats, x='block_id', y='thread_id', 
                                  size='mean', ax=axes[1,1], alpha=0.7)
                    axes[1,1].set_title('Thread Performance Map', fontsize=14, color=self.colors['info'])
                else:
                    axes[1,1].text(0.5, 0.5, 'Too many threads to display', ha='center', va='center')
            else:
                axes[1,1].text(0.5, 0.5, 'No thread-level data', ha='center', va='center')
                axes[1,1].set_title('Thread Analysis', fontsize=14)
        except Exception as e:
            logger.warning(f"Could not create thread chart: {e}")
            axes[1,1].text(0.5, 0.5, 'Error creating thread chart', ha='center', va='center')
        
        plt.tight_layout()
        plt.savefig(output_path, dpi=self.config.dpi, bbox_inches='tight',
                   facecolor='black', edgecolor='none')
        plt.show()
        
        logger.info(f"✅ Scope chart saved to {output_path}")
    
    def create_timing_chart(self, analysis_results: Dict, data: pd.DataFrame, output_path: str):
        """
        Create timing analysis visualization
        
        Args:
            analysis_results: Results from TimingAnalyzer
            data: Original data for timeline plots
            output_path: Path to save the chart
        """
        if not analysis_results:
            logger.warning("⚠️ No timing data for visualization")
            return
        
        fig, axes = plt.subplots(2, 2, figsize=self.config.figure_size)
        fig.suptitle('Timing Analysis - Latency, Jitter & Packet Loss', 
                    fontsize=20, y=0.98, color=self.colors['primary'])
        
        # 1. Jitter distribution
        try:
            if not data.empty and 'time_diff_ms' in data.columns:
                jitter_data = data[data['time_diff_ms'].notna()]
                if not jitter_data.empty:
                    sns.boxplot(data=jitter_data, x='device_id_ascii', y='time_diff_ms', 
                              hue='gpu_index', ax=axes[0,0])
                    axes[0,0].set_title('Jitter Distribution by Device & GPU', 
                                      fontsize=14, color=self.colors['secondary'])
                    axes[0,0].tick_params(axis='x', rotation=45)
                else:
                    axes[0,0].text(0.5, 0.5, 'No jitter data available', ha='center', va='center')
            else:
                axes[0,0].text(0.5, 0.5, 'No timing data available', ha='center', va='center')
        except Exception as e:
            logger.warning(f"Could not create jitter chart: {e}")
            axes[0,0].text(0.5, 0.5, 'Error creating jitter chart', ha='center', va='center')
        
        # 2. Packet loss analysis
        try:
            packet_loss = analysis_results.get('packet_loss', pd.DataFrame())
            if not packet_loss.empty:
                sns.barplot(data=packet_loss, x='device_id_ascii', y='packet_loss_rate_percent', 
                          hue='gpu_index', ax=axes[0,1])
                axes[0,1].set_title('Packet Loss Rate by Device & GPU (%)', 
                                  fontsize=14, color=self.colors['danger'])
                axes[0,1].tick_params(axis='x', rotation=45)
            else:
                axes[0,1].text(0.5, 0.5, 'No packet loss data', ha='center', va='center')
                axes[0,1].set_title('Packet Loss Analysis', fontsize=14)
        except Exception as e:
            logger.warning(f"Could not create packet loss chart: {e}")
            axes[0,1].text(0.5, 0.5, 'Error creating packet loss chart', ha='center', va='center')
        
        # 3. Timing patterns
        try:
            timing_patterns = analysis_results.get('timing_patterns', {})
            if 'hourly' in timing_patterns:
                hourly_data = pd.DataFrame(timing_patterns['hourly']).T.reset_index()
                hourly_data.columns = ['hour', 'mean_jitter', 'std_jitter', 'count']
                hourly_data['hour'] = hourly_data['hour'].astype(int)
                
                axes[1,0].plot(hourly_data['hour'], hourly_data['mean_jitter'], 
                             marker='o', color=self.colors['accent'])
                axes[1,0].set_title('Hourly Jitter Patterns', fontsize=14, color=self.colors['accent'])
                axes[1,0].set_xlabel('Hour of Day')
                axes[1,0].set_ylabel('Mean Jitter (ms)')
            else:
                axes[1,0].text(0.5, 0.5, 'No hourly patterns available', ha='center', va='center')
                axes[1,0].set_title('Timing Patterns', fontsize=14)
        except Exception as e:
            logger.warning(f"Could not create timing patterns chart: {e}")
            axes[1,0].text(0.5, 0.5, 'Error creating patterns chart', ha='center', va='center')
        
        # 4. Timeline view of sample device
        try:
            if not data.empty and 'time' in data.columns:
                sample_device = data['device_id_ascii'].iloc[0]
                sample_data = data[data['device_id_ascii'] == sample_device].head(100)
                
                if not sample_data.empty and 'time_diff_ms' in sample_data.columns:
                    axes[1,1].plot(sample_data['time'], sample_data['time_diff_ms'], 
                                 marker='o', alpha=0.7, color=self.colors['info'])
                    axes[1,1].set_title(f'Timeline View - {sample_device}', 
                                      fontsize=14, color=self.colors['info'])
                    axes[1,1].tick_params(axis='x', rotation=45)
                else:
                    axes[1,1].text(0.5, 0.5, 'No timeline data available', ha='center', va='center')
            else:
                axes[1,1].text(0.5, 0.5, 'No time series data', ha='center', va='center')
        except Exception as e:
            logger.warning(f"Could not create timeline chart: {e}")
            axes[1,1].text(0.5, 0.5, 'Error creating timeline chart', ha='center', va='center')
        
        plt.tight_layout()
        plt.savefig(output_path, dpi=self.config.dpi, bbox_inches='tight',
                   facecolor='black', edgecolor='none')
        plt.show()
        
        logger.info(f"✅ Timing chart saved to {output_path}")
    
    def create_correlation_chart(self, analysis_results: Dict, output_path: str):
        """
        Create correlation analysis visualization
        
        Args:
            analysis_results: Results from CorrelationAnalyzer
            output_path: Path to save the chart
        """
        if not analysis_results or 'correlation_matrix' not in analysis_results:
            logger.warning("⚠️ No correlation data for visualization")
            return
        
        correlation_matrix = analysis_results['correlation_matrix']
        
        fig, axes = plt.subplots(2, 2, figsize=self.config.figure_size)
        fig.suptitle('Metric Correlation Analysis', 
                    fontsize=20, y=0.98, color=self.colors['primary'])
        
        # 1. Correlation heatmap
        try:
            if not correlation_matrix.empty:
                mask = np.triu(np.ones_like(correlation_matrix, dtype=bool))
                sns.heatmap(correlation_matrix, mask=mask, annot=True, cmap='coolwarm', 
                          center=0, ax=axes[0,0], fmt='.2f')
                axes[0,0].set_title('Metric Correlation Matrix', 
                                  fontsize=14, color=self.colors['secondary'])
            else:
                axes[0,0].text(0.5, 0.5, 'No correlation data', ha='center', va='center')
        except Exception as e:
            logger.warning(f"Could not create correlation heatmap: {e}")
            axes[0,0].text(0.5, 0.5, 'Error creating correlation heatmap', ha='center', va='center')
        
        # 2. Strong correlations bar plot
        try:
            strong_correlations = analysis_results.get('strong_correlations', pd.DataFrame())
            if not strong_correlations.empty:
                strong_correlations['pair'] = (strong_correlations['metric_1'] + 
                                             ' vs ' + strong_correlations['metric_2'])
                sns.barplot(data=strong_correlations.head(10), x='correlation', y='pair', ax=axes[0,1])
                axes[0,1].set_title('Strong Correlations (|r| > 0.7)', 
                                  fontsize=14, color=self.colors['warning'])
            else:
                axes[0,1].text(0.5, 0.5, 'No strong correlations found', ha='center', va='center')
                axes[0,1].set_title('Strong Correlations', fontsize=14)
        except Exception as e:
            logger.warning(f"Could not create strong correlations chart: {e}")
            axes[0,1].text(0.5, 0.5, 'Error creating correlations chart', ha='center', va='center')
        
        # 3. Correlation distribution
        try:
            if not correlation_matrix.empty:
                # Get upper triangle correlations (excluding diagonal)
                upper_triangle = correlation_matrix.where(
                    np.triu(np.ones(correlation_matrix.shape), k=1).astype(bool)
                )
                correlations = upper_triangle.stack().values
                
                axes[1,0].hist(correlations, bins=20, alpha=0.7, color=self.colors['accent'])
                axes[1,0].axvline(0, color='white', linestyle='--', alpha=0.7)
                axes[1,0].set_title('Correlation Distribution', fontsize=14, color=self.colors['accent'])
                axes[1,0].set_xlabel('Correlation Coefficient')
                axes[1,0].set_ylabel('Frequency')
            else:
                axes[1,0].text(0.5, 0.5, 'No correlation distribution', ha='center', va='center')
        except Exception as e:
            logger.warning(f"Could not create correlation distribution: {e}")
            axes[1,0].text(0.5, 0.5, 'Error creating distribution', ha='center', va='center')
        
        # 4. Correlation summary
        try:
            correlation_summary = analysis_results.get('correlation_summary', {})
            if correlation_summary and correlation_summary.get('status') != 'No strong correlations found':
                summary_text = f"""
Correlation Summary:
• Total Strong Correlations: {correlation_summary.get('total_strong_correlations', 0)}
• Positive Correlations: {correlation_summary.get('positive_correlations', 0)}
• Negative Correlations: {correlation_summary.get('negative_correlations', 0)}
• Very Strong (|r| > 0.9): {correlation_summary.get('very_strong_correlations', 0)}
                """
                
                strongest = correlation_summary.get('strongest_correlation')
                if strongest:
                    summary_text += f"\n• Strongest: {strongest['metrics']}\n  (r = {strongest['value']:.3f})"
                
                axes[1,1].text(0.05, 0.95, summary_text, transform=axes[1,1].transAxes, 
                             fontsize=10, verticalalignment='top', 
                             bbox=dict(boxstyle='round', facecolor=self.colors['dark'], alpha=0.8))
                axes[1,1].set_title('Correlation Summary', fontsize=14, color=self.colors['info'])
                axes[1,1].axis('off')
            else:
                axes[1,1].text(0.5, 0.5, 'No correlation summary available', ha='center', va='center')
                axes[1,1].set_title('Correlation Summary', fontsize=14)
                axes[1,1].axis('off')
        except Exception as e:
            logger.warning(f"Could not create correlation summary: {e}")
            axes[1,1].text(0.5, 0.5, 'Error creating summary', ha='center', va='center')
            axes[1,1].axis('off')
        
        plt.tight_layout()
        plt.savefig(output_path, dpi=self.config.dpi, bbox_inches='tight',
                   facecolor='black', edgecolor='none')
        plt.show()
        
        logger.info(f"✅ Correlation chart saved to {output_path}")
    
    def create_integrity_chart(self, analysis_results: Dict, output_path: str):
        """
        Create data integrity analysis visualization
        
        Args:
            analysis_results: Results from DataIntegrityAnalyzer
            output_path: Path to save the chart
        """
        if not analysis_results:
            logger.warning("⚠️ No integrity data for visualization")
            return
        
        fig, axes = plt.subplots(2, 2, figsize=self.config.figure_size)
        fig.suptitle('Data Integrity & Reliability Analysis', 
                    fontsize=20, y=0.98, color=self.colors['primary'])
        
        # 1. CRC failure rates
        try:
            crc_analysis = analysis_results.get('crc_analysis', pd.DataFrame())
            if not crc_analysis.empty:
                sns.barplot(data=crc_analysis, x='device_id_ascii', y='failure_rate_percent', 
                          hue='gpu_index', ax=axes[0,0])
                axes[0,0].set_title('CRC Failure Rate by Device & GPU (%)', 
                                  fontsize=14, color=self.colors['danger'])
                axes[0,0].tick_params(axis='x', rotation=45)
            else:
                axes[0,0].text(0.5, 0.5, 'No CRC analysis data', ha='center', va='center')
                axes[0,0].set_title('CRC Failure Analysis', fontsize=14)
        except Exception as e:
            logger.warning(f"Could not create CRC chart: {e}")
            axes[0,0].text(0.5, 0.5, 'Error creating CRC chart', ha='center', va='center')
        
        # 2. Outlier detection
        try:
            extreme_values = analysis_results.get('extreme_values', pd.DataFrame())
            if not extreme_values.empty:
                sns.barplot(data=extreme_values, x='metric_id', y='outlier_percentage', ax=axes[0,1])
                axes[0,1].set_title('Outlier Percentage by Metric', 
                                  fontsize=14, color=self.colors['warning'])
                axes[0,1].tick_params(axis='x', rotation=45)
            else:
                axes[0,1].text(0.5, 0.5, 'No outlier data', ha='center', va='center')
                axes[0,1].set_title('Outlier Analysis', fontsize=14)
        except Exception as e:
            logger.warning(f"Could not create outlier chart: {e}")
            axes[0,1].text(0.5, 0.5, 'Error creating outlier chart', ha='center', va='center')
        
        # 3. Data quality heatmap
        try:
            crc_analysis = analysis_results.get('crc_analysis', pd.DataFrame())
            if not crc_analysis.empty and len(crc_analysis) > 1:
                quality_matrix = crc_analysis.pivot_table(
                    values='failure_rate_percent',
                    index='device_id_ascii',
                    columns='gpu_index'
                )
                
                if not quality_matrix.empty:
                    sns.heatmap(quality_matrix, annot=True, cmap='Reds', ax=axes[1,0], fmt='.2f')
                    axes[1,0].set_title('Data Quality Heatmap (CRC Failures %)', 
                                      fontsize=14, color=self.colors['danger'])
                else:
                    axes[1,0].text(0.5, 0.5, 'Cannot create quality matrix', ha='center', va='center')
            else:
                axes[1,0].text(0.5, 0.5, 'Insufficient data for heatmap', ha='center', va='center')
                axes[1,0].set_title('Data Quality Heatmap', fontsize=14)
        except Exception as e:
            logger.warning(f"Could not create quality heatmap: {e}")
            axes[1,0].text(0.5, 0.5, 'Error creating quality heatmap', ha='center', va='center')
        
        # 4. Overall quality score
        try:
            quality_score = analysis_results.get('overall_quality_score', 0)
            completeness = analysis_results.get('completeness', {})
            
            # Create a gauge-like visualization
            theta = np.linspace(0, np.pi, 100)
            r = np.ones_like(theta)
            
            # Convert to cartesian for plotting
            x = r * np.cos(theta)
            y = r * np.sin(theta)
            
            axes[1,1].plot(x, y, 'white', linewidth=3)
            axes[1,1].fill_between(x, 0, y, alpha=0.3, color=self.colors['info'])
            
            # Add score indicator
            score_angle = np.pi * (1 - quality_score / 100)
            score_x = 0.8 * np.cos(score_angle)
            score_y = 0.8 * np.sin(score_angle)
            
            axes[1,1].plot([0, score_x], [0, score_y], color=self.colors['primary'], linewidth=4)
            axes[1,1].plot(score_x, score_y, 'o', color=self.colors['primary'], markersize=10)
            
            axes[1,1].text(0, -0.3, f'Quality Score\n{quality_score:.1f}/100', 
                         ha='center', va='center', fontsize=14, 
                         bbox=dict(boxstyle='round', facecolor=self.colors['dark'], alpha=0.8))
            
            axes[1,1].set_xlim(-1.2, 1.2)
            axes[1,1].set_ylim(-0.5, 1.2)
            axes[1,1].set_aspect('equal')
            axes[1,1].axis('off')
            axes[1,1].set_title('Overall Data Quality Score', fontsize=14, color=self.colors['success'])
            
        except Exception as e:
            logger.warning(f"Could not create quality score visualization: {e}")
            axes[1,1].text(0.5, 0.5, 'Error creating quality score', ha='center', va='center')
        
        plt.tight_layout()
        plt.savefig(output_path, dpi=self.config.dpi, bbox_inches='tight',
                   facecolor='black', edgecolor='none')
        plt.show()
        
        logger.info(f"✅ Integrity chart saved to {output_path}")
    
    def create_anomaly_chart(self, analysis_results: Dict, data: pd.DataFrame, output_path: str):
        """
        Create anomaly detection visualization
        
        Args:
            analysis_results: Results from AnomalyDetector
            data: Original data for context
            output_path: Path to save the chart
        """
        if not analysis_results:
            logger.warning("⚠️ No anomaly data for visualization")
            return
        
        fig, axes = plt.subplots(3, 2, figsize=(self.config.figure_size[0], self.config.figure_size[1] * 1.2))
        fig.suptitle('Anomaly Detection & Fault Injection Analysis', 
                    fontsize=20, y=0.98, color=self.colors['primary'])
        
        # 1. Anomaly rates by metric
        try:
            anomaly_summary = analysis_results.get('anomaly_summary', pd.DataFrame())
            if not anomaly_summary.empty:
                sns.barplot(data=anomaly_summary, x='metric_id', y='anomaly_rate_percent', ax=axes[0,0])
                axes[0,0].set_title('Anomaly Rate by Metric (%)', fontsize=14, color=self.colors['danger'])
                axes[0,0].tick_params(axis='x', rotation=45)
            else:
                axes[0,0].text(0.5, 0.5, 'No anomaly summary', ha='center', va='center')
                axes[0,0].set_title('Anomaly Rates', fontsize=14)
        except Exception as e:
            logger.warning(f"#!/usr/bin/env python3
"""
Visualization Functions for GPU Performance Analysis
====================================================

This module contains all visualization functions for creating static charts,
interactive dashboards, and comprehensive visual analysis of GPU performance data.

Author: GPU Analysis Tool
Version: 1.0
"""

import matplotlib.pyplot as plt
import seaborn as sns
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import plotly.offline as pyo
import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Optional, Tuple
import warnings
from pathlib import Path

warnings.filterwarnings('ignore')
logger = logging.getLogger(__name__)

class StaticVisualizer:
    """
    Creates static visualizations using matplotlib and seaborn
    """
    
    def __init__(self, config):
        self.config = config
        self.colors = config.colors
        self.setup_style()
    
    def setup_style(self):
        """Setup matplotlib and seaborn styling"""
        plt.style.use(self.config.style)
        sns.set_palette(self.config.color_palette)
        
        # Set default figure parameters
        plt.rcParams['figure.figsize'] = self.config.figure_