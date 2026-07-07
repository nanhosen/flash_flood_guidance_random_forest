#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu Sep 15 12:27:31 2022

@author: nanette.hosenfeld
"""

# import pyart
import os
import glob
import rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
from rasterio.mask import mask
from matplotlib import pyplot
import geopandas as gpd
import pandas as pd
import json
import shapely
import fiona
from shapely.geometry import shape, GeometryCollection, MultiPolygon, Point
from shapely import wkt
import numpy
from getBasinPrecip import maskTifWithBasinShapefile
# from getLSRsLoop import getReports
from getLSRsLoop import LsrStuff, getFloodReportsFromCsv
from getNexrad import getBasinPrecipNewer
from downloadAndConvertReports import getTif
from os.path import exists
import pyogrio


def bufferGeom(x):
    geom = x['geometry']
    return geom.buffer(0.001)

def dissolveMergedDictOrig(inDict, newBasinId):
    # print('newBasinId', newBasinId)
    gDfFromFeatures = gpd.GeoDataFrame.from_features(inDict)
    gDfFromFeatures['BASIN_ID'] = newBasinId
    # print('did this work',gDfFromFeatures)
    cols = list(inDict[0].keys())
    df = pd.DataFrame(inDict, columns = cols)
    df = df.drop(columns = ['BASIN_ID'],axis =1)
    # print('df cols', df.columns)
    df['BASIN_ID'] = newBasinId
    gDf = gpd.GeoDataFrame(df)
    gDf['geometry'] = gDf.apply(bufferGeom, axis=1)
    # dissolvedGeom = gDf.buffer(0).unary_union
    # dissolved = gpd.GeoDataFrame(geometry=[dissolvedGeom])
    # dissolved = gpd.overlay(dissolved, gDf, how='union')
    gDf = gDf.dissolve(by
                       = 'BASIN_ID', aggfunc={"lsrLon":"first", "lsrLat":"first","lsrTime":"first","lsrId":"first",  "LENGTH_MI":"sum", "AREA_SQ_MI":"sum", "HUC":'first', "HUC_NAME":'first', "STATE":'first'})   
    return gDf
def dissolveMergedDict(inDict, newBasinId):
    # print('newBasinId', newBasinId)
    gDfFromFeatures = gpd.GeoDataFrame.from_features(inDict)
    gDfFromFeatures['BASIN_ID'] = newBasinId
    # print('did this work',gDfFromFeatures['BASIN_ID'])
    # print('did this work',gDfFromFeatures)
    # cols = list(inDict[0].keys())
    # df = pd.DataFrame(inDict, columns = cols)
    # df = df.drop(columns = ['BASIN_ID'],axis =1)
    # print('df cols', df.columns)
    # df['BASIN_ID'] = newBasinId
    # gDf = gpd.GeoDataFrame(df)
    gDfFromFeatures['geometry'] = gDfFromFeatures.apply(bufferGeom, axis=1)
    # dissolvedGeom = gDf.buffer(0).unary_union
    # dissolved = gpd.GeoDataFrame(geometry=[dissolvedGeom])
    # dissolved = gpd.overlay(dissolved, gDf, how='union')
    gDf = gDfFromFeatures.dissolve(by = 'BASIN_ID', aggfunc={"lsrLon":"first", "lsrLat":"first","lsrTime":"first","lsrId":"first",  "LENGTH_MI":"sum", "AREA_SQ_MI":"sum", "HUC":'first', "HUC_NAME":'first', "STATE":'first'})   
    return gDf

def getMergedBasinId(dictList):
    # print('it says  i am nont', dictList)
    lsrBasinsSums = 0
    for curridx, featureObjj in enumerate(dictList):
        currFeatureId = featureObjj['PFAF_ID']
        lsrBasinsSums = lsrBasinsSums + int(currFeatureId)
    return lsrBasinsSums

def getUpstream(xIn): #get number of upstream basins
    # print('xIn', xIn)
    # print('xIn', xIn.info)
    # print('xIn', type(xIn))
    upstreamNum = 0
    upstreamNames = ['UPSTREAM1','UPSTREAM2','UPSTREAM3','UPSTREAM4','UPSTREAM5','UPSTREAM6','UPSTREAM6', 'UPSTREAM7', 'UPSTREAM8', 'UPSTREAM9', 'UPSTREAM10', 'UPSTREAM11']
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

def getUpstreamArray(xIn): #get number of upstream basins
    # print('xIn', xIn)
    # print('xIn', xIn.info)
    # print('xIn', type(xIn))
    upstreamNum = 0
    upstreamNames = ['UPSTREAM1','UPSTREAM2','UPSTREAM3','UPSTREAM4','UPSTREAM5','UPSTREAM6','UPSTREAM6', 'UPSTREAM7', 'UPSTREAM8', 'UPSTREAM9', 'UPSTREAM10', 'UPSTREAM11']
    upstreamAr = []
    for upstreamName in upstreamNames:
        # print(xIn[upstreamName].iloc[0])
        # print(type(xIn[upstreamName]))
        if isinstance(xIn, gpd.GeoDataFrame):
            if upstreamName in xIn.columns:
                if xIn[upstreamName].iloc[0] >0:
                    basinId = xIn[upstreamName].iloc[0]
                    upstreamAr.append(basinId)
                    upstreamNum = upstreamNum + 1
        elif isinstance(xIn, pd.Series):
            if upstreamName in xIn.index:
                # print('inedex of series', xIn.index)
                if xIn[upstreamName] >0:
                    basinId = xIn[upstreamName]
                    upstreamAr.append(basinId)
                    upstreamNum = upstreamNum + 1
    return (upstreamAr, upstreamNum)


def mergeUpstreamRefactored(basinData, basinLookupObj, maskPoint='null'):
    # print('test obj', basinLookupObj)
    # print('basin data type', basinData)
    basinDataObj = basinData[0]
    numUpstream = basinDataObj['numUpstream']
    # basinData.to_file('origBasin.shp')
    print('numUpstream', numUpstream)
    merged = removeNoneAndFlatten(basinData)
    wasMerged = False
    if numUpstream > 0:
        idx = 1
        while idx <= numUpstream:
            upstreamString = f"UPSTREAM{idx}" # upstreamString will be like 'UPSTREAM1' and will be used to get the id for that number
            currBasinId = basinDataObj[upstreamString]
            # print(upstreamString, currBasinId)
            whereStmt = f"BASIN_ID={currBasinId}"
            # upstreamBasin = pyogrio.read_dataframe(ffmpPath4326, where=whereStmt)
            upstreamBasin = basinLookupObj.get(currBasinId)
            # print('upstream basin from lookup', basinLookupObj[currBasinId])
            # print('upstream Basin', upstreamBasin)
            if upstreamBasin is None:
                print('could not get upstream basin shape')
            else:
                merged.append(upstreamBasin.copy())
                wasMerged = True
                # # upstreamBasindict = gpd.read_file(ffmpPath4326, mask=maskPoint)
                # upstreamBasinDict = removeNoneAndFlatten(upstreamBasin.to_dict('records'))
                # # print('readThig', removeNoneAndFlatten(upstreamBasinDict))
                # # print('len', len(upstreamBasinDict))
                # # print('merged!!!!!!!!!!!!!!!!!!!!!!!!!!! above',type(merged))
                # # print('upstreamBasinDict',upstreamBasinDict)
                # merged.append(upstreamBasinDict[0])
                # # print('merged!!!!!!!!!!!!!!!!!!!!!!!!!!!1',merged)
                # # upstreamBasin.to_file("upstream1.shp")
                wasMerged=True
            idx = idx + 1
        # print('merged', merged)
    return merged
            
    
def removeNoneAndFlatten(inAr):
    merged = []
    for record in inAr:
        for key, value in record.items():
            if value is None:
                record[key]='null'
        merged.append(record)
    return merged
    
# this is from psrAnalysis.py If I was a fancier programmer I'm sure I could turn it in to some class that I'd then extend but whatever
def mergeUpstream(basinData, ffmpPath4326, maskPoint):
    # print('in merge Upstream',ffmpPath4326)
    # print('basin data type', basinData)
    upstream1 = basinData[0]["UPSTREAM1"]
    upstream2 = basinData[0]["UPSTREAM2"]
    upstream3 = basinData[0]["UPSTREAM3"]
    # basinData.to_file('origBasin.shp')
    # print('upstream1', upstream1)
    merged = removeNoneAndFlatten(basinData)
    # for record in basinData:
    #     for key, value in record.items():
    #         if value is None:
    #             record[key]='null'
    #     merged.append(record)
                # print(key,value)
    # print('basin data dict', basinData.to_dict('records'))
    # print('merged', merged)
    wasMerged = False
    if upstream1 > 0:
        # print('has upstream basin')
        whereStmt = f"BASIN_ID={upstream1}"
        upstreamBasin = pyogrio.read_dataframe(ffmpPath4326, where=whereStmt)
        # print('upstream Basin', upstreamBasin)
        # print('upstream Basin', upstreamBasin.empty)
        if upstreamBasin.empty:
            print('could not get upstream basin shape')
        else:
            # upstreamBasindict = gpd.read_file(ffmpPath4326, mask=maskPoint)
            upstreamBasinDict = removeNoneAndFlatten(upstreamBasin.to_dict('records'))
            # print('readThig', removeNoneAndFlatten(upstreamBasinDict))
            # print('len', len(upstreamBasinDict))
            # print('merged!!!!!!!!!!!!!!!!!!!!!!!!!!! above',type(merged))
            merged.append(upstreamBasinDict[0])
            # print('merged!!!!!!!!!!!!!!!!!!!!!!!!!!!1',merged)
            # upstreamBasin.to_file("upstream1.shp")
            wasMerged=True
    if upstream2 > 0:
        # print('has upstream basin 2')
        whereStmt = f"BASIN_ID={upstream2}"
        upstreamBasin = pyogrio.read_dataframe(ffmpPath4326, where=whereStmt)
        if upstreamBasin.empty:
            print('could not get upstream basin shape')
        else:
            upstreamBasinDict = removeNoneAndFlatten(upstreamBasin.to_dict('records'))
            # print('readThig', upstreamBasinDict)
            merged.append(upstreamBasinDict[0])
            # upstreamBasin.to_file("upstream2.shp")
            # print(upstreamBasin)
            # print('merged!!!!!!!!!!!!!!!!!!!!!!!!!!!222',merged)
    if upstream3 > 0:
        # print('has upstream basin 3')
        whereStmt = f"BASIN_ID={upstream3}"
        upstreamBasin = pyogrio.read_dataframe(ffmpPath4326, where=whereStmt)
        if upstreamBasin.empty:
            print('could not get upstream basin shape')
        else:
            # upstreamBasin.to_file("upstream3.shp")
            upstreamBasinDict = removeNoneAndFlatten(upstreamBasin.to_dict('records'))
            # print('readThig', upstreamBasinDict)
            merged.append(upstreamBasinDict[0])
            # print(upstreamBasin)
            # print('merged!!!!!!!!!!!!!!!!!!!!!!!!!!!3',merged)
    # dissolved = merged.dissolve(aggfunc={"LENGTH_MI":"sum", "AREA_SQ_MI":"sum", "HUC":'first', "HUC_NAME":'first', "STATE":'first', "BASIN_ID":'first'})   
    # dissolved.to_file('dissolvedShp.shp')
    # print('$$$$$%$%$%$%$%$%$%$$%$ dissolved', dissolved)     
    return merged
    # if wasMerged == True:
    # # if wasMerged == True:
    #     # print('merged', merged)
    #     return merged
    # else:
    #     return False
# help(fiona.open)
    # wfo = 'SLC'
    # wfo = 'PSR'
    # date1=202005010000
    # date2=202209010000 
# # date1=200501010000
# date1=202206010000
# # date2=202301012359
# date2=202206312359
# 
# # wfoAr = ['TWC', 'GGW', 'REV', 'PSR', 'MFR', 'PQR', 'STO', 'VEF', 'MSO', 'LKN', 'OTX', 'LOX', 'MTR', 'HNX', 'SLC', 'SGX', 'SEW', 'FGZ', 'PIH', 'BYZ', 'BOI', 'EKA', 'PDT']
# # wfoAr = ['PSR', 'MFR', 'PQR', 'STO', 'VEF', 'MSO', 'LKN', 'OTX', 'LOX', 'MTR', 'HNX', 'SLC', 'SGX', 'SEW', 'FGZ', 'PIH', 'BYZ', 'BOI', 'EKA', 'PDT']
# wfoAr=['PSR','VEF']


def makeBasinDfsFromLsrs(date1, date2, wfoAr, indivOutLocation, dissolvedOutLocation, lsrCsvPath):
    badWfos = []
    dissolvedBasinDfArAllWfos = []
    # lrsBasinDfAr is an array of dataframes of just the ffmp basin corresponding to the LSR  lat/lon
    lrsBasinDfArAllWfos = []
    # allWfoFFfmpLsrPointFeatures is the feature collection for the lsr event points with basin info
    allWfoFFfmpLsrPointFeatures = {
        "type":"FeatureCollection",
        "features":[]
    } 
    
    # allWfoFfmpBasinsAndUpstreamFeatureCollection is a collection of the basins and upstream basins connected with LSR evetns
    allWfoFfmpBasinsAndUpstreamFeatureCollection = {
        "type":"FeatureCollection",
        "features":[]
     }
    for currWfo in wfoAr:
        # wfo = 'PSR'
        print('currWfo', currWfo)
        #  this is because the GJT basins are in the SLC area. 
        if currWfo == 'GJT':
            ffmpWfo = 'SLC'
        else:
            ffmpWfo = currWfo
        currWfoLower = currWfo.lower()
        print('ffmp wfo', ffmpWfo)
        ffmpPath = f'basinShapefiles/WR_FFMP_Manual/{ffmpWfo}/FFMP_aggr_basins.shp'
        # ffmpPath4326 = f'basinShapefiles/WR_FFMP_Manual/{ffmpWfo}/FFMP_aggr_basins_4326.shp'
        # ffmpPath4326 = f'basinShapefiles/WR_FFMP_Manual/{ffmpWfo}/FFMP_aggr_basins_4326.shp'
        ffmpPath4326 = f'basinShapefiles/WR_FFMP_Manual/{currWfo}/FFMP_aggr_basins_4326.pkl'
        if exists(ffmpPath4326):
            print('i exist')
            
        else:
            print('i dont exist, no ffmp basins for wfo', currWfo)
            continue
            # currWfoGeoDf = gpd.GeoDataFrame.from_file(ffmpPath, crs = 'EPSG:4326')
            # currWfoGeoDf.set_crs(crs='EPSG:4326', inplace=True)
            # currWfoGeoDf.to_crs(crs='EPSG:4326', inplace=True)
            # currWfoGeoDf.to_file(ffmpPath4326)
        
        print('done')  
        print('reading ffmp basin data', ffmpPath4326)
        # ffmpBasinData = gpd.read_file(ffmpPath4326, crs='EPSG:4326')
        ffmpBasinData = pd.read_pickle(ffmpPath4326)
        print('loaded FFMP basin data')

# Then use spatial index for fast lookups
        spatial_index = ffmpBasinData.sindex
        print('created spatila index')

        #doing this so don't have to look up every upstream basin
        basinLookup = {}

        print('making basin lookup')
        for idx, row in ffmpBasinData.iterrows():
            basinLookup[row['BASIN_ID']] = row.to_dict()
        print('made basin lookup')
        
        
        
        wfoLsrFeatures = {
            "type":"FeatureCollection",
            "features":[]
        } 
        # this is the lsr basin plus all upstream basins. Was originally returning this - i made this layer for the map but am thinking that don't want to run analysis on this because it will include basins that potentially had no precip
        
        currWfoFfmpAndUpstreamBasinFeatures = {
            "type":"FeatureCollection",
            "features":[]
        } 
        
        fullShapefileCollection = False
        lsrClass = LsrStuff(date1, date2, currWfo)
        
        if lsrCsvPath is not None:
            floodLSRs = getFloodReportsFromCsv(lsrCsvPath, currWfo)
            # print('lsrCsvPath', lsrCsvPath, floodLSRs)
        else:
            floodLSRs = lsrClass.getFloodReports()

        
        
        # print('lsrs', floodLSRs)
        # dissolvedBasinDfArCurrWfo is array of dataframes that contain unique dissolved basin shapefiles. The ID is the sum of the subbasins that have been added. Doing ids and geoms separate in case of duplicate basin combinations
        dissolvedBasinDfArCurrWfo = []
        
        # dissolveGroupsIds collection of id groups. Will check to see if already in there before adding to geoms so that don't get duplicate merged basins
        dissolvedBasinIdAr = []
        
        
    
        
        
        for i,currLsr in enumerate(floodLSRs):
            print(i, ' of ', len(floodLSRs), ' LSRs for WFO ', currWfo)
            
            currLsrProps = currLsr["properties"]
            # print('currLsrProps', currLsrProps)
            currPoint = lsrClass.returnPointGeoseries(currLsr)
            currLsrTime = currLsrProps['valid']
            currLsrLat = currLsrProps['lat']
            currLsrLon = currLsrProps['lon']
            currLsrId = currLsrProps['lsrId']
            currLsrWfo = currLsrProps['wfo']
            currLsrRemark = currLsrProps['remark']
            lsrBasinsSums = 0
            # dataframe with current ffmp basin
            # Use spatial index to find intersecting basin
            # possible_matches_idx = list(spatial_index.intersection(currPoint.bounds[0]))
            matches = spatial_index.query(currPoint.geometry, predicate='intersects')

            # Extract just the second array (the tree indices)
            # When you use spatial_index.query(), it actually returns two separate lists bundled together:

            # Index 0 (The Input): The index of the geometry you searched with (your point, which is 0).

            # Index 1 (The     Match): The index of the geometry it found in the tree (the basin, which is 144).
            possible_matches_idx = matches[1]
            print('possible_matches_idx', possible_matches_idx)
            lsrFFMPBasin = ffmpBasinData.iloc[possible_matches_idx].copy()
            if not lsrFFMPBasin.empty:
                lsrFFMPBasin['numUpstream'] = lsrFFMPBasin.apply(getUpstream, axis=1)
                lsrFFMPBasin_id =  lsrFFMPBasin['BASIN_ID'].iloc[0]
                upstreamData = basinLookup[lsrFFMPBasin_id]
                lsrFFMPBasinDict = lsrFFMPBasin.to_dict('records')
            else:
                # If no map intersection occurred, set this to empty so the rest of your loop paths handle it safely
                lsrFFMPBasinDict = [] 
                print(f"⚠️ Alert: LSR Point falls outside your map boundaries at Lat: {currLsrLat}, Lon: {currLsrLon}")

            # print('lsr ffmp data orig', lsrFFMPBasin)
            # print('row[BASIN_ID]', row['BASIN_ID'])
            # print('lsrFFMPBasin basin ID', lsrFFMPBasin['BASIN_ID'])
            # print('upstream data, new lookup', upstreamData)
            # lsrFFMPBasin['lsrTime'] = currLsrTime
            # lsrFFMPBasinDict is just the single basin conneccted to the LSR
            lsrFFMPBasinDict = lsrFFMPBasin.to_dict('records')
            # print('lsrFFMPBasinDict', lsrFFMPBasinDict)
            if len(lsrFFMPBasinDict) > 0: #checks to see if there is a basin connected to LSR
                # currLsrAllBasins is dictionary with lsr basin and upstream basins
                currLsrAllBasinsDictionaryList = mergeUpstreamRefactored(lsrFFMPBasinDict, basinLookup, currPoint) #returns a list of dictionaries. each dictionary is a basin that drains to the point
                # print('currLsrAllBasinsDictionaryList', currLsrAllBasinsDictionaryList)
                # print('this is the thing that is none', currLsrAllBasinsDictionaryList)
                # print('this is the thing that is sent to mergeUpstream that turns it to none', lsrFFMPBasinDict)
                # print('thisis what it was before it was turnd to dict in line 316', lsrFFMPBasin)
                newBasinId = getMergedBasinId(currLsrAllBasinsDictionaryList)
                # print('currLsrAllBasinsDictionaryList', len(currLsrAllBasinsDictionaryList))
                for key in lsrFFMPBasinDict[0]:
                    newKey = f"basin_{key}"
                    val = lsrFFMPBasinDict[0][key]
                    if key != 'geometry':
                        currLsr["properties"][newKey]= val
                # lsrBasinIds is an array of ffmp basin ids associated with report. Check to see if these ids exist in dissoved array list, if not then add them and the geoms
                lsrBasinIds = []
                lsrBasinGeoms = []
                # lsrBasinsSums = 0
                # have to make currLsrAllBasins a dictionary so that i can convert it to a DF since that is the only way to merge geometries
                currLsrAllBasinsFeatures = {
                    "type":"FeatureCollection",
                    "features":[]
                 }
                # loop through first time to get sum of basin ids so can add them up and make dissolved basin id
                for curridx, featureObjj in enumerate(currLsrAllBasinsDictionaryList):
                    currFeatureId = featureObjj['PFAF_ID']
                    lsrBasinsSums = lsrBasinsSums + int(currFeatureId)
                    # going to do this after DF hopefully not issue that not in dictionary featrurete thing 
                # # loop through agagin to add basin properties to LSR thing    # 
                for curridx, featureObjj in enumerate(currLsrAllBasinsDictionaryList): #looping through array where each element is a basin or upstream basin in dict form
                #     print('curridx', curridx)
                    currFeatureGeom = featureObjj["geometry"]
                #     lsrBasinIds.append(currFeatureId)
                    # copying attributes from the ffmp basins shapefile
                    propertyObj = featureObjj.copy()
                    del propertyObj['geometry']
                    # add lsr info to the basin. wonder what happens when multiple lsrs. prob just does the first one 
                    propertyObj['dissolved_parent_ID'] = lsrBasinsSums
                    propertyObj['lsrTime'] = currLsrTime
                    propertyObj['lsrLat'] = currLsrLat
                    propertyObj['lsrLon'] = currLsrLon
                    propertyObj['lsrId'] = currLsrId
                    propertyObj['lsrWfo'] = currLsrWfo
                    propertyObj['lsrRemark'] = currLsrRemark
                    # this thing below gets added to a few places but is basically a geojson entry for  each basin or upstream basin
                    currLsrAllBasinsFeaturesObj = {
                        "id":featureObjj['PFAF_ID'],
                        "type":"Feature",
                        "geometry":currFeatureGeom,
                        "properties":propertyObj
                    }
                    # print('propertyObj', propertyObj)
                    # have three places this goes. First to just the current lsr thing, second to the thing for all of the wfos and then third to the current wfo
                    currLsrAllBasinsFeatures["features"].append(currLsrAllBasinsFeaturesObj)
                    allWfoFfmpBasinsAndUpstreamFeatureCollection["features"].append(currLsrAllBasinsFeaturesObj)
                    currWfoFfmpAndUpstreamBasinFeatures["features"].append(currLsrAllBasinsFeaturesObj)

                # print('basins sums', lsrBasinsSums)
                # now make a single basin from the lsr basin + upstream basins
                if lsrBasinsSums not in dissolvedBasinIdAr:
                    # print('this is what i am sending',currLsrAllBasinsDictionaryList)
                    # print('this is what i need to send', currLsrAllBasinsFeatures)
                    dissolvedBasinIdAr.append(lsrBasinsSums)
                    dissolvedLsrBasins = dissolveMergedDict(currLsrAllBasinsFeatures, newBasinId)
                    # dissolvedLsrBasins = dissolveMergedDict(currLsrAllBasinsDictionaryList, newBasinId)
                    
                    
                    # currLsrAllBasinsDf = gpd.GeoDataFrame.from_features(currLsrAllBasinsFeatures, crs='EPSG:4326')
                    # dissolvedLsrBasins = currLsrAllBasinsDf.dissolve(aggfunc={"lsrLon":"first", "lsrLat":"first","lsrTime":"first","lsrId":"first",  "LENGTH_MI":"sum", "AREA_SQ_MI":"sum", "HUC":'first', "HUC_NAME":'first', "STATE":'first', "BASIN_ID":'first'})   
                    dissolvedLsrBasins['BASIN_ID'] = lsrBasinsSums
                    dissolvedBasinDfArCurrWfo.append(dissolvedLsrBasins)
                    dissolvedBasinDfArAllWfos.append(dissolvedLsrBasins)
                    
                
            else:
                print('no basins for current lsr', lsrFFMPBasinDict)
            if lsrBasinsSums >0:
                wfoLsrFeatures["features"].append(currLsr)
                allWfoFFfmpLsrPointFeatures["features"].append(currLsr)
                # lsrFfmpBasin[]
                lsrFFMPBasin['dissolved_parent_ID'] = lsrBasinsSums
                lsrFFMPBasin['lsrTime'] = currLsrTime
                lsrFFMPBasin['lsrLat'] = currLsrLat
                lsrFFMPBasin['lsrLon'] = currLsrLon
                lsrFFMPBasin['lsrId'] = currLsrId
                lsrFFMPBasin['lsrWfo'] = currLsrWfo
                lsrFFMPBasin['lsrRemark'] = currLsrRemark
                lrsBasinDfArAllWfos.append(lsrFFMPBasin)
            else:
                print('No basins found for this point; check to see if it is inthe list of WFOs that you are running this for')
            
            # print('lsasdf', lsrFFMPBasin.columns)
            
        if len(currWfoFfmpAndUpstreamBasinFeatures['features']) > 0:
    
            fullShapefileCollectionDF =  gpd.GeoDataFrame.from_features(currWfoFfmpAndUpstreamBasinFeatures, crs='EPSG:4326')
            fullShapefileCollectionDF.drop_duplicates('PFAF_ID')
            # fullShapefileCollectionDF.to_file(f'leahLSRs/{currWfo}_mergedUpstreamShpfile.shp')  
            if len(wfoLsrFeatures['features']) > 0:
                gdfWfo = gpd.GeoDataFrame.from_features(wfoLsrFeatures)
                featurePath = f'leahLSRs/{currWfo}_testPoints.shp'
                # gdfWfo.to_file(featurePath)
            else:
                print('!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!! this wfo has no features', currWfo)
                badWfos.append(currWfo)
        # if there are dissolved dataframes, turn them into a single dataframe so that they can be merged and saved as a WFO shapefile
        if len(dissolvedBasinDfArCurrWfo)>0:
            dissolvedBasinsDf = gpd.GeoDataFrame(pd.concat(dissolvedBasinDfArCurrWfo, ignore_index=True))
            # esri sapefile doest support time fields so need to add dataframe with time 
            dissolvedBasinsDfWithTime = dissolvedBasinsDf.copy()
            dissolvedBasinsDfWithTime['time'] = pd.to_datetime(dissolvedBasinsDfWithTime['lsrTime'], format="%Y-%m-%dT%H:%M:%SZ")
            dissolvedBasinsPath = f'leahLSRs/{currWfo}_dissolvedBasins.shp'
            # dissolvedBasinsDf.to_file(dissolvedBasinsPath)
    if len(allWfoFFfmpLsrPointFeatures['features']) > 0:
        allLsrPointsDf = gpd.GeoDataFrame.from_features(allWfoFFfmpLsrPointFeatures, crs='EPSG:4326')
        featurePathAll = 'leahLSRs/all_testPoints.shp'
        featurePathAllJson = 'leahLSRs/all_testPoints.json'
        # allLsrPointsDf.to_file(featurePathAll)    
        # allLsrPointsDf.to_file(featurePathAllJson, driver="GeoJSON")   
        
    if len(allWfoFfmpBasinsAndUpstreamFeatureCollection['features']) > 0:
        allFffmpBasinsDf = gpd.GeoDataFrame.from_features(allWfoFfmpBasinsAndUpstreamFeatureCollection, crs='EPSG:4326')
        allFffmpBasinsDf.drop_duplicates('PFAF_ID')
        featurePathAll = 'leahLSRs/all_testPoints.shp'
        featurePathAllJson = 'leahLSRs/all_testPoints.json'
        # allFffmpBasinsDf.to_file(featurePathAll)    
        # allFffmpBasinsDf.to_file(featurePathAllJson, driver="GeoJSON")          
    dissolvedBasinsDfAllWfos = None    
    if len(dissolvedBasinDfArAllWfos)>0:
        dissolvedBasinsDfAllWfos = gpd.GeoDataFrame(pd.concat(dissolvedBasinDfArAllWfos, ignore_index=True))    
        dissolvedBasinsDfAllWfos.to_file(dissolvedOutLocation)
    allLsrBasinsDf = None
    if len(lrsBasinDfArAllWfos) > 0:
        allLsrBasinsDf = gpd.GeoDataFrame(pd.concat(lrsBasinDfArAllWfos, ignore_index=True))   
        allLsrBasinsDf.to_file(indivOutLocation)
    return (allLsrBasinsDf,dissolvedBasinsDfAllWfos)
 
