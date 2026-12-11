# -*- coding: utf-8 -*-
"""
Created on Tue Sep 29 19:04:24 2020

@author: esa
"""

# %%
# FUNCTIONS

import math

angle = 1.5
height = math.sin(angle) # how to use the function sin from the module math

# how to create your own function

def newLine():
    print()
    
def threeLines():
    newLine()
    newLine()
    newLine()
    
print('First line')
newLine()
print('Second line')


print('First line')
threeLines()
print('Second line')


def printTwice(a):
    print(a,a)
    
printTwice('Luke')

songLine = 'Happy birthday to you!'
printTwice(songLine)

# this is a fruitful function because it returns the value of the local variable netP
def netPrecipitation(p, interc):
    netP = p-interc
    return netP

p = 10
i = 1
Result = netPrecipitation(p, i) # I call the funciton netPrecipitation 
# and I save the value that the function returns in a variable called Result



# %%
# DEVELOP YOUR PROGRAM STEP BY STEP

def infiltration(P, interc, Runoff_co):
    netP = P-interc
    result = netP*(1-Runoff_co)
    return result

Infil = infiltration(10.2, 0.4, 0.6)

# create a function that compute the distance of two points given their coordinates
import math

def Distance(x1, x2, y1, y2):
    dx = x1 - x2
    dy = y1 - y2
    dsquared = dx**2 + dy**2
    result = math.sqrt(dsquared)
    return result

MyDistance = Distance(0,0,0,2) # the result should be 2













