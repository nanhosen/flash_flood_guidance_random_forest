#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu Sep 15 12:27:31 2022

@author: nanette.hosenfeld
"""
# import tempfile
# import pyart
# import os
# import glob
# import rasterio
# from rasterio.warp import calculate_default_transform, reproject, Resampling
# from rasterio.mask import mask
# import matplotlib.pyplot as plt
# from rasterio.plot import show as rio_show
# from matplotlib import pyplot
# import geopandas as gpd
# import json
# import shapely
# from shapely.geometry import shape, GeometryCollection, MultiPolygon, mapping
# from shapely import wkt
# import numpy
# from getBasinPrecip import formatBasinShapefiles
# from getAORC import getAorcTime
# from shapely.geometry import mapping
# import urllib.request
# import gzip
# import shutil
# import numpy as np
# from datetime import datetime, timedelta
# import io
# import tarfile
# import re
# import pandas as pd
# from rasterio.io import MemoryFile
# from concurrent.futures import ThreadPoolExecutor

# =============================================================================
# 1. Standard Library Imports
# =============================================================================
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import glob
import gzip
import io
import json
import os
import re
import shutil
import tarfile
import tempfile
import urllib.request

# =============================================================================
# 2. Third-Party GIS, Math, and Plotting Packages
# =============================================================================
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyart
import rasterio
import rasterio.mask  # Explicitly used as rasterio.mask.mask in your code
from rasterio.plot import show as rio_show
from rasterio.warp import Resampling, calculate_default_transform, reproject
import shapely
from shapely import wkt
from shapely.geometry import GeometryCollection, MultiPolygon, mapping, shape

# =============================================================================
# 3. Local Project Modules
# =============================================================================
from getAORC import getAorcTime
from getBasinPrecip import formatBasinShapefiles

NEXRAD_TAR_CACHE = {}
MRMS_GRIB_CACHE = {}

# Disk-backed cache dir for raw NEXRAD L3 day tarballs. Persists across
# reports, runs, and crashes -- unlike NEXRAD_TAR_CACHE above, which only
# lives for one process and is re-populated from scratch every run.
# We keep NEXRAD_TAR_CACHE too as a first-check layer to avoid even a local
# disk read when the same (radar, day) is hit twice in one process.
RAW_TAR_CACHE_DIR = "googleCloudRadarData/raw_gz_cache"


def _raw_tar_cache_path(reportRadar, day_obj):
    radar_dir = os.path.join(RAW_TAR_CACHE_DIR, reportRadar)
    os.makedirs(radar_dir, exist_ok=True)
    return os.path.join(radar_dir, f"{day_obj.strftime('%Y%m%d')}.tar.gz")

def getRadar(radarFile):
    # print('get radar radarFile input', radarFile)
    tifPath = radarFile.split('.')[0]
    dst_file = f"{tifPath}.tif"
    print('in get radar')
    # print('radarfile', radarFile)
    radar = pyart.io.read_nexrad_level3(radarFile)
    print('i got the radar')
    nSweeps = [0,1,2]
    # radar1 = radar.extract_sweeps(range(nSweeps))
    fields = radar.fields
    fieldKeys = list(radar.fields)
    # print('keys', fieldKeys[0])
    field = fieldKeys[0]
    # print(radar.iter_field(field))
    info = radar.info(level='s')
    gatexyz = radar.get_gate_x_y_z(0, edges = True)
    (gatex, gatey, gatez) = gatexyz
    # print('swep',gatexyz)
    print(np.amin(gatex))
    xmin = np.amin(gatex)
    xmax = np.amax(gatex)
    ymin = np.amin(gatey)
    ymax = np.amax(gatey)
    zmin = np.amin(gatez)
    zmax = np.amax(gatez)
    # print('xmin', xmin, 'xmax', xmax, 'ymin', ymin, 'ymax', ymax, 'zmin', zmin, 'zmax', zmax)
    # print('making grid')
    grid = pyart.map.grid_from_radars(radar, grid_shape=(41,201,201), grid_limits=((0.,20000),(-100000., 100000),(-100000., 100000)))
    # print('making grid bigger')
    # gridBigger = pyart.map.grid_from_radars(radar, grid_shape=(410,2010,2010), grid_limits=((0.,20000),(-100000., 100000),(-100000., 100000)))
    gridBigger = pyart.map.grid_from_radars(radar, grid_shape=(41,201,201), grid_limits=((zmin,zmax),(ymin, ymax),(xmin, xmax)))
    # print('made grid bigger')
    # print(radar.info(level='s'))
    pyart.io.write_grid_geotiff(grid, filename="test2", field=field)
    pyart.io.write_grid_geotiff(gridBigger, filename="test2Bigger", field=field)

    # def find_files(abbrev, search_path):
    #     for name in glob.glob(search_path):
    #         if name.find(abbrev) >= 0:
                # print('found file', name.find(abbrev))
                # print(name)
    # /home/nanette.hosenfeld/code/ffGrib/googleCloudRadarData/KSLC_NXUS65_GSMICX_202208190000

    # print('files', find_files('N1P', '/home/nanette.hosenfeld/code/ffGrib/googleCloudRadarData/*'))
    src_file = "test2Bigger.tif"
    # dst_file = "test2warped.tif"
    # gdf = geopandas.read_file('confidence.shp')
    dst_crs = 'EPSG:4326'

        
    with rasterio.open(src_file) as src:
        transform, width, height = calculate_default_transform(
            src.crs, dst_crs, src.width, src.height, *src.bounds)
        kwargs = src.meta.copy()
        kwargs.update({
            'crs': dst_crs,
            'transform': transform,
            'width': width,
            'height': height
        })
    
        with rasterio.open(dst_file, 'w', **kwargs) as dst:
            for i in range(1, src.count + 1):
                reproject(
                    source=rasterio.band(src, i),
                    destination=rasterio.band(dst, i),
                    src_transform=src.transform,
                    src_crs=src.crs,
                    dst_transform=transform,
                    dst_crs=dst_crs,
                    resampling=Resampling.nearest)
    
    after = rasterio.open(dst_file)
    # print('this is what comes from getradar should be what i am looking for', dst_file)
    return dst_file

def makeGoogleUrl(reportRadar, reportYear, reportMonthStr, reportDayStr):
    datestart = f"{reportYear}{reportMonthStr}{reportDayStr}000000"
    dateend = f"{reportYear}{reportMonthStr}{reportDayStr}235959"
    googleUrl = f"https://storage.googleapis.com/gcp-public-data-nexrad-l3/{reportYear}/{reportMonthStr}/{reportDayStr}/{reportRadar}/NWS_NEXRAD_NXL3_{reportRadar}_{datestart}_{dateend}.tar.gz"
    return googleUrl


def requestAndStreamSingleDay(reportRadar, day_obj, target_hours, abbrev='DAA'): #do it like this because the google API puts all of the hours of a single day into one tarball so ahve to do it separately for each day
    print('in requestAndStreamSingleDay')
    googleUrl = makeGoogleUrl(
        reportRadar, 
        day_obj.strftime("%Y"), 
        day_obj.strftime("%m"), 
        day_obj.strftime("%d")
    )
    best_files = {th: {"diff_seconds": float('inf'), "memory_file": None, "name": ""} for th in target_hours}
    print('lenght of target hours', len(target_hours))

    found_files = [] # found files essentially the same as best_files, but it will only include hours that contain data. best_files has every single hour; found; files is just those witwh data

    # print('target_hours:')
    # for th in target_hours:
    #     print("  -", th)
    # print('best files', best_files)
#################################       
# OG method: just grab the first file that matches the hour and hope for the best. this is what i had before i did the more complex "best file per hour" method below. leaving it here for reference in case i need to revert back for some reasonpraswde 
    
    print('going to request now', day_obj)
    try:
        # --- CACHE CHECK ---
        # Layer 1: in-process dict -- avoids even a disk read if this exact
        # (radar, day) was already touched earlier in this same run.
        if googleUrl in NEXRAD_TAR_CACHE:
            tar_bytes = NEXRAD_TAR_CACHE[googleUrl]
        else:
            # Layer 2: disk cache -- persists across reports, runs, and
            # crashes. This is the fix for the 27-hour runtime: previously
            # every report re-downloaded the full day tarball even if a
            # prior report (in a prior run) already pulled the same
            # (radar, day).
            raw_cache_path = _raw_tar_cache_path(reportRadar, day_obj)
            if os.path.exists(raw_cache_path) and os.path.getsize(raw_cache_path) > 0:
                print(f"[disk cache hit] {raw_cache_path}")
                with open(raw_cache_path, "rb") as f:
                    tar_bytes = f.read()
            else:
                print(f"[disk cache miss] downloading {googleUrl}")
                req = urllib.request.Request(googleUrl)
                with urllib.request.urlopen(req) as response:
                    tar_bytes = response.read()
                # Write atomically: download to a .partial name, then rename,
                # so a crash mid-download never leaves a corrupt cache file
                # that looks valid on the next run.
                tmp_path = raw_cache_path + ".partial"
                with open(tmp_path, "wb") as f:
                    f.write(tar_bytes)
                os.replace(tmp_path, raw_cache_path)
            NEXRAD_TAR_CACHE[googleUrl] = tar_bytes
        # -------------------

        # Read the tarball out of memory bytes instead of hitting the network stream
        with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r|gz") as tar:
            filesToGrab = []
                
            for member in tar:
                currFileName = member.name
                # print('currFileName', currFileName)
                splitted = currFileName.split("_")
                if len(splitted) < 4:
                    continue
                    
                dataType = splitted[2]
                dataTime = splitted[3]

                if abbrev in dataType: 
                    # print('curr file name', member.name)
                    # print('found file with correct abbrev', currFileName)
                    currFileYear = int(dataTime[:4])
                    currFileMonth = int(dataTime[4:6])
                    currFileDay = int(dataTime[6:8])
                    currFileHour = int(dataTime[8:10])
                    currFileMinute = int(dataTime[10:12])
                    fileDateTime = datetime(currFileYear, currFileMonth, currFileDay, currFileHour, currFileMinute)
                    # print('fileDatetime', fileDateTime)
                    ######### this prevDateTIme is from when was not doing the streaming        
                    # if prevDatetime <= fileDateTime <= aftDatetime:
                    #     filesToGrab.append(member)
                    #########

                        # if prevDatetime <= fileDateTime <= aftDatetime:
                        # filesToGrab.append(member)
                        # extracted_file = tar.extractfile(member)
                        # filesToGrab.append((member, extracted_file, fileDateTime))
                    # for target_hour in target_hours:
                    #     diff_seconds = abs((fileDateTime - target_hour).total_seconds())
                    #     if diff_seconds <1800:  # only consider files within 30 minutes of the target hour
                    #         if diff_seconds < best_files[target_hour]["diff_seconds"]:
                    #             print(f"Found a closer file for {target_hour}: {currFileName} (diff: {diff_seconds} seconds)")
                    for target_hour in target_hours:
                        # Define the absolute end of this specific hour (e.g., 17:59:59)
                        target_hour_end = target_hour + timedelta(minutes=59, seconds=59)
                        
                        # 1. Strictly bound it: The file MUST fall within this specific hour
                        if target_hour <= fileDateTime <= target_hour_end:
                            
                            # 2. Calculate how far the file is from the very end of the hour
                            diff_seconds = (target_hour_end - fileDateTime).total_seconds()
                            
                            # 3. Keep the file with the SMALLEST diff_seconds (the latest one in the hour)
                            if diff_seconds <900:  # only consider files within 30 minutes of the target hour
                                if diff_seconds < best_files[target_hour]["diff_seconds"]:
                                    # Optional: You can still enforce your 30-minute rule if you want to ensure 
                                    # the scan happened in the bottom half of the hour (diff_seconds < 1800)
                                    
                                    print(f"Found latest file for {target_hour}: {currFileName} ({diff_seconds}s from end of hour)")
                                    extracted_file = tar.extractfile(member)
                                    if extracted_file:
                                        #this is where actuall load the data
                                        fileBytes = extracted_file.read()
                                        # Update our "best found" dictionary
                                        best_files[target_hour]["diff_seconds"] = diff_seconds
                                        best_files[target_hour]["memory_file"] = io.BytesIO(fileBytes)
                                        best_files[target_hour]["name"] = currFileName
                                break  # no need to check other target hours once we've found a match
                    # else:
                        # print(f'{abbrev} not found in {dataType} for file {currFileName}')
                # if len(filesToGrab) > 0:
                #     print('files to grab', [f.name for f in filesToGrab])
                #     singleFileMember = filesToGrab[-1]
                #     print(f"Found {singleFileMember.name}! Loading to memory...")
                    
                #     extracted_file = tar.extractfile(singleFileMember)
                #     return io.BytesIO(extracted_file.read())
                # else:
                #     print("No radar file found in that time window.")
                #     return None
        # print('best files', best_files)
        # this just filters hou hours that nhave no data
        for target_hr in target_hours:
            if target_hours is None:
                print('target hour not found', target_hr)
            if best_files[target_hr]["memory_file"] is not None:
                found_files.append({
                    "name": best_files[target_hr]["name"],
                    "memory_file": best_files[target_hr]["memory_file"],
                    "target_hour": target_hr
                })
            else:
                print(f"No file found within 30 minutes of {target_hr}.")
    except Exception as e:
        print(f"Failed to stream radar: {e}")
    print('returning found files from the stream single day functions', len(found_files))
    return found_files

def get_lsr_window_bounds(df, time_col, windowSize_hours):
    #window edge is if it is the beginning or the end of the window
    datetimes = pd.to_datetime(df[time_col])
    deltaHours = windowSize_hours/2
    delta = pd.Timedelta(hours=deltaHours)
    # reportSplit = re.split('-|T|:|Z', validTime)
    start_times = datetimes - delta
    end_times = datetimes + delta
    
    return start_times, end_times
    reportYear, reportMonthStr, reportDayStr = reportSplit[0], reportSplit[1], reportSplit[2]
    reportHour, reportMinute, reportSecond = int(reportSplit[3]), int(reportSplit[4]), int(reportSplit[5])
    reportDatetime = datetime(int(reportYear), int(reportMonthStr), int(reportDayStr), reportHour, reportMinute, reportSecond)
    if windowEdge == 'start':
        targetDatetime = reportDatetime - timedelta(hours=deltaHours)
        return targetDatetime
    elif windowEdge == 'end':
        targetDatetime = reportDatetime + timedelta(hours=deltaHours)
        return targetDatetime
    else:
        print('window edge should be start or end')
        return None

def get_report_L3_data_stream(validTime, reportLat, reportLon, abbrev='DAA'):
    """
    Streams the NEXRAD tarball from Google Cloud and extracts the target 
    file directly into RAM, returning a Py-ART compatible file-like object.
    """
    print('in get_report_L3_data_stream', validTime, reportLat, reportLon)
    # 1. Get the Radar site (Make sure getRelevantRadar is imported!)
    from downloadGooglePrecip import getRelevantRadar
    reportRadar = getRelevantRadar(reportLat, reportLon)
    
    if reportRadar is None:
        print("No radar site found.")
        return None

    # 2. Parse the time
    reportSplit = re.split('-|T|:|Z', validTime)
    reportYear, reportMonthStr, reportDayStr = reportSplit[0], reportSplit[1], reportSplit[2]
    reportHour, reportMinute, reportSecond = int(reportSplit[3]), int(reportSplit[4]), int(reportSplit[5])

    datestart = f"{reportYear}{reportMonthStr}{reportDayStr}000000"
    dateend = f"{reportYear}{reportMonthStr}{reportDayStr}235959"

    # 3. Build Google URL
    googleUrl = f"https://storage.googleapis.com/gcp-public-data-nexrad-l3/{reportYear}/{reportMonthStr}/{reportDayStr}/{reportRadar}/NWS_NEXRAD_NXL3_{reportRadar}_{datestart}_{dateend}.tar.gz"
    print('google URL', googleUrl)

    # 4. Set up the time window (-20 mins to +20 mins)
    reportDatetime = datetime(int(reportYear), int(reportMonthStr), int(reportDayStr), reportHour, reportMinute, reportSecond)
    print('')
    print('')
    print('reportDatetime', reportDatetime, type(reportDatetime))
    print('')
    print('')

    prevDatetime = reportDatetime - timedelta(hours=6)
    aftDatetime = reportDatetime + timedelta(hours=6)
    print('prevDatetime', prevDatetime, type(prevDatetime))
    print('aftDatetime', aftDatetime, type(aftDatetime))
    print(f"Streaming from: {googleUrl}")
    start_day = prevDatetime.replace(hour=0, minute=0, second=0, microsecond=0)
    end_day = aftDatetime.replace(hour=0, minute=0, second=0, microsecond=0)

    # 2. Generate the array of unique day datetime objects
    unique_days = [
        start_day + timedelta(days=i) 
        for i in range((end_day - start_day).days + 1)
    ]
    print('start_day', start_day, 'endday', end_day)
    print('unique_days', unique_days)

    #####future nanette: doing this because the google tarball conatains multiple OHP files per hour and i just want the one at the top of the hour. also they are out of chronological order with is fun
    start_hour = prevDatetime.replace(minute=0, second=0, microsecond=0)
    end_hour = aftDatetime.replace(minute=0, second=0, microsecond=0)

    # We create a list of the specific 12 hours we actually want to find
    target_hours = [
        start_hour + timedelta(hours=i) 
        for i in range(int((end_hour - start_hour).total_seconds() // 3600) + 1)
    ]
    allExtractedFiles = []
    for day_obj in unique_days:
        # Call the single-day function
        # (googleUrl,  target_hours, abbrev='N1P')
        print('entering request adn stream single day')
        day_results = requestAndStreamSingleDay(reportRadar, day_obj, target_hours, abbrev)
        print('got out from requst and stream single day')
        
        # Add this day's results to our master list
        allExtractedFiles.extend(day_results)

    # Sort the master list chronologically just to be safe
    allExtractedFiles.sort(key=lambda x: x['target_hour'])

    return allExtractedFiles, target_hours

    

def getBasinPrecip(radarFile, abbrev):
    print('radarffile', radarFile)
    # f= open('googleCloudRadarData/2022_08_19_KICX_NWS_NEXRAD_NXL3_KICX_20220819000000_20220819235959.tar')
    # pyart.io
    # f = 'googleCloudRadarData/KSLC_NXUS65_GSMICX_202208190026'
    # g = 'nexradArchiveDownload/HAS012307002/0001/KSLC_SDUS85_DTAICX_202208182102'
    # h = 'nexradArchiveDownload/KSLC_SDUS55_DSPICX_202208192300'
    # i = 'nexradArchiveDownload/KSLC_SDUS55_DSPICX_202208192300'
    # # j = 'nexradArchiveDownload/KSLC_SDUS85_DSPICX_202208190932'
    # j = 'nexradArchiveDownload/KSLC_SDUS55_DSPICX_202208190952'
    # k = 'nexradArchiveDownload/KSLC_SDUS85_OHAICX_202208191901'
    l = 'nexradArchiveDownload/precipICXAug18/KSLC_SDUS85_DTAICX_202208182356'
    m = 'googleCloudRadarData/KSLC_SDUS85_DTAICX_202208191755'
    n =  'googleCloudRadarData/KSLC_SDUS35_N1PICX_202208191428'
    # field = 'radar_estimated_rain_rate'
    # radar = pyart.io.read_nexrad_level3(g)
    # radar = pyart.io.read_nexrad_level3(h)
    # radar = pyart.io.read_nexrad_level3(j)
    # radar = pyart.io.read_nexrad_level3(l)
    radar = pyart.io.read_nexrad_level3(radarFile)
    nSweeps = [0,1,2]
    # radar1 = radar.extract_sweeps(range(nSweeps))
    fields = radar.fields
    fieldKeys = list(radar.fields)
    # print('keys', fieldKeys[0])
    field = fieldKeys[0]
    # print(radar.iter_field(field))
    info = radar.info(level='s')
    grid = pyart.map.grid_from_radars(radar, grid_shape=(41,201,201), grid_limits=((0.,20000),(-100000., 100000),(-100000., 100000)))
    gridBigger = pyart.map.grid_from_radars(radar, grid_shape=(410,2010,2010), grid_limits=((0.,20000),(-100000., 100000),(-100000., 100000)))
    # print(radar.info(level='s'))
    pyart.io.write_grid_geotiff(grid, filename="test2", field=field)
    pyart.io.write_grid_geotiff(gridBigger, filename="test2Bigger", field=field)

    # def find_files(abbrev, search_path):
    #     for name in glob.glob(search_path):
    #         if name.find(abbrev) >= 0:
                # print('found file', name.find(abbrev))
                # print(name)
    # /home/nanette.hosenfeld/code/ffGrib/googleCloudRadarData/KSLC_NXUS65_GSMICX_202208190000

    # print('files', find_files('N1P', '/home/nanette.hosenfeld/code/ffGrib/googleCloudRadarData/*'))
    src_file = "test2.tif"
    dst_file = "test2warped.tif"
    # gdf = geopandas.read_file('confidence.shp')
    dst_crs = 'EPSG:4326'

        
    with rasterio.open(src_file) as src:
        transform, width, height = calculate_default_transform(
            src.crs, dst_crs, src.width, src.height, *src.bounds)
        kwargs = src.meta.copy()
        kwargs.update({
            'crs': dst_crs,
            'transform': transform,
            'width': width,
            'height': height
        })
    
        with rasterio.open(dst_file, 'w', **kwargs) as dst:
            for i in range(1, src.count + 1):
                reproject(
                    source=rasterio.band(src, i),
                    destination=rasterio.band(dst, i),
                    src_transform=src.transform,
                    src_crs=src.crs,
                    dst_transform=transform,
                    dst_crs=dst_crs,
                    resampling=Resampling.nearest)
    
    after = rasterio.open(dst_file)
    # print('crs', after.crs)
    # print(radar.get_field(0, 'radar_estimated_rain_rate'))
    # src = rasterio.open(dst_file)
    # pyplot.imshow(src.read(1))
    # pyplot.show()
    
    
    ############### basin code from findPolyForPoint.py ##########################
    
    sampleReports = json.load(open("sampleReports.json",))
    sampleReportsGdf = gpd.GeoDataFrame.from_features(sampleReports["features"], crs = "EPSG:4326")
    # have to do the [0] at the end because it comes back as a series and just want the point
    singleReportPoint = singleReport = sampleReportsGdf.loc[[0], "geometry"][0]
    # geom = singleReport["geometry"]
    # gdf.set_crs('epsg:4326')
    
    # rfcBasins = gpd.read_file('basin2')
    # rfcBasinsEpsg4326 = rfcBasins.to_crs("EPSG:4326")
    # reportBasin = rfcBasinsEpsg4326[rfcBasinsEpsg4326.contains(singleReportPoint)]
    
    # rfcBasins = gpd.read_file('basin2')
    rfcBasins = gpd.read_file('SLCSlotCanyonBasins')
    rfcBasinsEpsg4326 = rfcBasins.to_crs("EPSG:4326")
    slcFFMPBasins = 'basinShapefiles/ffmpBasins/slc/basins/FFMP_aggr_basins.shp'
    fnBasin = formatBasinShapefiles(slcFFMPBasins)
    reportBasin = fnBasin[rfcBasinsEpsg4326.contains(singleReportPoint)]
    
    print('fnbasin', fnBasin)
    
    
    ############################################################################
    
    reportBasinGeometry = reportBasin.iloc[0]["geometry"]
    reportBasinGeometryall = rfcBasinsEpsg4326["geometry"]
    if(type(reportBasinGeometry)) == shapely.geometry.polygon.Polygon:
        # print('change this!!!!!!!!!!')
        reportBasinGeometry = shapely.geometry.MultiPolygon([reportBasin.iloc[0]["geometry"]])
    # print('report basin geom', type(reportBasinGeometry))
    # print('reportBasinGeometry', reportBasinGeometry)
    
    with rasterio.open(dst_file) as src:
        out_imageRfcBasin, out_transformRfcBasin = rasterio.mask.mask(src, reportBasinGeometry, crop=True, all_touched=True)
        out_metaRfcBasin = src.meta  
        
    noNan = np.nan_to_num(out_imageRfcBasin)    
        
    out_metaRfcBasin.update({"driver": "GTiff",
                     "height": noNan.shape[1],
                     "width": noNan.shape[2],
                     "transform": out_transformRfcBasin})   
    
      
    # print('this array', noNan[0])
    noNanAr = noNan
    basinMax = np.max(noNan)
    basinAvg = np.average(noNan)
    basinMedian = np.median(noNan)
    basinMean = np.mean(noNan)
    basinSum = np.sum(noNan)
    basinSumNan = np.sum(out_imageRfcBasin)
    # basinMean = np.mean(noNan)
    basinHist = np.histogram(noNan)
    # tifFileName = f"RFCBasinOutput{radarFile}.tif"
    radName = radarFile.split("_")
    # tifFileName = "./outTifs/RFCBasinOuptut.tif"
    tifFileName = f"./outTifs/RFCBasinOuptut{radName[2]}{radName[3]}.tif"
    (values, other) = basinHist
    if basinSum > 0:
        with rasterio.open(tifFileName, "w", **out_metaRfcBasin) as dest:
            dest.write(out_imageRfcBasin)    
        src = rasterio.open(tifFileName)
        pyplot.imshow(src.read(1))
        pyplot.show()
    # print(out_imageRfcBasin, 'image')
    
    
    
    pyplot.hist
    # N_points = noNanAr.length
    # print(out_imageRfcBasin[0][0])
    
    # print(basinMax, basinAvg, basinMedian, basinMean, basinSum, basinSumNan)
    return (basinSum, out_imageRfcBasin)
    # print(noNanAr)
    # print(radar.fields[field]['data'])
    # pyart.graph.RadarMapDisplay(radar)
    
def getBasinPrecipNewer(radarFile, abbrev, reportBasinGeometry):
    # print('radarffile', radarFile)
    # f= open('googleCloudRadarData/2022_08_19_KICX_NWS_NEXRAD_NXL3_KICX_20220819000000_20220819235959.tar')
    # pyart.io
    # f = 'googleCloudRadarData/KSLC_NXUS65_GSMICX_202208190026'
    # g = 'nexradArchiveDownload/HAS012307002/0001/KSLC_SDUS85_DTAICX_202208182102'
    # h = 'nexradArchiveDownload/KSLC_SDUS55_DSPICX_202208192300'
    # i = 'nexradArchiveDownload/KSLC_SDUS55_DSPICX_202208192300'
    # # j = 'nexradArchiveDownload/KSLC_SDUS85_DSPICX_202208190932'
    # j = 'nexradArchiveDownload/KSLC_SDUS55_DSPICX_202208190952'
    # k = 'nexradArchiveDownload/KSLC_SDUS85_OHAICX_202208191901'
    l = 'nexradArchiveDownload/precipICXAug18/KSLC_SDUS85_DTAICX_202208182356'
    m = 'googleCloudRadarData/KSLC_SDUS85_DTAICX_202208191755'
    n =  'googleCloudRadarData/KSLC_SDUS35_N1PICX_202208191428'
    # field = 'radar_estimated_rain_rate'
    # radar = pyart.io.read_nexrad_level3(g)
    # radar = pyart.io.read_nexrad_level3(h)
    # radar = pyart.io.read_nexrad_level3(j)
    # radar = pyart.io.read_nexrad_level3(l)
    radar = pyart.io.read_nexrad_level3(radarFile)
    nSweeps = [0,1,2]
    # radar1 = radar.extract_sweeps(range(nSweeps))
    fields = radar.fields
    fieldKeys = list(radar.fields)
    # print('keys', fieldKeys[0])
    field = fieldKeys[0]
    # print(radar.iter_field(field))
    info = radar.info(level='s')
    grid = pyart.map.grid_from_radars(radar, grid_shape=(410,2010,2010), grid_limits=((0.,2000000),(-10000000., 10000000),(-10000000., 10000000)))
    # print(radar.info(level='s'))
    pyart.io.write_grid_geotiff(grid, filename="test2Bigger", field=field)

    # def find_files(abbrev, search_path):
    #     for name in glob.glob(search_path):
    #         if name.find(abbrev) >= 0:
                # print('found file', name.find(abbrev))
                # print(name)
    # /home/nanette.hosenfeld/code/ffGrib/googleCloudRadarData/KSLC_NXUS65_GSMICX_202208190000

    # print('files', find_files('N1P', '/home/nanette.hosenfeld/code/ffGrib/googleCloudRadarData/*'))
    src_file = "test2.tif"
    dst_file = "test2warpedBigger.tif"
    # gdf = geopandas.read_file('confidence.shp')
    dst_crs = 'EPSG:4326'

        
    with rasterio.open(src_file) as src:
        transform, width, height = calculate_default_transform(
            src.crs, dst_crs, src.width, src.height, *src.bounds)
        kwargs = src.meta.copy()
        kwargs.update({
            'crs': dst_crs,
            'transform': transform,
            'width': width,
            'height': height
        })
    
        with rasterio.open(dst_file, 'w', **kwargs) as dst:
            for i in range(1, src.count + 1):
                reproject(
                    source=rasterio.band(src, i),
                    destination=rasterio.band(dst, i),
                    src_transform=src.transform,
                    src_crs=src.crs,
                    dst_transform=transform,
                    dst_crs=dst_crs,
                    resampling=Resampling.nearest)
    
    after = rasterio.open(dst_file)
    # print('done with bigger')
    return 'hi'
    # print('crs', after.crs)
    # print(radar.get_field(0, 'radar_estimated_rain_rate'))
    # src = rasterio.open(dst_file)
    # pyplot.imshow(src.read(1))
    # pyplot.show()
    
    
    ############### basin code from findPolyForPoint.py ##########################
    
    # sampleReports = json.load(open("sampleReports.json",))
    # sampleReportsGdf = gpd.GeoDataFrame.from_features(sampleReports["features"], crs = 4326)
    # have to do the [0] at the end because it comes back as a series and just want the point
    # singleReportPoint = singleReport = sampleReportsGdf.loc[[0], "geometry"][0]
    # geom = singleReport["geometry"]
    # gdf.set_crs('epsg:4326')
    
    # rfcBasins = gpd.read_file('basin2')
    # rfcBasinsEpsg4326 = rfcBasins.to_crs("EPSG:4326")
    # reportBasin = rfcBasinsEpsg4326[rfcBasinsEpsg4326.contains(singleReportPoint)]
    
    # rfcBasins = gpd.read_file('basin2')
    # rfcBasins = gpd.read_file('SLCSlotCanyonBasins')
    # rfcBasinsEpsg4326 = rfcBasins.to_crs("EPSG:4326")
    # slcFFMPBasins = 'basinShapefiles/ffmpBasins/slc'
    # fnBasin = formatBasinShapefiles(slcFFMPBasins)
    # reportBasin = fnBasin[rfcBasinsEpsg4326.contains(singleReportPoint)]
    
    # print('fnbasin', fnBasin)
    
    
    ############################################################################
    
    # reportBasinGeometry = reportBasin.iloc[0]["geometry"]
    # reportBasinGeometryall = rfcBasinsEpsg4326["geometry"]
    # if(type(reportBasinGeometry)) == shapely.geometry.polygon.Polygon:
        # print('change this!!!!!!!!!!')
        # reportBasinGeometry = shapely.geometry.MultiPolygon([reportBasin.iloc[0]["geometry"]])
    # print('report basin geom', type(reportBasinGeometry))
    # print('reportBasinGeometry', reportBasinGeometry)
    
    with rasterio.open(dst_file) as src:
        out_imageRfcBasin, out_transformRfcBasin = rasterio.mask.mask(src, reportBasinGeometry, crop=True, all_touched=True)
        out_metaRfcBasin = src.meta  
        
    noNan = np.nan_to_num(out_imageRfcBasin)    
        
    out_metaRfcBasin.update({"driver": "GTiff",
                     "height": noNan.shape[1],
                     "width": noNan.shape[2],
                     "transform": out_transformRfcBasin})   
    
      
    # print('this array', noNan[0])
    
    noNanAr = noNan
    basinMax = np.max(noNan)
    basinAvg = np.average(noNan)
    basinMedian = np.median(noNan)
    basinMean = np.mean(noNan)
    basinSum = np.sum(noNan)
    basinSumNan = np.sum(out_imageRfcBasin)
    # basinMean = np.mean(noNan)
    basinHist = np.histogram(noNan)
    # tifFileName = f"RFCBasinOutput{radarFile}.tif"
    radName = radarFile.split("_")
    # tifFileName = "./outTifs/RFCBasinOuptut.tif"
    tifFileName = f"./outTifs/RFCBasinOuptut{radName[2]}{radName[3]}.tif"
    (values, other) = basinHist
    if basinSum > 0:
        with rasterio.open(tifFileName, "w", **out_metaRfcBasin) as dest:
            dest.write(out_imageRfcBasin)    
        src = rasterio.open(tifFileName)
        pyplot.imshow(src.read(1))
        pyplot.show()
    # print(out_imageRfcBasin, 'image')
    
    
    
    pyplot.hist
    # N_points = noNanAr.length
    # print(out_imageRfcBasin[0][0])
    
    # print(basinMax, basinAvg, basinMedian, basinMean, basinSum, basinSumNan)
    return (basinSum, out_imageRfcBasin)
    # print(noNanAr)
    # print(radar.fields[field]['data'])
    # pyart.graph.RadarMapDisplay(radar)    

def handleRadarMemoryFilesFOr_getBasinPrecipNewestGemini(radar_files_list, target_hours, basinGeometry, lsrId, save_debug_plots=False):
                
    print('in handleRadarMemoryFilesFOr_getBasinPrecipNewestGemini', lsrId, 'should have lsrId')
    radar_1hr_max = None
    radar_1hr_mean = None
    # print('radar_files_listradar_files_list', radar_files_list)
    hourlyPrecipArray = []
    hourlyFilenameArray = []

        
    # 2. Loop through the 12 hours one file at a time
    for file_info in radar_files_list:
        print('file infooooooo', file_info)
        print('processing file', file_info['name'], 'for target hour', file_info['target_hour'])
        single_hour_stream = file_info['memory_file']
        radar_file_name =  file_info['name']

        # print('single_hour_stream', single_hour_stream)
        
        # CRUCIAL: Rewind the virtual tape before handing it to Py-ART!
        single_hour_stream.seek(0)
        # print('single_hour_stream.seek(0)', single_hour_stream.seek(0))
        
        # 3. Calculate stats for THIS specific hour completely in RAM
        # print('going into the getBasinPrecipNewestGemini function for this file')
        radar_stats = getBasinPrecipNewestGemini(single_hour_stream, basinGeometry, lsrId, radar_file_name, save_debug_plots=save_debug_plots)
        currMax = radar_stats['radarMax']
        currMean = radar_stats['radarMean']
        currFileName = file_info['name']
        print(f"Stats for {file_info['name']}: {radar_stats}")
        print('curr max', currMax)
        print('')
        hourlyPrecipArray.append(currMax)
        hourlyFilenameArray.append(currFileName)

        
    if not hourlyPrecipArray:
        print("No precipitation data found.")
        return None

    # 2. Find the highest single hour value and its index position
    max_1hr_value = max(hourlyPrecipArray)
    max_idx = hourlyPrecipArray.index(max_1hr_value)
    max_1hr_time = hourlyFilenameArray[max_idx]
    
    print(f"Peak 1-hour precip is {max_1hr_value} at index {max_idx} ({max_1hr_time})")

    # 3. Sum the 3-hour window: 1 hour before, the max hour, 1 hour after
    # Index range needed: from (max_idx - 1) to (max_idx + 1)
    precip_3hr_sum = 0
    for i in range(max_idx - 1, max_idx + 2):
        if 0 <= i < len(hourlyPrecipArray):  # Keeps it safely inside the 0-11 index bounds
            precip_3hr_sum += hourlyPrecipArray[i]

    # 4. Sum the 6-hour window: 2 hours before, the max hour, 3 hours after
    # Index range needed: from (max_idx - 2) to (max_idx + 3)
    precip_6hr_sum = 0
    for i in range(max_idx - 2, max_idx + 4):  # range stop is exclusive, so +4 checks up to +3
        if 0 <= i < len(hourlyPrecipArray):  # Keeps it safely inside the 0-11 index bounds
            precip_6hr_sum += hourlyPrecipArray[i]

    # 5. Return all calculations
    return {
        "max_1hr_value": max_1hr_value,
        "max_1hr_time": max_1hr_time,
        "precip_3hr_sum": precip_3hr_sum,
        "precip_6hr_sum": precip_6hr_sum
    }
def getBasinPrecipNewestGemini(radarFile, reportBasinGeometry, lsrId, radar_file_name, save_debug_plots=False):
    print('\n--- In getBasinPrecipNewestGemini ---')
    print('lsr ID in the aove', lsrId)
    
    # 1. Read directly from the BytesIO stream
    # 1. Read directly from the BytesIO stream
    radar = pyart.io.read_nexrad_level3(radarFile)
    fieldKeys = list(radar.fields)
    field = fieldKeys[0]

    # --- NEW DYNAMIC GRID LIMITS ---
    # Find the radar center point
    radar_lat = radar.latitude['data'][0]
    radar_lon = radar.longitude['data'][0]
    
    # Extract the bounding box of your basin polygon (in degrees lat/lon)
    minx, miny, maxx, maxy = reportBasinGeometry.bounds
    
    # Convert the degrees difference to approximate meters relative to the radar
    lat_to_meters = 111000
    lon_to_meters = 111000 * np.cos(np.radians(radar_lat))
    
    y_min = (miny - radar_lat) * lat_to_meters - 15000  # Adding a 15km safety buffer
    y_max = (maxy - radar_lat) * lat_to_meters + 15000
    x_min = (minx - radar_lon) * lon_to_meters - 15000
    x_max = (maxx - radar_lon) * lon_to_meters + 15000

    # 2. Optimized localized gridding
    # grid = pyart.map.grid_from_radars(
    #     radar, 
    #     grid_shape=(1, 150, 150), # We can lower the shape dimension since the bounding box is small
    #     grid_limits=((0., 2000.), (y_min, y_max), (x_min, x_max)),
    #     roi_func='constant', 
    #     constant_roi=5000.0,
    #     gridding_algo='map_gates_to_grid'
    # )

    grid = pyart.map.grid_from_radars(
        radar, 
        grid_shape=(1, 500, 500), 
        grid_limits=((0., 10000.), (-400000., 400000.), (-400000., 400000.))
    )
    
    # 3. Use Python's built-in tempfile generator
    with tempfile.NamedTemporaryFile(suffix='.tif', delete=False) as src_temp, \
         tempfile.NamedTemporaryFile(suffix='.tif', delete=False) as dst_temp:
         
        src_file = src_temp.name
        dst_file = dst_temp.name

    try:
        # 4. Write to physical disk so Py-ART flushes properly
        pyart.io.write_grid_geotiff(grid, filename=src_file, field=field)

        # 5. Reproject to EPSG:4326
        dst_crs = 'EPSG:4326'
        with rasterio.open(src_file) as src:
            transform, width, height = calculate_default_transform(
                src.crs, dst_crs, src.width, src.height, *src.bounds)
            kwargs = src.meta.copy()
            kwargs.update({
                'crs': dst_crs,
                'transform': transform,
                'width': width,
                'height': height
            })
        
            with rasterio.open(dst_file, 'w', **kwargs) as dst:
                reproject(
                    source=rasterio.band(src, 1),
                    destination=rasterio.band(dst, 1),
                    src_transform=src.transform,
                    src_crs=src.crs,
                    dst_transform=transform,
                    dst_crs=dst_crs,
                    resampling=Resampling.nearest)
                    
        # 6. Mask with Basin Geometry
        if isinstance(reportBasinGeometry, shapely.geometry.polygon.Polygon):
            reportBasinGeometry = shapely.geometry.MultiPolygon([reportBasinGeometry])
        
        try:
            with rasterio.open(dst_file) as src:
                out_image, out_transform = rasterio.mask.mask(src, [mapping(reportBasinGeometry)], crop=True, all_touched=True)
                
            # 7. Safe Statistics Calculation
            # Convert all NaNs to 0.0 first so they don't break our > 0 logic
            out_image = np.nan_to_num(out_image, nan=0.0)
            
            # Only keep pixels with actual precipitation (>0)
            valid_pixels = out_image[out_image > 0]
            
            print(f"Max pixel in CROPPED basin: {np.max(out_image)}")
            print(f"Total valid rain pixels (>0): {len(valid_pixels)}")
            
            if len(valid_pixels) > 0:
                basinMean = np.mean(valid_pixels)
                basinMax = np.max(valid_pixels)
            else:
                basinMean = 0.0
                basinMax = 0.0
            if save_debug_plots:
                try:
                    fig, ax = plt.subplots(figsize=(10, 10))

                    # 1. Plot the reprojected radar raster grid (in EPSG:4326)
                    with rasterio.open(dst_file) as src_debug:
                        rio_show(src_debug, ax=ax, cmap='viridis', title=f"Mismatch: File vs Basin")

                    # 2. Overlay your basin geometry outline in a bold color
                    gpd.GeoSeries([reportBasinGeometry]).plot(ax=ax, facecolor='none', edgecolor='red', linewidth=2, label='Basin')

                    # 3. Save to a dedicated debug folder so the script doesn't freeze
                    os.makedirs('debug_plots/success', exist_ok=True)
                    # Clean up the filename to make it easy to find
                    clean_name = os.path.basename(radarFile) if isinstance(radarFile, str) else "streamed_radar"
                    plot_path = f"debug_plots/success/mismatch_{clean_name}_{lsrId}_{radar_file_name}.png"

                    plt.savefig(plot_path, bbox_inches='tight')
                    plt.close(fig)
                    print(f"📸 Diagnostic plot successfully saved to: {plot_path}")
                except Exception as plot_err:
                    print(f"Could not generate debug plot: {plot_err}")
            # --- VISUAL DEBUGGER END (gated behind save_debug_plots) ---
        except ValueError as e:
            # --- VISUAL DEBUGGER START ---
            
            
            print(f"⚠️ Overlap error caught.")
            if save_debug_plots:
                print("Generating diagnostic plot...")
                try:
                    fig, ax = plt.subplots(figsize=(10, 10))

                    # 1. Plot the reprojected radar raster grid (in EPSG:4326)
                    with rasterio.open(dst_file) as src_debug:
                        rio_show(src_debug, ax=ax, cmap='viridis', title=f"Mismatch: File vs Basin")

                    # 2. Overlay your basin geometry outline in a bold color
                    gpd.GeoSeries([reportBasinGeometry]).plot(ax=ax, facecolor='none', edgecolor='red', linewidth=2, label='Basin')

                    # 3. Save to a dedicated debug folder so the script doesn't freeze
                    os.makedirs('debug_plots/fail', exist_ok=True)
                    # Clean up the filename to make it easy to find
                    clean_name = os.path.basename(radarFile) if isinstance(radarFile, str) else "streamed_radar"
                    plot_path = f"debug_plots/fail/mismatch_{clean_name}_{lsrId}_{radar_file_name}.png"

                    plt.savefig(plot_path, bbox_inches='tight')
                    plt.close(fig)
                    print(f"📸 Diagnostic plot successfully saved to: {plot_path}")
                except Exception as plot_err:
                    print(f"Could not generate debug plot: {plot_err}")
            # --- VISUAL DEBUGGER END (gated behind save_debug_plots) ---
            
    finally:
        # 8. Clean up temp files safely
        if os.path.exists(src_file):
            os.remove(src_file)
        if os.path.exists(dst_file):
            os.remove(dst_file)

    print(f"Stats returned: Mean: {basinMean}, Max: {basinMax}")
    return {'radarMean': basinMean, 'radarMax': basinMax}

def getBasinPrecipNewerGemini_prestreaming(radarFile, reportBasinGeometry):
    # 1. Read the radar file 
    # (radarFile can now be a string path OR an io.BytesIO stream!)
    radar = pyart.io.read_nexrad_level3(radarFile)
    fieldKeys = list(radar.fields)
    field = fieldKeys[0]

    # 2. Create a properly sized grid for a 2D Level 3 product
    # Shape: (Z, Y, X). Z is 1 because N1P is a 2D surface product.
    # Limits: Z (0 to 10km), Y and X (-400km to 400km from radar)
    grid = pyart.map.grid_from_radars(
        radar, 
        grid_shape=(1, 500, 500), 
        grid_limits=((0., 10000.), (-400000., 400000.), (-400000., 400000.))
    )
    
    # 3. Write intermediate TIFF
    src_file = "temp_radar_grid.tif"
    dst_file = "temp_radar_warped.tif"
    pyart.io.write_grid_geotiff(grid, filename=src_file, field=field)

    # 4. Reproject to EPSG:4326
    dst_crs = 'EPSG:4326'
    with rasterio.open(src_file) as src:
        transform, width, height = calculate_default_transform(
            src.crs, dst_crs, src.width, src.height, *src.bounds)
        kwargs = src.meta.copy()
        kwargs.update({
            'crs': dst_crs,
            'transform': transform,
            'width': width,
            'height': height
        })
    
        with rasterio.open(dst_file, 'w', **kwargs) as dst:
            # We only need the first band for a 2D product
            reproject(
                source=rasterio.band(src, 1),
                destination=rasterio.band(dst, 1),
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=transform,
                dst_crs=dst_crs,
                resampling=Resampling.nearest)
                
    # 5. Mask with Basin Geometry
    # Ensure geometry is formatted correctly for Rasterio
    if type(reportBasinGeometry) == shapely.geometry.polygon.Polygon:
        reportBasinGeometry = shapely.geometry.MultiPolygon([reportBasinGeometry])

    with rasterio.open(dst_file) as src:
        # out_image, out_transform = rasterio.mask.mask(src, reportBasinGeometry, crop=True, all_touched=True)
        out_image, out_transform = rasterio.mask.mask(src, [mapping(reportBasinGeometry)], crop=True, all_touched=True)
        
    # 6. Calculate correct statistics (ignoring nodata values)
    # Py-ART often sets nodata to highly negative numbers or 0 depending on the file
    valid_pixels = out_image[(out_image > 0) & (out_image != src.nodata)]
    
    if len(valid_pixels) > 0:
        basinMean = np.mean(valid_pixels)
        basinMax = np.max(valid_pixels)
    else:
        basinMean = 0
        basinMax = 0
        
    # Clean up temp files (optional but recommended)
    os.remove(src_file)
    os.remove(dst_file)

    # Return the mean and max so you can compare directly with AORC
    return {'radarMean': basinMean, 'radarMax': basinMax}

def get_mrms_accumulations(valid_time_str, basinGeometry, product, lsrId):
    """
    Downloads and computes 1-hr, 3-hr, and 6-hr MRMS max accumulation values 
    completely in-memory and in parallel.
    
    Windows relative to peak time:
      1-hr: Peak hour [0]
      3-hr: [-1, 0, +1]
      6-hr: [-2, -1, 0, +1, +2, +3]
    """
    if not valid_time_str:
        return None, None, None

    dt_center = datetime.strptime(valid_time_str, "%Y-%m-%dT%H:%M:%SZ")
    
    # Define the 6 hourly offsets we need to download
    hour_offsets = [-2, -1, 0, 1, 2, 3]
    
    # Standardize geometry to MultiPolygon as your original code did
    if isinstance(basinGeometry, shapely.geometry.polygon.Polygon):
        basinGeometry = shapely.geometry.MultiPolygon([basinGeometry])
    geom_mapping = [mapping(basinGeometry)]

    # Worker function to download and crop a single hour in memory
    def fetch_hour_grid(offset):
        dt = dt_center + timedelta(hours=offset)
        y, m, d, h = dt.strftime("%Y"), dt.strftime("%m"), dt.strftime("%d"), dt.strftime("%H")
        filename = f"{product}_00.00_{y}{m}{d}-{h}0000.grib2.gz"
        url = f"https://mtarchive.geol.iastate.edu/{y}/{m}/{d}/mrms/ncep/{product}/{filename}"
        
        try:
            # --- CACHE CHECK ---
            if url in MRMS_GRIB_CACHE:
                grib_bytes = MRMS_GRIB_CACHE[url]
            else:
                # Download and decompress only if missing from cache
                with urllib.request.urlopen(url, timeout=10) as response:
                    compressed_bytes = response.read()
                with gzip.GzipFile(fileobj=io.BytesIO(compressed_bytes)) as gz:
                    grib_bytes = gz.read()
                MRMS_GRIB_CACHE[url] = grib_bytes
            # -------------------
            
            # Read and mask GRIB completely out of virtual memory
            with rasterio.MemoryFile(grib_bytes) as memfile:
                with memfile.open() as src:
                    out_image, _ = rasterio.mask.mask(src, geom_mapping, crop=True, all_touched=True)
                    grid = out_image[0]
                    grid[grid < 0] = 0.0
                    return offset, grid
        except Exception as e:
            print(f"MRMS download failed for offset {offset} ({y}-{m}-{d} {h}Z): {e}")
            return offset, None

    # Execute all 6 network downloads concurrently in parallel threads
    grid_dict = {}
    with ThreadPoolExecutor(max_workers=6) as executor:
        results = executor.map(fetch_hour_grid, hour_offsets)
        for offset, grid in results:
            grid_dict[offset] = grid

    # Verify we got at least the center peak hour to proceed
    if grid_dict.get(0) is None:
        print(f"Critical Error: Base peak hour (offset 0) missing for MRMS {product}.")
        return None, None, None

    # Get a reference grid shape to handle missing hours gracefully
    grid_shape = grid_dict[0].shape
    for offset in hour_offsets:
        if grid_dict[offset] is None:
            grid_dict[offset] = np.zeros(grid_shape) # Fallback to zeros if an hour failed

    # --- 1-Hour Calculation ---
    mrms_1hr_max = round(np.max(grid_dict[0]) / 25.4, 4)

    # --- 3-Hour Accumulation --- (Hours: -1, 0, 1)
    grid_3hr = grid_dict[-1] + grid_dict[0] + grid_dict[1]
    mrms_3hr_max = round(np.max(grid_3hr) / 25.4, 4)

    # --- 6-Hour Accumulation --- (Hours: -2, -1, 0, 1, 2, 3)
    grid_6hr = sum(grid_dict[offset] for offset in hour_offsets)
    mrms_6hr_max = round(np.max(grid_6hr) / 25.4, 4)

    return mrms_1hr_max, mrms_3hr_max, mrms_6hr_max

def get_mrms_1hr_max(valid_time_str, basinGeometry, product):
    """
    Downloads IEM MRMS GRIB2, masks to basin, and returns max precip in inches.
    Products: 'RadarOnly_QPE_01H' or 'MultiSensor_QPE_01H_Pass2'
    """
    dt = datetime.strptime(valid_time_str, "%Y-%m-%dT%H:%M:%SZ")
    y, m, d, h = dt.strftime("%Y"), dt.strftime("%m"), dt.strftime("%d"), dt.strftime("%H")
    
    filename = f"{product}_00.00_{y}{m}{d}-{h}0000.grib2.gz"
    url = f"https://mtarchive.geol.iastate.edu/{y}/{m}/{d}/mrms/ncep/{product}/{filename}"
    
    temp_gz = f"temp_{product}.grib2.gz"
    temp_grib = f"temp_{product}.grib2"
    
    try:
        urllib.request.urlretrieve(url, temp_gz)
        with gzip.open(temp_gz, 'rb') as f_in:
            with open(temp_grib, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
                
        if type(basinGeometry) == shapely.geometry.polygon.Polygon:
            basinGeometry = shapely.geometry.MultiPolygon([basinGeometry])
            
        with rasterio.open(temp_grib) as src:
            out_image, _ = rasterio.mask.mask(src, [mapping(basinGeometry)], crop=True, all_touched=True)
            
        # MRMS nodata is typically negative
        valid_pixels = out_image[out_image >= 0]
        
        # Clean up temp files
        if os.path.exists(temp_gz): os.remove(temp_gz)
        if os.path.exists(temp_grib): os.remove(temp_grib)
        
        if len(valid_pixels) > 0:
            return round(np.max(valid_pixels) / 25.4, 4) # Convert mm to inches
            
    except Exception as e:
        print(f"MRMS {product} failed for {valid_time_str}: {e}")
        
    return None
def find_files(abbrev, search_path):
    fileList = []
    for name in glob.glob(search_path):
        if name.find(abbrev) >= 0:
            # print('found file', name.find(abbrev))
            # print(name)    
            useName = name.split('ffGrib/')
            fileList.append(useName[1])
    return fileList

# abbrev = 'N1P'
# abbrev = 'NTP'

def workingRunFile(fileLoc = '/home/nanette.hosenfeld/code/ffGrib/googleCloudRadarData/*'):
    resultObj = {'N1P':[], 'NTP':[]}
    resultObj1 = {}
    n1Par = []
    ntpAr = []
    ntpTimeAr = []
    # SRs# for currFile in fileList:
    abbrevAr = ['N1P', 'NTP']    
    # abbrevAr = ['N1P']    
    emptyAr = []
    for abbrev in abbrevAr:
        # print('abb', abbrev)
        fileList = find_files(abbrev, fileLoc)
        # fileList = find_files(abbrev, '/home/nanette.hosenfeld/code/ffGrib/googleCloudRadarData/20220819/*')
        shortList = [fileList[0], fileList[1], fileList[2]]
        mediumList = []
        i = 190
        while i <220:
            mediumList.append(fileList[i])
            i += 1
            
            
        
        # for currFile in mediumList:
        for currFile in shortList:
            # getBasinPrecip(currFile)
            print('curr file', currFile)
            currFileDate = currFile.split("_")[3]
            if currFileDate not in resultObj1:
                resultObj1[currFileDate] = {}
            # print('date', currFileDate)
            (precipResult, outImg) = getBasinPrecip(currFile, abbrev)
            # print('precip recut', precipResult)
            if precipResult > 0:
                resultObj[abbrev].append(precipResult)
                if abbrev == 'N1P':
                    n1Par.append(precipResult)
                else:
                    ntpAr.append(precipResult)
                    ntpTimeAr.append(currFileDate)
                    
                # print('i am obaboe sero', precipResult)
            else:
                emptyAr.append(precipResult)
            # resultObj[currFile] = precipResult
            resultObj1[currFileDate][abbrev] = precipResult
    # getBasinPrecip('googleCloudRadarData/KSLC_SDUS35_N1PICX_202208191428')
    allValsSorted = {'NTP':[], 'N1P':[]}
    allTimesInOrder = sorted(resultObj1.keys())
    for blah in allTimesInOrder:
        timeResult = resultObj1[blah]
        for abbrev1 in timeResult:
            hmm = f"{abbrev1}times"
            if not hmm in allValsSorted:
                allValsSorted[hmm] = []
            print('timeResult', timeResult, 'allValsSorted', allValsSorted, 'abbrev1', abbrev1, 'abbrev1timeResult', timeResult[abbrev1])
            allValsSorted[abbrev1].append(timeResult[abbrev1])
            allValsSorted[hmm].append(blah)
            
        # print('blah', resultObj1[blah])
        
# workingRunFile()        
# getRadar('googleCloudRadarData/20220819/kicx/KSLC_SDUS35_N1PICX_202208191428')
if __name__ == "__main__":
    
    get_report_L3_data_stream('2023-08-26T21:40:00Z', 38.21, -111.16)