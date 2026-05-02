"""
Frontend Visualization Dashboard
Interactive mapping interface for crop stress visualization
"""

import folium
from folium import plugins
import geemap
import pandas as pd
import numpy as np
from datetime import datetime
import sys

sys.path.insert(0, '../config')
from config import VIS_PARAMS, STRESS_LABELS


class StressDashboard:
    """Interactive dashboard for crop stress visualization"""
    
    def __init__(self, center_lat=21.5, center_lon=81.6, zoom_start=8):
        """
        Initialize dashboard
        
        Args:
            center_lat: Center latitude (default: Chhattisgarh)
            center_lon: Center longitude
            zoom_start: Initial zoom level
        """
        self.map = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=zoom_start,
            max_zoom=24, # Deep-zoom enabled for 10cm analysis
            tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            attr='Esri'
        )
        
        # Removed early LayerControl addition
        
        # Add draw control for selecting areas
        self.draw = plugins.Draw()
        self.map.add_child(self.draw)
    
    def add_stress_layer(self, tile_url, name="Stress Map", show=True):
        """
        Add Earth Engine tile layer to map
        """
        folium.TileLayer(
            tiles=tile_url,
            attr='Google Earth Engine',
            name=name,
            overlay=True,
            control=True,
            show=show
        ).add_to(self.map)
        
        print(f"✓ Added stress layer: {name}")

    def add_image_overlay(self, image_path, bounds, name="High-Res Layer", show=True):
        """
        Add a local high-resolution image overlay to map
        """
        folium.raster_layers.ImageOverlay(
            image=image_path,
            bounds=bounds,
            opacity=0.8,
            name=name,
            interactive=True,
            cross_origin=False,
            zindex=10, # High z-index to overlay GEE tiles
            show=show
        ).add_to(self.map)
        print(f"✓ Added image overlay: {name}")

    def add_detail_stack(self, layer_paths, bounds):
        """
        Add multiple filtered detail layers as a stack with checkboxes
        """
        layer_config = [
            ('texture', '🔍 Micro-Texture Analysis (10cm)', False),
            ('sharpened', '🎯 Edge-Sharpened NDVI (10cm)', True),
            ('raw', '📡 Raw Upscaled NDVI (10cm)', False)
        ]
        
        for key, label, show in layer_config:
            if key in layer_paths:
                self.add_image_overlay(
                    layer_paths[key], 
                    bounds, 
                    name=label, 
                    show=show
                )
        print(f"✓ Detail stack added with {len(layer_paths)} layers")

    def add_prescription_grid(self, grid_geojson, name="Prescription Grid (Rows/Cols)"):
        """
        Add the vector grid with row/column data to the map
        """
        def style_fn(feature):
            ndvi = feature['properties'].get('NDVI', 0)
            # Industry coloring: Red < 0.4 (Dead), Yellow < 0.7 (Stressed), Green > 0.7 (Healthy)
            color = '#d73027' if ndvi < 0.4 else '#fee08b' if ndvi < 0.7 else '#1a9850'
            return {
                'fillColor': color,
                'color': 'white',
                'weight': 0.5,
                'fillOpacity': 0.5
            }

        folium.GeoJson(
            grid_geojson,
            name=name,
            style_function=style_fn,
            tooltip=folium.GeoJsonTooltip(
                fields=['NDVI', 'NDWI'], 
                aliases=['Health Index:', 'Moisture Index:'],
                localize=True
            )
        ).add_to(self.map)
        print(f"✓ Added prescription grid layer")

    def add_marker(self, location, popup, icon='info-sign', color='blue'):
        """Add a marker to the map"""
        folium.Marker(
            location=location,
            popup=popup,
            icon=folium.Icon(icon=icon, color=color, prefix='fa')
        ).add_to(self.map)
    
    def add_legend(self, risk_data=None):
        """
        Add a premium multi-source intelligence legend to the map.
        
        Args:
            risk_data: Optional dict containing risk scores for the summary box
        """
        # Define color schemes for different indices
        legend_html = f'''
        <div id="agri-legend" style="position: fixed; 
            bottom: 30px; right: 30px; width: 280px; max-height: 80vh;
            background-color: rgba(255, 255, 255, 0.95); 
            backdrop-filter: blur(5px);
            border: 1px solid #ccc; border-radius: 12px;
            box-shadow: 0 8px 32px rgba(0,0,0,0.15);
            z-index: 9999; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; 
            padding: 15px; overflow-y: auto;">
            
            <div style="display: flex; align-items: center; margin-bottom: 12px; border-bottom: 2px solid #2E7D32; padding-bottom: 8px;">
                <div style="background: #2E7D32; width: 12px; height: 12px; border-radius: 50%; margin-right: 8px;"></div>
                <strong style="font-size: 16px; color: #1B5E20;">Intelligence Legend</strong>
            </div>

            <!-- Vegetation Health (NDVI) -->
            <div style="margin-bottom: 15px;">
                <p style="margin: 0 0 8px 0; font-weight: 600; font-size: 13px; color: #333;">Vegetation Health (NDVI)</p>
                <div style="display: flex; align-items: center; margin-bottom: 4px;">
                    <i style="background: #1a9850; width: 20px; height: 12px; float: left; margin-right: 8px; border-radius: 2px;"></i>
                    <span style="font-size: 12px;">Optimal ( > 0.7)</span>
                </div>
                <div style="display: flex; align-items: center; margin-bottom: 4px;">
                    <i style="background: #fee08b; width: 20px; height: 12px; float: left; margin-right: 8px; border-radius: 2px;"></i>
                    <span style="font-size: 12px;">Moderate (0.4 - 0.7)</span>
                </div>
                <div style="display: flex; align-items: center; margin-bottom: 4px;">
                    <i style="background: #d73027; width: 20px; height: 12px; float: left; margin-right: 8px; border-radius: 2px;"></i>
                    <span style="font-size: 12px;">Critical ( < 0.4)</span>
                </div>
            </div>

            <!-- Disease Risk Heatmap -->
            <div style="margin-bottom: 15px;">
                <p style="margin: 0 0 8px 0; font-weight: 600; font-size: 13px; color: #333;">Disease Risk Score</p>
                <div style="height: 10px; width: 100%; background: linear-gradient(to right, green, yellow, orange, red, darkred); border-radius: 5px; margin-bottom: 5px;"></div>
                <div style="display: flex; justify-content: space-between; font-size: 10px; color: #666;">
                    <span>Low (0)</span>
                    <span>Extreme (100)</span>
                </div>
            </div>

            <!-- Radar / SAR Intensity -->
            <div style="margin-bottom: 15px;">
                <p style="margin: 0 0 8px 0; font-weight: 600; font-size: 13px; color: #333;">SAR Radar Intensity</p>
                <div style="height: 10px; width: 100%; background: linear-gradient(to right, black, #444, #888, white); border-radius: 5px; margin-bottom: 5px;"></div>
                <div style="display: flex; justify-content: space-between; font-size: 10px; color: #666;">
                    <span>-25 dB (Smooth)</span>
                    <span>0 dB (Rough)</span>
                </div>
            </div>

            <!-- LST Temperature -->
            <div style="margin-bottom: 15px;">
                <p style="margin: 0 0 8px 0; font-weight: 600; font-size: 13px; color: #333;">Surface Temp (°C)</p>
                <div style="height: 10px; width: 100%; background: linear-gradient(to right, blue, cyan, yellow, orange, red); border-radius: 5px; margin-bottom: 5px;"></div>
                <div style="display: flex; justify-content: space-between; font-size: 10px; color: #666;">
                    <span>15°C</span>
                    <span>45°C</span>
                </div>
            </div>

            <hr style="margin: 10px 0; border: none; border-top: 1px solid #eee;">
            
            <p style="margin: 5px 0; font-size: 11px; color: #888; text-align: center;">
                Multi-Sensor Fusion Engine v2.0.0<br>
                Updated: {datetime.now().strftime("%Y-%m-%d %H:%M")}
            </p>
        </div>
        '''
        
        # Add risk summary box if data is provided
        if risk_data:
            score = risk_data.get('composite_risk_score', 0)
            zone = risk_data.get('risk_zone', 'Unknown').upper()
            color = '#2E7D32' if zone == 'LOW' else '#F9A825' if zone == 'MODERATE' else '#C62828'
            
            summary_html = f'''
            <div id="risk-summary" style="position: fixed; 
                top: 30px; right: 30px; width: 250px;
                background-color: rgba(255, 255, 255, 0.95); 
                backdrop-filter: blur(5px);
                border: 2px solid {color}; border-radius: 12px;
                box-shadow: 0 8px 32px rgba(0,0,0,0.15);
                z-index: 9999; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; 
                padding: 15px;">
                
                <div style="text-align: center; margin-bottom: 10px;">
                    <span style="font-size: 12px; text-transform: uppercase; letter-spacing: 1px; color: #666;">Disease Risk Level</span>
                    <h2 style="margin: 5px 0; color: {color}; font-size: 24px;">{zone}</h2>
                </div>
                
                <div style="background: #f5f5f5; border-radius: 8px; padding: 10px; text-align: center;">
                    <div style="font-size: 32px; font-weight: bold; color: #333;">{score}<span style="font-size: 14px; color: #888;">/100</span></div>
                    <div style="font-size: 12px; color: #666;">Composite Risk Index</div>
                </div>
                
                <div style="margin-top: 12px; font-size: 12px;">
                    <div style="display: flex; justify-content: space-between; margin-bottom: 4px;">
                        <span>Dominant:</span>
                        <span style="font-weight: 600;">{risk_data.get('dominant_risk_type', 'N/A').replace('_', ' ').title()}</span>
                    </div>
                </div>
            </div>
            '''
            self.map.get_root().html.add_child(folium.Element(summary_html))

        self.map.get_root().html.add_child(folium.Element(legend_html))
    
    def add_statistics_hud(self, stats):
        """
        Add a glassmorphism-style Statistics HUD to the top of the dashboard.
        """
        ndvi = stats.get('NDVI', 0)
        ndwi = stats.get('NDWI', 0)
        sar = stats.get('VV', -15.0)
        
        hud_html = f'''
        <div id="agri-hud" style="position: fixed; 
            top: 20px; left: 50%; transform: translateX(-50%);
            width: 70%; max-width: 900px;
            background-color: rgba(25, 25, 25, 0.8); 
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 16px;
            box-shadow: 0 12px 40px rgba(0,0,0,0.4);
            z-index: 10000; font-family: 'Segoe UI', sans-serif; 
            padding: 10px 25px; display: flex; justify-content: space-between; align-items: center;
            color: white;">
            
            <div style="display: flex; align-items: center;">
                <div style="font-size: 10px; color: #888; text-transform: uppercase; margin-right: 15px;">System<br><b style="color: #4CAF50;">Active</b></div>
                <div style="height: 30px; width: 1px; background: rgba(255,255,255,0.1); margin-right: 15px;"></div>
            </div>

            <div style="text-align: center;">
                <div style="font-size: 10px; color: #aaa; text-transform: uppercase;">NDVI Health</div>
                <div style="font-size: 18px; font-weight: 600; color: {'#4CAF50' if ndvi > 0.6 else '#FFC107' if ndvi > 0.4 else '#F44336'};">{ndvi:.3f}</div>
            </div>

            <div style="text-align: center;">
                <div style="font-size: 10px; color: #aaa; text-transform: uppercase;">Moisture (NDWI)</div>
                <div style="font-size: 18px; font-weight: 600; color: #03A9F4;">{ndwi:.3f}</div>
            </div>

            <div style="text-align: center;">
                <div style="font-size: 10px; color: #aaa; text-transform: uppercase;">SAR Radar</div>
                <div style="font-size: 18px; font-weight: 600;">{sar:.1f} <span style="font-size: 10px; color: #888;">dB</span></div>
            </div>

            <div style="text-align: center;">
                <div style="font-size: 10px; color: #aaa; text-transform: uppercase;">Resolution</div>
                <div style="font-size: 18px; font-weight: 600; color: #E91E63;">0.1 <span style="font-size: 10px;">m</span></div>
            </div>

            <div style="display: flex; align-items: center;">
                <div style="height: 30px; width: 1px; background: rgba(255,255,255,0.1); margin-left: 15px;"></div>
                <div style="margin-left: 15px; text-align: right;">
                    <div style="font-size: 10px; color: #888; text-transform: uppercase;">Scan Mode</div>
                    <div style="font-size: 12px; color: #fff; font-weight: 600;">Multi-Sensor Fusion</div>
                </div>
            </div>
        </div>
        '''
        self.map.get_root().html.add_child(folium.Element(hud_html))

    def add_district_boundary(self, geojson_data, name="District Boundary"):
        """Add district boundary from GeoJSON"""
        folium.GeoJson(
            geojson_data,
            name=name,
            style_function=lambda x: {
                'fillColor': 'blue',
                'fillOpacity': 0.15,
                'color': 'blue',
                'weight': 3,
                'dashArray': '5, 5'
            }
        ).add_to(self.map)
        
        print(f"✓ Added boundary layer: {name}")
    
    def add_farm_markers(self, farms_data):
        """
        Add farm locations as markers
        
        Args:
            farms_data: List of dicts with 'name', 'lat', 'lon', 'stress_level'
        """
        for farm in farms_data:
            stress = farm.get('stress_level', 'Unknown')
            
            # Determine color based on stress level
            if stress == 'Healthy':
                color = 'green'
                icon = 'smile'
            elif stress == 'Mild Stress':
                color = 'orange'
                icon = 'exclamation'
            else:
                color = 'red'
                icon = 'frown'
            
            # Create popup
            popup_text = f"""
            <div style="font-family: Arial; width: 200px;">
                <h4 style="margin: 0 0 10px 0;">{farm['name']}</h4>
                <table style="width: 100%;">
                    <tr><td><b>Stress Level:</b></td><td>{stress}</td></tr>
                    <tr><td><b>NDVI:</b></td><td>{farm.get('ndvi', 'N/A'):.3f}</td></tr>
                    <tr><td><b>NDRE:</b></td><td>{farm.get('ndre', 'N/A'):.3f}</td></tr>
                    <tr><td><b>Area:</b></td><td>{farm.get('area', 'N/A')} acres</td></tr>
                </table>
            </div>
            """
            
            folium.Marker(
                location=[farm['lat'], farm['lon']],
                popup=folium.Popup(popup_text, max_width=300),
                icon=folium.Icon(color=color, icon=icon),
                tooltip=farm['name']
            ).add_to(self.map)
        
        print(f"✓ Added {len(farms_data)} farm markers")
    
    def add_heatmap(self, coordinates_data):
        """
        Add heatmap layer
        
        Args:
            coordinates_data: List of [lat, lon, intensity] values
        """
        plugins.HeatMap(
            coordinates_data,
            name='Stress Heatmap',
            overlay=True,
            control=True,
            radius=15,
            blur=25
        ).add_to(self.map)
        
        print(f"✓ Added heatmap layer")
    
    def add_measurement_tool(self):
        """Add measurement tool to map"""
        plugins.MeasureControl(
            primary_length_unit='kilometers',
            secondary_length_unit='miles'
        ).add_to(self.map)
    
    def add_fullscreen(self):
        """Add fullscreen button"""
        plugins.Fullscreen().add_to(self.map)
    
    def save_map(self, file_path='stress_map.html', risk_data=None):
        """
        Save map to HTML file
        
        Args:
            file_path: Output file path
            risk_data: Optional risk analysis dict
        """
        self.add_legend(risk_data)
        
        # Add layer control right before saving so it captures all layers
        folium.LayerControl(collapsed=False).add_to(self.map)
        
        self.map.save(file_path)
        print(f"✓ Map saved to {file_path}")
        return file_path
    
    def get_html(self):
        """Get map HTML as string"""
        return self.map._repr_html_()


