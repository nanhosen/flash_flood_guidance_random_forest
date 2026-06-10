#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Jan 25 14:57:17 2023

@author: nanette.hosenfeld
"""
# look at towardsdatascience "read netcdf data with python article by konrad hafen
import netCDF4 as nc
import numpy as np
import numpy.ma as ma
import xarray as xr
import rioxarray as rxr
import geopandas as gpd
import pandas as pd
from shapely.geometry import mapping
import rasterio
from rasterio.mask import mask
# from getLSRsLoop import getReports
from getLSRsLoop import LsrStuff
from getBasinPrecip import maskTifWithBasinShapefileDiffName
import json
from datetime import timedelta
from datetime import date
from datetime import datetime
import re
from math import sin, cos, sqrt, radians
from scipy import stats
import statistics

# latitude = 36.86
# deg = 0.1
# earthRadius = 3958.6
# latRadians = radians(latitude)
# distanceMiles = deg*(earthRadius* cos(latRadians))
# print('distanceMiles', distanceMiles)

# fn = 'AORCData/CBRFC/AORC_APCP_CBRFC_2022082507.nc4'
fn = 'AORCData/aorc-historic/AORC_CBRFC_4km/CBRFC_precip_partition/unzipped/AORC_APCP_CBRFC_2022082507.nc4'
fn1 = 'AORCData/aorc-historic/AORC_CNRFC_4km/CNRFC_precip_partition/unzipped/AORC_APCP_CNRFC_2022082507.nc4'
def hourRounder(t):
    return (t.replace(second=0, microsecond=0, minute=0, hour=t.hour)+timedelta(hours=t.minute//30))

def getAorcTime(lsrTime, hoursBefore = 4, hoursAfter=1, returnLsrTimeStr=False):
    # print('!!!!!! lsr time', lsrTime)
    def timeToStr(reqTime):
        return f"{reqTime.year}{reqTime.strftime('%m')}{reqTime.strftime('%d')}{reqTime.strftime('%H')}"
    # print('lsrTime', lsrTime)
    # print('timeTiy[e', type(lsrTime))
    if isinstance(lsrTime, datetime):
        print('datetime time tpe', lsrTime)
        givenTimeRaw = lsrTime
    else:
        timeSplit = re.split('[-T:Z]',lsrTime)
        dateFormatStr = '%Y-%m-%dT%H:%M:%SZ'
        givenTimeRaw = datetime.strptime(lsrTime, dateFormatStr)
    givenTime = hourRounder(givenTimeRaw)
    endTime = givenTime + timedelta(hours=hoursAfter)
    beginTime = givenTime - timedelta(hours=hoursBefore)
    lsrTimeStr = timeToStr(givenTime)
    # print('')
    # print('lsr time', lsrTime)
    # print('aorc begintime', beginTime)
    # print('aorc end time', endTime)
    # print('')
    incOneHour = timedelta(hours=1)
    reqTime = beginTime
    reqTimeEndTimeDiff = (reqTime - endTime).total_seconds()
    # print('begin time', beginTime)
    # print('reqTime', reqTime)
    # print('end time', endTime)
    # print('time diff', (reqTime - endTime).total_seconds())
    requestTimes = []
    i = 7
    while (reqTime - endTime).total_seconds()<=0:
        # print('currHour', reqTime.day)
        # print('reqtime', reqTime)
        # print('this here', (endTime- reqTime).total_seconds())
        requestStr = timeToStr(reqTime)
        requestTimes.append(requestStr)
        reqTimeEndTimeDiff = endTime - timedelta(hours=i)
        reqTime = reqTime + incOneHour
        # print('str', requestStr)
        # i=i-1
    # while i>=0:
    #     reqTime = endTime - timedelta(hours=i)
    #     # print('currHour', reqTime.day)
    #     print('reqtime', reqTime)
    #     print('this here', (endTime- reqTime).total_seconds())
    #     requestStr = f"{reqTime.year}{reqTime.strftime('%m')}{reqTime.strftime('%d')}{reqTime.strftime('%H')}"
    #     requestTimes.append(requestStr)
    #     # print('str', requestStr)
    #     i=i-1
    # print('requestTimes',requestTimes)
    return requestTimes if returnLsrTimeStr == False else (requestTimes, lsrTimeStr)



# shpDir = 'leahLSRs/FGZ_mergedUpstreamShpfile.shp'


# shapefile = gpd.read_file(shpDir, crs="EPSG:4326")
# shapefile.to_crs("EPSG:4326", inplace=True)
# shapefile.set_crs("EPSG:4326", inplace=True)
# shapefile.to_file('AORCData/CBRFC/tifClipBasinTest.shp')
# firstRepBasinGeometry = shapefile.iloc[0]["geometry"]



# with rasterio.open(fn) as src: 
#     pMsk, pTransform = mask(src, [mapping(firstRepBasinGeometry)], crop=True, all_touched=True, nodata=-32767)
#     pMsk[pMsk == -32767] = 0
#     # print(pMsk.sum())
#     # print(pMsk.sum()/25)

# def getAorcPrecip(basinGeometry):
#     # print(basinGeometry)
#     # print(type(basinGeometry))
#     precipInches = None
#     try:
#         with rasterio.open(fn) as src: 
#             pMsk, pTransform = mask(src, [mapping(basinGeometry)], crop=True, all_touched=True, nodata=-32767)
#             pMsk[pMsk == -32767] = 0
#             # print(pMsk.sum())
#             # print(pMsk.sum()/25)
#             return pMsk.sum()/25
#     except Exception as e:
#         return e
        
        # testPrecip = maskTifWithBasinShapefileDiffName(basinGeometry, )
    
def processRasterPrecip(pMsk, scaleFactor=0.1):
    # pMsk[pMsk == -32767] = 0
    flatAr = pMsk.flatten()
    flatAr = flatAr[flatAr != -32767]
    # print(pMsk.sum())
    pMskInches = (flatAr*scaleFactor)/25 
    # pMskInches = pMsk/25
    hasPrecip = True
    if flatAr.sum() <= 0:
        hasPrecip = False
    flatArNoZeros = np.delete(pMskInches, np.where(flatAr<=0) )
        
    # noZeros = np.ma.masked_equal(pMskInches, 0)
    meanIndiv = round(ma.average(pMskInches),4) if hasPrecip  else 0
    minIndiv = round(ma.min(flatArNoZeros),4) if hasPrecip  else 0
    hourlyMax = round(np.max(pMskInches),4) if hasPrecip  else 0
    
    # flatAr = pMskInches.flatten()
    
    # flatArNoZeros = np.where(flatAr>0, flatAr)[0]
    # print('median', statistics.median(flatArNoZeros))
    # print('flatAr', pMskInches)
    # print('flatArNoZeros', flatArNoZeros)
    # print('mean', meanIndiv)
    hourlyMode = round(stats.mode(flatArNoZeros, axis=None, keepdims=False)[0],4) if hasPrecip  else 0
    # print('mode', stats.mode(flatArNoZeros, axis=None, keepdims=False))
    # print('mode var', hourlyMode)
    hourlyMedian = round(statistics.median(flatArNoZeros),4) if hasPrecip  else 0
    nonZeroLen = len(flatArNoZeros)
    percentCovered = round((nonZeroLen/len(flatAr))*100,4) if len(flatAr) >0 else 0
    # print('percent covered', percentCovered)
    return {'hourlyMode': hourlyMode, 'hourlyMedian': hourlyMedian, 'hourlyVolume': pMskInches.sum(), "hourlyPrecipMean": meanIndiv, "hourlyMax":hourlyMax, "hourlyMin":minIndiv, "percentCovered":percentCovered}

def netCdfToTiff(netcdfPath, outPath):
    try:
        xds = xr.open_dataset(netcdfPath)
        xds.rio.write_crs("epsg:4326", inplace=True)
        print(xds.crs)
            

    except Exception as e:
        print('exception',e)
    
   # patches = [PolygonPatch(feature) for feature in [features]]
   # ax.add_collection(mpl.collections.PatchCollection(patches))
   # pyplot.show()
   # print('testTif crs', testTif.crs)
   # with rasterio.open(tifLocation) as src:
   #     out_imageRfcBasin, out_transformRfcBasin = rasterio.mask.mask(src, useGeometry, crop=False, all_touched=True)
   #     out_metaRfcBasin = src.meta  
   # print('output fromfialed mask', 'out image', out_imageRfcBasin, 'out transofrm', out_transformRfcBasin, 'out meta', out_metaRfcBasin)        
   # out_metaRfcBasin.update({"driver": "GTiff",
   #                  "height": out_imageRfcBasin.shape[1],
   #                  "width": out_imageRfcBasin.shape[2],
   #                  "transform": out_transformRfcBasin}) 
   # with rasterio.open(outFile, "w", **out_metaRfcBasin) as dest:
   #     dest.write(out_imageRfcBasin)
   # # print('outimage here', out_imageRfcBasin)
   # return {'outMeta':out_metaRfcBasin, "outImage":out_imageRfcBasin, "outTransform":out_transformRfcBasin}    

def getAorcPrecipData(basinGeometry,lsrTime,periodWindows = [1,3,6], returnColAr = []): #this used to be inside the getAorcPrecipTest but pulled it out to use in the db population portion
    # period windows are the accumulation timeframes. 
    buffer_distance = 0.15
    print('input lsr time', lsrTime)
    # print('type geom', type(basinGeometry))
    buffered_geometry = basinGeometry.buffer(buffer_distance)
    # periodWindow = 6 # this is time window that precip will be added for. aka accumulation timeframe
    searchWindow = 36 #this is how many hours aruond the lsr time that look for max to center window on
    requestTimes, lsrTimeStr = getAorcTime(lsrTime,searchWindow/2,searchWindow/2,returnLsrTimeStr=True) #now going to do a 12 hour window and then find precip max and then get 6 hours around the max time
    # print('request lsrTime', lsrTime)
    # print('request times', requestTimes)
    resultsByPeriod = {} #holds results for each specified time period
# =============================================================================
#     The precip arrays hold values for each time period. SO, for example, if looking at the 6 hour period, each array will have
#       six values, one for each hour of data prior to the lsr. 
# =============================================================================
    totalPrecip = 0
    hourlyPrecip = []
    hourlyPrecipMean = []
    hourlyPrecipMeanAll = []
    hourlyPrecipMax = []
    hourlyPrecipMin = []
    hourlyPctCovered = []
    hourlyMode = []
    hourlyMedian = []
    for currTime in requestTimes:
        # print('currTime', currTime)
        # location = f'AORCData/CBRFC/AORC_APCP_CBRFC_{currTime}.nc4'
        location = f'AORCData/aorc-historic/AORC_CBRFC_4km/CBRFC_precip_partition/unzipped/AORC_APCP_CBRFC_{currTime}.nc4'
        outlocation = f'AORCData/AORC_APCP_CBRFC_{currTime}.tiff'
        # outlocation = f'AORCData/AORC_APCP_CBRFC_{currTime}.tiff'
        location2 = f'AORCData/aorc-historic/AORC_CNRFC_4km/CNRFC_precip_partition/unzipped/AORC_APCP_CNRFC_{currTime}.nc4'
        outlocation2 = f'AORCData/AORC_APCP_CNRFC_{currTime}.tiff'
        location3 = f'AORCData/aorc-historic/AORC_NWRFC_4km/NWRFC_precip_partition/unzipped/AORC_APCP_NWRFC_{currTime}.nc4'
        outlocation3 = f'AORCData/AORC_APCP_NWRFC_{currTime}.tiff'
        # location2 = 'AORCData/aorc-historic/AORC_CNRFC_4km/CNRFC_precip_partition/unzipped/AORC_APCP_CNRFC_2000010110.nc4'
        # print('location', location)
        precipInches = None
        try:
            with rasterio.open(location) as src: 
                pMsk, pTransform = mask(src, [mapping(buffered_geometry)], pad = False, crop=True, all_touched=True, nodata=-32767)
                out_meta = src.meta.copy()
                out_meta.update({
                    "driver": "GTiff",
                    "height": pMsk.shape[1],
                    "width": pMsk.shape[2],
                    "transform": pTransform
                })
                with rasterio.open(outlocation, "w", **out_meta) as dest:
                    dest.write(pMsk)
                # print('pmsk type', type(pMsk))
                # print('scale', src.scales)
                currPrecipInfo = processRasterPrecip(pMsk, src.scales)
                # return {'hourlyMode': hourlyMode, 'hourlyMedian': hourlyMedian, 'hourlyVolume': pMskInches.sum(), "hourlyPrecipMean": meanIndiv, "hourlyMax":hourlyMax, "hourlyMin":minIndiv, "percentCovered":percentCovered}
                currVolume = currPrecipInfo['hourlyVolume']
                currPrecipMean = currPrecipInfo['hourlyPrecipMean']
                currMax = currPrecipInfo['hourlyMax']
                currMin = currPrecipInfo['hourlyMin']
                percentCovered = currPrecipInfo['percentCovered']
                currMode = currPrecipInfo['hourlyMode']
                currMedian = currPrecipInfo['hourlyMedian']

                hourlyPrecipMean.append(currPrecipMean)
                hourlyPrecipMeanAll.append(currPrecipMean)
                hourlyPrecipMax.append(currMax)
                hourlyPrecipMin.append(currMin)
                hourlyPctCovered.append(percentCovered)
                hourlyMedian.append(currMedian)
                hourlyMode.append(currMode)
                # print('hourly precip max location 1', currMax)
                

        except Exception as e:
            # print('exception',e)
            try:
                with rasterio.open(location2) as src: 
                    pMsk, pTransform = mask(src, [mapping(buffered_geometry)], crop=True, all_touched=True, nodata=-32767)
                    currPrecipInfo = processRasterPrecip(pMsk)
                    currVolume = currPrecipInfo['hourlyVolume']
                    currPrecipMean = currPrecipInfo['hourlyPrecipMean']
                    currMax = currPrecipInfo['hourlyMax']
                    currMin = currPrecipInfo['hourlyMin']
                    percentCovered = currPrecipInfo['percentCovered']
                    currMode = currPrecipInfo['hourlyMode']
                    currMedian = currPrecipInfo['hourlyMedian']
    
                    hourlyPrecipMean.append(currPrecipMean)
                    hourlyPrecipMeanAll.append(currPrecipMean)
                    hourlyPrecipMax.append(currMax)
                    hourlyPrecipMin.append(currMin)
                    hourlyPctCovered.append(percentCovered)
                    hourlyMedian.append(currMedian)
                    hourlyMode.append(currMode)
                    # print('hourly precip max location 2', currMax)
                    
            except Exception as e:
                # print('exception',e)
                # print('location2', location2)
                try:
                    with rasterio.open(location3) as src: 
                        pMsk, pTransform = mask(src, [mapping(buffered_geometry)], crop=True, all_touched=True, nodata=-32767)
                        # print('pmsk type', type(pMsk))
                        currPrecipInfo = processRasterPrecip(pMsk)
                        currVolume = currPrecipInfo['hourlyVolume']
                        currPrecipMean = currPrecipInfo['hourlyPrecipMean']
                        currMax = currPrecipInfo['hourlyMax']
                        currMin = currPrecipInfo['hourlyMin']
                        percentCovered = currPrecipInfo['percentCovered']
                        currMode = currPrecipInfo['hourlyMode']
                        currMedian = currPrecipInfo['hourlyMedian']
        
                        hourlyPrecipMean.append(currPrecipMean)
                        hourlyPrecipMeanAll.append(currPrecipMean)
                        hourlyPrecipMax.append(currMax)
                        hourlyPrecipMin.append(currMin)
                        hourlyPctCovered.append(percentCovered)
                        hourlyMedian.append(currMedian)
                        hourlyMode.append(currMode)
                        # print('hourly precip max location 3', currMax)
                except Exception as e:
                    # print('e', e)
                    # print('didnt find precip anywhere')
                    hourlyPrecipMean.append(0)
                    hourlyPrecipMeanAll.append(0)
                    hourlyPrecipMax.append(0)
                    hourlyPrecipMin.append(0)
                    hourlyPctCovered.append(0)
                    hourlyMedian.append(0)
                    hourlyMode.append(0)
                    # print('location2', location3)
            # return e
    # print('hourlyPrecipMax')    
    # print('lsr time', lsrTime)        
    # print(hourlyPrecipMax)            
    # print('hourlyPrecipMin', 'hourlyPrecipMean', 'hourlyPrecipMax')            
    # print(hourlyPrecipMin, hourlyPrecipMean, hourlyPrecipMax)     
    # print('went through all hours now ahave an array of each hour stats',)       
    # print('hourlyPrecip',hourlyPrecip)       
    # print('hourlyPrecipMean',hourlyPrecipMean)       
    # print('hourlyPrecipMeanAll',hourlyPrecipMeanAll)       
    # print('hourlyPrecipMax',hourlyPrecipMax)       
    # print('hourlyPrecipMin',hourlyPrecipMin)       
    # print('hourlyPctCovered',hourlyPctCovered)       
    # print('hourlyMode',hourlyMode)       
    eventMax = max(hourlyPrecipMax)
    # print('event max', eventMax)
    # print('now going to get a 1, 3, and 6 hour window around the max val')
    # # next few lines are to get a 6 hour window around the max max val
    eventMaxIndex = hourlyPrecipMax.index(eventMax)
    lsrIndex = requestTimes.index(lsrTimeStr)
    # print('lsrIndex', lsrIndex, 'event max index', eventMaxIndex)
    # lsrIndex = 
    lastIndex = len(hourlyPrecipMax)  - 1
    for periodWindow in periodWindows:
        # print('period window(this is essentially is it 1 3 or 6 hour precip)', periodWindow, 'search window', searchWindow)
        hoursBefore =int((periodWindow/2))
        hoursAfter  = int((periodWindow/2))
        #doint the hours before and after thing so that can get a window. Fore example, if doing a 6 hour window wntto search 2 index numbers before andthree after to get a 6 hourwindow centered around thei index of the max val
        # used to do it this way: analysisStartIndex = eventMaxIndex -2 if eventMaxIndex >= 2 else 0
        #                         analysisEndIndex = eventMaxIndex +3 if eventMaxIndex +3 <= lastIndex else lastIndex
        # print('eventMaxIndex', eventMaxIndex, 'hoursBefore', hoursBefore, 'math: min index', eventMaxIndex - hoursBefore, 'hoursAfter', hoursAfter, 'math: max index', eventMaxIndex + hoursAfter)
        analysisStartIndex = eventMaxIndex - hoursBefore if eventMaxIndex - hoursBefore >= 0 else 0
        analysisEndIndex = eventMaxIndex + hoursAfter if eventMaxIndex + hoursAfter <= lastIndex else lastIndex
        # print('analysis start index:', analysisStartIndex, 'analysis end index:', analysisEndIndex)
        totalHours = analysisEndIndex - analysisStartIndex
        # print('total hours before mysterious math', totalHours)
        if totalHours < periodWindow-1:
            hoursToAdd = periodWindow - totalHours -1
            if eventMaxIndex - hoursBefore <0 :# not enought time to make right size window, need to add hours to tne index
                analysisEndIndex= analysisEndIndex +hoursToAdd
            if eventMaxIndex + hoursAfter > lastIndex:
                analysisStartIndex = analysisStartIndex - hoursToAdd if eventMaxIndex - hoursBefore >= 0 else 0
        totalHours = analysisEndIndex - analysisStartIndex    
        # print('total hours after mysterious math', totalHours)
        # print('total hours', totalHours)
        # print('start and end', analysisStartIndex,analysisEndIndex )
        #each hour has a lot of diferent ways to calculate precip stats. Like can t capture all precip in the grid so can do like mean min sum max etc. this one is going iwith max
        hourlyPrecipMax6hrs =  hourlyPrecipMax[analysisStartIndex:analysisEndIndex+1]
        hourlyPrecipMin6hrs =  hourlyPrecipMin[analysisStartIndex:analysisEndIndex+1]
        hourlyPrecipMean6hrs =  hourlyPrecipMean[analysisStartIndex:analysisEndIndex+1]
        hourlyMedian6hrs =  hourlyMedian[analysisStartIndex:analysisEndIndex+1]
        hourlyMode6hrs =  hourlyMode[analysisStartIndex:analysisEndIndex+1]


        hourlyPrecipMax6hrs =  hourlyPrecipMax[analysisStartIndex:analysisEndIndex+1]
        # print('eventMaxVal',eventMax, eventMaxIndex)
        # print('lsr time val', hourlyPrecipMax[lsrIndex])
        # print('start index', analysisStartIndex, hourlyPrecipMax[analysisStartIndex])       
        # print(' end index', analysisEndIndex)
        # print('subset list', hourlyPrecipMax[analysisStartIndex:analysisEndIndex+1])
        # now these calculations are for the 1, 3, or 6 hour window, or period, around the maximum identified value
        periodMin = np.sum(hourlyPrecipMin6hrs) if len(hourlyPrecipMin6hrs) >0 else None
        periodMean = np.sum(hourlyPrecipMean6hrs) if len(hourlyPrecipMean6hrs) >0 else None
        periodMaxPrev = np.sum(hourlyPrecipMax) if len(hourlyPrecipMax) >0 else None
        periodMax = np.sum(hourlyPrecipMax6hrs) if len(hourlyPrecipMax6hrs) >0 else None
        periodMedian = np.sum(hourlyMedian6hrs) if len(hourlyMedian6hrs) >0 else None
        periodMode = np.sum(hourlyMode6hrs) if len(hourlyMode6hrs) >0 else None
        periodMedianTotal = np.sum(hourlyMedian)
        # print('okay now these values below are for the 1, 3 , or 6 hour window around the max val')
        # print('values below are for this number of hours', periodWindow)
        # print('periodMin',periodMin)
        # print('periodMean',periodMean)
        # print('periodMaxPrev',periodMaxPrev)
        # print('periodMax',periodMax)
        # print('periodMedian',periodMedian)
        # print('periodMode',periodMode)
        # print('periodMedianTotal',periodMedianTotal)
        # print('',)  
        resultsByPeriod[periodWindow] = {'periodMin':periodMin, 'periodMax':periodMax, 'periodMean':periodMean, 'periodMedian':periodMedian, 'periodMode':periodMode}
        # return(periodMin, periodMax, periodMean, periodMedian, periodMode)
    resultsByPeriod['hourlyPrecipMax']=hourlyPrecipMax
    # print('results by period', resultsByPeriod)        
    return resultsByPeriod


def getAorcPrecipTestSQL(row, statType="mean", datasetLen = '', timeColName = 'lsrTime', returnColAr = ['aorcPrecip6hrMin','aorcPrecip6hrMax','aorcPrecip6hrMean', 'aorcPrecip6hrMedian', 'aorcPrecip6hrMode'], colConfig={}):
    # print('row number', row.name, 'of', datasetLen)
    accumPeriods = colConfig['accumPeriods'] if 'accumPeriods' in colConfig else [6]
    basinGeometry = row['geometry']
    lsrTime = row[timeColName]
    returnVals = getAorcPrecipData(basinGeometry,lsrTime, periodWindows=accumPeriods)
    # returnVals looks like this {1: {'periodMin': 0, 'periodMax': 0, 'periodMean': 0, 'periodMedian': 0, 'periodMode': 0}, 3: {'periodMin': 0, 'periodMax': 0, 'periodMean': 0, 'periodMedian': 0, 'periodMode': 0}, 6: {'periodMin': 0, 'periodMax': 0, 'periodMean': 0, 'periodMedian': 0, 'periodMode': 0}, 'hourlyPrecipMax': [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]}
    # periodMin, periodMax, periodMean, periodMedian, periodMode = getAorcPrecipData(basinGeometry,lsrTime)
    returnValAr = []
    # print('colConfig', colConfig)
    # print('colConfig[periodConfig]', colConfig['periodConfig'])
    for columnName in returnColAr:
        if columnName in colConfig['periodConfig']:
            columnInformation = colConfig['periodConfig'][columnName]
            hourKey = columnInformation['windowNum'] #hourKey corresponds to 'windowNum' in colconfig
            statKey = columnInformation['statName'] #statName correponds to statName in colCOnfog
            columnVal = returnVals[hourKey][statKey]            
        elif columnName in colConfig: # this is for 'seachwindowvalues' which is not in period config because it is all hour values
            statKey = colConfig[columnName]['statName']    
            columnVal = returnVals[statKey]
        else:
            columnVal = None
        # print('columnName, ', columnName, columnVal)
            # print('hey!!! not reading key correctly getAorc 392 ish')
        returnValAr.append(columnVal)
    # for columnName in colConfig['periodConfig']:
    #     print('columnName', columnName)
    #     print(' in colConfig', columnName in colConfig)
    #     if columnName in returnColAr:
    #         columnInformation = colConfig['periodConfig'][columnName]
    #         hourKey = columnInformation['windowNum'] #hourKey corresponds to 'windowNum' in colconfig
    #         statKey = columnInformation['statName'] #statName correponds to statName in colCOnfog
    #         # print('hour key', hourKey)
    #         columnVal = returnVals[hourKey][statKey]
    #     elif columnName in colConfig: # this is for 'seachwindowvalues' which is not in period config because it is all hour values
    #         columnVal = returnVals[statKey]
    #     else:
    #         columnVal = None
    #         # print('hey!!! not reading key correctly getAorc 392 ish')
    #     if columnVal is not None:    
    #         returnValAr.append(columnVal)
        
    # print('this fails', pd.Series(returnValAr))
    # print('this does not fail', pd.Series([1, 1, 1, 1,1]))
    # print('return val ar return', pd.Series(returnValAr))
    return pd.Series(returnValAr)
    # return pd.Series([1, 1, 1, 1,1])
    # return pd.Series([periodMin, periodMax, periodMean, periodMedian, periodMode])

def getAorcPrecip_forMasterScript(row, guidance_time_interval, statType="mean", datasetLen = '', timeColName = 'lsrTime', returnColAr = ['aorcPrecip6hrMin','aorcPrecip6hrMax','aorcPrecip6hrMean', 'aorcPrecip6hrMedian', 'aorcPrecip6hrMode']):
    # print('row number', row.name, 'of', datasetLen)
    basinGeometry = row['geometry']
    lsrTime = row[timeColName]
    aorcPrecipData = getAorcPrecipData(basinGeometry,lsrTime)
    precipData_1hr = aorcPrecipData[1]
    precipData_3hr = aorcPrecipData[3]
    precipData_6hr = aorcPrecipData[6]
    aorcPrecipData_selected_time_interval = aorcPrecipData[guidance_time_interval]
    periodMin = aorcPrecipData_selected_time_interval['periodMin']
    periodMax_1hr = precipData_1hr['periodMax']
    periodMax_3hr = precipData_3hr['periodMax']
    periodMax_6hr = precipData_6hr['periodMax']
    periodMean = aorcPrecipData_selected_time_interval['periodMean']
    periodMedian = aorcPrecipData_selected_time_interval['periodMedian']
    periodMode = aorcPrecipData_selected_time_interval['periodMode']
    # print('aorcPrecipData_selected_time_interval', aorcPrecipData_selected_time_interval)
    # periodMin, periodMax, periodMean, periodMedian, periodMode = getAorcPrecipData(basinGeometry,lsrTime)
    return pd.Series([periodMax_1hr, periodMax_3hr, periodMax_6hr])
    # return pd.Series([periodMin, periodMax, periodMean, periodMedian, periodMode])
        
def getBasinPrecipFromTiffExport(inTiffPath, basinGeom):
    # print('basin crs', basinGeom.crs)
    src = rasterio.open(inTiffPath)
    # print('tiff cts', src.crs)
    buffer_distance = 0.15
    # print('type geom', type(basinGeometry))
    # buffered_geometry = basinGeom.buffer(buffer_distance)
    pMsk, pTransform = mask(src, [mapping(basinGeom)], crop=True, all_touched=True, nodata=-32767)
    # rio_arr = src.read(1)
    # rio_arr = np.where(rio_arr == 32767, np.nan, rio_arr)
    # Multiply by scaling factor
    # rio_arr = rio_arr * src.scales
    # print('scales~~~~~~~~~~~~~', src.scales)
    
    
#the orig one does for a single accumulation windwo
def getAorcPrecipDataOrig(basinGeometry,lsrTime): #this used to be inside the getAorcPrecipTest but pulled it out to use in the db population portion
    buffer_distance = 0.25
    # print('type geom', type(basinGeometry))
    buffered_geometry = basinGeometry.buffer(buffer_distance)
    periodWindow = 6 # this is time window that precip will be added for
    searchWindow = 24 #this is how many hours aruond the lsr time that look for max to center window on
    requestTimes, lsrTimeStr = getAorcTime(lsrTime,searchWindow/2,searchWindow/2,returnLsrTimeStr=True) #now going to do a 12 hour window and then find precip max and then get 6 hours around the max time
    
    # print('request lsrTime', lsrTime)
    # print('request times', requestTimes)
    # print('period window', periodWindow, 'search window', searchWindow)
# =============================================================================
#     The precip arrays hold values for each time period. SO, for example, if looking at the 6 hour period, each array will have
#       six values, one for each hour of data prior to the lsr. 
# =============================================================================
    totalPrecip = 0
    hourlyPrecip = []
    hourlyPrecipMean = []
    hourlyPrecipMeanAll = []
    hourlyPrecipMax = []
    hourlyPrecipMin = []
    hourlyPctCovered = []
    hourlyMode = []
    hourlyMedian = []
    for currTime in requestTimes:
        # print('currTime', currTime)
        # location = f'AORCData/CBRFC/AORC_APCP_CBRFC_{currTime}.nc4'
        location = f'AORCData/aorc-historic/AORC_CBRFC_4km/CBRFC_precip_partition/unzipped/AORC_APCP_CBRFC_{currTime}.nc4'
        outlocation = f'AORCData/AORC_APCP_CBRFC_{currTime}.tiff'
        location2 = f'AORCData/aorc-historic/AORC_CNRFC_4km/CNRFC_precip_partition/unzipped/AORC_APCP_CNRFC_{currTime}.nc4'
        location3 = f'AORCData/aorc-historic/AORC_NWRFC_4km/NWRFC_precip_partition/unzipped/AORC_APCP_NWRFC_{currTime}.nc4'
        # location2 = 'AORCData/aorc-historic/AORC_CNRFC_4km/CNRFC_precip_partition/unzipped/AORC_APCP_CNRFC_2000010110.nc4'
        # print('location', location)
        precipInches = None
        try:
            with rasterio.open(location) as src: 
                pMsk, pTransform = mask(src, [mapping(buffered_geometry)], pad = False, crop=True, all_touched=True, nodata=-32767)
                # print('pmsk type', type(pMsk))
                # print('scale', src.scales)
                currPrecipInfo = processRasterPrecip(pMsk, src.scales)
                # return {'hourlyMode': hourlyMode, 'hourlyMedian': hourlyMedian, 'hourlyVolume': pMskInches.sum(), "hourlyPrecipMean": meanIndiv, "hourlyMax":hourlyMax, "hourlyMin":minIndiv, "percentCovered":percentCovered}
                currVolume = currPrecipInfo['hourlyVolume']
                currPrecipMean = currPrecipInfo['hourlyPrecipMean']
                currMax = currPrecipInfo['hourlyMax']
                currMin = currPrecipInfo['hourlyMin']
                percentCovered = currPrecipInfo['percentCovered']
                currMode = currPrecipInfo['hourlyMode']
                currMedian = currPrecipInfo['hourlyMedian']

                hourlyPrecipMean.append(currPrecipMean)
                hourlyPrecipMeanAll.append(currPrecipMean)
                hourlyPrecipMax.append(currMax)
                hourlyPrecipMin.append(currMin)
                hourlyPctCovered.append(percentCovered)
                hourlyMedian.append(currMedian)
                hourlyMode.append(currMode)
                

        except Exception as e:
            # print('exception',e)
            try:
                with rasterio.open(location2) as src: 
                    pMsk, pTransform = mask(src, [mapping(buffered_geometry)], crop=True, all_touched=True, nodata=-32767)
                    currPrecipInfo = processRasterPrecip(pMsk)
                    currVolume = currPrecipInfo['hourlyVolume']
                    currPrecipMean = currPrecipInfo['hourlyPrecipMean']
                    currMax = currPrecipInfo['hourlyMax']
                    currMin = currPrecipInfo['hourlyMin']
                    percentCovered = currPrecipInfo['percentCovered']
                    currMode = currPrecipInfo['hourlyMode']
                    currMedian = currPrecipInfo['hourlyMedian']
    
                    hourlyPrecipMean.append(currPrecipMean)
                    hourlyPrecipMeanAll.append(currPrecipMean)
                    hourlyPrecipMax.append(currMax)
                    hourlyPrecipMin.append(currMin)
                    hourlyPctCovered.append(percentCovered)
                    hourlyMedian.append(currMedian)
                    hourlyMode.append(currMode)
                    
            except Exception as e:
                # print('exception',e)
                # print('location2', location2)
                try:
                    with rasterio.open(location3) as src: 
                        pMsk, pTransform = mask(src, [mapping(buffered_geometry)], crop=True, all_touched=True, nodata=-32767)
                        # print('pmsk type', type(pMsk))
                        currPrecipInfo = processRasterPrecip(pMsk)
                        currVolume = currPrecipInfo['hourlyVolume']
                        currPrecipMean = currPrecipInfo['hourlyPrecipMean']
                        currMax = currPrecipInfo['hourlyMax']
                        currMin = currPrecipInfo['hourlyMin']
                        percentCovered = currPrecipInfo['percentCovered']
                        currMode = currPrecipInfo['hourlyMode']
                        currMedian = currPrecipInfo['hourlyMedian']
        
                        hourlyPrecipMean.append(currPrecipMean)
                        hourlyPrecipMeanAll.append(currPrecipMean)
                        hourlyPrecipMax.append(currMax)
                        hourlyPrecipMin.append(currMin)
                        hourlyPctCovered.append(percentCovered)
                        hourlyMedian.append(currMedian)
                        hourlyMode.append(currMode)
                except Exception as e:
                    # print('e', e)
                    # print('didnt find precip anywhere')
                    hourlyPrecipMean.append(0)
                    hourlyPrecipMeanAll.append(0)
                    hourlyPrecipMax.append(0)
                    hourlyPrecipMin.append(0)
                    hourlyPctCovered.append(0)
                    hourlyMedian.append(0)
                    hourlyMode.append(0)
                    # print('location2', location3)
            # return e
    # print('hourlyPrecipMax')            
    # print(hourlyPrecipMax)            
    # print('hourlyPrecipMin', 'hourlyPrecipMean', 'hourlyPrecipMax')            
    # print(hourlyPrecipMin, hourlyPrecipMean, hourlyPrecipMax)     
    # print('',)       
    # print('hourlyPrecip',hourlyPrecip)       
    # print('hourlyPrecipMean',hourlyPrecipMean)       
    # print('hourlyPrecipMeanAll',hourlyPrecipMeanAll)       
    # print('hourlyPrecipMax',hourlyPrecipMax)       
    # print('hourlyPrecipMin',hourlyPrecipMin)       
    # print('hourlyPctCovered',hourlyPctCovered)       
    # print('hourlyMode',hourlyMode)       
    eventMax = max(hourlyPrecipMax)
    # next few lines are to get a 6 hour window around the max max val
    eventMaxIndex = hourlyPrecipMax.index(eventMax)
    lsrIndex = requestTimes.index(lsrTimeStr)
    # print('lsrIndex', lsrIndex, 'event max index', eventMaxIndex)
    # lsrIndex = 
    lastIndex = len(hourlyPrecipMax)  - 1
    hoursBefore =int((periodWindow/2) -1)
    hoursAfter  = int((periodWindow/2))
    #doint the hours before and after thing so that can get a window. Fore example, if doing a 6 hour window wntto search 2 index numbers before andthree after to get a 6 hourwindow centered around thei index of the max val
    # used to do it this way: analysisStartIndex = eventMaxIndex -2 if eventMaxIndex >= 2 else 0
    #                         analysisEndIndex = eventMaxIndex +3 if eventMaxIndex +3 <= lastIndex else lastIndex
    # print('eventMaxIndex', eventMaxIndex, 'hoursBefore', hoursBefore, 'math', eventMaxIndex - hoursBefore, 'hoursAfter', hoursAfter, 'math', eventMaxIndex + hoursAfter)
    analysisStartIndex = eventMaxIndex - hoursBefore if eventMaxIndex - hoursBefore >= 0 else 0
    analysisEndIndex = eventMaxIndex + hoursAfter if eventMaxIndex + hoursAfter <= lastIndex else lastIndex
    totalHours = analysisEndIndex - analysisStartIndex
    if totalHours < periodWindow-1:
        hoursToAdd = periodWindow - totalHours -1
        if eventMaxIndex - hoursBefore <0 :# not enought time to make right size window, need to add hours to tne index
            analysisEndIndex= analysisEndIndex +hoursToAdd
        if eventMaxIndex + hoursAfter > lastIndex:
            analysisStartIndex = analysisStartIndex - hoursToAdd if eventMaxIndex - hoursBefore >= 0 else 0
    totalHours = analysisEndIndex - analysisStartIndex    
    # print('total hours', totalHours)
    # print('start and end', analysisStartIndex,analysisEndIndex )
    hourlyPrecipMax6hrs =  hourlyPrecipMax[analysisStartIndex:analysisEndIndex+1]
    # print('eventMaxVal',eventMax, eventMaxIndex)
    # print('lsr time val', hourlyPrecipMax[lsrIndex])
    # print('start index', analysisStartIndex, hourlyPrecipMax[analysisStartIndex])       
    # print(' end index', analysisEndIndex)
    # print('subset list', hourlyPrecipMax[analysisStartIndex:analysisEndIndex+1])
    periodMin = np.sum(hourlyPrecipMin) if len(hourlyPrecipMin) >0 else None
    periodMean = np.sum(hourlyPrecipMean) if len(hourlyPrecipMean) >0 else None
    periodMaxPrev = np.sum(hourlyPrecipMax) if len(hourlyPrecipMax) >0 else None
    periodMax = np.sum(hourlyPrecipMax6hrs) if len(hourlyPrecipMax6hrs) >0 else None
    periodMedian = np.sum(hourlyMedian) if len(hourlyPrecipMax) >0 else None
    periodMode = np.sum(hourlyMode) if len(hourlyPrecipMax) >0 else None
    periodMedianTotal = np.sum(hourlyMedian)
    # print('periodMin',periodMin)
    # print('periodMean',periodMean)
    # print('periodMaxPrev',periodMaxPrev)
    # print('periodMax',periodMax)
    # print('periodMedian',periodMedian)
    # print('periodMode',periodMode)
    # print('periodMedianTotal',periodMedianTotal)
    # print('',)      
    return(periodMin, periodMax, periodMean, periodMedian, periodMode)    


