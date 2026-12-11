# -*- coding: utf-8 -*-
"""
Created on Fri Sep 27 14:33:49 2019

@author: esa
"""
import math

# VERSION 1: compute distance when coordinates of two points are provided as arguments

def distance(X1, X2, Y1, Y2):
    dx = X2-X1
    dy=Y2-Y1
    dsquared = dx**2+dy**2
    result = math.sqrt(dsquared)
    return result


Mydistance = distance(0,0,0,10)
print("Mydistance is", Mydistance)



# VERSION 2: using user inputs from keyboard

def distance():
    X1 = float(input('X1: '))
    X2 = float(input('X2: '))
    Y1 = float(input('Y1: '))
    Y2 = float(input('Y2: '))
    dx = X2-X1
    dy=Y2-Y1
    dsquared = dx**2+dy**2
    result = math.sqrt(dsquared)
    return result


Userdistance = distance()
print("Your distance is ", Userdistance)