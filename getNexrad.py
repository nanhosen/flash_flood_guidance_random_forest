#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu Sep 15 12:27:31 2022

@author: nanette.hosenfeld
"""
import tempfile
import pyart
import os
import glob
import rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
from rasterio.mask import mask
from matplotlib import pyplot
import geopandas as gpd
import json
import shapely
from shapely.geometry import shape, GeometryCollection, MultiPolygon, mapping
from shapely import wkt
import numpy
from getBasinPrecip import formatBasinShapefiles
from getAORC import getAorcTime
from shapely.geometry import mapping
import urllib.request
import gzip
import shutil
import numpy as np
from datetime import datetime, timedelta
import io
import tarfile
import re
from rasterio.io import MemoryFile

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
    print(numpy.amin(gatex))
    xmin = numpy.amin(gatex)
    xmax = numpy.amax(gatex)
    ymin = numpy.amin(gatey)
    ymax = numpy.amax(gatey)
    zmin = numpy.amin(gatez)
    zmax = numpy.amax(gatez)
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
        req = urllib.request.Request(googleUrl)
        with urllib.request.urlopen(req) as response:
            with tarfile.open(fileobj=response, mode="r|gz") as tar:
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
        print('best files', best_files)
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
    print('allExtractedFiles', allExtractedFiles)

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
        
    noNan = numpy.nan_to_num(out_imageRfcBasin)    
        
    out_metaRfcBasin.update({"driver": "GTiff",
                     "height": noNan.shape[1],
                     "width": noNan.shape[2],
                     "transform": out_transformRfcBasin})   
    
      
    # print('this array', noNan[0])
    noNanAr = noNan
    basinMax = numpy.max(noNan)
    basinAvg = numpy.average(noNan)
    basinMedian = numpy.median(noNan)
    basinMean = numpy.mean(noNan)
    basinSum = numpy.sum(noNan)
    basinSumNan = numpy.sum(out_imageRfcBasin)
    # basinMean = numpy.mean(noNan)
    basinHist = numpy.histogram(noNan)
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
        
    noNan = numpy.nan_to_num(out_imageRfcBasin)    
        
    out_metaRfcBasin.update({"driver": "GTiff",
                     "height": noNan.shape[1],
                     "width": noNan.shape[2],
                     "transform": out_transformRfcBasin})   
    
      
    # print('this array', noNan[0])
    
    noNanAr = noNan
    basinMax = numpy.max(noNan)
    basinAvg = numpy.average(noNan)
    basinMedian = numpy.median(noNan)
    basinMean = numpy.mean(noNan)
    basinSum = numpy.sum(noNan)
    basinSumNan = numpy.sum(out_imageRfcBasin)
    # basinMean = numpy.mean(noNan)
    basinHist = numpy.histogram(noNan)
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

def handleRadarMemoryFilesFOr_getBasinPrecipNewestGemini(radar_files_list,target_hours, basinGeometry):
                
    print('in handleRadarMemoryFilesFOr_getBasinPrecipNewestGemini')
    radar_1hr_max = None
    radar_1hr_mean = None
    print('radar_files_listradar_files_list', radar_files_list)

        
    # 2. Loop through the 12 hours one file at a time
    for file_info in radar_files_list:
        print('processing file', file_info['name'], 'for target hour', file_info['target_hour'])
        single_hour_stream = file_info['memory_file']

        print('single_hour_stream', single_hour_stream)
        
        # CRUCIAL: Rewind the virtual tape before handing it to Py-ART!
        single_hour_stream.seek(0)
        # print('single_hour_stream.seek(0)', single_hour_stream.seek(0))
        
        # 3. Calculate stats for THIS specific hour completely in RAM
        print('going into the getBasinPrecipNewestGemini function for this file')
        radar_stats = getBasinPrecipNewestGemini(single_hour_stream, basinGeometry)
        currMax = radar_stats['radarMax']
        currMean = radar_stats['radarMean']
        print(f"Stats for {file_info['name']}: {radar_stats}")
        print('curr max', currMax)
        print('')

        
        # 4. If this hour is heavier than our previous record, update our peak variables!
        if currMax is not None:
            if radar_1hr_max is None or currMax > radar_1hr_max:
                radar_1hr_max = currMax
                radar_1hr_mean = currMean  # Keep the mean corresponding to the max
                print(f"New 1-hr max found: {radar_1hr_max} with mean {radar_1hr_mean} from file {file_info['name']}")
        else:
            print(f"No valid radar data found in file {file_info['name']}. Skipping.")
    return {'radarMax': radar_1hr_max, 'radarMean': radar_1hr_mean}
def getBasinPrecipNewestGemini(radarFile, reportBasinGeometry):
    print('\n--- In getBasinPrecipNewestGemini ---')
    
    # 1. Read directly from the BytesIO stream
    radar = pyart.io.read_nexrad_level3(radarFile)
    fieldKeys = list(radar.fields)
    field = fieldKeys[0]

    # 2. CRITICAL FIX: 2D Gridding Parameters!
    # Lower Z-limits to surface level (0 to 2000m) and set a Radius of Influence (roi) 
    # so Py-ART actually captures the sparse Level 3 gates.
    grid = pyart.map.grid_from_radars(
        radar, 
        grid_shape=(1, 500, 500), 
        grid_limits=((0., 2000.), (-400000., 400000.), (-400000., 400000.)),
        roi_func='constant', 
        constant_roi=5000.0,
        gridding_algo='map_gates_to_grid' # previous time 266.2960844039917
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
        basinMean = numpy.mean(valid_pixels)
        basinMax = numpy.max(valid_pixels)
    else:
        basinMean = 0
        basinMax = 0
        
    # Clean up temp files (optional but recommended)
    os.remove(src_file)
    os.remove(dst_file)

    # Return the mean and max so you can compare directly with AORC
    return {'radarMean': basinMean, 'radarMax': basinMax}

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