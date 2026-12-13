**Where Is Ames Growing? Land Cover Change, 2005-2025**



Shreya Poudel (shreya01@iastate.edu)



**About my project**



Ames is growing, and a lot of new buildings go on farmland at the edge of the city. I wanted to find out how much land became developed between 2005 and 2025, and what kind of land it was before.



My script does the whole analysis by itself. It:



1. Downloads the Iowa city boundaries from the Census website

2\. Picks Ames and makes a 1-mile buffer around it (this is my study area)

3\. Cuts the 2005 and 2025 NLCD land cover maps to the study area

4\. Groups the 16 NLCD land types into 5 groups: Developed, Farmland, Forest, Water and Other

5\. Compares the two years to see what changed (for example, farmland to developed)

6\. Counts the acres and saves them in a CSV file

7\. Makes a bar chart and 5 maps



What I found: 2,578 acres of farmland became developed. Developed land grew from 13,213 to 15,825 acres (+20%), and 96% of the new development was on farmland.



**What is in this folder**

File / folder	What it is

Landcover\_Change.py	(My Python script)

Ames\_Landcover.atbx	(The toolbox. It has my Script Tool, Ames Land Cover Change, which runs the script)

Ames\_Landcover.aprx	(My ArcGIS Pro project with the map layout)

Data	                (The NLCD land cover files for 2005 and 2025)

Symbology               (3 layer files with the map colors I picked in ArcGIS Pro)

output                  (change\_results.csv, with the acres for each type of change)

Maps                    (The 5 maps and the bar chart)



**How to run it**



There is only one script, so there is no run order.



Download this folder and keep all the folders inside it the same.

Open Ames\_Landcover.aprx in ArcGIS Pro and click Save.

In the Catalog pane, open Ames\_Landcover.atbx and double-click Ames Land Cover Change.

Click Run. The CSV goes into output, and the maps and chart go into Maps.



You can also run the script in IDLE, but ArcGIS Pro has to be open and signed in first, or you get a license error.





Setting	What it means

CITY\_NAME	The city to study. It is "Ames", but any Iowa city name works.

STATE\_FIPS	The state code for the Census download. "19" is Iowa.

YEARS	The two years to compare: \[2005, 2025]

BUFFER\_DISTANCE	How far around the city to look: "1 Miles"



You need ArcGIS Pro with the Spatial Analyst extension.



**Data**

City boundaries: Census TIGER/Line 2025. The script downloads these itself, so they are not in the folder.

Land cover: Annual NLCD 2005 and 2025 from USGS / MRLC. I downloaded these for the Ames area from the MRLC Viewer, and they are in the Data folder.





**Use of AI**



I used AI to help me plan the project, write parts of the code, and fix errors when I got stuck.



Example prompt: When I ran my script, ArcGIS gave me the error "ERROR 000871: unable to delete". I asked Claude what the error meant and how to fix it.



How I changed the answer: AI said my output files were still open as layers in ArcGIS Pro, so they were locked. I closed the layers, and I changed my script to open the saved project file instead of "CURRENT". After that, the files did not get locked when I ran the script again.



I picked the study area, the 5 land cover groups and the map design (I made the layout and colors by myself in ArcGIS Pro). I also ran and tested every version of the script and checked the results myself.

