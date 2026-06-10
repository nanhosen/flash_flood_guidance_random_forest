#!/usr/bin/env python3
import xarray as xr
import rioxarray

def convert_aorc_to_tiff(nc4_file, tiff_file, target_var="APCP_surface"):
    print(f"Opening {nc4_file}...")
    
    # 1. Open the netCDF file using xarray
    ds = xr.open_dataset(nc4_file)
    
    # 2. Identify the precipitation variable
    # AORC precipitation is usually stored under 'APCP_surface' or just 'APCP'
    if target_var not in ds.data_vars:
        available_vars = list(ds.data_vars.keys())
        print(f"Variable '{target_var}' not found.")
        print(f"Available variables: {available_vars}")
        
        # Fallback to the first available data variable
        target_var = available_vars[0]
        print(f"Automatically switching to '{target_var}'...")
        
    da = ds[target_var]
    
    # 3. Ensure rioxarray knows which dimensions are spatial
    # AORC data typically uses 'lat' and 'lon'.
    if 'lat' in da.dims and 'lon' in da.dims:
        da = da.rio.set_spatial_dims(x_dim="lon", y_dim="lat")
    
    # 4. Set the Coordinate Reference System (CRS) if it's missing
    # AORC historic data usually maps to standard WGS84 (EPSG:4326)
    if da.rio.crs is None:
        print("No CRS found in metadata. Setting to EPSG:4326 (WGS 84)...")
        da.rio.write_crs("epsg:4326", inplace=True)
        
    # 5. Export to GeoTIFF
    print(f"Saving to {tiff_file}...")
    da.rio.to_raster(tiff_file)
    print("Done! Conversion complete.")

if __name__ == "__main__":
    # --- Edit these paths to match your files ---
    date = '2023082523'
    input_file = f"AORCData/aorc-historic/AORC_CBRFC_4km/CBRFC_precip_partition/unzipped/AORC_APCP_CBRFC_{date}.nc4"
    output_file = f"AORC_APCP_CBRFC_{date}_FULL.tiff"
    
    convert_aorc_to_tiff(input_file, output_file)