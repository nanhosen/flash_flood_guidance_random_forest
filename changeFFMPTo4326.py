#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu May  4 12:57:14 2023

@author: nanette.hosenfeld
"""
import rasterio
from rasterio.mask import mask
from rasterio.warp import calculate_default_transform, reproject, Resampling
from rasterio.crs import CRS
import geopandas as gpd
import pandas as pd
import json
import shapely
from shapely.geometry import shape, GeometryCollection
import matplotlib as mpl
from matplotlib import pyplot
import matplotlib.pyplot as plt
import fiona
import numpy
# from descartes import PolygonPatch
import rioxarray as rxr
import statistics
from scipy import stats
# import py3dep
# from pynhd import NLDI
from collections import Counter
# from getN3SlopeWfoTiffs import expor/tFn
# from getN3SlopeWfoTiffs import getSlopeStats
from pyproj import CRS

# currWfo = 'MFR'
# wfoAr = [ 'GGW', 'REV', 'MFR', 'PQR', 'STO', 'MSO', 'LKN', 'OTX', 'LOX', 'MTR', 'HNX', 'SGX', 'SEW', 'PIH', 'BYZ', 'BOI', 'EKA', 'PDT','TWC', 'PSR', 'SLC', 'VEF', 'FGZ']
wfoAr = ['ABQ']
# wfoAr = ['PQR', 'STO', 'MSO', 'LKN', 'OTX', 'LOX', 'MTR', 'HNX', 'SGX', 'SEW', 'PIH', 'BYZ', 'BOI', 'EKA', 'PDT','TWC', 'PSR', 'SLC', 'VEF', 'FGZ']

# firstLatAr = [33.53]
# firstLonAr = [-111.39]

# firstLatAr = [33.69]
# firstLonAr = [-113.83]

# firstLatAr = [32.97]
# firstLonAr = [-112.72]

# firstLatAr = [32.94]  
# # 962542
# firstLonAr = [-112.73]

# useFFMPBasins4326 = f'basinShapefiles/WR_FFMP_Manual/{currWfo}/FFMP_aggr_basins_4326.shp'
# useFFMPBasins = f'basinShapefiles/WR_FFMP_Manual/{currWfo}/FFMP_aggr_basins.shp'
# pointGeoseriesFirstRep = gpd.GeoSeries.from_xy(firstLonAr,firstLatAr, crs = 'EPSG:4326')
# # firstRepBasin = gpd.read_file(useFFMPBasins4326, mask=pointGeoseriesFirstRep, crs = 'EPSG:4326')
# allBasins = gpd.read_file(useFFMPBasins,  crs = 'EPSG:4326')

# individualBasinDf = pd.read_csv('rowByLSR_allwofs_2015_to_2022.csv')
# def getWfo(lsrId):
#     return lsrId.split("-")[0]
# individualBasinDf = pd.read_csv('rowByLSR_allwofs_2015_to_2022.csv')
# individualBasinDf['wfo'] = individualBasinDf['lsrId'].map(getWfo)
# # individualBasinDfSLCPSR = individualBasinDf.loc[(individualBasinDf['wfo']== 'SLC') | (individualBasinDf['wfo']== 'PSR')]
# individualBasinDfPSR = individualBasinDf.loc[individualBasinDf['wfo']== 'PSR']
# wfo = 'GGW'
# currWfo = 'GGW'
crs = CRS.from_epsg(4326)

for currWfo in wfoAr:
    print('curr wfo', currWfo)
    useFFMPBasins4326 = f'basinShapefiles/WR_FFMP_Manual/{currWfo}/FFMP_aggr_basins_4326.shp' #1100 features
    # useFFMPBasins = f'basinShapefiles/WR_FFMP_Manual/{currWfo}/FFMP_aggr_basins.shp' #29622
    useFFMPBasins = '/home/nanette.hosenfeld/code/ffGrib/basinShapefiles/ffmpDownloadAug22/ABQ/FFMP_aggr_basins.shp'
    useFFMPBasins4326New = f'basinShapefiles/WR_FFMP_Manual/{currWfo}/FFMP_aggr_basins_4326_new.shp' #29622
    
    # basinShapefile = fiona.open(useFFMPBasins)
    basinShapefile = gpd.read_file(useFFMPBasins)
    print(basinShapefile.crs)
    print('isNone', basinShapefile.crs == None)
    if basinShapefile.crs == None:
        print('setting CRS')
        basinShapefile.set_crs(crs=crs, inplace=True)
    # print('pyproj crs', crs)
    # print('curr crs', basinShapefile.crs)
    basinShapefile.to_crs(crs=crs, inplace=True)
    # basinShapefile.to_crs(4326, inplace=True)
    # fuuuuu = basinShapefile.to_crs(4326)
    print('converted crs', basinShapefile.crs)
    # convertedPath = f'basinShapefiles/WR_FFMP_Manual/{wfo}/FFMP_aggr_basins_converted.shp'
    basinShapefile.to_file(useFFMPBasins4326New, crs=crs)
    basinShapefileConverted = gpd.read_file(useFFMPBasins4326New,  crs="EPSG:4326")
    print('converted path,', basinShapefileConverted.crs)



# testLat = 46.779
# testLon = -112.0601
# # useFFMPBasins = f"basinShapefiles/ffmpBasins/{wfoLower}/basins/FFMP_aggr_basins.shp"
# # useFFMPBasins4326 = f"basinShapefiles/ffmpBasins/{wfoLower}/basins/FFMP_aggr_basins4326.shp"
# useFFMPBasins4326 = f'basinShapefiles/WR_FFMP_Manual/{currWfo}/FFMP_aggr_basins_4326.shp'
# useFFMPBasins = f'basinShapefiles/WR_FFMP_Manual/{currWfo}/FFMP_aggr_basins.shp'
# firstLonAr =[testLon]
# firstLatAr =[testLat]
# pointGeoseriesFirstRep = gpd.GeoSeries.from_xy(firstLonAr,firstLatAr, crs = 'EPSG:4326')
# # pointGeoseries6326 = pointGeoseriesFirstRep.to_crs('EPSG:6326')
# print('point geoseries', pointGeoseriesFirstRep)
# print('point geoseries', pointGeoseriesFirstRep.crs)
# firstRepBasin = gpd.read_file(useFFMPBasins4326, mask=pointGeoseriesFirstRep, crs = 'EPSG:4326')