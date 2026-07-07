#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu Sep 15 12:27:31 2022

@author: nanette.hosenfeld
"""
# breaking this so that i remember this:
#     moved the master script in files to lsrData because that makes more sense
#     make sure that you are getting the right precip out because the thing at the bery bottom where you 
#     run precip only does it for either dissolved or individiual . have to do it manually
import os
import geopandas as gpd
import pandas as pd
import numpy
from makeLsrAndBasinData import makeBasinDfsFromLsrs
# from getAORC import getAorcPrecip
from getAORC import getAorcPrecip_forMasterScript
from getNexrad import handleRadarMemoryFilesFOr_getBasinPrecipNewestGemini, get_mrms_1hr_max, get_report_L3_data_stream, get_mrms_accumulations
from downloadGooglePrecip import downloadDataFile, getSingleFile
from datetime import datetime
import matplotlib.pyplot as plt

import time

def getUpstream(xIn): #get number of upstream basins
    # print('xIn', xIn)
    # print('xIn', xIn.info)
    # print('xIn', type(xIn))
    upstreamNum = 0
    upstreamNames = ['UPSTREAM1','UPSTREAM2','UPSTREAM3','UPSTREAM4','UPSTREAM5','UPSTREAM6']
    for upstreamName in upstreamNames:
        # print(xIn[upstreamName].iloc[0])
        # print(type(xIn[upstreamName]))
        if isinstance(xIn, gpd.GeoDataFrame):
            if upstreamName in xIn.columns:
                if xIn[upstreamName].iloc[0] >0:
                    upstreamNum = upstreamNum + 1
        elif isinstance(xIn, pd.Series):
            if upstreamName in xIn.index:
                # print('inedex of series', xIn.index)
                if xIn[upstreamName] >0:
                    upstreamNum = upstreamNum + 1
    return upstreamNum

def getPrecipCategory1(MaxCat, interval = 0.25):
    breakpoints = []
    rangeBottom = 0
    iMax = 5000
    index = 0
    interval = 0.25
    rangeNames= []
    while index<=MaxCat:
        breakpoints.append(rangeBottom)
        rangeNames.append(f"{rangeBottom}-{rangeBottom + interval}")
        rangeBottom = rangeBottom + interval
        index = index + 1
    return(breakpoints, rangeNames)
    
    
    # print('breakpoints', breakpoints)
    
def getPrecipCategory(val):
    currRange = 0
    precipCatNum = 0
    interval = 0.25
    if val == None:
        return None
    else:
        # print('curr range', currRange, 'val', val)
        while currRange<=val:

            # breakpoints.append(rangeBottom)
            currRange = currRange + interval
            
            precipCatNum = precipCatNum+1
        # breakpoprecipCatNums.append(iMax + 200)
        return(precipCatNum) #subtracting one so that it  lines up with the index of the caegory name
        # return(precipCatNum-1) #subtracting one so that it  lines up with the index of the caegory name
        
def getPrecipCategoryExport(val, interval):
    # interval is the distance between categories. so, if the interval is 0.3 the categories will be every 0.3 inches
    currRange = 0
    precipCatNum = 0
    if val == None:
        return None
    else:
        while currRange<=val:
            # breakpoints.append(rangeBottom)
            currRange = currRange + interval
            
            precipCatNum = precipCatNum+1
        # breakpoprecipCatNums.append(iMax + 200)
        return(precipCatNum) #subtracting one so that it  lines up with the index of the caegory name
        # return(precipCatNum-1) #subtracting one so that it  lines up with the index of the caegory name        
    
    
    # print('currRange', int, rangeName)    


def getBasinAttrsGrouped(x): #for each group calculates the following attributes
    # print('x', x.info())
    # print(x['aorcPrecip6hr'])
    # print(x)
    # min6hrPcp = x['aorcPrecip6hrMin'].median()
    # max6hrPcp = x['aorcPrecip6hrMax'].median()
    # median6hrPcp = x['aorcPrecip6hrMean'].median()
    med_1hr = x['aorcPrecip6hrMin'].median()
    med_3hr = x['aorcPrecip6hrMax'].median()
    med_6hr = x['aorcPrecip6hrMean'].median()
    lsrCount = x['BASIN_ID'].count()
    LENGTH_MI = x['LENGTH_MI'].max()
    AREA_SQ_MI = x['AREA_SQ_MI'].max()
    numUpstream = getUpstream(x)
    precipRangeMin = getPrecipCategory(min6hrPcp)
    precipRangeMax = getPrecipCategory(max6hrPcp)
    precipRangeMedian = getPrecipCategory(median6hrPcp)
    flag=True
    return pd.Series([min6hrPcp,max6hrPcp,median6hrPcp,lsrCount,LENGTH_MI,AREA_SQ_MI,numUpstream,precipRangeMin, precipRangeMax,precipRangeMedian],index=['min6hrPcp','max6hrPcp','median6hrPcp','lsrCount','LENGTH_MI','AREA_SQ_MI','numUpstream','precipRangeMin','precipRangeMax','precipRangeMedian'])

def getBasinAttrsUnGrouped(x): #for each group calculates the following attributes
    numUpstream = getUpstream(x)
    # minCat = getPrecipCategory(x['aorcPrecip6hrMin'])
    # meanCat = getPrecipCategory(x['aorcPrecip6hrMean'])
    # maxCat = getPrecipCategory(x['aorcPrecip6hrMax'])
    # medianCat = getPrecipCategory(x['aorcPrecip6hrMedian'])
    # modeCat = getPrecipCategory(x['aorcPrecip6hrMode'])
    cat_1hr = getPrecipCategory(x['precip_1'])
    cat_3hr = getPrecipCategory(x['precip_3'])
    cat_6hr = getPrecipCategory(x['precip_6'])
    # print('max cat', maxCat)
    # return pd.Series([ numUpstream, minCat, meanCat, maxCat, medianCat, modeCat], index=['numUpstream', 'minPrecipCat', 'meanPrecipCat', 'maxPrecipCat','medianPrecipCat','modePrecipCat'])
    return pd.Series([ numUpstream, cat_1hr, cat_3hr, cat_6hr], index=['numUpstream', 'cat_1hr', 'cat_3hr', 'cat_6hr'])

def get_combined_precip(row, guidance_time_interval, **kwargs): #this gets both radar adn oarc precip
    print('new row', row['lsrId'], row['lsrTime'])
    lsrTime = row['lsrTime']
    lsrLat = row['lsrLat']
    lsrLon = row['lsrLon']
    lsrId = row['lsrId']
    basinGeometry = row['geometry']
    buffer_distance = 0.25
    # print('type geom', type(basinGeometry))
    buffered_geometry = basinGeometry.buffer(buffer_distance)
    # 1. Get the AORC data using your existing function
    aorc_series = getAorcPrecip_forMasterScript(
        row, 
        guidance_time_interval, 
        statType="mean", 
        datasetLen=0, 
        timeColName='lsrTime'
    )
    aorc_1hr_max = aorc_series[0] 
    aorc_3hr_max = aorc_series[1]
    aorc_6hr_max = aorc_series[2]

    ##################################################################################################
    ######################################################################################################
    ###   THIS PART DOES THE DATA FOR NEXRAD AND MRMS. UNCOMMENT TO NEXT DOUBLE HASH ROW TO RUN ##
    # sTART cOMMENTED SECTION 

    # 2. Extract variables needed for Radar download
    

    # 3. Get the Radar data (wrapped in try/except because radar files are sometimes missing)
    radar_1hr_max = None
    radar_3hr_sum = None
    radar_6hr_sum = None
    radar_1hr_max_time = None
    
    try:
###################################################
####### This is my OG method with I/O        
        # Download the TAR file from Google Cloud
        # radar_file_tar = downloadDataFile(lsrTime, lsrLat, lsrLon)
        
        # if radar_file_tar:
        #     # Extract the 1-hour precip product (N1P)
        #     radar_file = getSingleFile(radar_file_tar, lsrTime, abbrev='N1P')
            
        #     if radar_file:
        #         # Calculate basin stats using your corrected Py-ART function
        #         radar_stats = getBasinPrecipNewerGemini(radar_file, basinGeometry)
        #         radar_1hr_max = radar_stats['radarMax']
        #         radar_1hr_mean = radar_stats['radarMean']
#### end of OG method
############################### 
        print('in master script going to the get repord L# data stream function')
        radar_files_list, target_hours  = get_report_L3_data_stream(lsrTime, lsrLat, lsrLon, abbrev='DAA')
        print('radar_files_list from masterscript. sending these to nadnle radar memory files function', radar_files_list)
        print('have the radar files list in masterscript now passing it to that other script')
        if radar_files_list is not None and len(radar_files_list) > 0 and target_hours is not None:
            print('do i have an lsr Id here?', lsrId)
            radar_stats = handleRadarMemoryFilesFOr_getBasinPrecipNewestGemini(radar_files_list,target_hours, buffered_geometry, lsrId)
            print('got some radar stats ***********************!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!')
            print('radar stats', radar_stats)
            radar_1hr_max = radar_stats['max_1hr_value']
            radar_1hr_max_time = radar_stats['max_1hr_time']
            radar_3hr_sum =  radar_stats["precip_3hr_sum"]
            radar_6hr_sum =  radar_stats["precip_6hr_sum"]

            print(radar_1hr_max, radar_3hr_sum, radar_6hr_sum, radar_1hr_max_time)
                   
    except Exception as e:
        print(f"Failed to process radar for this row: {e}")

    # 3. Get MRMS Radar-Only (1km, Raw Radar)
    # Convert datetime object to string if your radar script returns a datetime object instead of a string
    # Determine timing reference for MRMS
    print('lsr time', lsrTime)
    if radar_1hr_max_time and isinstance(radar_1hr_max_time, str) and "_" in radar_1hr_max_time:
        try:
            # 1. Isolate the "202303150959" piece from the end of the filename
            raw_timestamp = radar_1hr_max_time.split("_")[-1]
            
            # 2. Parse the string using the pattern: YearMonthDayHourMinute
            parsed_dt = datetime.strptime(raw_timestamp, "%Y%m%d%H%M")
            
            # 3. Convert it to the standardized format for MRMS
            mrms_time = parsed_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            
        except Exception as parse_error:
            print(f"Failed to parse radar filename timestamp '{radar_1hr_max_time}': {parse_error}")
            mrms_time = lsrTime  # Fallback if the string formatting breaks
    else:
        # Fallback to the original LSR report time if no radar file was processed
        mrms_time = lsrTime

    print(f"Fetching MRMS data arrays using timestamp: {mrms_time}")

    # 3. Fetch all Radar-Only MRMS accumulations (1hr, 3hr, 6hr)
    mrms_rad_1h, mrms_rad_3h, mrms_rad_6h = get_mrms_accumulations(
        mrms_time, buffered_geometry, product="RadarOnly_QPE_01H", lsrId = lsrId
    )

    # 4. Fetch all MultiSensor MRMS accumulations (1hr, 3hr, 6hr)
    mrms_gag_1h, mrms_gag_3h, mrms_gag_6h = get_mrms_accumulations(
        mrms_time, buffered_geometry, product="MultiSensor_QPE_01H_Pass2", lsrId = lsrId
    )

    out_data = [
        aorc_1hr_max, aorc_3hr_max, aorc_6hr_max, 
        radar_1hr_max, radar_3hr_sum, radar_6hr_sum,
        mrms_rad_1h, mrms_rad_3h, mrms_rad_6h,
        mrms_gag_1h, mrms_gag_3h, mrms_gag_6h
    ]
    
    # 2. Append the line directly to your CSV file on disk
    cols = ['lsrId', 'lsrTime', 'lsrLat', 'lsrLon', 'aorc_1hr_max', 'aorc_3hr_max', 'aorc_6hr_max', 'nexrad_1hr_max', 'nexrad_3hr_sum', 'nexrad_6hr_sum', 'mrms_radar_1hr', 'mrms_radar_3hr', 'mrms_radar_6hr', 'mrms_gauge_1hr', 'mrms_gauge_3hr', 'mrms_gauge_6hr']
    pd.DataFrame([[lsrId, lsrTime, lsrLat, lsrLon] + out_data], columns=cols).to_csv(finalDfByLsrOutName, mode='a', header=not os.path.exists(finalDfByLsrOutName), index=False)
    
    # 3. Return your original Series exactly as before
    return pd.Series(out_data)


# STOP COMMENT SECTION 
#############################################################################################
#### END OF THE PART THAT GETS NEXRAD AND MRMS. 
######################################################################

    # return pd.Series([
    #     aorc_1hr_max, aorc_3hr_max, aorc_6hr_max
    # ])


def getAorcPrecip(basinDf, finalDfByLsrOutName, categoryInfoDfOutName, guidance_time_interval):
    if isinstance(basinDf, gpd.GeoDataFrame):
        shapefilePath = f"{finalDfByLsrOutName.split('.')[0]}.shp"
        print('shapefile path name line 123', shapefilePath)
        # --- This resets the csvs where saving run data as it runs Wipe out old file at the start of a fresh run ---
        if os.path.exists(finalDfByLsrOutName):
            print(f"🧹 Clearing out old version of {finalDfByLsrOutName} before initializing apply...")
            os.remove(finalDfByLsrOutName)
        # ----------------------------------------------------------------
        # print('basin df', basinDf)
        # basinDf[['aorcPrecip6hrMin','aorcPrecip6hrMax','aorcPrecip6hrMean', 'aorcPrecip6hrMedian', 'aorcPrecip6hrMode']] = basinDf.apply(getAorcPrecipTest, guidance_time_interval, statType="mean", datasetLen = len(basinDf), axis=1)
        # basinDf[['precip_1','precip_3','precip_6']] = basinDf.apply(
#####################################
# # ## UNCOMMENT BELOW IF DOING only AORC     
#         basinDf[['precip_1', 'precip_3', 'precip_6']] = basinDf.apply(
#             get_combined_precip, 
#             # getAorcPrecip_forMasterScript, 
#             axis=1, 
#             args=(guidance_time_interval,), # Positional arguments go here as a tuple
#             statType="mean",               # Keyword arguments can stay as they are
#             datasetLen=len(basinDf)        # Keyword arguments
#         )
# # end of uncomment for only AORC        
#####################################
## UNCOMMENT BELOW IF DOING MULTIPLE PRECIP SOURCES        



        basinDf[['aorc_1hr_max', 'aorc_3hr_max', 'aorc_6hr_max', 
        'nexrad_1hr_max', 'nexrad_3hr_sum', 'nexrad_6hr_sum',
        'mrms_radar_1hr', 'mrms_radar_3hr', 'mrms_radar_6hr', 'mrms_gauge_1hr', 'mrms_gauge_3hr', 'mrms_gauge_6hr']] = basinDf.apply(
            get_combined_precip, 
            # getAorcPrecip_forMasterScript, 
            axis=1, 
            args=(guidance_time_interval,), # Positional arguments go here as a tuple
            statType="mean",               # Keyword arguments can stay as they are
            datasetLen=len(basinDf)        # Keyword arguments
        )
# END UNCOMMENT FOR MULTIPLE PRECIP SOURCES
# #############################        
        finalDfByLsr = basinDf.copy()
        # print('final df by lsr line 140', finalDfByLsr.head(10))
        # finalDfByLsr[['numUpstream', 'cat_1hr', 'cat_3hr', 'cat_6hr']] = finalDfByLsr.apply(getBasinAttrsUnGrouped, axis=1)
        # finalDfByLsr[['numUpstream', 'minPrecipCat', 'meanPrecipCat', 'maxPrecipCat', 'medianPrecipCat', 'modePrecipCat']] = finalDfByLsr.apply(getBasinAttrsUnGrouped, axis=1)
        # finalDfByLsr = finalDfByLsr[finalDfByLsr.aorcPrecip6hrMean != 0]
        # finalDfByLsr = finalDfByLsr[finalDfByLsr.aorcPrecip6hrMean != ]
        
        # have to do the drop thing this way because it gets mad if i try to drop a column that isn't in the DF
        # dropCols = ['HUC_NAME','X_OUTLET','Y_OUTLET','STATE','COUNTYNAME', 'geometry','FIPS', 'RFC', 'MODIFIED', 'RESERVOIR', 'X_CENTROID', 'Y_CENTROID', 'PFAF_AGGR', 'CWA', 'MERGED', 'UPSTREAM1', 'UPSTREAM2', 'UPSTREAM3', 'UPSTREAM4', 'UPSTREAM5', 'UPSTREAM6', 'UPSTREAM7', 'UPSTREAM8','UPSTREAM9','UPSTREAM10','UPSTREAM11','dissolved_']
        dropColsNotGeom =  ['HUC_NAME','X_OUTLET','Y_OUTLET','STATE','COUNTYNAME','FIPS', 'RFC', 'MODIFIED', 'RESERVOIR', 'X_CENTROID', 'Y_CENTROID', 'PFAF_AGGR', 'CWA', 'MERGED', 'UPSTREAM1', 'UPSTREAM2', 'UPSTREAM3', 'UPSTREAM4', 'UPSTREAM5', 'UPSTREAM6', 'UPSTREAM7', 'UPSTREAM8','UPSTREAM9','UPSTREAM10','UPSTREAM11','dissolved_']
        currDropCols = []
        currCols = finalDfByLsr.columns
        
        for currCol in currCols:
            if currCol in dropColsNotGeom:
                currDropCols.append(currCol)
        # dataframe still has geometery. save as shapefile then remove geom and save as csv
       
        finalDfByLsrWithGeom =  finalDfByLsr.drop(columns = currDropCols, inplace=False)
        finalDfByLsrNoGeom = finalDfByLsrWithGeom.drop(columns = 'geometry')
        
        
        print('saving csv', finalDfByLsrOutName)
        finalDfByLsrNoGeom.to_csv(finalDfByLsrOutName)
        # print('csv saved saving shapefile', shapefilePath)
        # finalDfByLsrWithGeom.to_file(shapefilePath)
        # 
        # maxCategory_1 = finalDfByLsr['maxPrecipCat'].max()
        
        # categoryInfo = getPrecipCategory1(maxCategory) # tuple with info for the category ranges and names
        # categoryInfoDf = pd.DataFrame({'categoryName':categoryInfo[1]})
        # categoryInfoDf.to_csv(categoryInfoDfOutName)
        
        # categoryInfoDf.to_csv(categoryInfoDfOutName)
    else:
        print('wrong dataframe type',type(basinDf))
        
def getAorcPrecipSaveShapefile(basinDf, shapefileWithPrecipPath):
    if isinstance(basinDf, gpd.GeoDataFrame):
        basinDf[['precip_1','precip_3','precip_6']] = basinDf.apply(
            getAorcPrecip_forMasterScript, 
            axis=1, 
            args=(guidance_time_interval,), # Positional arguments go here as a tuple
            statType="mean",               # Keyword arguments can stay as they are
            datasetLen=len(basinDf)        # Keyword arguments
        )
        finalDfByLsr = basinDf.copy()
        # print('finalDfByLsr', finalDfByLsr.head(10))
        finalDfByLsr[['numUpstream', 'cat_1hr', 'cat_3hr', 'cat_6hr']] = finalDfByLsr.apply(getBasinAttrsUnGrouped, axis=1)
        finalDfByLsr = finalDfByLsr[finalDfByLsr.aorcPrecip6hrMean != 0]
        # finalDfByLsr = finalDfByLsr[finalDfByLsr.aorcPrecip6hrMean != ]
        
        # have to do the drop thing this way because it gets mad if i try to drop a column that isn't in the DF
        dropCols = ['HUC_NAME','X_OUTLET','Y_OUTLET','STATE','COUNTYNAME','FIPS', 'RFC', 'MODIFIED', 'RESERVOIR', 'X_CENTROID', 'Y_CENTROID', 'PFAF_AGGR', 'CWA', 'MERGED', 'UPSTREAM1', 'UPSTREAM2', 'UPSTREAM3', 'UPSTREAM4', 'UPSTREAM5', 'UPSTREAM6', 'UPSTREAM7', 'UPSTREAM8','UPSTREAM9','UPSTREAM10','UPSTREAM11','dissolved_']
        currDropCols = []
        currCols = finalDfByLsr.columns
        
        for currCol in currCols:
            if currCol in dropCols:
                currDropCols.append(currCol)
        finalDfByLsr.drop(columns = currDropCols, inplace=True)
 
        
        finalDfByLsr.to_file(shapefileWithPrecipPath)
    else:
        print('wrong dataframe type',type(basinDf))        
        
# =============================================================================
# This generates new dataframes. Need to do this wheenver the wfoAr or dates change. It is a lot faster if those don't change to use static dataframes

def getDfs(generateNew = True, lsrCsvPath = None):
    disolvedDf = None
    individualBasinDf = None
    if generateNew == True:
        individualBasinDf, dissolvedDf = makeBasinDfsFromLsrs(date1, date2, wfoAr, indivOutLocation, dissolvedOutLocation, lsrCsvPath)
        print('indiv df', individualBasinDf.columns)
    else:
        individualBasinDf = gpd.GeoDataFrame.from_file(indivOutLocation, crs = 'EPSG:4326')
        dissolvedDf = gpd.GeoDataFrame.from_file(dissolvedOutLocation, crs = 'EPSG:4326')
        print('dissolved crs', dissolvedDf.crs)
        if  dissolvedDf.crs is None:
            dissolvedDf.set_crs(crs='EPSG:4326', inplace=True)
        else:
            dissolvedDf.to_crs(crs='EPSG:4326', inplace=True)
        print('dissolved crs after', dissolvedDf.crs)
        individualBasinDf.to_crs(crs='EPSG:4326', inplace=True)
    return(individualBasinDf, dissolvedDf)


# =============================================================================

date1=202301010000
# date1=201501010000
# date1=202107012300
# date1=20220731010000
# date1=201501301800
# date2=202208310000
# date2=20220810030000
date2=202507282359
# date2=202108010200
# wfoAr = ["ABQ", "BOI", "BOU", "EKA", "FGZ", "GJT", "HNX", "LKN", "LOX", "MFR", "MSO", "MTR", "OTX", "PDT", "PIH", "PSR", "REV", "RIW", "SGX", "SLC", "STO", "TWC", "VEF"]
# this below  is the one to use with the csv 
# wfoAr = ["ABQ", "CYS", "BOU", "BOI", "EKA", "FGZ", "GJT", "HNX", "LKN", "LOX", "MFR", "MSO", "MTR", "OTX", "PDT", "PIH", "PSR", "REV", "SGX", "STO", "TWC", "VEF","SLC"]
# wfoAr = [ 'ABQ', 'BOU', '!GGW', 'REV', 'MFR', '!PQR', 'STO', 'MSO', 'LKN', 'OTX', 'LOX', 'MTR', 'HNX', 'SGX', '!SEW', 'PIH', '!BYZ', 'BOI', 'EKA', 'PDT','TWC', 'PSR', 'SLC', 'VEF', 'FGZ', 'GJT', ]
# wfoAr = ['GGW', 'PQR', 'SEW', 'BYZ']
# missingWfoAr = ['GGW', 'PQR', 'SEW', 'BYZ']
# wfoAr=['REV']
# wfoAr=['LOX']
# wfoAr=['PSR', 'VEF', 'SLC']
# wfoAr=['GGW']
wfoAr=['SLC']
# wfoAr=['ABQ','FGZ']
# wfoAr = ["SLC","VEF","PSR","LOX","HNX","REV","SGX","PDT","BOI","OTX","LKN","PIH","BOU"]

generateNew = True
# generateNew = False
# 
guidance_time_interval = 1
# indivOutLocation = 'masterScriptIn/masterScriptStaticIndividualInput_PSR_short.shp'
# dissolvedOutLocation = 'masterScriptIn/masterScriptStaticDissolvedInput_PSR_short.shp'

# indivOutLocation = 'masterScriptIn/masterScriptStaticIndividualInput_PSR_oneMonth.shp'
# dissolvedOutLocation = 'masterScriptIn/masterScriptStaticDissolvedInput_PSR_oneMonth.shp'

# indivOutLocation = 'masterScriptIn/masterScriptStaticIndividualInput_SLCTEST.shp'
indivOutLocation = 'lsrData/masterScriptStaticIndividualInput_allwfo_2024test_buffered_point1deg.shp'
# indivOutLocation = 'lsrData/masterScriptStaticIndividualInput_FGZ_08_30_2015.shp'
dissolvedOutLocation = 'lsrData/masterScriptStaticDissolvedInput_allwfo_2024test_buffered_point1deg.shp'
# dissolvedOutLocation = 'masterScriptIn/masterScriptStaticDissolvedInput_FGZ_08_30_2015.shp'

# indivOutLocation = 'masterScriptIn/masterScriptStaticIndividualInput_PSR_5yrs.shp'
# dissolvedOutLocation = 'masterScriptIn/masterScriptStaticDissolvedInput_PSR_5yrs.shp'

# indivOutLocation = 'masterScriptIn/masterScriptStaticIndividualInput_allWfos_2010_to_2022.shp'
# dissolvedOutLocation = 'masterScriptIn/masterScriptStaticDissolvedInput_allWfos_2010_to_2022.shp'                                       
# indivOutLocation = 'masterScriptIn/masterScriptStaticIndividualInput_allWfos_2020_to_2022.shp'
# dissolvedOutLocation = 'masterScriptIn/masterScriptStaticDissolvedInput_allWfos_2020_to_2022.shp'

# finalDfByLsrOutName = 'masterScriptOut/rowByLSR_SLCTEST.csv'
# finalDfByLsrDissolvedOutName = 'masterScriptOut/rowByLSR_dissolved_SLCTEST.csv'
# basinDissolvedShapefileWithPrecipPath = 'masterScriptOut/rowByLSR_dissolved_SLCTEST.shp'
# dfForSlopeOutName = 'masterScriptOut/dfForSlope_SLCTEST.csv'
# categoryInfoDfOutName = 'masterScriptOut/categoryInfo_SLCTEST.csv'
# categoryInfoDissolvedDfOutName = 'masterScriptOut/categoryInfo_dissolved_SLCTEST.csv'


# finalDfByLsrOutName = 'masterScriptOut/rowByLSR_allWfos_01_30_2015_to_12_31_2022_buffered_point1deg.csv'
# finalDfByLsrDissolvedOutName = 'masterScriptOut/rowByLSR_dissolved_allWfos_01_30_2015_to_12_31_2022_buffered_point1deg.csv'
# basinDissolvedShapefileWithPrecipPath = 'masterScriptOut/rowByLSR_dissolved__precip_allWfos_01_30_2015_to_12_31_2022_buffered_point1deg.shp'
# dfForSlopeOutName = 'masterScriptOut/dfForSlope_allWfos_01_30_2015_to_12_31_2022_buffered_point1deg.csv'
# categoryInfoDfOutName = 'masterScriptOut/categoryInfo_allWfos_01_30_2015_to_12_31_2022_buffered_point1deg.csv'
# categoryInfoDissolvedDfOutName = 'masterScriptOut/categoryInfo_dissolved_allWfos_01_30_2015_to_12_31_2022_buffered_point1deg.csv'


# finalDfByLsrOutName = 'masterScriptOut/rowByLSR_2023_to_2025_CSV_test_psr_slc_vef.csv'
finalDfByLsrOutName = 'masterScriptOut/test_broken_abq_fgz.csv'
finalDfByLsrDissolvedOutName = 'masterScriptOut/rowByLSR_dissolved_allwfo_2024test_buffered_point1deg.csv'
basinDissolvedShapefileWithPrecipPath = 'masterScriptOut/rowByLSR_dissolved__precip_allwfo_2024test_buffered_point1deg.shp'
dfForSlopeOutName = 'masterScriptOut/dfForSlope_allwfo_2024test_buffered_point1deg.csv'
categoryInfoDfOutName = 'masterScriptOut/categoryInfo_allwfo_2024test_buffered_point1deg.csv'
categoryInfoDissolvedDfOutName = 'masterScriptOut/categoryInfo_dissolved_allwfo_2024test_buffered_point1deg.csv'

# inalDfByLsrOutName = 'masterScriptOut/rowByLSR_SlcVefPsr_2020_2021__buffered_point1deg.csv'
# finalDfByLsrDissolvedOutName = 'masterScriptOut/rowByLSR_dissolved_SlcVefPsr_2020_2021__buffered_point1deg.csv'
# dfForSlopeOutName = 'masterScriptOut/dfForSlope_SlcVefPsr_2020_2021__buffered_point1deg.csv'
# categoryInfoDfOutName = 'masterScriptOut/categoryInfo_SlcVefPsr_2020_2021__buffered_point1deg.csv'
# categoryInfoDissolvedDfOutName = 'masterScriptOut/categoryInfo_dissolved_SlcVefPsr_2020_2021__buffered_point1deg.csv'


# finalDfByLsrOutName = 'masterScriptIn/rowByLSR_PSR_short.csv'
# dfForSlopeOutName = 'dfForSlope_PSR_short.csv'_
# categoryInfoDfOutName = 'categoryInfo_PSR_debug.csv'

# finalDfByLsrOutName = 'masterScriptIn/rowByLSR_allWfos_2020_to_2022.csv'
# dfForSlopeOutName = 'dfForSlope_allWfos_2020_to_2022.csv'
# categoryInfoDfOutName = 'categoryInfo_allWfos_2020_to_2022.csv'

def runScript(lsrCsvPath  = None):
    startTime = time.time()
    # =============================================================================
    # get Dataframes to analyze. This reurns two datarames as a tuple. 
    # the first is just the ffmp basin associated with each LSR. The second is a dissolved basin gf that includes the ffmpb basin dissolved and merged with all upsteram basins
    #these are actually geodataframes. if "generate new" is false, then it's just reading in the shapefile that is in dissolvedOutLocation. if generate new is true, it creates the shapefile that gets saved to dissolvedOutLocation
    print('lsrCsvPath',lsrCsvPath)
    print('running ged dataframes')
    individualBasinGdf, dissolvedGdf = getDfs(generateNew, lsrCsvPath)
    individualBasinGdf.to_file('/home/nanette.hosenfeld/code/ffGrib/basinShapefiles/slc_subset_individualBasinGdf.shp')
    
    # 1. Plot everything
    individualBasinGdf.plot(figsize=(10, 10), facecolor='lightblue', edgecolor='blue', alpha=0.6)

    # 2. Save to disk (bbox_inches='tight' prevents the edges from being cut off)
    plt.savefig('all_basins.png', bbox_inches='tight')
    plt.close()
    # individualBasinDf, dissolvedDf = getDfs(False)
    # originalIndiv = individualBasinDf.copy()        
    
    # =============================================================================
    # this runs the script to generate the precip numbers. this is only doing it for dissolved. Need to add individual basins if want that.  
            
    # getAorcPrecip(dissolvedGdf, finalDfByLsrDissolvedOutName, categoryInfoDissolvedDfOutName, guidance_time_interval)       
    print('getting precip')
    getAorcPrecip(individualBasinGdf, finalDfByLsrOutName, categoryInfoDfOutName, guidance_time_interval)       
    # getAorcPrecipSaveShapefile(dissolvedGdf, basinDissolvedShapefileWithPrecipPath)       
    endTime = time.time()
    executionTIme = endTime-startTime
    print('exection time', executionTIme)


# runScript('/home/nanette.hosenfeld/code/ffGrib/lsrData/test_broken_abq_fgz.csv')
# runScript('/home/nanette.hosenfeld/code/ffGrib/lsrData/lsr_202301010000_202507282359.csv')
# runScript('/home/nanette.hosenfeld/code/ffGrib/lsrData/lsr_filtered_202301010000_202507282359.csv')
# runScript('/home/nanette.hosenfeld/code/ffGrib/lsrData/lsr_test_subset_most.csv')
# runScript('/home/nanette.hosenfeld/code/ffGrib/lsrData/test_slc_vef_psr.csv')
# runScript('/home/nanette.hosenfeld/code/ffGrib/lsrData/testslc_broken.csv')
runScript('/home/nanette.hosenfeld/code/ffGrib/lsrData/slc_subset_28.csv')
# runScript()

# getPrecipForLsrs(lsrCsv):
#     getAorcPrecip()

