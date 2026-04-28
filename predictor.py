import numpy as np
from scipy.ndimage import generic_filter

class LULCPredictor:
    """
    Implements CA-Markov Chain model for Land Use/Land Cover prediction.
    """
    def __init__(self, n_classes=7):
        self.n_classes = n_classes
        self.transition_matrix = None

    def calculate_transition_matrix(self, lulc_t1, lulc_t2):
        """
        Calculates the transition probability matrix between two LULC maps.
        lulc_t1, lulc_t2: 2D numpy arrays (integer class labels)
        """
        # Ensure arrays are same shape
        if lulc_t1.shape != lulc_t2.shape:
            raise ValueError("Input maps must have the same dimensions.")

        matrix = np.zeros((self.n_classes, self.n_classes))
        
        # Flatten and compute transitions
        flat_t1 = lulc_t1.flatten()
        flat_t2 = lulc_t2.flatten()
        
        for i in range(len(flat_t1)):
            c1 = int(flat_t1[i])
            c2 = int(flat_t2[i])
            # Assuming classes are 0 to n_classes-1
            if 0 <= c1 < self.n_classes and 0 <= c2 < self.n_classes:
                matrix[c1, c2] += 1
                
        # Normalize to get probabilities
        row_sums = matrix.sum(axis=1, keepdims=True)
        # Avoid division by zero
        self.transition_matrix = np.divide(matrix, row_sums, out=np.zeros_like(matrix), where=row_sums!=0)
        
        return self.transition_matrix

    def predict_markov(self, current_distribution, steps):
        """
        Predicts future area distribution using Markov Chain.
        current_distribution: 1D array of areas/proportions per class
        steps: Number of transition periods forward
        """
        if self.transition_matrix is None:
            raise ValueError("Transition matrix must be calculated first.")
            
        future_dist = current_distribution
        for _ in range(steps):
            future_dist = np.dot(future_dist, self.transition_matrix)
            
        return future_dist

    def ca_simulation(self, base_lulc, iterations=10, neighborhood_size=3):
        """
        Simple Cellular Automata for spatial allocation based on neighborhood.
        """
        if self.transition_matrix is None:
            raise ValueError("Transition matrix must be calculated first.")
            
        current_map = base_lulc.copy()
        
        for _ in range(iterations):
            new_map = current_map.copy()
            # For each cell, consider neighborhood and transition probability
            # This is a simplified version of spatial allocation
            # Real CA-Markov uses Suitability Maps which we can add if needed
            
            # Simple rule: Classes are more likely to expand into neighbors
            for r in range(1, current_map.shape[0]-1):
                for c in range(1, current_map.shape[1]-1):
                    # Get neighborhood
                    neighborhood = current_map[r-1:r+2, c-1:c+2]
                    # Find most frequent neighbor
                    counts = np.bincount(neighborhood.flatten(), minlength=self.n_classes)
                    dominant_neighbor = np.argmax(counts)
                    
                    # Randomly decide based on transition probability
                    current_class = int(current_map[r, c])
                    if np.random.random() < self.transition_matrix[current_class, dominant_neighbor]:
                        new_map[r, c] = dominant_neighbor
                        
            current_map = new_map
            
        return current_map

# Example Usage & Testing
if __name__ == "__main__":
    # Generate mock data for testing (100x100 grid)
    mock_t1 = np.random.randint(0, 7, (100, 100))
    mock_t2 = np.random.randint(0, 7, (100, 100))
    
    predictor = LULCPredictor(n_classes=7)
    matrix = predictor.calculate_transition_matrix(mock_t1, mock_t2)
    print("Transition Matrix Computed Successfully.")
    print(matrix)
    
    # Predict future distribution
    current_counts = np.bincount(mock_t2.flatten(), minlength=7)
    future_counts = predictor.predict_markov(current_counts, steps=1) # 1 period forward (e.g. 2031)
    print("\nPredicted Distribution for 2031:", future_counts)
    
    # Run CA Simulation
    # future_map = predictor.ca_simulation(mock_t2, iterations=5)
    # print("\nFuture Map Generated via CA.")
