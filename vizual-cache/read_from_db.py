import os
import sys
import pandas as pd
import json
import webbrowser
from pathlib import Path

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(BASE_DIR)

from src.utils.logging_config import setup_logging
logger = setup_logging()

from src.io.influx_writer import InfluxWriterLP


def create_advanced_html_viewer(df: pd.DataFrame):
    """
    יצירת ממשק HTML מתקדם עם Chart.js + פקדי תפעול מושלמים
    """
    if 'time' not in df.columns:
        logger.error("Column 'time' not found in DataFrame")
        return

    # המרה ל־datetime
    df['timestamp'] = pd.to_datetime(df['time'], unit='ns')
    df = df.sort_values('timestamp').reset_index(drop=True)

    if df.empty:
        logger.warning("DataFrame is empty")
        return

    logger.info(f"📊 Preparing data for visualization ({len(df):,} points)...")

    # הכנת הנתונים ל-JSON
    data = {
        'timestamps': df['timestamp'].dt.strftime('%Y-%m-%d %H:%M:%S.%f').tolist(),
        'l1_hits': df['l1_hits'].fillna(0).tolist() if 'l1_hits' in df.columns else [],
        'l1_misses': df['l1_misses'].fillna(0).tolist() if 'l1_misses' in df.columns else [],
        'l2_hits': df['l2_hits'].fillna(0).tolist() if 'l2_hits' in df.columns else [],
        'l2_misses': df['l2_misses'].fillna(0).tolist() if 'l2_misses' in df.columns else [],
    }

    # סטטיסטיקות
    stats = {
        'total_points': len(df),
        'time_range': f"{df['timestamp'].min()} to {df['timestamp'].max()}",
        'duration_seconds': (df['timestamp'].max() - df['timestamp'].min()).total_seconds(),
        'l1_hits_avg': float(df['l1_hits'].mean()) if 'l1_hits' in df.columns else 0,
        'l1_hits_max': float(df['l1_hits'].max()) if 'l1_hits' in df.columns else 0,
        'l1_misses_avg': float(df['l1_misses'].mean()) if 'l1_misses' in df.columns else 0,
        'l1_misses_max': float(df['l1_misses'].max()) if 'l1_misses' in df.columns else 0,
        'l2_hits_avg': float(df['l2_hits'].mean()) if 'l2_hits' in df.columns else 0,
        'l2_hits_max': float(df['l2_hits'].max()) if 'l2_hits' in df.columns else 0,
        'l2_misses_avg': float(df['l2_misses'].mean()) if 'l2_misses' in df.columns else 0,
        'l2_misses_max': float(df['l2_misses'].max()) if 'l2_misses' in df.columns else 0,
    }

    # יצירת HTML מתקדם
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>GPU Cache Telemetry Dashboard</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-zoom@2.0.1/dist/chartjs-plugin-zoom.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/hammerjs@2.0.8/hammer.min.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: #333;
            overflow-x: hidden;
        }}
        
        .container {{
            max-width: 1800px;
            margin: 0 auto;
            padding: 20px;
        }}
        
        .header {{
            background: rgba(255, 255, 255, 0.95);
            backdrop-filter: blur(10px);
            border-radius: 15px;
            padding: 25px;
            margin-bottom: 20px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
        }}
        
        .header h1 {{
            font-size: 2.5em;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 10px;
        }}
        
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-top: 20px;
        }}
        
        .stat-card {{
            background: linear-gradient(135deg, rgba(102, 126, 234, 0.1), rgba(118, 75, 162, 0.1));
            padding: 15px;
            border-radius: 10px;
            border: 1px solid rgba(102, 126, 234, 0.3);
        }}
        
        .stat-card h3 {{
            font-size: 0.9em;
            color: #666;
            margin-bottom: 5px;
        }}
        
        .stat-card p {{
            font-size: 1.3em;
            font-weight: bold;
            color: #667eea;
        }}
        
        .controls {{
            background: rgba(255, 255, 255, 0.95);
            backdrop-filter: blur(10px);
            border-radius: 15px;
            padding: 20px;
            margin-bottom: 20px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
        }}
        
        .controls h2 {{
            margin-bottom: 15px;
            color: #667eea;
        }}
        
        .button-group {{
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }}
        
        button {{
            padding: 12px 24px;
            border: none;
            border-radius: 8px;
            font-size: 1em;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s ease;
            box-shadow: 0 4px 15px rgba(0,0,0,0.1);
        }}
        
        button:hover {{
            transform: translateY(-2px);
            box-shadow: 0 6px 20px rgba(0,0,0,0.15);
        }}
        
        .btn-primary {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
        }}
        
        .btn-secondary {{
            background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
            color: white;
        }}
        
        .btn-success {{
            background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
            color: white;
        }}
        
        .btn-warning {{
            background: linear-gradient(135deg, #fa709a 0%, #fee140 100%);
            color: white;
        }}
        
        .chart-container {{
            background: rgba(255, 255, 255, 0.95);
            backdrop-filter: blur(10px);
            border-radius: 15px;
            padding: 25px;
            margin-bottom: 20px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
            position: relative;
        }}
        
        .chart-container h2 {{
            margin-bottom: 20px;
            color: #667eea;
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        
        canvas {{
            max-height: 400px;
        }}
        
        .icon {{
            font-size: 1.5em;
        }}
        
        .toggle-group {{
            display: flex;
            gap: 10px;
            margin-top: 15px;
        }}
        
        .toggle-btn {{
            padding: 8px 16px;
            border: 2px solid #667eea;
            background: white;
            color: #667eea;
            border-radius: 6px;
            font-size: 0.9em;
            cursor: pointer;
            transition: all 0.3s ease;
        }}
        
        .toggle-btn.active {{
            background: #667eea;
            color: white;
        }}
        
        .instructions {{
            background: rgba(255, 255, 255, 0.95);
            backdrop-filter: blur(10px);
            border-radius: 15px;
            padding: 20px;
            margin-top: 20px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
        }}
        
        .instructions h3 {{
            color: #667eea;
            margin-bottom: 10px;
        }}
        
        .instructions ul {{
            list-style: none;
            padding-right: 20px;
        }}
        
        .instructions li {{
            padding: 8px 0;
            border-bottom: 1px solid rgba(102, 126, 234, 0.1);
        }}
        
        .instructions li:before {{
            content: "✓ ";
            color: #667eea;
            font-weight: bold;
            margin-left: 10px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 GPU Cache Telemetry Dashboard</h1>
            <p>ניטור ביצועי Cache בזמן אמת עם פקדים מתקדמים</p>
            
            <div class="stats-grid">
                <div class="stat-card">
                    <h3>סך נקודות מידע</h3>
                    <p>{stats['total_points']:,}</p>
                </div>
                <div class="stat-card">
                    <h3>משך זמן</h3>
                    <p>{stats['duration_seconds']:.2f}s</p>
                </div>
                <div class="stat-card">
                    <h3>L1 Hits (ממוצע)</h3>
                    <p>{stats['l1_hits_avg']:,.0f}</p>
                </div>
                <div class="stat-card">
                    <h3>L1 Misses (ממוצע)</h3>
                    <p>{stats['l1_misses_avg']:,.0f}</p>
                </div>
                <div class="stat-card">
                    <h3>L2 Hits (ממוצע)</h3>
                    <p>{stats['l2_hits_avg']:,.0f}</p>
                </div>
                <div class="stat-card">
                    <h3>L2 Misses (ממוצע)</h3>
                    <p>{stats['l2_misses_avg']:,.0f}</p>
                </div>
            </div>
        </div>

        <div class="controls">
            <h2>🎮 פקדי תפעול</h2>
            <div class="button-group">
                <button class="btn-primary" onclick="resetZoom()">🔄 איפוס תצוגה</button>
                <button class="btn-secondary" onclick="zoomIn()">🔍 זום פנימה</button>
                <button class="btn-secondary" onclick="zoomOut()">🔍 זום החוצה</button>
                <button class="btn-success" onclick="panLeft()">⬅️ הזזה שמאלה</button>
                <button class="btn-success" onclick="panRight()">➡️ הזזזה ימינה</button>
                <button class="btn-warning" onclick="toggleAnimation()">⚡ אנימציה</button>
                <button class="btn-primary" onclick="downloadChart()">💾 שמירה</button>
            </div>
            
            <div class="toggle-group">
                <button class="toggle-btn active" onclick="toggleDataset(0, this)">L1 Hits</button>
                <button class="toggle-btn active" onclick="toggleDataset(1, this)">L1 Misses</button>
                <button class="toggle-btn active" onclick="toggleDataset(2, this)">L2 Hits</button>
                <button class="toggle-btn active" onclick="toggleDataset(3, this)">L2 Misses</button>
            </div>
        </div>

        <div class="chart-container">
            <h2><span class="icon">🔷</span> L1 Cache Performance</h2>
            <canvas id="l1Chart"></canvas>
        </div>

        <div class="chart-container">
            <h2><span class="icon">🔶</span> L2 Cache Performance</h2>
            <canvas id="l2Chart"></canvas>
        </div>

        <div class="instructions">
            <h3>🎯 הוראות שימוש</h3>
            <ul>
                <li>גלגל עכבר - זום פנימה/החוצה על הגרף</li>
                <li>גרירה עם העכבר - הזזת הגרף לצדדים</li>
                <li>לחיצה כפולה - איפוס תצוגה מהיר</li>
                <li>כפתורי הזום - שליטה מדויקת בהגדלה</li>
                <li>כפתורי ההזזה - תזוזה חלקה בגרף</li>
                <li>הסתרת נתונים - לחץ על הכפתורים למעלה</li>
                <li>Shift + גרירה - זום בתיבה על אזור ספציפי</li>
            </ul>
        </div>
    </div>

    <script>
        const rawData = {json.dumps(data)};
        
        const chartConfig = {{
            type: 'line',
            options: {{
                responsive: true,
                maintainAspectRatio: true,
                interaction: {{
                    mode: 'index',
                    intersect: false,
                }},
                plugins: {{
                    zoom: {{
                        zoom: {{
                            wheel: {{
                                enabled: true,
                                speed: 0.1
                            }},
                            pinch: {{
                                enabled: true
                            }},
                            mode: 'x',
                        }},
                        pan: {{
                            enabled: true,
                            mode: 'x',
                        }},
                        limits: {{
                            x: {{min: 'original', max: 'original'}}
                        }}
                    }},
                    legend: {{
                        display: true,
                        position: 'top',
                    }},
                    tooltip: {{
                        backgroundColor: 'rgba(0, 0, 0, 0.8)',
                        padding: 12,
                        titleColor: '#fff',
                        bodyColor: '#fff',
                        borderColor: '#667eea',
                        borderWidth: 2
                    }}
                }},
                scales: {{
                    x: {{
                        display: true,
                        title: {{
                            display: true,
                            text: 'Time'
                        }},
                        ticks: {{
                            maxTicksLimit: 20,
                            autoSkip: true
                        }}
                    }},
                    y: {{
                        display: true,
                        title: {{
                            display: true,
                            text: 'Events'
                        }}
                    }}
                }},
                animation: {{
                    duration: 750
                }}
            }}
        }};

        // L1 Chart
        const l1Chart = new Chart(document.getElementById('l1Chart'), {{
            ...chartConfig,
            data: {{
                labels: rawData.timestamps,
                datasets: [
                    {{
                        label: 'L1 Hits',
                        data: rawData.l1_hits,
                        borderColor: 'rgb(46, 134, 222)',
                        backgroundColor: 'rgba(46, 134, 222, 0.1)',
                        borderWidth: 2,
                        fill: true,
                        tension: 0.4,
                        pointRadius: 0,
                        pointHoverRadius: 5
                    }},
                    {{
                        label: 'L1 Misses',
                        data: rawData.l1_misses,
                        borderColor: 'rgb(255, 99, 72)',
                        backgroundColor: 'rgba(255, 99, 72, 0.1)',
                        borderWidth: 2,
                        fill: true,
                        tension: 0.4,
                        pointRadius: 0,
                        pointHoverRadius: 5
                    }}
                ]
            }}
        }});

        // L2 Chart
        const l2Chart = new Chart(document.getElementById('l2Chart'), {{
            ...chartConfig,
            data: {{
                labels: rawData.timestamps,
                datasets: [
                    {{
                        label: 'L2 Hits',
                        data: rawData.l2_hits,
                        borderColor: 'rgb(16, 172, 132)',
                        backgroundColor: 'rgba(16, 172, 132, 0.1)',
                        borderWidth: 2,
                        fill: true,
                        tension: 0.4,
                        pointRadius: 0,
                        pointHoverRadius: 5
                    }},
                    {{
                        label: 'L2 Misses',
                        data: rawData.l2_misses,
                        borderColor: 'rgb(238, 90, 111)',
                        backgroundColor: 'rgba(238, 90, 111, 0.1)',
                        borderWidth: 2,
                        fill: true,
                        tension: 0.4,
                        pointRadius: 0,
                        pointHoverRadius: 5
                    }}
                ]
            }}
        }});

        function resetZoom() {{
            l1Chart.resetZoom();
            l2Chart.resetZoom();
        }}

        function zoomIn() {{
            l1Chart.zoom(1.1);
            l2Chart.zoom(1.1);
        }}

        function zoomOut() {{
            l1Chart.zoom(0.9);
            l2Chart.zoom(0.9);
        }}

        function panLeft() {{
            l1Chart.pan({{x: -100}}, undefined, 'default');
            l2Chart.pan({{x: -100}}, undefined, 'default');
        }}

        function panRight() {{
            l1Chart.pan({{x: 100}}, undefined, 'default');
            l2Chart.pan({{x: 100}}, undefined, 'default');
        }}

        function toggleAnimation() {{
            const duration = l1Chart.options.animation.duration === 0 ? 750 : 0;
            l1Chart.options.animation.duration = duration;
            l2Chart.options.animation.duration = duration;
            alert(duration === 0 ? 'אנימציה כבויה' : 'אנימציה פעילה');
        }}

        function toggleDataset(index, btn) {{
            const chart = index < 2 ? l1Chart : l2Chart;
            const datasetIndex = index % 2;
            const isVisible = chart.isDatasetVisible(datasetIndex);
            
            if (isVisible) {{
                chart.hide(datasetIndex);
                btn.classList.remove('active');
            }} else {{
                chart.show(datasetIndex);
                btn.classList.add('active');
            }}
        }}

        function downloadChart() {{
            const link = document.createElement('a');
            link.download = 'l1_cache_chart.png';
            link.href = l1Chart.toBase64Image();
            link.click();
            
            setTimeout(() => {{
                link.download = 'l2_cache_chart.png';
                link.href = l2Chart.toBase64Image();
                link.click();
            }}, 500);
            
            alert('הגרפים נשמרו בהצלחה!');
        }}
    </script>
</body>
</html>"""

    # שמירה
    output_dir = Path(__file__).parent / "output"
    output_dir.mkdir(exist_ok=True)
    html_file = output_dir / "gpu_cache_dashboard.html"
    
    logger.info(f"💾 Saving dashboard to: {html_file}")
    
    with open(html_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    logger.info(f"✅ Dashboard saved successfully!")
    logger.info(f"🌐 Opening dashboard in browser...")
    
    webbrowser.open('file://' + str(html_file.resolve()))
    
    logger.info(f"\n{'='*70}")
    logger.info(f"📊 STATISTICS")
    logger.info(f"{'='*70}")
    logger.info(f"📈 Total data points: {stats['total_points']:,}")
    logger.info(f"⏱️  Duration: {stats['duration_seconds']:.2f} seconds")
    logger.info(f"🔷 L1 Hits: avg={stats['l1_hits_avg']:,.0f}, max={stats['l1_hits_max']:,.0f}")
    logger.info(f"🔷 L1 Misses: avg={stats['l1_misses_avg']:,.0f}, max={stats['l1_misses_max']:,.0f}")
    logger.info(f"🔶 L2 Hits: avg={stats['l2_hits_avg']:,.0f}, max={stats['l2_hits_max']:,.0f}")
    logger.info(f"🔶 L2 Misses: avg={stats['l2_misses_avg']:,.0f}, max={stats['l2_misses_max']:,.0f}")
    logger.info(f"{'='*70}")
    logger.info(f"📁 File: {html_file.resolve()}")
    logger.info(f"{'='*70}\n")


if __name__ == "__main__":
    try:
        logger.info("="*70)
        logger.info("🚀 GPU Cache Telemetry Advanced Dashboard")
        logger.info("="*70)
        
        query = 'SELECT * FROM "gpu_cache_telemetry_v1" ORDER BY time'
        db = InfluxWriterLP()
        
        logger.info("📡 Querying InfluxDB...")
        result_df = db.db.query(query).to_pandas()

        if isinstance(result_df, pd.DataFrame) and not result_df.empty:
            logger.info(f"✅ Retrieved {len(result_df):,} records")
            
            for col in ['seq_no', 'l1_hits', 'l1_misses', 'l2_hits', 'l2_misses']:
                if col in result_df.columns:
                    result_df[col] = pd.to_numeric(result_df[col], errors='coerce')

            create_advanced_html_viewer(result_df)
            
            logger.info("✨ Dashboard Complete!")
        else:
            logger.warning("⚠️  No data returned from InfluxDB.")

    except Exception as e:
        logger.error(f"❌ Error: {e}", exc_info=True)