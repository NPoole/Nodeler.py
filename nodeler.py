import re
import time
import random
from operator import itemgetter

inFilePath = 'input.txt'
outFilePath = 'output.txt'
with open(inFilePath, 'r') as inFile:
    lines = inFile.readlines()

runTime = str(time.time()).replace(".","") # Remove decimals to treat unix time as delicious int microseconds
logStartTime = None
logEndTime = None
interfaceName = "can0"
framePrototypes = []
retransmitDelay = 12

# Format time properly (int seconds<10>.int microseconds<6>)
# Generate random byte values
# Format log entry correctly
# Append to open logout file    
def writeFrame(frame):
    print(".", end="")
    logEntry = "(" + str(frame["FrameTime"])[:10] + "." + str(frame["FrameTime"])[10:] + ") "
    logEntry += interfaceName + " "
    logEntry += frame["FrameID"] + "#"
    for i in range(8):
        byte = frame["D"+str(1+i)] # Check D1-D8       
        if byte is not None:
            if byte.startswith("["): # If it's a range, generate the random byte
                logEntry += hex(random.randint(int("0x"+byte[1:3], 16),int("0x"+byte[4:6], 16))).split("x")[1]
            else: # If it's just a value, write it
                logEntry += byte
    # Write frame to the log
    with open(outFilePath, 'a') as outFile:
        outFile.write(logEntry+"\n")

print("Parsing Descriptor File...", end= "")

for idx, line in enumerate(lines):
    print(".", end="")
    line = line.split("//")[0] # Strip comments
    if line.startswith('T'): # Deal with time tag  
        if line.split()[1] == 'S':
            # Parse start time
            startString = line.split()[2] # Grab end of T line
            if re.search("\d{10}[.]\d{6}", startString) is not None: # If it's formatted like unix time, use it
                logStartTime = startString.replace(".","") # Remove decimals to treat unix time as delicious int microseconds
            if startString == "0": # If it's zero, use it
                logStartTime = 0
            if startString == "NOW": # If it's 'NOW' then grab unix time
                logStartTime = str(time.time()).replace(".","") # Remove decimals to treat unix time as delicious int microseconds
        elif line.split()[1] == 'E':
            # Parse end time
            endString = line.split()[2] # Grab end of T line
            if re.search("\d{10}[.]\d{6}", endString) is not None: # If it's formatted like unix time, use it
                logEndTime = endString.replace(".","") # Remove decimals to treat unix time as delicious int microseconds
        elif line.split()[1] == 'D':
            # Parse duration
            endString = line.split()[2] # grab end of T line
            if len(re.findall("[.]", endString)) > 1 or len(re.findall("[^.\d]", endString)) > 0:
                # ERR: duration is not a number
                print("Duration is NaN")
            else:
                if logStartTime == None:
                    logStartTime = 0
                    # ERR: Found duration before start time, assuming start time = 0
                logEndTime = int(logStartTime) + int(line.split()[2].replace(".",""))
                   
    elif line.startswith('N'): # Deal with node tag
        # Grab the node name (currently used only for convenience but we'll associate them with their frames jic)
        nodeName = line.split()[1]
        if len(line.split()) > 2: # If there's more, look for a Latency tag
            if line.split()[2] == "L":
                nodeLatency = line.split()[3]
        # The main loop here will skip anything that doesn't start with N or T
        # so we can do a little loop here to iterate over each node block 
        offset = 1
        burstType = None
        burstTime = None
        burstRate = None
        while lines[idx+offset].strip() != "":
            nodeLine = lines[idx+offset].split("//")[0].split()
            dataIndex = 0
            if len(nodeLine) == 0: # This line must be commented out
                offset += 1
                continue
            if nodeLine[0] == "F": # Frame definition
                burstType = None
                burstTime = None
                burstRate = None            
                frameDict = {
                    "Node": nodeName,
                    "FrameType": None,
                    "FrameTime": None,
                    "FrameID": None,
                    "D1": None,
                    "D2": None,
                    "D3": None,
                    "D4": None,
                    "D5": None,
                    "D6": None,
                    "D7": None,
                    "D8": None
                }
                if nodeLine[1] != "R": # RTR response definitions need to be packed differently so we check this isn't one
                    frameDict["FrameType"] = nodeLine[1]
                    frameDict["FrameTime"] = nodeLine[2].replace(".","") # remove decimals to treat unix time as delicious int microseconds
                    frameDict["FrameID"] = nodeLine[3]
                    dataIndex = 4
                else: # Packing for RTR response definitions
                    frameDict["FrameType"] = nodeLine[1]
                    frameDict["FrameID"] = nodeLine[2]
                    dataIndex = 3
                # Pack the data bytes for the frame    
                for i in range(8):
                    try:
                        frameDict["D"+str(1+i)] = nodeLine[dataIndex+i]
                    except IndexError:
                        frameDict["D"] = None
                framePrototypes.append(frameDict)
            elif nodeLine[0] == "B": # Burst definition, pack up the block attributes, we'll use them to translate the burst frames
                burstType = nodeLine[1]
                burstTime = nodeLine[2].replace(".","") # remove decimals to treat unix time as delicious int microseconds
                burstRate = nodeLine[3]
            elif nodeLine[0] == ".": # This must be a burst frame, grab the block attributes. If they're not there... oops. 
                if burstType is None:
                    # ERR: we've encountered a burst frame without a preceding block definition
                    Print("Encountered orphan burst frame")
                else:
                    frameDict = {
                        "Node": nodeName,
                        "FrameType": burstType,
                        "FrameTime": burstTime,
                        "FrameID": nodeLine[1],
                        "D1": None,
                        "D2": None,
                        "D3": None,
                        "D4": None,
                        "D5": None,
                        "D6": None,
                        "D7": None,
                        "D8": None
                    }
                    # Pack the data bytes for the frame
                    for i in range(8):
                        try:
                            frameDict["D"+str(1+i)] = nodeLine[2+i]
                        except IndexError:
                            frameDict["D"] = None
                    # Update the time for the next burst frame
                    burstTime = int(burstTime) + int(burstRate)
                    framePrototypes.append(frameDict)
            offset += 1
            if idx+offset == len(lines):
                break

