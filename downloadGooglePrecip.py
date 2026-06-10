#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Sep 16 14:26:21 2022

@author: nanette.hosenfeld
"""

import geopandas as gpd
import re
import datetime
import subprocess
from subprocess import check_output
import tarfile
from os.path import exists
from shapely.geometry import Point
# testLonAr = [-116.03] 
# testLatAr = [38.01]
# testLonAr = [-111.61] 
# testLatAr = [37.909]

# pointGeoseriesSLCMultiple = gpd.GeoSeries.from_xy(testLonAr,  testLatAr, crs = 'EPSG:4326')
# df = gpd.read_file('radarCoverageShp/radarCoverageID.geojson', mask=pointGeoseriesSLCMultiple, crs = 'EPSG:4326')
# # print(df.iloc[0])
# # print(df.first_valid_index())
# thing = df.first_valid_index()
# # print(df.iloc[thing]['CSITEICAO'])

def runcmd(cmd, verbose = False, *args, **kwargs):

    process = subprocess.Popen(
        cmd,
        stdout = subprocess.PIPE,
        stderr = subprocess.PIPE,
        text = True,
        shell = True
    )
    std_out, std_err = process.communicate()
    if verbose:
        print(std_out.strip(), std_err)
    pass

def getRelevantRadar(lat,lon):
    print('in getting relevant radar for lat', lat, 'lon', lon)
    # gdf_all = gpd.read_file('radarCoverageShp/radarCoverageID.geojson')
    
    # gdf_all.to_file('radarCoverageShp/radarCoverageID.gpkg', driver='GPKG')
    # print('done with geopackage')
    # print('thislat', lat, 'lon', lon)
    pointGeoseriesSLCMultiple = gpd.GeoSeries.from_xy([lon],  [lat], crs = 'EPSG:4326')
    floodPoint = Point(lon, lat)
    search_buffer = floodPoint.buffer(1) 
    # projectedPoint = pointGeoseriesSLCMultiple.iloc[0]
    # print(pointGeoseriesSLCMultiple)
    # gdf = gpd.read_file('radarCoverageShp/radarCoverageID.geojson', mask=pointGeoseriesSLCMultiple, crs = 'EPSG:4326')
    gdf = gpd.read_file('radarCoverageShp/radarCoverageID.gpkg', bbox=search_buffer)
    if gdf.empty:
        print('no radar found in buffer, lo siento', lat, lon)
    gdf_projected = gdf.to_crs(epsg=3857)
    pointSeries = gpd.GeoSeries([floodPoint], crs='EPSG:4326').to_crs(epsg=3857)
    projectedPoint = pointSeries.iloc[0]

    _, nearestIndex = gdf_projected.sindex.nearest(projectedPoint, return_all=False)
    # print("_", _)
    # print("nearest index", nearestIndex)
    # centroids = gdf.geometry.centroid
    # centroids = centroids.to_crs('EPSG:4326')
    # gdf = gpd.GeoDataFrame(df, geometry='geometry')
    # print('dfhead', df.head())
    # firstIndex = gdf.first_valid_index()
    # nearest_index = gdf.sindex.nearest(projectedPoint)
    closest_polygon = gdf.iloc[nearestIndex[0]]
    # print('closest polygon', closest_polygon, type(closest_polygon))
    # print('closest polygon', closest_polygon['CSITEICAO'], type(closest_polygon['CSITEICAO']))
    # print('first index', firstIndex)
    # print('i am none', firstIndex is None)
    # print(df.iloc[firstIndex])
    # if firstIndex is None:
    #     return None
    # else:
    if 'CSITEICAO' in closest_polygon and closest_polygon['CSITEICAO'] is not None:
        print('current script radar', closest_polygon['CSITEICAO'])
        # print(type(closest_polygon['CSITEICAO']))
        return closest_polygon['CSITEICAO']
    else:
        return None
    
def downloadDataFile(validTime, reportLat, reportLon):
    # print('reportlat', reportLat, 'lon', reportLon)
    
# neww = getRelevantRadar(37.909, -111.61)    
    # validTime = "2022-08-19T20:30:00Z"
    reportSplit = re.split('-|T|:|Z', validTime)
    reportYear = int(reportSplit[0])
    reportYearStr = reportSplit[0]
    reportMonthStr = reportSplit[1]
    reportMonth = int(reportSplit[1])
    reportDay = int(reportSplit[2])
    reportDayStr = reportSplit[2]
    reportHour = int(reportSplit[3])
    reportMinute = int(reportSplit[4])
    reportSecond = int(reportSplit[5])
    datestart = f"{reportYear}{reportMonthStr}{reportDayStr}000000"
    dateend = f"{reportYear}{reportMonthStr}{reportDayStr}235959"
    
    # reportLat = 37.909
    # reportLon = -111.61
    
    # reportRadar = 'KIWA'
    print('hi')
    reportRadar = getRelevantRadar(reportLat, reportLon)
    print('report radar', reportRadar)
    
    if reportRadar is None:
        print('cannot download file didnt fine radar')
        return None
    else:
        # print('donwloading file')
        googleUrl = f"https://storage.googleapis.com/gcp-public-data-nexrad-l3/{reportYear}/{reportMonthStr}/{reportDayStr}/{reportRadar}/NWS_NEXRAD_NXL3_{reportRadar}_{datestart}_{dateend}.tar.gz"
        print('googleUrl', googleUrl)
        saveName = f'NWS_NEXRAD_NXL3_{reportRadar}_{datestart}_{dateend}.tar.gz'
        savePath = 'googleCloudRadarData/testDownload'
        saveStr = f'{savePath}/{saveName}'
        # if exists(saveStr):
        #     print('already downloaded google file')
        # else:
        #     print('need to download file')
        dynamicCmd = f'wget -c -O {savePath}/{saveName} {googleUrl}'
        # print('this is the command', dynamicCmd)
        # cmd = (
        #     'wget' + googleUrl
        # )
        # cmd = (
        #     'wget -L -O ' + savePath + saveName + ' ' + googleUrl
        # )
        # subprocess.run(cmd, shell=True)
        # subprocess.run(["wget", "-r", "-nc", "-P", saveStr, googleUrl])
        # subprocess.run(["wget", "-r", "-nc", "-P", saveStr, googleUrl])
        runcmd(dynamicCmd)
        print('file downloaded', f'{savePath}/{saveName}')
        return f'{savePath}/{saveName}'

def getSingleFile(tarPath, reportTime, abbrev = 'NTP'):
    tar = tarfile.open(tarPath)
    tarMembers = tar.getnames()
    savePath = 'googleCloudRadarData/testDownload/'
    extractPath = 'googleCloudRadarData/testDownload/extractTest'
    # tar.list
    # print(tarMembers)
    # print('tarPath get single file input', tarPath)
    reportSplit = re.split('-|T|:|Z', reportTime)
    reportYear = int(reportSplit[0])
    reportMonth = int(reportSplit[1])
    reportDay = int(reportSplit[2])
    reportHour = int(reportSplit[3])
    reportMinute = int(reportSplit[4])
    reportSecond = int(reportSplit[5])
    # reportDelta = datetime.timedelta(hours=1)
    reportDelta = datetime.timedelta(minutes=20)
    reportDeltaAft = datetime.timedelta(minutes=20)
    # print(reportYear, reportMonth, reportDay, reportHour, reportMinute, reportSecond)
    reportDatetime = datetime.datetime(reportYear, reportMonth, reportDay, reportHour, reportMinute, reportSecond)
    prevDatetime = reportDatetime - reportDelta
    aftDatetime = reportDatetime + reportDeltaAft
    # print(reportDelta, reportDatetime, prevDatetime)
    filesToGrab = []
    print('searching tar files')
    for currFileName in tarMembers:
        # print('currFileName', currFileName)
        splitted = currFileName.split("_")
        dataType = splitted[2]
        dataTime = splitted[3]
        # if len(dataType.split(abbrev)) > 1 or len(dataType.split('N1P')) > 1:
        if len(dataType.split(abbrev)) > 1: 
            currFileYear = int(dataTime[:4])
            currFileMonth = int(dataTime[4:6])
            currFileDay = int(dataTime[6:8])
            currFileHour = int(dataTime[8:10])
            currFileMinute = int(dataTime[10:12])
            fileDateTime = datetime.datetime(currFileYear, currFileMonth, currFileDay, currFileHour, currFileMinute)
            # print('fileDateTiem', fileDateTime)
            # if fileDateTime >= prevDatetime and fileDateTime <= reportDatetime:
            # filesToGrab.append(currFileName)
            if fileDateTime >= prevDatetime and fileDateTime <= aftDatetime:
                # print('in time window', fileDateTime, currFileName)
                filesToGrab.append(currFileName)
    extracted = None                
    if len(filesToGrab) >0:
        singleFileName = filesToGrab[-1]
        
        singleFile = tar.getmember(singleFileName)
        # print('single file name;', singleFileName)
        extracted = tar.extractall(extractPath, members=[singleFile])
        # print('extracted', extracted)
    # print('i extraced a file from the tar path here',  f"{extractPath}/{singleFileName}")
        return f"{extractPath}/{singleFileName}"
    else:
        print('no tif found or something #############################################from download google precip line 158 ish')
        return False
    
    # print(googleUrl)
    
    # fileName = 'googleCloudRadarData/testDownload/test18.tar.gz'


# https://storage.googleapis.com/gcp-public-data-nexrad-l3/2022/08/19/KICX/NWS_NEXRAD_NXL3_KICX_20220819000000_20220819235959.tar.gz
# https://storage.cloud.google.com/gcp-public-data-nexrad-l3/2022/8/19/KICX/NWS_NEXRAD_NXL3_KICX_2022819000000_2022819235959.tar.gz


# mine
# https://storage.googleapis.com/gcp-public-data-nexrad-l3/2022/8/19/KICX/NWS_NEXRAD_NXL3_KICX_2022819000000_2022819235959.tar.gz
# https://storage.googleapis.com/gcp-public-data-nexrad-l3/2022/08/19/KICX/NWS_NEXRAD_NXL3_KICX_20220819000000_20220819235959.tar.gz

# real
		
# downloadDataFile("2023-08-25T22:16:00Z", 38.34, -111.54)
    # print('reportlat', reportLat, 'lon', reportLon)
    
# neww = getRelevantRadar(37.909, -111.61)    
    # validTime = "2022-08-19T20:30:00Z"

if __name__ == "__main__":
    getRelevantRadar(39.38, -111.08)