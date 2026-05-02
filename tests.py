"""
Test Suite for Crop Stress Detection System
Run all tests to verify system functionality
"""

import sys
import os
sys.path.insert(0, 'src')
sys.path.insert(0, 'config')

import unittest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# Import modules to test
from ml_classifier import CropStressClassifier, TrainingDataGenerator
from alert_system import AlertSystem
from utils import ValidationHelper, DateTimeHelper, DataHandler


class TestTrainingDataGenerator(unittest.TestCase):
    """Test training data generation"""
    
    def test_synthetic_data_generation(self):
        """Test synthetic data generation"""
        data = TrainingDataGenerator.generate_lucas_like_data(n_samples=100)
        
        self.assertEqual(len(data), 100)
        self.assertIn('NDVI', data.columns)
        self.assertIn('stress_label', data.columns)
        
    def test_data_ranges(self):
        """Test data is in valid ranges"""
        data = TrainingDataGenerator.generate_lucas_like_data(n_samples=50)
        
        # Check ranges
        self.assertTrue((data['NDVI'] >= 0.0).all() and (data['NDVI'] <= 1.0).all())
        self.assertTrue((data['NDRE'] >= 0.0).all() and (data['NDRE'] <= 1.0).all())


class TestMLClassifier(unittest.TestCase):
    """Test machine learning classifier"""
    
    def setUp(self):
        """Setup test data"""
        self.classifier = CropStressClassifier()
        self.train_data = TrainingDataGenerator.generate_lucas_like_data(n_samples=500)
    
    def test_model_training(self):
        """Test model training"""
        feature_cols = ['NDVI', 'NDRE', 'NDWI', 'NDMI']
        X, y = self.classifier.prepare_data(self.train_data, feature_cols)
        
        metrics = self.classifier.train(X, y, test_size=0.2)
        
        # Check metrics
        self.assertIn('accuracy', metrics)
        self.assertGreater(metrics['accuracy'], 0.5)  # Should be >50% accurate
    
    def test_prediction(self):
        """Test prediction"""
        feature_cols = ['NDVI', 'NDRE', 'NDWI', 'NDMI']
        X, y = self.classifier.prepare_data(self.train_data, feature_cols)
        
        self.classifier.train(X, y)
        
        # Test prediction
        test_features = np.array([[0.75, 0.55, 0.35, 0.40]])
        prediction = self.classifier.predict(test_features)
        
        self.assertIsNotNone(prediction)
        self.assertEqual(len(prediction), 1)


class TestAlertSystem(unittest.TestCase):
    """Test alert system"""
    
    def setUp(self):
        """Setup alert system"""
        self.alert_system = AlertSystem()
    
    def test_stress_evaluation_healthy(self):
        """Test healthy stress evaluation"""
        stress = self.alert_system.evaluate_stress_level(0.55, 0.75)
        self.assertEqual(stress, 'Healthy')
    
    def test_stress_evaluation_mild(self):
        """Test mild stress evaluation"""
        stress = self.alert_system.evaluate_stress_level(0.35, 0.55)
        self.assertEqual(stress, 'Mild Stress')
    
    def test_stress_evaluation_critical(self):
        """Test critical stress evaluation"""
        stress = self.alert_system.evaluate_stress_level(0.25, 0.35)
        self.assertEqual(stress, 'Critical Stress')
    
    def test_alert_trigger(self):
        """Test alert trigger logic"""
        # Should trigger for stressed levels
        self.assertTrue(self.alert_system.should_trigger_alert('Mild Stress'))
        self.assertTrue(self.alert_system.should_trigger_alert('Critical Stress'))
        self.assertFalse(self.alert_system.should_trigger_alert('Healthy'))


