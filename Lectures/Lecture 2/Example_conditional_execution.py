# -*- coding: utf-8 -*-
"""
Created on Tue Dec  7 08:39:14 2021

@author: esa
"""

# VUB Environemntal Programming course
# Examples from the lecture on Flow Control and Conditional Execution
# Dr. Salvadore
# based on:
# 1) the “Environmental Programming course” of the eMWRE
# 2) Open Water Network YouTube videos
# https://www.youtube.com/watch?v=uoxqzE6YX4k&t=173s
# https://www.youtube.com/watch?v=Ir0Tmmz5sBU
# 3) Python for everybody 
# https://www.youtube.com/watch?v=2aA3VBdcl6A
# https://www.youtube.com/watch?v=OczkNrHPBps

#%%
x = 5
if x < 10:
   print('x is smaller than 10')
if x > 20:
   print ('x is greater than 20')

print('End!')


#%%
# one-way decision
P_limit = 10
P = 15
if P > P_limit:
   P_excess = P - P_limit
   print ('Excess rain = ', P_excess)
print('End!')	

#%%
# nested conditions
x=12
if 0 < x:
    if x < 10:
        print('x is a positive single digit')

# alternative 1:
if 0 < x and x < 10:
    print('x is a positive single digit')

# alternative 2:
if 0 < x < 10:
    print('x is a positive single digit')


#%%

# Two-way decision

P_limit = 10 # threshold for precip
P=8 # current precip

if P>P_limit: # this is the condition
    P_excess = P-P_limit
else:
    P_excess = 0
print('Excess rain = ', P_excess)
print('End!')

#%%

# Multi-way decision
P_limit1 = 5
P_limit2 = 10
P = 7
if P < P_limit1:
   P_excess = 0
elif P < P_limit2:
   P_excess = (P - P_limit1)*0.2
else:
   P_excess = P - P_limit1
print ('Excess rain = ', P_excess)
