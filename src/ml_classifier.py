"""
Machine Learning Module for Crop Stress Classification
Handles model training, evaluation, and prediction using Random Forest
"""

import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix
import joblib
import sys
import os

sys.path.insert(0, '../config')
from config import STRESS_LABELS, RANDOM_FOREST_PARAMS, TRAIN_TEST_SPLIT


class CropStressClassifier:
    """Random Forest classifier for crop stress detection"""
    
    def __init__(self, model_path=None):
        """
        Initialize classifier
        
        Args:
            model_path (str): Path to pre-trained model (optional)
        """
        if model_path and os.path.exists(model_path):
            self.model = joblib.load(model_path)
            print(f"✓ Loaded pre-trained model from {model_path}")
        else:
            self.model = RandomForestClassifier(**RANDOM_FOREST_PARAMS)
            print("✓ Initialized new Random Forest model")
        
        self.is_trained = model_path is not None
        self.feature_names = None
        self.feature_importance = None
    
    def prepare_data(self, dataframe, feature_columns, label_column='stress_label'):
        """
        Prepare data for training
        
        Args:
            dataframe (pd.DataFrame): Input dataframe
            feature_columns (list): Column names for features
            label_column (str): Column name for labels
            
        Returns:
            tuple: X, y (features, labels)
        """
        # Remove rows with missing values
        df_clean = dataframe[feature_columns + [label_column]].dropna()
        
        X = df_clean[feature_columns].values
        y = df_clean[label_column].values
        
        self.feature_names = feature_columns
        
        print(f"✓ Prepared data: {X.shape[0]} samples, {X.shape[1]} features")
        print(f"  Class distribution: {np.bincount(y.astype(int))}")
        
        return X, y
    
    def train(self, X, y, test_size=TRAIN_TEST_SPLIT, random_state=42):
        """
        Train the Random Forest model
        
        Args:
            X (np.array): Features
            y (np.array): Labels
            test_size (float): Test set proportion
            random_state (int): Random state for reproducibility
            
        Returns:
            dict: Training metrics
        """
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=random_state, stratify=y
        )
        
        print(f"\nTraining set size: {X_train.shape[0]}")
        print(f"Test set size: {X_test.shape[0]}")
        
        # Train model
        self.model.fit(X_train, y_train)
        self.is_trained = True
        
        # Get feature importance
        self.feature_importance = {
            name: importance 
            for name, importance in zip(self.feature_names, self.model.feature_importances_)
        }
        
        # Evaluate
        metrics = self._evaluate(X_test, y_test)
        
        return metrics
    
    def _evaluate(self, X_test, y_test):
        """
        Evaluate model performance
        
        Args:
            X_test (np.array): Test features
            y_test (np.array): Test labels
            
        Returns:
            dict: Evaluation metrics
        """
        y_pred = self.model.predict(X_test)
        
        accuracy = accuracy_score(y_test, y_pred)
        precision = precision_score(y_test, y_pred, average='weighted', zero_division=0)
        recall = recall_score(y_test, y_pred, average='weighted', zero_division=0)
        f1 = f1_score(y_test, y_pred, average='weighted', zero_division=0)
        
        print(f"\n{'='*50}")
        print(f"Model Performance Metrics")
        print(f"{'='*50}")
        print(f"Accuracy:  {accuracy:.4f}")
        print(f"Precision: {precision:.4f}")
        print(f"Recall:    {recall:.4f}")
        print(f"F1-Score:  {f1:.4f}")
        print(f"{'='*50}")
        
        print(f"\nConfusion Matrix:")
        cm = confusion_matrix(y_test, y_pred)
        print(cm)
        
        print(f"\nFeature Importance (Top 5):")
        sorted_features = sorted(self.feature_importance.items(), key=lambda x: x[1], reverse=True)
        for feature, importance in sorted_features[:5]:
            print(f"  {feature}: {importance:.4f}")
        
        return {
            'accuracy': accuracy,
            'precision': precision,
            'recall': recall,
            'f1': f1,
            'confusion_matrix': cm.tolist()
        }
    
    def predict(self, X):
        """
        Make predictions
        
        Args:
            X (np.array): Features to predict
            
        Returns:
            np.array: Predicted labels
        """
        if not self.is_trained:
            raise ValueError("Model must be trained before making predictions")
        
        return self.model.predict(X)
    
    def predict_proba(self, X):
        """
        Get prediction probabilities
        
        Args:
            X (np.array): Features to predict
            
        Returns:
            np.array: Probability for each class
        """
        if not self.is_trained:
            raise ValueError("Model must be trained before making predictions")
        
        return self.model.predict_proba(X)
    
    def save_model(self, save_path):
        """
        Save trained model to disk
        
        Args:
            save_path (str): Path to save model
        """
        joblib.dump(self.model, save_path)
        print(f"✓ Model saved to {save_path}")
    
    def predict_dataframe(self, dataframe, feature_columns):
        """
        Predict on a dataframe
        
        Args:
            dataframe (pd.DataFrame): Input dataframe
            feature_columns (list): Feature column names
            
        Returns:
            pd.DataFrame: DataFrame with predictions and probabilities
        """
        X = dataframe[feature_columns].values
        
        predictions = self.predict(X)
        probabilities = self.predict_proba(X)
        
        result_df = dataframe.copy()
        result_df['prediction'] = predictions
        result_df['confidence'] = np.max(probabilities, axis=1)
        
        for i, stress_label in STRESS_LABELS.items():
            result_df[f'prob_{stress_label.lower().replace(" ", "_")}'] = probabilities[:, i]
        
        return result_df


