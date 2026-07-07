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

"""
Confirms whether the existing in-process NEXRAD_TAR_CACHE dict (in getNexrad.py)
actually avoids a second download when two reports share the same radar and
calendar day, called back-to-back in the same process.

If call #2 is fast (~similar to radar_hourly_processing time, not ~44s), the
cache logic works fine as far as it goes -- the problem is purely that it
doesn't persist across reports/runs (which the disk cache in Part 1 fixes).

If call #2 is STILL ~44s, something is off with the cache itself (e.g. the
12-hour window pulls in a different second day depending on report time, so
the "same day" assumption doesn't actually produce the same cache key -- or
the googleUrl key construction has some mismatch). That would need to be
understood before the disk-cache rewrite, since the same bug would just be
copied into the new version.

Usage:
    1. Find (or construct) two rows in your dataframe with the same radar
       AND same calendar UTC date for their LSR time.
    2. Fill in lsr_a / lsr_b below with (lsrTime, lat, lon) for each.
    3. Run this script.
"""

import time
	
from getNexrad import get_report_L3_data_stream

# --- Fill these in with two real reports that share radar + calendar day ---
lsr_a = {"validTime": "2023-08-10T20:30:00Z", "lat": 37.2, "lon": -113.19}  # example -- replace
lsr_b = {"validTime": "2023-08-10T22:10:00Z", "lat": 37.2, "lon": -113.19}  # example -- replace, SAME UTC DAY, SAME RADAR
# ----------------------------------------------------------------------------

print("=== Call 1 (cold -- should download) ===")
t0 = time.perf_counter()
files_a, hours_a = get_report_L3_data_stream(
    lsr_a["validTime"], lsr_a["lat"], lsr_a["lon"], abbrev="DAA"
)
t1 = time.perf_counter()
print(f"Call 1 took {t1 - t0:.2f}s, found {len(files_a) if files_a else 0} hours")

print("\n=== Call 2 (same process -- should hit NEXRAD_TAR_CACHE if it works) ===")
t0 = time.perf_counter()
files_b, hours_b = get_report_L3_data_stream(
    lsr_b["validTime"], lsr_b["lat"], lsr_b["lon"], abbrev="DAA"
)
t1 = time.perf_counter()
print(f"Call 2 took {t1 - t0:.2f}s, found {len(files_b) if files_b else 0} hours")

print("\n--- Interpretation ---")
print("If call 2 is close to call 1's time: the in-process cache isn't helping")
print("  at all here -- check whether the two reports' 12hr windows actually")
print("  span the exact same set of calendar days, and whether the googleUrl")
print("  built for each matches exactly (same radar site resolved).")
print("If call 2 is much faster (a few seconds or less): the cache mechanism")
print("  itself is fine, and the fix is purely about persistence across")
print("  reports/runs -- which the disk-backed Part 1 cache will provide.")

# Call 1 took 37.66s, found 8 hours
# Call 2 took 7.08s, found 10 hours

# downloadGooglePrecip.py getNexrad.py makeLsrAndBasinData.py masterScript.py 