class TestValidationHelper(unittest.TestCase):
    """Test validation utilities"""
    
    def test_valid_coordinates(self):
        """Test coordinate validation"""
        self.assertTrue(ValidationHelper.validate_coordinates(21.5, 81.6))
        self.assertFalse(ValidationHelper.validate_coordinates(91, 81.6))
        self.assertFalse(ValidationHelper.validate_coordinates(21.5, 181))
    
    def test_valid_date(self):
        """Test date validation"""
        self.assertTrue(ValidationHelper.validate_date('2023-10-01'))
        self.assertFalse(ValidationHelper.validate_date('2023-13-01'))
        self.assertFalse(ValidationHelper.validate_date('invalid'))
    
    def test_valid_indices(self):
        """Test spectral index validation"""
        self.assertTrue(ValidationHelper.validate_indices(0.75, 0.55, 0.35, 0.40))
        self.assertFalse(ValidationHelper.validate_indices(1.5, 0.55, 0.35, 0.40))


class TestDateTimeHelper(unittest.TestCase):
    """Test date/time utilities"""
    
    def test_date_range(self):
        """Test date range generation"""
        start, end = DateTimeHelper.get_date_range(30)
        
        # Parse dates
        start_date = datetime.strptime(start, "%Y-%m-%d")
        end_date = datetime.strptime(end, "%Y-%m-%d")
        
        # Check difference is approximately 30 days
        diff = (end_date - start_date).days
        self.assertGreaterEqual(diff, 29)
        self.assertLessEqual(diff, 31)
    
    def test_monthly_range(self):
        """Test monthly date range"""
        start, end = DateTimeHelper.get_monthly_range(2023, 10)
        
        self.assertEqual(start, '2023-10-01')
        self.assertEqual(end, '2023-10-31')


class TestDataHandler(unittest.TestCase):
    """Test data handling utilities"""
    
    def test_dataframe_operations(self):
        """Test DataFrame save/load"""
        df = pd.DataFrame({
            'NDVI': [0.75, 0.55, 0.35],
            'NDRE': [0.55, 0.35, 0.25],
            'stress': ['Healthy', 'Mild', 'Critical']
        })
        
        # Test normalization
        normalized = DataHandler.normalize_indices(df, ['NDVI', 'NDRE'])
        
        # Check normalized values are between 0 and 1
        self.assertTrue((normalized['NDVI'] >= 0).all() and (normalized['NDVI'] <= 1).all())
        self.assertTrue((normalized['NDRE'] >= 0).all() and (normalized['NDRE'] <= 1).all())


class TestIntegration(unittest.TestCase):
    """Integration tests"""
    
    def test_complete_workflow(self):
        """Test complete workflow"""
        # 1. Generate data
        train_data = TrainingDataGenerator.generate_lucas_like_data(n_samples=200)
        self.assertIsNotNone(train_data)
        
        # 2. Train model
        classifier = CropStressClassifier()
        feature_cols = ['NDVI', 'NDRE', 'NDWI', 'NDMI']
        X, y = classifier.prepare_data(train_data, feature_cols)
        metrics = classifier.train(X, y)
        self.assertIsNotNone(metrics)
        
        # 3. Make prediction
        test_features = np.array([[0.75, 0.55, 0.35, 0.40]])
        prediction = classifier.predict(test_features)
        self.assertIsNotNone(prediction)
        
        # 4. Generate alert
        alert_system = AlertSystem()
        stress = alert_system.evaluate_stress_level(0.55, 0.75)
        self.assertIsNotNone(stress)
        
        print("✓ Complete workflow test passed")


def run_all_tests():
    """Run all tests"""
    print("="*70)
    print("CROP STRESS DETECTION SYSTEM - TEST SUITE")
    print("="*70)
    print()
    
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add tests
    suite.addTests(loader.loadTestsFromTestCase(TestTrainingDataGenerator))
    suite.addTests(loader.loadTestsFromTestCase(TestMLClassifier))
    suite.addTests(loader.loadTestsFromTestCase(TestAlertSystem))
    suite.addTests(loader.loadTestsFromTestCase(TestValidationHelper))
    suite.addTests(loader.loadTestsFromTestCase(TestDateTimeHelper))
    suite.addTests(loader.loadTestsFromTestCase(TestDataHandler))
    suite.addTests(loader.loadTestsFromTestCase(TestIntegration))
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Print summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Success rate: {((result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100):.1f}%")
    print("="*70)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
