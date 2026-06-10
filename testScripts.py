#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import pandas as pd
inPath = '/home/nanette.hosenfeld/code/ffGrib/lsrData/lsr_filtered_202301010000_202507282359.csv'
outCsvPath = '/home/nanette.hosenfeld/code/ffGrib/masterScriptOut/rowByLSR_2023_to_2025_CSV.csv' 
df_in = pd.read_csv(inPath)
df_out = pd.read_csv(outCsvPath)

# uniqueWfoIn = df_in['WFO'].nunique()
uniqueWfoIn = df_in['WFO']
uniqueWfoOut = df_out['lsrWfo']

inCounts = uniqueWfoIn.value_counts()
outCounts = uniqueWfoOut.value_counts()


bothCounts = pd.concat([inCounts, outCounts], axis=1, keys=['in', 'out'])
bothCounts['difference'] = bothCounts['in'] - bothCounts['out']
bothCounts = bothCounts.sort_values(by='difference', ascending=False)
print(bothCounts)
# print(df_in.columns)
# print(df_out.columns)

print('unique wfo in', uniqueWfoIn.value_counts())
print('unique wfo out', uniqueWfoOut.value_counts())