class TrainingDataGenerator:
    """Generate synthetic training data for demonstration"""
    
    @staticmethod
    def generate_lucas_like_data(n_samples=1000, random_state=42):
        """
        Generate synthetic training data mimicking LUCAS dataset characteristics
        
        Args:
            n_samples (int): Number of samples to generate
            random_state (int): Random state
            
        Returns:
            pd.DataFrame: Generated training data
        """
        np.random.seed(random_state)
        
        # Generate synthetic spectral indices
        data = {
            'NDVI': np.random.uniform(0.2, 0.9, n_samples),
            'NDRE': np.random.uniform(0.1, 0.7, n_samples),
            'NDWI': np.random.uniform(-0.2, 0.6, n_samples),
            'NDMI': np.random.uniform(0.0, 0.5, n_samples),
        }
        
        # Create labels based on index relationships
        stress_label = []
        for i in range(n_samples):
            ndvi = data['NDVI'][i]
            ndre = data['NDRE'][i]
            
            if ndvi > 0.7 and ndre > 0.5:
                label = 0  # Healthy
            elif ndvi > 0.4 and ndre > 0.3:
                label = 1  # Mild Stress
            else:
                label = 2  # Critical Stress
            
            # Add some noise for realism
            if np.random.random() < 0.1:
                label = np.random.randint(0, 3)
            
            stress_label.append(label)
        
        data['stress_label'] = stress_label
        df = pd.DataFrame(data)
        
        print(f"✓ Generated synthetic training data with {n_samples} samples")
        print(f"  Class distribution:\n{df['stress_label'].value_counts().sort_index()}")
        
        return df
    
    @staticmethod
    def load_geojson_training_data(geojson_path):
        """
        Load training data from GeoJSON file
        
        Args:
            geojson_path (str): Path to GeoJSON file with labeled polygons
            
        Returns:
            pd.DataFrame: Training data extracted from GeoJSON
        """
        try:
            import geojson
            with open(geojson_path, 'r') as f:
                gj = geojson.load(f)
            
            data_list = []
            for feature in gj['features']:
                properties = feature.get('properties', {})
                properties['geometry'] = feature['geometry']
                data_list.append(properties)
            
            df = pd.DataFrame(data_list)
            print(f"✓ Loaded {len(df)} training samples from GeoJSON")
            return df
        except Exception as e:
            print(f"✗ Error loading GeoJSON: {e}")
            return None


if __name__ == "__main__":
    # Example usage
    print("Crop Stress Classification System\n")
    
    # Generate synthetic training data
    train_data = TrainingDataGenerator.generate_lucas_like_data(n_samples=2000)
    
    # Initialize classifier
    classifier = CropStressClassifier()
    
    # Prepare features
    feature_cols = ['NDVI', 'NDRE', 'NDWI', 'NDMI']
    X, y = classifier.prepare_data(train_data, feature_cols)
    
    # Train model
    metrics = classifier.train(X, y)
    
    # Save model
    classifier.save_model('../models/stress_classifier.pkl')
    
    # Example prediction
    print("\n" + "="*50)
    print("Example Prediction")
    print("="*50)
    sample_data = pd.DataFrame({
        'NDVI': [0.75],
        'NDRE': [0.55],
        'NDWI': [0.30],
        'NDMI': [0.35]
    })
    
    prediction_df = classifier.predict_dataframe(sample_data, feature_cols)
    print(prediction_df)
