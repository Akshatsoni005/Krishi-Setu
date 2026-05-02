"""
Utility functions for the Crop Stress Detection System
"""

import os
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys

sys.path.insert(0, '../config')
from config import STRESS_LABELS


class DataHandler:
    """Handle data loading, saving, and transformation"""
    
    @staticmethod
    def save_dataframe_to_csv(df, file_path):
        """Save DataFrame to CSV"""
        df.to_csv(file_path, index=False)
        print(f"✓ Data saved to {file_path}")
    
    @staticmethod
    def load_dataframe_from_csv(file_path):
        """Load DataFrame from CSV"""
        df = pd.read_csv(file_path)
        print(f"✓ Loaded {len(df)} rows from {file_path}")
        return df
    
    @staticmethod
    def save_to_geojson(data, file_path):
        """Save data to GeoJSON format"""
        with open(file_path, 'w') as f:
            json.dump(data, f, indent=2)
        print(f"✓ GeoJSON saved to {file_path}")
    
    @staticmethod
    def load_geojson(file_path):
        """Load GeoJSON data"""
        with open(file_path, 'r') as f:
            data = json.load(f)
        print(f"✓ GeoJSON loaded from {file_path}")
        return data
    
    @staticmethod
    def normalize_indices(df, columns):
        """Normalize spectral indices to 0-1 range"""
        normalized_df = df.copy()
        for col in columns:
            if col in normalized_df.columns:
                min_val = normalized_df[col].min()
                max_val = normalized_df[col].max()
                if max_val - min_val != 0:
                    normalized_df[col] = (normalized_df[col] - min_val) / (max_val - min_val)
        return normalized_df


class DateTimeHelper:
    """Handle date and time operations"""
    
    @staticmethod
    def get_growing_season(region='india'):
        """Get typical growing season dates for region"""
        seasons = {
            'india': {
                'kharif': ('2023-06-01', '2023-10-31'),  # Monsoon crop
                'rabi': ('2023-10-01', '2024-03-31'),    # Winter crop
                'summer': ('2024-03-01', '2024-05-31')   # Summer crop
            }
        }
        return seasons.get(region, seasons['india'])
    
    @staticmethod
    def get_date_range(days_back=30):
        """Get date range for last N days"""
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days_back)
        return start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d")
    
    @staticmethod
    def get_monthly_range(year, month):
        """Get start and end dates for a specific month"""
        from calendar import monthrange
        start = f"{year}-{month:02d}-01"
        _, last_day = monthrange(year, month)
        end = f"{year}-{month:02d}-{last_day}"
        return start, end


class ValidationHelper:
    """Input validation utilities"""
    
    @staticmethod
    def validate_coordinates(lat, lon):
        """Validate latitude and longitude"""
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return True
        return False
    
    @staticmethod
    def validate_date(date_string):
        """Validate date format YYYY-MM-DD"""
        try:
            datetime.strptime(date_string, "%Y-%m-%d")
            return True
        except ValueError:
            return False
    
    @staticmethod
    def validate_indices(ndvi, ndre, ndwi, ndmi):
        """Validate spectral index values"""
        indices = [ndvi, ndre, ndwi, ndmi]
        # Most indices are between -1 and 1
        return all(-1 <= idx <= 1 for idx in indices)


class ReportBuilder:
    """Build structured reports"""
    
    @staticmethod
    def create_summary(analysis_results):
        """Create summary report"""
        summary = {
            'generated_at': datetime.now().isoformat(),
            'total_farms': len(analysis_results),
            'farms_healthy': sum(1 for r in analysis_results if r['stress_level'] == 'Healthy'),
            'farms_mild_stress': sum(1 for r in analysis_results if r['stress_level'] == 'Mild Stress'),
            'farms_critical_stress': sum(1 for r in analysis_results if r['stress_level'] == 'Critical Stress'),
            'average_ndvi': np.mean([r['ndvi'] for r in analysis_results]),
            'average_ndre': np.mean([r['ndre'] for r in analysis_results]),
        }
        return summary
    
    @staticmethod
    def export_to_excel(data_dict, file_path):
        """Export multiple DataFrames to Excel"""
        try:
            with pd.ExcelWriter(file_path) as writer:
                for sheet_name, df in data_dict.items():
                    df.to_excel(writer, sheet_name=sheet_name, index=False)
            print(f"✓ Excel file created: {file_path}")
        except Exception as e:
            print(f"✗ Error creating Excel file: {e}")


class LoggingHelper:
    """Logging utilities"""
    
    def __init__(self, log_file='system.log'):
        self.log_file = log_file
    
    def log_event(self, level, message):
        """Log event to file"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_message = f"[{timestamp}] [{level}] {message}"
        
        with open(self.log_file, 'a') as f:
            f.write(log_message + '\n')
        
        print(log_message)
    
    def log_info(self, message):
        self.log_event("INFO", message)
    
    def log_error(self, message):
        self.log_event("ERROR", message)
    
    def log_warning(self, message):
        self.log_event("WARNING", message)


class PerformanceMonitor:
    """Monitor system performance"""
    
    def __init__(self):
        self.start_time = None
        self.metrics = {}
    
    def start_timer(self):
        """Start performance timer"""
        self.start_time = datetime.now()
    
    def end_timer(self, operation_name):
        """End timer and record duration"""
        if self.start_time:
            duration = (datetime.now() - self.start_time).total_seconds()
            self.metrics[operation_name] = duration
            print(f"✓ {operation_name}: {duration:.2f}s")
            return duration
        return None
    
    def get_report(self):
        """Get performance report"""
        total_time = sum(self.metrics.values())
        report = {
            'total_time': total_time,
            'operations': self.metrics,
            'generated_at': datetime.now().isoformat()
        }
        return report


if __name__ == "__main__":
    print("Testing utility functions...\n")
    
    # Test DateTimeHelper
    print("1. Date/Time Functions:")
    start, end = DateTimeHelper.get_date_range(30)
    print(f"   Last 30 days: {start} to {end}")
    
    # Test ValidationHelper
    print("\n2. Validation Functions:")
    print(f"   Valid coordinates (21.5, 81.6): {ValidationHelper.validate_coordinates(21.5, 81.6)}")
    print(f"   Valid date (2023-10-01): {ValidationHelper.validate_date('2023-10-01')}")
    
    # Test PerformanceMonitor
    print("\n3. Performance Monitoring:")
    monitor = PerformanceMonitor()
    monitor.start_timer()
    import time
    time.sleep(0.1)
    monitor.end_timer("sample_operation")
    print(f"   Metrics: {monitor.get_report()}")
