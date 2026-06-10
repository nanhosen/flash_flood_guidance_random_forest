#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Sep 16 14:26:21 2022

@author: nanette.hosenfeld
"""
import asyncio
import aiohttp
import requests
from datetime import date, time, datetime, timedelta
import json
import time
import re
from findPolyForPoint import getBasin
import geopandas as gpd
from shapely.geometry import Point
import logging
from dateutil.relativedelta import relativedelta
import csv

logging.basicConfig(
    filename='failed_requests.log',
    level=logging.INFO,
    format='%(asctime)s - %(message)s'
)

# wfo = 'SLC'
# date1=202005010000
# date2=202209010000 
# dynamicUrl = f"http://mesonet.agron.iastate.edu/geojson/lsr.php?sts={date1}&ets={date2}&wfos={wfo}"

# try:
#     r = requests.get(dynamicUrl)
#     allReports = r.json()
#     # print(r.json())
# except:
#     print('problem')    
format_string = "%m-%d-%y"
    
def getReports(date1, date2, wfo):
    # wfo = 'SLC'
    # wfo = 'PSR'
    # date1=202005010000
    # date2=202209010000 
    # date1=202208180000
    # date2=202208190600 
    dynamicUrl = f"http://mesonet.agron.iastate.edu/geojson/lsr.php?sts={date1}&ets={date2}&wfos={wfo}"
    # print('dynam', dynamicUrl)

    try:
        r = requests.get(dynamicUrl)
        allReports = r.json()
        # print(r.json())
        return allReports
    except:
        # print('problem')  
        return 'error'

def getFloodReports(jsonReports):
    allWfoReports = jsonReports['features']  
    returnAr = []
    for a in allWfoReports:
        # print('hhhhhhhh',a)
        props = a['properties']
        lon1 = props['lon']
        # print(lon1)
        reportType = props['type']
        if reportType == 'F':
            returnAr.append(a)
            # print(props)
            location = [props['lat'], props['lon']]
            lat = props['lat']
            # if lat == -112.20:
                # print('found it', a)
            lon = props['lon']
            # print(lon)
            time = props['valid']
    return returnAr

# def formatReportsForGeoseries(jsonReports)    :




def getFloodReportsFromCsv(csv_filepath, target_wfo):
    csv_reports = []
    
    with open(csv_filepath, mode='r', encoding='utf-8') as file:
        reader = csv.DictReader(file)
        
        for idx, row in enumerate(reader):
            # Skip if it's not a flash flood OR if it's the wrong WFO
            if row['TYPECODE'] != 'F' or row['WFO'] != target_wfo:
                continue
                
            rawEventTime = row['VALID2']  
            parsed_date = datetime.strptime(rawEventTime, "%Y/%m/%d %H:%M")
            
            # 2. Reformat it into the exact string the API used to give you!
            eventTime = parsed_date.strftime("%Y-%m-%dT%H:%M:%SZ")
            wfo = row['WFO']
            lon1 = float(row['LON'])
            lat1 = float(row['LAT'])
            reportType = row['TYPECODE']
            
            date_only = parsed_date.strftime("%Y-%m-%d")
            lsrId = f"{wfo}-CSV-{idx}-{date_only}"
            
            feature = {
                'type': 'Feature',
                'id': f"CSV-{idx}", 
                'geometry': {
                    'type': 'Point',
                    'coordinates': [lon1, lat1]
                },
                'properties': {
                    'valid': eventTime,
                    'lon': lon1,
                    'lat': lat1,
                    'type': reportType,
                    'wfo': wfo,
                    'lsrId': lsrId,
                    'remark': row['REMARK'] 
                }
            }
            csv_reports.append(feature)
    print('lenght of csv reports', len(csv_reports))
            
    return csv_reports
    
    
class LsrStuff:
    def __init__(self, date1, date2, wfo):
        self.date1 = date1
        self.date2 = date2
        self.wfo = wfo
        
    def getReports1(self):
        dynamicUrl = f"http://mesonet.agron.iastate.edu/geojson/lsr.php?sts={self.date1}&ets={self.date2}&wfos={self.wfo}"
        print('dynam', dynamicUrl)

        try:
            r = requests.get(dynamicUrl)
            allReports = r.json()
            # print(r.json())
            return allReports
        except:
            print('problem')  
            return 'error'
        
    def getFloodReports(self):
        # print('reports', self.getReports1())
        allWfoReports = self.getReports1()['features']  
        returnAr = []
        for idx,a in enumerate(allWfoReports):
            # print('hhhhhhhh',a)
            props = a['properties']
            eventTime = props['valid']
            iemId = a['id']
            # print('iem id', iemId)
            # print('time type', eventTime.split("T"))
            lsrId = f"{self.wfo}-{iemId}-{eventTime.split('T')[0]}"
            lon1 = props['lon']
            a['properties']['lsrId'] = lsrId
            # a['properties']['wfo'] = self.wfo
            # print('a', a)
            # print(lon1)
            reportType = props['type']
            if reportType == 'F':
                returnAr.append(a)
                print('a appended', a)
                # print(props)
                # location = [props['lat'], props['lon']]
                # lat = props['lat']
                # if lat == -112.20:
                #     print('found it', a)
                # lon = props['lon']
                # # print(lon)
                # time = props['valid']
        return returnAr
    
    def getReportsByCode(self, typeCode):
        # print('reports', self.getReports1())
        allWfoReports = self.getReports1()['features']  
        returnAr = []
        for idx,a in enumerate(allWfoReports):
            # print('hhhhhhhh',a)
            props = a['properties']
            eventTime = props['valid']
            iemId = a['id']
            print('iem id', iemId)
            # print('time type', eventTime.split("T"))
            lsrId = f"{self.wfo}-{iemId}-{eventTime.split('T')[0]}"
            lon1 = props['lon']
            a['properties']['lsrId'] = lsrId
            # print('a', a)
            # print(lon1)
            reportType = props['type']
            print('report typ[e', reportType)
            if reportType == typeCode:
                returnAr.append(a)
                # print(props)
                # location = [props['lat'], props['lon']]
                # lat = props['lat']
                # if lat == -112.20:
                #     print('found it', a)
                # lon = props['lon']
                # # print(lon)
                # time = props['valid']
        return returnAr
    
    def returnPoint(self, currReport):
            # print('fullCount', fullCount)
            # print('targetCount', targetCount)
        # for currReport in shortReps:
            # currReport = floodReps[1]
        # print('currReport', currReport)
        # validTime = currReport['properties']['valid']
        reportLon = currReport['geometry']['coordinates'][0]
        reportLat = currReport['geometry']['coordinates'][1]
        firstLonAr =[reportLon]
        firstLatAr =[reportLat]
        reportPoint = Point(reportLon, reportLat)
        return reportPoint
    def returnPointGeoseries(self, currReport):
            # print('fullCount', fullCount)
            # print('targetCount', targetCount)
        # for currReport in shortReps:
            # currReport = floodReps[1]
        # print('currReport', currReport)
        # validTime = currReport['properties']['valid']
        reportLon = currReport['geometry']['coordinates'][0]
        reportLat = currReport['geometry']['coordinates'][1]
        firstLonAr =[reportLon]
        firstLatAr =[reportLat]
        pointGeoseries = gpd.GeoSeries.from_xy(firstLonAr,firstLatAr, crs = 'EPSG:4326')
        return pointGeoseries
    def formatForXYBasinThing(self,reports):
        # print('reports', reports)
        returnAr = []
        latAr = []
        lonAr = []
        timeAr = []
        for a in reports:
            props = a['properties']
            lon1 = props['lon']
            lat1 = props['lat']
            time = props['valid']
            latAr.append(lat1)
            lonAr.append(lon1)
            timeAr.append(time)
        # print(latAr, lonAr, timeAr)   
        return({'latArray': latAr, 'lonArray':lonAr, 'timeArray':timeAr})         
    







#########################################################
#########################################################
#### below here is the code for making the map data for the jetstream thing
##########################################################
##########################################################
    
wfo_list = [
    'ABQ', 'AFC', 'AFG', 'AJK', 'AKQ', 'ALY', 'AMA', 'APX', 'ARX', 'BGM', 'BIS', 'BMX', 'BOI',
    'BOX', 'BRO', 'BTV', 'BUF', 'BYZ', 'CAE', 'CAR', 'CHS', 'CLE', 'CLL', 'CRH', 'CRP',
    'CTP', 'CYS', 'DDC', 'DLH', 'DMX', 'DTX', 'DVN', 'EAX', 'EMX', 'EPZ', 'EWX', 'FGC',
    'FGF', 'FGZ', 'FFC', 'FLC', 'FSD', 'FWD', 'GGW', 'GJT', 'GLD', 'GRB', 'GRR', 'GSP',
    'GYX', 'HFO', 'HGX', 'HNX', 'HUN', 'ICT', 'ILM', 'IND', 'IWX', 'JAN', 'JAX', 'JKL',
    'KEY', 'KIC', 'KOH', 'LBF', 'LCH', 'LIX', 'LMK', 'LOX', 'LSX', 'LUB', 'LWX', 'MAF',
    'MFL', 'MEG', 'MKX', 'MOB', 'MPX', 'MQT', 'MRX', 'MSO', 'MTR', 'OAX', 'OHX', 'OKX',
    'OUN', 'OTX', 'PAH', 'PBZ', 'PHI', 'PHX', 'PIH', 'PQR', 'PSR', 'PUB', 'RAH', 'REV',
    'RIC', 'RIW', 'RLX', 'RNK', 'SBN', 'SDR', 'SEW', 'SGF', 'SGX', 'SHV', 'SJT', 'SLC',
    'SOO', 'SPH', 'SRX', 'STJ', 'STO', 'TAE', 'TFX', 'TOP', 'TPA', 'TSA', 'TWC', 'UNR',
    'VEF', 'WFO', 'WFW', 'WGX', 'WMO'
]

# Set the batch size for WFOs
WFO_BATCH_SIZE = 10

async def fetch_reports(session, url, date_str_start, date_str_end, wfo_batch_str):
    """
    Fetches reports for a given URL and returns the JSON response.
    Handles exceptions and logs failed requests.
    """
    try:
        async with session.get(url, timeout=30) as response:
            response.raise_for_status()  # This will raise an HTTPError for bad responses
            return await response.json()
    except aiohttp.ClientError as e:
        log_message = (
            f"Error: {e} | "
            f"Date Range: {date_str_start} to {date_str_end} | "
            f"WFOs: {wfo_batch_str}"
        )
        logging.error(log_message)
        return None
    
def log_failed_request(start_date, end_date, wfo_batch, error):
    """
    Appends details of a failed request to a log file.
    """
    with open('failed_requests.log', 'a') as f:
        log_message = (
            f"Timestamp: {datetime.now().isoformat()} | "
            f"Error: {error} | "
            f"Date Range: {start_date} to {end_date} | "
            f"WFOs: {','.join(wfo_batch)}\n"
        )
        f.write(log_message)    
    
async def main():
    start_date = date(2015, 8, 15)
    end_date = date(2025, 8, 15)
    
    all_flood_reports = []
    
    # Generate all the URLs upfront to run them concurrently
    tasks = []
    async with aiohttp.ClientSession() as session:
        current_date = start_date
        while current_date <= end_date:
            date_str_start = current_date.strftime("%Y%m%d%H%M")
            
            # Determine the end of the current month
            next_month = current_date + relativedelta(months=1)
            end_of_month = next_month - timedelta(days=1)
            date_str_end = end_of_month.strftime("%Y%m%d2359")
            
            # Loop through WFOs in batches
            for i in range(0, len(wfo_list), WFO_BATCH_SIZE):
                wfo_batch = wfo_list[i:i + WFO_BATCH_SIZE]
                wfos_string = ','.join(wfo_batch)
                
                dynamicUrl = f"http://mesonet.agron.iastate.edu/geojson/lsr.php?sts={date_str_start}&ets={date_str_end}&wfos={wfos_string}"
                
                # Create a task for each request
                tasks.append(fetch_reports(session, dynamicUrl, date_str_start, date_str_end, wfos_string))
            
            # Move to the first day of the next month
            current_date = next_month
            
        print(f"Total number of requests to be made: {len(tasks)}")
        
        # Run all tasks concurrently and gather results
        responses = await asyncio.gather(*tasks)
        
        for response in responses:
            if response is not None and 'features' in response:
                # Filter for flash flood reports
                flash_flood_reports_batch = [
                    report for report in response['features'] 
                    if report['properties']['type'] == 'F'
                ]
                all_flood_reports.extend(flash_flood_reports_batch)
    
    # Save the aggregated data to a file
    with open('all_flash_flood_reports_10_years.json', 'w') as f:
        json.dump(all_flood_reports, f, indent=4)
        
    print(f"\nTotal reports collected: {len(all_flood_reports)}")
# --- Main Execution Block ---
if __name__ == "__main__":
    # Use the older method to run the coroutine
    loop = asyncio.get_event_loop()
    loop.run_until_complete(main())
    
  # runId = 3283
#   date1=202208180000
#   date2=202208190600 
#   wfo = 'SLC'
#   lsrClass_wfo = LsrStuff(date1, date2, wfo)
#   reportAt = lsrClass_wfo.getFloodReports()
#   print('reportAt', reportAt)
#   # print('reportAt', len(reportAt))
  # print('reportAt', reportAt[0])
  # print('reportAt', reportAt[0]['properties']['valid'])
  # print('reportAt', reportAt[0]['geometry']['coordinates'])
  # print('reportAt', reportAt[0]['properties']['type'])
  # print('reportAt', reportAt[0]['properties']['wfo'])
  # print('reportAt', reportAt[0]['properties']['id'])
  # print('reportAt', reportAt[0]['properties']['lsrId'])

    
# p1 = LsrStuff(202208010000, 202208190600, 'SLC')
# floodReps = p1.getFloodReports()
# formmated = p1.formatForXYBasinThing(floodReps)
# date1=202208180000
# date2=202208190600 
# wfo = 'SLC'    
# newDict = {}    
# newAr = []
# dateDict = {}
# dateBasinDict = {'basinInfo':{}, 'dateInfo':{}}
# basinDict = {}
# allWfoReports = getReports(date1, date2, wfo)['features']    
# # print(allWfoReports.keys())
# for a in allWfoReports:
#     # print('hhhhhhhh',a)
#     props = a['properties']
#     lon1 = props['lon']
#     print(lon1)
#     reportType = props['type']
#     if type == 'F':
#         # print(props)
#         location = [props['lat'], props['lon']]
#         lat = props['lat']
#         if lat == -112.20:
#             print('found it', a)
#         lon = props['lon']
#         print(lon)
#         time = props['valid']
#         dateWithoutHours = time.split('T')[0]
#         hours = time.split('T')[1]
#         shPoint = Point(lon,lat)
#         newAr.append({'location': location, 'time':time})
#         pointBasin = getBasin(lat, lon)
#         pointBasinId = pointBasin.iloc[0]['ch5_id']
#         print(pointBasinId)
#         # print(dateWithoutHours)
#         if pointBasinId in basinDict:
#             basinDateAr = basinDict[pointBasinId]
#             if dateWithoutHours not in basinDateAr:
#                 basinDict[pointBasinId].append(dateWithoutHours)
#         else:
#             basinDict[pointBasinId] = [dateWithoutHours]
            
            
#         if dateWithoutHours in dateDict:
#             dateDict[dateWithoutHours].append(time.split('T')[1])
#         else:
#             dateDict[dateWithoutHours] = [time.split('T')[1]]
            
#         if dateWithoutHours not in dateBasinDict['dateInfo']:
#             dateBasinDict['dateInfo'][dateWithoutHours] = [hours]
#         else:
#             dateBasinDict['dateInfo'][dateWithoutHours].append(hours)
            
#         if dateWithoutHours not in dateBasinDict['basinInfo']:
#             dateBasinDict['basinInfo'][dateWithoutHours] = {pointBasinId:[hours]}
#         else:
#             if pointBasinId not in dateBasinDict['basinInfo'][dateWithoutHours]:
#                 dateBasinDict['basinInfo'][dateWithoutHours][pointBasinId] = [hours]
#             else:
#                 dateBasinDict['basinInfo'][dateWithoutHours][pointBasinId].append(hours)
    # print(props['type'])
    # print(props)
# for key, value in allWfoReports['features'].items():
#     print(key)
# print(newAr)