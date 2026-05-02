import numpy as np
import scipy.ndimage
from skimage.feature import blob_log

class DiseaseDetectionEngine:
    """
    Advanced spatial analyzer for early disease and pest detection.
    Identifies localized patterns that indicate non-abiotic stress.
    """
    
    @staticmethod
    def detect_disease_hotspots(ndvi_sr, ndwi_sr):
        """
        Detects disease blobs using Laplacian of Gaussian (LoG).
        Differentiates from drought by checking moisture levels.
        """
        print("  Running Spatial Disease Pattern Analysis...")
        
        # 1. Invert NDVI to find 'low health' spots
        inverted_ndvi = 1.0 - (ndvi_sr - ndvi_sr.min()) / (ndvi_sr.max() - ndvi_sr.min())
        
        # 2. Detect blobs (hotspots of localized stress)
        # min_sigma=1 (small spots), max_sigma=10 (larger clusters)
        blobs = blob_log(inverted_ndvi, min_sigma=2, max_sigma=15, num_sigma=10, threshold=.05)
        
        # 3. Filter blobs by Moisture (NDWI)
        # If the spot is stressed but moisture is HIGH, it's likely disease/pests (not drought)
        disease_candidates = []
        for i in range(len(blobs)):
            blob = blobs[i]
            y, x, sigma = blob[0], blob[1], blob[2]
            y, x = int(y), int(x)
            
            # Sample moisture in the blob center
            # Ensure within bounds
            if 0 <= y < ndwi_sr.shape[0] and 0 <= x < ndwi_sr.shape[1]:
                moisture = ndwi_sr[y, x]
                # High moisture + Low Health = High Disease Probability
                if moisture > 0.1:  # Threshold for 'not dry'
                    disease_candidates.append({
                        'y': y, 'x': x, 'radius': sigma * np.sqrt(2),
                        'probability': 0.85, # Logic-based prob
                        'type': 'Fungal/Pest Potential'
                    })
        
        print(f"  ✓ Identified {len(disease_candidates)} potential disease/pest hotspots")
        return disease_candidates

    @staticmethod
    def generate_disease_overlay(ndvi_sr, disease_candidates):
        """
        Generates a visual mask highlighting the hotspots.
        """
        mask = np.zeros_like(ndvi_sr)
        for cand in disease_candidates:
            y, x = cand['y'], cand['x']
            r = int(cand['radius'])
            # Create a simple circle mask
            yy, xx = np.ogrid[:mask.shape[0], :mask.shape[1]]
            dist_from_center = np.sqrt((yy - y)**2 + (xx - x)**2)
            mask[dist_from_center <= r] = 1.0
            
        return mask
