"""
Crop Stress Detection System - Core Package
"""

__version__ = "1.0.0"
__author__ = "Agricultural Technology Team"

from .earth_engine_manager import EarthEngineManager, generate_stress_map
from .ml_classifier import CropStressClassifier, TrainingDataGenerator
from .alert_system import AlertSystem
from .utils import DataHandler, DateTimeHelper, ValidationHelper

__all__ = [
    'EarthEngineManager',
    'generate_stress_map',
    'CropStressClassifier',
    'TrainingDataGenerator',
    'AlertSystem',
    'DataHandler',
    'DateTimeHelper',
    'ValidationHelper'
]