print(".")
print("Log Start Time: " + str(logStartTime))
print("Log End Time: " + str(logEndTime))
print("Successfully Created Frame Dictionary:")
print(framePrototypes)

print("Expanding Periodic Frames...", end="")
# Before generating the log, update the times in all of the periodic frames 
# so that their first occurrence is after the start time
for entry in framePrototypes:
    if entry["FrameType"] == "P": 
        print(".", end="")
        timeInterval = int(entry["FrameTime"])
        entry["FrameTime"] = int(entry["FrameTime"]) + int(logStartTime) # Adjust first entry
        # Duplicate out all future entries
        timeAccumulator = int(entry["FrameTime"])
        while timeAccumulator < logEndTime:
            timeAccumulator += timeInterval            
            newFrame = entry.copy()
            newFrame["FrameTime"] = timeAccumulator
            newFrame["FrameType"] = "S"
            framePrototypes.append(newFrame)
 
print(".") 
print("Expanded Frame Dictionary: ", end="")
print(framePrototypes)
print("Generating Logfile...", end="")
# Generate log
currentTime = logStartTime
while currentTime < logEndTime:
    #print("Simulating Time: " + str(currentTime) + "/" + str(logEndTime))
    candidateFrames = [] # This is where we'll collect all frames that are supposed to transmit on this microsecond
    for entry in framePrototypes:
        if int(entry["FrameTime"]) == currentTime:
            candidateFrames.append(entry)
    if len(candidateFrames) == 0: # No transmit candidates, tick the clock
        currentTime += 1
        continue
    elif len(candidateFrames) == 1: # One transmit candidate, write it and tick the clock
        writeFrame(candidateFrames[0])
        currentTime += 1
        continue
    elif len(candidateFrames) > 1: # Several transmit candidates, go to arbitration
        arbitration = [0,536870911] # 536870911 is base10 largest possible extended ID
        for idx, frame in enumerate(candidateFrames):
            # Lowest ID always wins arbitration
            if int("0x"+frame["FrameID"], 16) < arbitration[1]:
                arbitration[1] = int("0x"+frame["FrameID"], 16)
                arbitration[0] = idx
            # In the event that two frames have the same ID but one is in extended (29-bit) format
            # the standard (11-bit) frame will win because of the IDE bit 
            if int("0x"+frame["FrameID"], 16) == arbitration[1]:
                if len(frame["FrameID"]) == 3:
                    arbitration[1] = int("0x"+frame["FrameID"], 16)
                    arbitration[0] = idx
            # Now we should have the index of the frame that won arbitration so we cycle through
            # the candidate frames and "delay" the losers by adding to their frame times. We don't 
            # need to actually modify the frame objects from framePrototypes (they're in the past, baby)
            # we just need to add new ones based on the candidateFrames objects.
        for idx, frame in enumerate(candidateFrames):
            if idx == arbitration[0]:
                writeFrame(frame)
            else:
                frame["FrameTime"] = int(frame["FrameTime"]) + retransmitDelay
                framePrototypes.append(frame)
        # Tick the clock
        currentTime += 1
    
print(".")
print("Finished Successfully!")