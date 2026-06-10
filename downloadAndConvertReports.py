#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Sep 16 14:26:21 2022

@author: nanette.hosenfeld
"""
from downloadGooglePrecip import downloadDataFile
from downloadGooglePrecip import getSingleFile
from downloadGooglePrecip import getRelevantRadar
import geopandas as gpd
import re
import os
import datetime
import subprocess
import tarfile
from getLSRsLoop import LsrStuff
from getNexrad import getRadar
from os.path import exists


# p1 = LsrStuff(202208010000, 202208190600, 'SLC')
# sampleReports = p1.getFloodReports()

# # firstReport = sampleReports[0]
# firstReport = sampleReports[13]
# latLon = firstReport['geometry']['coordinates']
# validTime = firstReport['properties']['valid']
# reportLat = latLon[1]
# reportLon = latLon[0]

# radarDataPath = downloadDataFile(validTime, reportLat, reportLon)

# tifPath = radarDataPath.split('.')
# print('radarDataPath', radarDataPath)
# # singleFile = gebbtSingleFile(radarDataPath, validTime, 'N1P')
# singleFile = getSingleFile(radarDataPath, validTime, 'NTP')
# # singleFile.open()
# nowImaTif = getRadar(singleFile)

# filenmae_re  KIWA_......_NTP..._202171522...tif
# filenmae_re1 KPSR_......_NTP..._2021071522...tif

# filenmae_re  KIWA_......_NTP..._2021071522...tif
# filenmae_re1 KPSR_......_NTP..._2021071522...tif
# print('nowImatif', nowImaTif)
def findTif(validTime, reportLat, reportLon):
    print('finding tif', validTime, reportLat, reportLon)
    lsrRadar = getRelevantRadar(reportLat,reportLon)
    extractPath = 'googleCloudRadarData/testDownload/extractTest'
    reportSplit = re.split('-|T|:|Z', validTime)
    reportYear = reportSplit[0]
    reportMonth = reportSplit[1]
    reportDay = reportSplit[2]
    reportHour = reportSplit[3]
    reportMinute = reportSplit[4]
    reportSecond = reportSplit[5]
    # reportDelta = datetime.timedelta(hours=1)
    reportDelta = datetime.timedelta(minutes=20)
    reportDeltaAft = datetime.timedelta(minutes=20)
    filename_re1 = 'KPSR_......_NTP..._2021071522...tif'
    filename_re = rf'KPSR_......_NTP..._{reportYear}{reportMonth}{reportDay}{reportHour}...tif'
    # filename_re = rf'{lsrRadar}_......_NTP..._{reportYear}{reportMonth}{reportDay}{reportHour}...tif'
    print('filenmae_re', filename_re)
    print('filenmae_re1', filename_re1)
    for filename in os.listdir(extractPath):
        if re.search(filename_re, filename):
            print('tif exists', filename)
        # else:
        #     print('no tiff found')
    # print(reportYear, reportMonth, reportDay, reportHour, reportMinute, reportSecond)
    # reportDatetime = datetime.datetime(reportYear, reportMonth, reportDay, reportHour, reportMinute, reportSecond)
    # prevDatetime = reportDatetime - reportDelta
    # aftDatetime = reportDatetime + reportDeltaAft
    # print(reportDelta, reportDatetime, prevDatetime)
    print('radar', lsrRadar)

def getTif(validTime, reportLat, reportLon):
    # print('validTime', validTime, reportLat, reportLon)
    print('in get tif')
    # gets loaction of full tiff tar
    radarDataPath = downloadDataFile(validTime, reportLat, reportLon)
    
    print('radar data saved here as tar:', radarDataPath)
    if radarDataPath is None:
        return None
    else:
        print('i have the radar data 49')
        tifPath = radarDataPath.split('.')[0]
        # print('radarDataPath where i am looking for tar file', radarDataPath)
        # singleFile = getSingleFile(radarDataPath, validTime, 'N1P')
        singleFile = getSingleFile(radarDataPath, validTime, 'DAA')
        # print('this is where the extracted radar file is', singleFile)
        print('')
        print('')
        print('5555%%%single file bal', singleFile)
        print('')
        if singleFile == False:
            print('single file is not true returning none', singleFile)
            return None
            
        else:
            
            print('single file is not faflse gong to make or get tif 58')
            checkFileLocation = f"{singleFile}.tif"
            print('this is where the tif should be stored 56', checkFileLocation)
            # print('i exist!!!!!!!!!!!!!!!!!!!1', exists(checkFileLocation), 'location', checkFileLocation)
            # print('single file', singleFile)
            if exists(checkFileLocation):
                print('the tif has already been made 64')
                # print('i know that I exist')
                return checkFileLocation
            else:
            # singleFile.open()
                print('the tif has not been made going to make one 69')
                # print('i dont exist and am going to make a tif sending this fiel', singleFile)
                nowImaTif = getRadar(singleFile)
                return nowImaTif
    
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

# def getRelevantRadar(lat,lon):
#     pointGeoseriesSLCMultiple = gpd.GeoSeries.from_xy([lon],  [lat], crs = 'EPSG:4326')
#     df = gpd.read_file('radarCoverageShp/radarCoverageID.geojson', mask=pointGeoseriesSLCMultiple, crs = 'EPSG:4326')
#     firstIndex = df.first_valid_index()
#     print(df.iloc[firstIndex])
#     print(firstIndex)
#     if 'CSITEICAO' in df.iloc[firstIndex]:
#         return df.iloc[firstIndex]['CSITEICAO']
#     else:
#         return 'no site found'
    
# def downloadDataFile(validTime, reportLat, reportLon):
    
# # neww = getRelevantRadar(37.909, -111.61)    
#     # validTime = "2022-08-19T20:30:00Z"
#     reportSplit = re.split('-|T|:|Z', validTime)
#     reportYear = int(reportSplit[0])
#     reportYearStr = reportSplit[0]
#     reportMonthStr = reportSplit[1]
#     reportMonth = int(reportSplit[1])
#     reportDay = int(reportSplit[2])
#     reportDayStr = reportSplit[2]
#     reportHour = int(reportSplit[3])
#     reportMinute = int(reportSplit[4])
#     reportSecond = int(reportSplit[5])
#     datestart = f"{reportYear}{reportMonthStr}{reportDayStr}000000"
#     dateend = f"{reportYear}{reportMonthStr}{reportDayStr}235959"
    
#     # reportLat = 37.909
#     # reportLon = -111.61
    
#     reportRadar = getRelevantRadar(reportLat, reportLon)
    
    
#     # Get hourly files from June 1 and June 2 2021
#     # now = datetime.datetime(2021, 8, 18, 18)
#     # utc_end = datetime.datetime(2021, 8, 19, 1)
    
#     # while now < utc_end:
#     #     cmd = (
#     #         'wget -L -O ' + now.strftime('%Y%m%d%H') + '.zip ' +
#     #         'https://mrms.agron.iastate.edu/' + now.strftime('%Y/%m/%d/%Y%m%d%H') + '.zip'
#     #     )
#     #     print(cmd)
#     #     subprocess.run(cmd, shell=True)
#     #     now += datetime.timedelta(hours=1)
        
#     # https://storage.cloud.google.com/gcp-public-data-nexrad-l3/2022/08/18/KICX/NWS_NEXRAD_NXL3_KICX_20220818000000_20220818235959.tar.gz
#     googleUrl = f"https://storage.googleapis.com/gcp-public-data-nexrad-l3/{reportYear}/{reportMonthStr}/{reportDayStr}/{reportRadar}/NWS_NEXRAD_NXL3_{reportRadar}_{datestart}_{dateend}.tar.gz"
#     saveName = f'NWS_NEXRAD_NXL3_{reportRadar}_{datestart}_{dateend}.tar.gz'
#     # cmd = (
#     #     'wget' + googleUrl
#     # )
#     cmd = (
#         'wget -L -O ' + 'googleCloudRadarData/testDownload/' + saveName + ' ' + googleUrl
#     )
#     subprocess.run(cmd, shell=True)
#     print('file downloaded', saveName)
#     return saveName
#     # print(googleUrl)
    
#     # fileName = 'googleCloudRadarData/testDownload/test18.tar.gz'
#     # tar = tarfile.open(fileName)
#     # inf = tar.getnames()


# # https://storage.googleapis.com/gcp-public-data-nexrad-l3/2022/08/19/KICX/NWS_NEXRAD_NXL3_KICX_20220819000000_20220819235959.tar.gz
# # https://storage.cloud.google.com/gcp-public-data-nexrad-l3/2022/8/19/KICX/NWS_NEXRAD_NXL3_KICX_2022819000000_2022819235959.tar.gz


# # mine
# # https://storage.googleapis.com/gcp-public-data-nexrad-l3/2022/8/19/KICX/NWS_NEXRAD_NXL3_KICX_2022819000000_2022819235959.tar.gz
# # https://storage.googleapis.com/gcp-public-data-nexrad-l3/2022/08/19/KICX/NWS_NEXRAD_NXL3_KICX_20220819000000_20220819235959.tar.gz

# # real
if __name__ == "__main__":
    getTif("2024-07-21T21:20:00Z", 37.48, -111.98)