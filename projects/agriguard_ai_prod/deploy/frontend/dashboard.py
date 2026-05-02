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
            max_zoom=20, # Stabilized for GEE tiles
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
            zindex=1,
            show=show
        ).add_to(self.map)
        print(f"✓ Added image overlay: {name}")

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
    
    def add_legend(self):
        """Add color legend to map"""
        legend_html = '''
        <div style="position: fixed; 
            bottom: 50px; right: 50px; width: 220px; height: 200px; 
            background-color: white; border:2px solid grey; z-index:9999; 
            font-size:14px; padding: 10px">
            
            <p style="margin: 0 0 10px 0;"><strong>Crop Stress Legend</strong></p>
            
            <p style="margin: 5px 0;"><i style="background: green; width: 18px; height: 18px; 
                float: left; margin-right: 8px; border-radius: 2px;"></i>Healthy (NDVI > 0.7)</p>
            
            <p style="margin: 5px 0;"><i style="background: yellow; width: 18px; height: 18px; 
                float: left; margin-right: 8px; border-radius: 2px;"></i>Mild Stress (NDVI 0.4-0.7)</p>
            
            <p style="margin: 5px 0;"><i style="background: red; width: 18px; height: 18px; 
                float: left; margin-right: 8px; border-radius: 2px;"></i>Critical (NDVI < 0.4)</p>
            
            <hr style="margin: 10px 0;">
            
            <p style="margin: 5px 0; font-size: 12px; color: #666;">
                Generated: ''' + datetime.now().strftime("%Y-%m-%d %H:%M") + '''
            </p>
        </div>
        '''
        self.map.get_root().html.add_child(folium.Element(legend_html))
    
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
    
    def save_map(self, file_path='stress_map.html'):
        """
        Save map to HTML file
        
        Args:
            file_path: Output file path
        """
        self.add_legend()
        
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
