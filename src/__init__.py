"""
Crop Stress Detection System - Core Package
"""

__version__ = "2.0.0"
__author__ = "Agricultural Technology Team"

from .earth_engine_manager import EarthEngineManager, generate_stress_map
from .ml_classifier import CropStressClassifier, TrainingDataGenerator
from .alert_system import AlertSystem
from .utils import DataHandler, DateTimeHelper, ValidationHelper
from .multi_satellite_manager import Sentinel1Manager, LandsatManager, MODISManager, WeatherDataManager
from .data_fusion import DataFusionEngine
from .disease_engine import DiseaseDetectionEngine
from .stress_analysis import StressIntelligenceEngine

__all__ = [
    'EarthEngineManager',
    'generate_stress_map',
    'CropStressClassifier',
    'TrainingDataGenerator',
    'AlertSystem',
    'DataHandler',
    'DateTimeHelper',
    'ValidationHelper',
    'Sentinel1Manager',
    'LandsatManager',
    'MODISManager',
    'WeatherDataManager',
    'DataFusionEngine',
    'DiseaseDetectionEngine',
    'StressIntelligenceEngine',
]
