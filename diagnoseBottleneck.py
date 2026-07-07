#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu Sep 15 12:27:31 2022

@author: nanette.hosenfeld
"""

"""
Diagnostic script -- measures where time actually goes per report, using
your REAL, CURRENT functions unmodified. Run this before changing anything.

Tier 1: coarse phase timing (radar lookup / tar download+scan / per-hour
         grid processing / MRMS / AORC) across a small sample of reports.

Tier 2: if "radar_hourly_processing" dominates in Tier 1 (likely, but let's
         confirm rather than assume), cProfile drills into
         getBasinPrecipNewestGemini specifically to show whether the cost is
         grid_from_radars, the GeoTIFF write, the reprojection, the mask, or
         the debug plot.

Usage:
    python diagnose_bottleneck.py
"""

import cProfile
import pstats
import time

import pandas as pd

from downloadGooglePrecip import getRelevantRadar
from getNexrad import (
    get_report_L3_data_stream,
    getBasinPrecipNewestGemini,
    get_mrms_accumulations,
    handleRadarMemoryFilesFOr_getBasinPrecipNewestGemini,
)
from getAORC import getAorcPrecip_forMasterScript


# ---------------------------------------------------------------------------
# Tier 1: coarse phase timing
# ---------------------------------------------------------------------------

def profile_row(row, guidance_time_interval: int = 1) -> dict:
    timings = {}
    lsrTime = row["lsrTime"]
    lsrLat = row["lsrLat"]
    lsrLon = row["lsrLon"]
    lsrId = row["lsrId"]
    basinGeometry = row["geometry"]
    buffered_geometry = basinGeometry.buffer(0.25)

    # --- AORC ---
    t0 = time.perf_counter()
    try:
        getAorcPrecip_forMasterScript(
            row, guidance_time_interval, statType="mean", datasetLen=0,
            timeColName="lsrTime",
        )
    except Exception as e:
        print(f"  [aorc failed] {e}")
    timings["aorc"] = time.perf_counter() - t0

    # --- radar lookup (current production path: single-point getRelevantRadar) ---
    t0 = time.perf_counter()
    try:
        getRelevantRadar(lsrLat, lsrLon)
    except Exception as e:
        print(f"  [radar lookup failed] {e}")
    timings["radar_lookup"] = time.perf_counter() - t0

    # --- tar download + hour scan ---
    t0 = time.perf_counter()
    radar_files_list, target_hours = get_report_L3_data_stream(
        lsrTime, lsrLat, lsrLon, abbrev="DAA"
    )
    timings["tar_download_and_scan"] = time.perf_counter() - t0
    timings["n_hours_found"] = len(radar_files_list) if radar_files_list else 0

    # --- per-hour grid/geotiff/reproject/mask/plot loop, all hours ---
    t0 = time.perf_counter()
    if radar_files_list:
        handleRadarMemoryFilesFOr_getBasinPrecipNewestGemini(
            radar_files_list, target_hours, buffered_geometry, lsrId
        )
    timings["radar_hourly_processing_TOTAL"] = time.perf_counter() - t0
    if timings["n_hours_found"] > 0:
        timings["radar_hourly_processing_PER_HOUR"] = (
            timings["radar_hourly_processing_TOTAL"] / timings["n_hours_found"]
        )

    # --- MRMS: radar-only ---
    t0 = time.perf_counter()
    try:
        get_mrms_accumulations(
            lsrTime, buffered_geometry, product="RadarOnly_QPE_01H", lsrId=lsrId
        )
    except Exception as e:
        print(f"  [mrms radar failed] {e}")
    timings["mrms_radar"] = time.perf_counter() - t0

    # --- MRMS: gauge-corrected ---
    t0 = time.perf_counter()
    try:
        get_mrms_accumulations(
            lsrTime, buffered_geometry, product="MultiSensor_QPE_01H_Pass2", lsrId=lsrId
        )
    except Exception as e:
        print(f"  [mrms gauge failed] {e}")
    timings["mrms_gauge"] = time.perf_counter() - t0

    timings["TOTAL_ROW"] = sum(
        v for k, v in timings.items()
        if k not in ("n_hours_found", "radar_hourly_processing_PER_HOUR")
    )
    return timings


def run_tier1(basin_gdf, n_sample: int = 8, random_sample: bool = True):
    """
    Run on a SMALL sample first (5-10 rows) -- this makes real network calls
    and real pyart/rasterio processing, so don't run it on all 3000 rows.
    random_sample=True is worth using so your sample isn't all the same
    radar/day (which would hide or exaggerate caching effects).
    """
    sample = basin_gdf.sample(n_sample) if random_sample else basin_gdf.head(n_sample)

    results = []
    for idx, row in sample.iterrows():
        print(f"\n=== profiling row {idx}: {row.get('lsrId', idx)} ===")
        t = profile_row(row)
        t["lsrId"] = row.get("lsrId", idx)
        results.append(t)

    results_df = pd.DataFrame(results)
    print("\n\n=== PER-ROW TIMINGS (seconds) ===")
    print(results_df.to_string(index=False))

    print("\n=== AVERAGE TIME PER PHASE ACROSS SAMPLE (seconds) ===")
    numeric_cols = [c for c in results_df.columns if c != "lsrId"]
    print(results_df[numeric_cols].mean(numeric_only=True).sort_values(ascending=False))

    return results_df


# ---------------------------------------------------------------------------
# Tier 2: drill into getBasinPrecipNewestGemini for ONE hour, if Tier 1 shows
# radar_hourly_processing dominating. This tells you which line inside that
# function -- grid_from_radars, geotiff write, reprojection, mask, or the
# debug plot -- is actually eating the time.
# ---------------------------------------------------------------------------

def run_tier2_single_hour(basin_gdf, row_index=0):
    row = basin_gdf.iloc[row_index]
    lsrTime, lsrLat, lsrLon, lsrId = row["lsrTime"], row["lsrLat"], row["lsrLon"], row["lsrId"]
    buffered_geometry = row["geometry"].buffer(0.25)

    radar_files_list, target_hours = get_report_L3_data_stream(lsrTime, lsrLat, lsrLon, abbrev="DAA")
    if not radar_files_list:
        print("No radar files found for this row -- pick a different row_index.")
        return

    file_info = radar_files_list[0]
    file_info["memory_file"].seek(0)

    profiler = cProfile.Profile()
    profiler.enable()
    getBasinPrecipNewestGemini(
        file_info["memory_file"], buffered_geometry, lsrId, file_info["name"]
    )
    profiler.disable()

    stats = pstats.Stats(profiler).sort_stats("cumulative")
    print("\n=== cProfile breakdown of ONE hour's processing ===")
    stats.print_stats(25)


if __name__ == "__main__":
    import geopandas as gpd

    # Point this at your actual individualBasinGdf source, e.g.:
    # basin_gdf = gpd.GeoDataFrame.from_file("lsrData/masterScriptStaticIndividualInput_....shp")
    basin_gdf = gpd.GeoDataFrame.from_file('/home/nanette.hosenfeld/code/ffGrib/basinShapefiles/slc_subset_individualBasinGdf.shp')

    print("############ TIER 1: coarse phase timing ############")
    results_df = run_tier1(basin_gdf, n_sample=3, random_sample=True)

    print("\n\n############ TIER 2: cProfile on one hour ############")
    run_tier2_single_hour(basin_gdf, row_index=0)