class GeemapDashboard:
    """Advanced dashboard using Geemap for EE integration"""
    
    def __init__(self, center=[21.5, 81.6], zoom=8):
        """Initialize Geemap dashboard"""
        self.map = geemap.Map(center=center, zoom=zoom)
    
    def add_ee_layer(self, ee_image, vis_params, name):
        """
        Add Earth Engine layer
        
        Args:
            ee_image: ee.Image object
            vis_params: Visualization parameters
            name: Layer name
        """
        self.map.addLayer(ee_image, vis_params, name)
        print(f"✓ Added Earth Engine layer: {name}")
    
    def add_basemaps(self):
        """Add multiple basemap options"""
        self.map.add_basemap('SATELLITE')
        self.map.add_basemap('OpenTopoMap')
        self.map.add_basemap('Stamen Terrain')
    
    def save_map(self, file_path='geemap_dashboard.html'):
        """Save Geemap to HTML"""
        self.map.save(file_path)
        print(f"✓ Geemap saved to {file_path}")
        return file_path


class ReportGenerator:
    """Generate HTML reports from analysis data"""
    
    @staticmethod
    def generate_farm_report(farm_data):
        """
        Generate farm-level stress report
        
        Args:
            farm_data: Dictionary with farm information
            
        Returns:
            HTML string
        """
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Farm Stress Report - {farm_data['name']}</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }}
                .header {{ background-color: #2c3e50; color: white; padding: 20px; border-radius: 5px; }}
                .section {{ background-color: white; padding: 20px; margin: 20px 0; border-radius: 5px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); }}
                .metric {{ display: inline-block; width: 23%; margin: 1%; padding: 15px; background-color: #ecf0f1; border-radius: 5px; text-align: center; }}
                .metric-value {{ font-size: 28px; font-weight: bold; margin: 10px 0; }}
                .metric-label {{ font-size: 12px; color: #666; }}
                .status-healthy {{ color: #27ae60; }}
                .status-mild {{ color: #f39c12; }}
                .status-critical {{ color: #e74c3c; }}
                table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
                th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }}
                th {{ background-color: #34495e; color: white; }}
                .chart-container {{ margin: 20px 0; }}
                .recommendation {{ background-color: #e8f4f8; padding: 15px; border-left: 4px solid #3498db; margin: 15px 0; border-radius: 3px; }}
                footer {{ text-align: center; font-size: 12px; color: #666; margin-top: 30px; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>{farm_data['name']}</h1>
                <p>Crop Stress Analysis Report</p>
                <p>Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
            </div>
            
            <div class="section">
                <h2>Farm Overview</h2>
                <div class="metric">
                    <div class="metric-label">Area</div>
                    <div class="metric-value">{farm_data.get('area', 'N/A')} acres</div>
                </div>
                <div class="metric">
                    <div class="metric-label">Crop Type</div>
                    <div class="metric-value">{farm_data.get('crop_type', 'N/A')}</div>
                </div>
                <div class="metric">
                    <div class="metric-label">Location</div>
                    <div class="metric-value">{farm_data.get('district', 'N/A')}</div>
                </div>
            </div>
            
            <div class="section">
                <h2>Stress Assessment</h2>
                <div class="metric">
                    <div class="metric-label">Current Status</div>
                    <div class="metric-value status-{farm_data.get('stress_level', 'unknown').lower().replace(' ', '-')}">{farm_data.get('stress_level', 'Unknown')}</div>
                </div>
                <div class="metric">
                    <div class="metric-label">NDVI</div>
                    <div class="metric-value">{farm_data.get('ndvi', 0):.3f}</div>
                </div>
                <div class="metric">
                    <div class="metric-label">NDRE</div>
                    <div class="metric-value">{farm_data.get('ndre', 0):.3f}</div>
                </div>
                <div class="metric">
                    <div class="metric-label">Confidence</div>
                    <div class="metric-value">{farm_data.get('confidence', 0)*100:.1f}%</div>
                </div>
            </div>
            
            <div class="section">
                <h2>Spectral Index Details</h2>
                <table>
                    <tr>
                        <th>Index</th>
                        <th>Value</th>
                        <th>Status</th>
                        <th>Interpretation</th>
                    </tr>
                    <tr>
                        <td>NDVI (Vegetation Index)</td>
                        <td>{farm_data.get('ndvi', 'N/A'):.4f}</td>
                        <td>{'✓ Good' if farm_data.get('ndvi', 0) > 0.6 else '⚠ Low' if farm_data.get('ndvi', 0) > 0.4 else '✗ Critical'}</td>
                        <td>Measures overall vegetation health and vigor</td>
                    </tr>
                    <tr>
                        <td>NDRE (Red-Edge Index)</td>
                        <td>{farm_data.get('ndre', 'N/A'):.4f}</td>
                        <td>{'✓ Good' if farm_data.get('ndre', 0) > 0.4 else '⚠ Low' if farm_data.get('ndre', 0) > 0.3 else '✗ Critical'}</td>
                        <td>Sensitive to early stress detection and nitrogen content</td>
                    </tr>
                    <tr>
                        <td>NDWI (Water Index)</td>
                        <td>{farm_data.get('ndwi', 'N/A'):.4f}</td>
                        <td>{'✓ Good' if farm_data.get('ndwi', 0) > 0.3 else '⚠ Low'}</td>
                        <td>Indicates moisture content and water stress</td>
                    </tr>
                </table>
            </div>
            
            <div class="section">
                <h2>Recommendations</h2>
                <div class="recommendation">
                    <strong>Analysis:</strong> Based on satellite imagery analysis for the period {farm_data.get('start_date', 'N/A')} to {farm_data.get('end_date', 'N/A')}, the farm shows {farm_data.get('stress_level', 'unknown')} stress levels.
                </div>
                <div class="recommendation">
                    <strong>Action Items:</strong>
                    <ul>
                        <li>Monitor soil moisture levels regularly</li>
                        <li>Conduct on-ground verification of satellite observations</li>
                        <li>Consider supplementary irrigation if moisture stress is confirmed</li>
                        <li>Check for pest and disease infestations</li>
                        <li>Adjust fertilizer application if needed</li>
                    </ul>
                </div>
            </div>
            
            <footer>
                <p>This report is generated by the Crop Stress Detection System using satellite imagery analysis.</p>
                <p>For accuracy, always verify results with on-ground observations.</p>
            </footer>
        </body>
        </html>
        """
        return html
    
    @staticmethod
    def save_farm_report(farm_data, file_path='farm_report.html'):
        """Save farm report to file"""
        html = ReportGenerator.generate_farm_report(farm_data)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(html)
        print(f"✓ Farm report saved to {file_path}")
        return file_path


if __name__ == "__main__":
    # Example usage
    print("Initializing dashboard...")
    
    # Create dashboard
    dashboard = StressDashboard()
    
    # Add sample farm markers
    sample_farms = [
        {
            'name': 'Farm Alpha',
            'lat': 21.51,
            'lon': 81.62,
            'stress_level': 'Healthy',
            'ndvi': 0.75,
            'ndre': 0.55,
            'area': 50
        },
        {
            'name': 'Farm Beta',
            'lat': 21.50,
            'lon': 81.64,
            'stress_level': 'Mild Stress',
            'ndvi': 0.55,
            'ndre': 0.35,
            'area': 40
        },
        {
            'name': 'Farm Gamma',
            'lat': 21.52,
            'lon': 81.60,
            'stress_level': 'Critical Stress',
            'ndvi': 0.35,
            'ndre': 0.25,
            'area': 30
        }
    ]
    
    dashboard.add_farm_markers(sample_farms)
    dashboard.add_measurement_tool()
    dashboard.add_fullscreen()
    dashboard.save_map()
    
    # Generate sample report
    farm_report_data = {
        'name': 'Farm Alpha',
        'area': 50,
        'crop_type': 'Rice',
        'district': 'Raipur',
        'stress_level': 'Healthy',
        'ndvi': 0.75,
        'ndre': 0.55,
        'ndwi': 0.35,
        'confidence': 0.92,
        'start_date': '2023-10-01',
        'end_date': '2023-10-31'
    }
    
    ReportGenerator.save_farm_report(farm_report_data)
