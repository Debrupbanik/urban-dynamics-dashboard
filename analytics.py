import numpy as np
import pandas as pd

class UrbanAnalytics:
    def __init__(self):
        # Default ESV Coefficients (USD/ha/year) based on Costanza et al. (1997)
        # Note: These should be adjusted based on the user's specific notebook values
        self.esv_coefficients = {
            'Agricultural': 92,
            'Built-up': 0,
            'Vegetation': 969,
            'Water': 8498,
            'Fallow': 92, # Often treated same as agricultural
            'Industrial': 0,
            'Sand': 30
        }

    def calculate_total_esv(self, area_stats_km2):
        """
        Calculates Total ESV for a given year.
        area_stats_km2: Dict or List of dicts { 'class': name, 'area': value }
        """
        total_esv = 0
        breakdown = {}
        
        for item in area_stats_km2:
            class_name = item['class']
            area_ha = item['area'] * 100 # Convert km2 to hectares
            
            coeff = self.esv_coefficients.get(class_name, 0)
            value = area_ha * coeff
            
            total_esv += value
            breakdown[class_name] = value
            
        return total_esv, breakdown

    def calculate_shannon_entropy(self, built_up_mask):
        """
        Calculates Shannon Entropy to measure urban sprawl.
        built_up_mask: 2D binary numpy array (1 for built-up, 0 otherwise)
        """
        # Split the mask into concentric zones or a grid
        # For simplicity, we'll use a grid-based entropy
        rows, cols = built_up_mask.shape
        grid_size = 10 # 10x10 grid
        
        row_step = rows // grid_size
        col_step = cols // grid_size
        
        p_i = []
        for i in range(grid_size):
            for j in range(grid_size):
                zone = built_up_mask[i*row_step:(i+1)*row_step, j*col_step:(j+1)*col_step]
                area = np.sum(zone)
                if area > 0:
                    p_i.append(area)
        
        p_i = np.array(p_i)
        total_area = np.sum(p_i)
        
        if total_area == 0:
            return 0
            
        # Probabilities
        probs = p_i / total_area
        
        # Shannon Entropy formula: H = -sum(P_i * log(P_i)) / log(n)
        entropy = -np.sum(probs * np.log(probs)) / np.log(len(probs))
        
        return entropy

    def get_net_change(self, area_t1, area_t2):
        """
        Computes net change and percentage change between two time periods.
        """
        df1 = pd.DataFrame(area_t1)
        df2 = pd.DataFrame(area_t2)
        
        merged = pd.merge(df1, df2, on='class', suffixes=('_t1', '_t2'))
        merged['net_change'] = merged['area_t2'] - merged['area_t1']
        merged['pct_change'] = (merged['net_change'] / merged['area_t1']) * 100
        
        return merged.to_dict(orient='records')

# Example usage
if __name__ == "__main__":
    analytics = UrbanAnalytics()
    mock_stats = [
        {'class': 'Vegetation', 'area': 150},
        {'class': 'Built-up', 'area': 50},
        {'class': 'Water', 'area': 20}
    ]
    total, breakdown = analytics.calculate_total_esv(mock_stats)
    print(f"Total ESV: ${total:,.2f}")
    print("Breakdown:", breakdown)
