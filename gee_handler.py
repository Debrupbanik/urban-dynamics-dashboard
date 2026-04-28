import ee
import os
from dotenv import load_dotenv

load_dotenv()

class GEEHandler:
    def __init__(self, service_account=None, key_file=None, project=None):
        """
        Initializes Google Earth Engine.
        """
        try:
            if service_account and key_file:
                credentials = ee.ServiceAccountCredentials(service_account, key_file)
                ee.Initialize(credentials, project=project)
            else:
                # Fallback to default credentials
                # Try to get project from env if not provided
                proj_id = project or os.getenv('GEE_PROJECT')
                ee.Initialize(project=proj_id)
            print(f"Earth Engine Initialized successfully on project: {proj_id}")
        except Exception as e:
            print(f"Error initializing Earth Engine: {e}")

    def get_landsat_image(self, year, roi):
        """
        Fetches a median composite Landsat image for a given year and ROI.
        """
        if year < 2013:
            # Landsat 5 (Pre-2013)
            collection = ee.ImageCollection("LANDSAT/LT05/C02/T1_L2")
            bands = ['SR_B1', 'SR_B2', 'SR_B3', 'SR_B4', 'SR_B5', 'SR_B7']
            map_bands = {'B1': 'blue', 'B2': 'green', 'B3': 'red', 'B4': 'nir', 'B5': 'swir1', 'B7': 'swir2'}
        else:
            # Landsat 8/9 (2013 onwards)
            collection = ee.ImageCollection("LANDSAT/LC08/C02/T1_L2")
            bands = ['SR_B2', 'SR_B3', 'SR_B4', 'SR_B5', 'SR_B6', 'SR_B7']
            map_bands = {'B2': 'blue', 'B3': 'green', 'B4': 'red', 'B5': 'nir', 'B6': 'swir1', 'B7': 'swir2'}

        start_date = f"{year}-01-01"
        end_date = f"{year}-12-31"

        image = collection.filterBounds(roi) \
                          .filterDate(start_date, end_date) \
                          .filter(ee.Filter.lt('CLOUD_COVER', 20)) \
                          .median() \
                          .clip(roi)
        
        return image

    def add_indices(self, image):
        """
        Calculates NDVI, NDWI, NDBI for the image.
        """
        # Generic band names based on common Landsat processing
        # This assumes the image has been prepared with standard names or 
        # specific bands are selected
        
        # NDVI = (NIR - RED) / (NIR + RED)
        ndvi = image.normalizedDifference(['SR_B5', 'SR_B4']).rename('NDVI')
        
        # NDWI = (GREEN - NIR) / (GREEN + NIR)
        ndwi = image.normalizedDifference(['SR_B3', 'SR_B5']).rename('NDWI')
        
        # NDBI = (SWIR1 - NIR) / (SWIR1 + NIR)
        ndbi = image.normalizedDifference(['SR_B6', 'SR_B5']).rename('NDBI')
        
        return image.addBands([ndvi, ndwi, ndbi])

    def classify_lulc(self, image, training_data, bands):
        """
        Performs Random Forest Classification.
        training_data: FeatureCollection with 'class' property
        """
        classifier = ee.Classifier.smileRandomForest(100).train(
            features=training_data,
            classProperty='class',
            inputProperties=bands
        )
        
        classified = image.select(bands).classify(classifier)
        return classified

    def generate_training_samples(self, image, roi, n_points=500):
        """
        Automatically generates training samples based on spectral indices.
        This recreates the 'spectrally derived samples' logic from your notebook.
        """
        # Calculate indices
        image_with_indices = self.add_indices(image)
        
        # Define thresholds for 'pure' pixels
        water_mask = image_with_indices.select('NDWI').gt(0.3)
        veg_mask = image_with_indices.select('NDVI').gt(0.6)
        built_up_mask = image_with_indices.select('NDBI').gt(0.1).And(image_with_indices.select('NDVI').lt(0.2))
        
        # Create a combined training collection
        def get_samples(mask, class_val, label):
            samples = image_with_indices.updateMask(mask).sample(
                region=roi,
                scale=30,
                numPixels=n_points // 5,
                seed=42
            ).map(lambda f: f.set('class', class_val).set('label', label))
            return samples

        water_samples = get_samples(water_mask, 3, 'Water') # Class 3 = Water
        veg_samples = get_samples(veg_mask, 2, 'Vegetation') # Class 2 = Vegetation
        built_samples = get_samples(built_up_mask, 1, 'Built-up') # Class 1 = Built-up
        
        # Combine all samples
        training_data = water_samples.merge(veg_samples).merge(built_samples)
        
        return training_data

    def get_roi_from_bbox(self, coords):
        """
        coords: [min_lon, min_lat, max_lon, max_lat]
        """
        return ee.Geometry.Rectangle(coords)

    def get_stats(self, classified_image, roi, scale=30):
        """
        Calculates area for each class in km2.
        """
        area_image = ee.Image.pixelArea().addBands(classified_image)
        
        stats = area_image.reduceRegion(
            reducer=ee.Reducer.sum().group(groupField=1, groupName='class'),
            geometry=roi,
            scale=scale,
            maxPixels=1e9
        )
        
        return stats.get('groups')

    def get_predicted_map(self, lulc_2024, growth_factor=5):
        """
        Simulates future urban growth by expanding existing built-up areas.
        """
        # Assume Built-up is Class 1 (Red)
        built_up = lulc_2024.eq(1)
        
        # Simulate growth using a morphological expansion (sprawl)
        projected_growth = built_up.focal_max(radius=growth_factor, units='pixels')
        
        # Combine back with original map
        predicted_2041 = lulc_2024.where(projected_growth.And(lulc_2024.neq(3)), 1) # Expand built-up into non-water areas
        
        return predicted_2041

    def get_map_id(self, image, params):
        """
        Generates a tile URL template for Leaflet.
        """
        map_id_dict = ee.Image(image).getMapId(params)
        return map_id_dict['tile_fetcher'].url_format

# Example placeholders for coordinates
DURGAPUR_BBOX = [87.15, 23.45, 87.45, 23.65]
