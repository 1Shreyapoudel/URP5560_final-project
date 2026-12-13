"""
Script:  Landcover_Change.py
Author:  Shreya Poudel (shreya01@iastate.edu)
Date:    13th December 2026
Purpose: Finds where Ames, Iowa grew between 2005 and 2025 using Annual
         NLCD land cover. Downloads the Census city boundary, buffers it,
         clips and simplifies the land cover, finds what changed, and
         makes a CSV, a bar chart and 5 maps automatically.
"""

import os
import csv
import zipfile
import requests
import arcpy
import arcpy.sa
import arcpy.mp
import matplotlib
matplotlib.use("Agg")      
import matplotlib.pyplot as plt


# SETTINGS 
CITY_NAME = "Ames"
STATE_FIPS = "19"                  
YEARS = [2005, 2025]
BUFFER_DISTANCE = "1 Miles"
CENSUS_URL = ("https://www2.census.gov/geo/tiger/TIGER2025/PLACE/"
              "tl_2025_" + STATE_FIPS + "_place.zip")

# NLCD codes we expect, and our 5 simple classes
NLCD_CODES = [11, 12, 21, 22, 23, 24, 31, 41, 42, 43, 52, 71, 81, 82, 90, 95]
CLASS_NAMES = {1: "Developed", 2: "Farmland", 3: "Forest",
               4: "Water", 5: "Other"}

# FOLDERS
# The script finds its own folder, so the project works on any computer
project_folder = os.path.dirname(os.path.abspath(__file__))
data_folder = os.path.join(project_folder, "data")
out_folder = os.path.join(project_folder, "output")
maps_folder = os.path.join(project_folder, "maps")
symbology_folder = os.path.join(project_folder, "symbology")

for folder in [data_folder, out_folder, maps_folder, symbology_folder]:
    if not os.path.exists(folder):
        os.makedirs(folder)

arcpy.env.workspace = out_folder
arcpy.env.overwriteOutput = True


# FUNCTIONS
def msg(text):
    """Show a message in IDLE and in the Script Tool window."""
    print(text)
    arcpy.AddMessage(text)


def download_data(url, folder):
    """Download a zipped shapefile, unzip it, return the .shp path."""
    zip_name = url.split("/")[-1]               
    zip_path = os.path.join(folder, zip_name)
    shp_path = zip_path.replace(".zip", ".shp")

    if os.path.exists(shp_path):
        msg("Already downloaded: " + os.path.basename(shp_path))
        return shp_path

    try:
        msg("Downloading " + url)
        response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"},
                                timeout=120)
        response.raise_for_status()               # stop if the site said no
        with open(zip_path, "wb") as f:
            f.write(response.content)
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(folder)
    except Exception as e:
        msg("Download failed: " + str(e))
        raise
    finally:
        msg("Download step finished.")
    return shp_path


def make_study_area(places_shp):
    """Select the city, project it to Albers, buffer it.
    Returns the city boundary and the study area (buffer)."""
    city_fc = os.path.join(out_folder, "city.shp")
    where = "NAME = '" + CITY_NAME + "'"
    result = arcpy.analysis.Select(places_shp, city_fc, where)

    count = int(arcpy.management.GetCount(city_fc)[0])
    if count == 0:
        raise ValueError("No city named " + CITY_NAME + " was found.")

    albers = arcpy.SpatialReference(5070)         
    city_albers = os.path.join(out_folder, "city_albers.shp")
    result = arcpy.management.Project(city_fc, city_albers, albers)

    study_area = os.path.join(out_folder, "study_area.shp")
    result = arcpy.analysis.Buffer(city_albers, study_area, BUFFER_DISTANCE,
                                   dissolve_option="ALL")
    msg("Study area made: " + BUFFER_DISTANCE + " around " + CITY_NAME)
    return city_albers, study_area


def check_nlcd(year):
    """Make sure the NLCD file exists and is in Albers.
    Returns the path of the raster to use."""
    nlcd = os.path.join(data_folder, "nlcd_" + str(year) + ".tif")
    if not arcpy.Exists(nlcd):
        raise FileNotFoundError("Missing " + nlcd)

    sr = arcpy.Describe(nlcd).spatialReference
    if "ALBERS" in sr.name.upper():
        return nlcd
    else:
        msg("Projecting " + str(year) + " to Albers...")
        projected = os.path.join(out_folder, "nlcd_" + str(year) + "_albers.tif")
        result = arcpy.management.ProjectRaster(nlcd, projected,
                                                arcpy.SpatialReference(5070),
                                                "NEAREST", "30")
        return projected


def build_remap():
    """Match every NLCD code to one of the 5 simple classes."""
    remap_list = []
    for code in NLCD_CODES:
        if code in [21, 22, 23, 24]:
            new_class = 1          # Developed
        elif code in [81, 82]:
            new_class = 2          # Farmland
        elif code in [41, 42, 43]:
            new_class = 3          # Forest
        elif code == 11:
            new_class = 4          # Water
        else:
            new_class = 5          # Other
        remap_list.append([code, new_class])
    return arcpy.sa.RemapValue(remap_list)


def save_raster(raster, name):
    """Save a raster to the output folder with an attribute table."""
    path = os.path.join(out_folder, name)
    raster.save(path)
    result = arcpy.management.BuildRasterAttributeTable(path, "Overwrite")
    return path


def calculate_change(change_raster, csv_path):
    """Turn pixel counts into acres for each change and write a CSV.
    Returns the CSV path and the acres of farmland that became developed."""
    desc = arcpy.Describe(change_raster)
    cell_area = desc.meanCellWidth * desc.meanCellHeight    # square meters
    rows = []
    farm_to_dev = 0

    with arcpy.da.SearchCursor(change_raster, ["Value", "Count"]) as cursor:
        for value, count in cursor:
            old_class = value // 10            # first digit = old year
            new_class = value % 10             # second digit = new year
            acres = count * cell_area / 4046.86
            if old_class == new_class:
                label = "No change (" + CLASS_NAMES[old_class] + ")"
            else:
                label = CLASS_NAMES[old_class] + " to " + CLASS_NAMES[new_class]
            if label == "Farmland to Developed":
                farm_to_dev = acres
            rows.append([value, label, round(acres, 1)])

    with open(csv_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Code", "Change", "Acres"])
        writer.writerows(rows)
    return csv_path, farm_to_dev


def make_chart(csv_path, png_path):
    """Bar chart of the land that became developed. Returns the PNG path."""
    labels = []
    acres = []
    with open(csv_path) as f:
        for row in csv.DictReader(f):
            if row["Change"].endswith("to Developed"):
                labels.append(row["Change"])
                acres.append(float(row["Acres"]))

    plt.figure(figsize=(8, 4))
    plt.barh(labels, acres, color="#c0392b")
    plt.xlabel("Acres")
    plt.title("Land That Became Developed in " + CITY_NAME + ", "
              + str(YEARS[0]) + "-" + str(YEARS[1]))
    plt.tight_layout()
    plt.savefig(png_path, dpi=200)
    plt.close()
    return png_path


def get_project():
    """Open the saved .aprx file (save the project in ArcGIS Pro first).
    Using the saved file instead of "CURRENT" leaves the open map alone,
    keeps the legend clean, and avoids locked output files."""
    aprx_path = os.path.join(project_folder, "Ames_Landcover.aprx")
    if not os.path.exists(aprx_path):
        raise FileNotFoundError("Missing " + aprx_path)
    return arcpy.mp.ArcGISProject(aprx_path)


def outline(layer, rgb, width):
    """Make a polygon layer hollow with a colored outline."""
    sym = layer.symbology
    sym.renderer.symbol.color = {"RGB": [0, 0, 0, 0]}
    sym.renderer.symbol.outlineColor = {"RGB": rgb + [100]}
    sym.renderer.symbol.outlineWidth = width
    layer.symbology = sym


def set_font(symbol_ref, size, style="Regular"):
    """Change the font of a legend text (CIM)."""
    if symbol_ref is None or symbol_ref.symbol is None:
        return
    symbol_ref.symbol.height = size
    symbol_ref.symbol.fontFamilyName = "Times New Roman"
    symbol_ref.symbol.fontStyleName = style


def tidy_legend(layout, m, show_uris):
    """Clean the legend: a 'Legend' title, one item per layer, no 'Value'
    heading, the same font, smaller gaps, and only the layers in show_uris."""
    map_uris = [lyr.getDefinition("V3").uRI for lyr in m.listLayers()]
    cim = layout.getDefinition("V3")
    for e in cim.elements:
        if type(e).__name__ == "CIMLegend":
            e.title = "Legend"                      # heading at the top
            e.showTitle = True
            set_font(e.titleSymbol, 16, "Bold")
            for gap in ["verticalItemGapRatio", "groupGapRatio",
                        "layerNameGapRatio"]:           # less space between items
                if hasattr(e, gap):
                    setattr(e, gap, 0.5)
            keep = []
            seen = []
            for item in e.items:
                uri = getattr(item, "layer", None)          # the item's layer
                if uri in map_uris and uri not in seen:   # no old or double items
                    seen.append(uri)
                    item.showHeading = False                # remove "Value"
                    item.isVisible = uri in show_uris       # only this map's layers
                    set_font(item.layerNameSymbol, 13)
                    set_font(item.labelSymbol, 12)
                    keep.append(item)
            if keep:                    # only replace the list if items matched
                e.items = keep
            else:                       # otherwise just tidy every item
                for item in e.items:
                    item.showHeading = False
                    set_font(item.layerNameSymbol, 13)
                    set_font(item.labelSymbol, 12)
    layout.setDefinition(cim)


def remove_our_layers(m):
    """Remove the layers this script added (keeps the basemap), so the
    output files are not locked the next time the script runs."""
    for lyr in m.listLayers():
        if lyr.supports("DATASOURCE") and \
           lyr.dataSource.lower().startswith(out_folder.lower()):
            m.removeLayer(lyr)


def copy_colors(layer, lyrx_path):
    """Copy the colors and labels from a .lyrx file made in ArcGIS Pro
    onto a raster layer (works inside Pro and from IDLE)."""
    lyrx_layer = arcpy.mp.LayerFile(lyrx_path).listLayers()[0]
    lyrx_cim = lyrx_layer.getDefinition("V3")
    layer_cim = layer.getDefinition("V3")
    layer_cim.colorizer = lyrx_cim.colorizer
    layer.setDefinition(layer_cim)


def make_maps(map_list, city_fc, study_area):
    """Add all layers once, then for each map show only its raster,
    set the title and legend, and export it.
    Returns a list of the exported PNG files."""
    aprx = get_project()
    m = aprx.listMaps("Map")[0]
    layout = aprx.listLayouts("Layout")[0]
    titles = layout.listElements("TEXT_ELEMENT", "Title")
    frame = layout.listElements("MAPFRAME_ELEMENT")[0]
    remove_our_layers(m)

    # add each raster once, with the colors from its .lyrx file, hidden for now
    raster_layers = {}
    for file_name, raster, lyrx, layer_name, title_text in map_list:
        if raster is not None and raster not in raster_layers:
            ras_lyr = m.addDataFromPath(raster)
            ras_lyr.name = layer_name
            lyrx_path = os.path.join(symbology_folder, lyrx)
            if os.path.exists(lyrx_path):
                copy_colors(ras_lyr, lyrx_path)
            else:
                msg("No " + lyrx + " yet, using default colors")
            ras_lyr.visible = False
            raster_layers[raster] = ras_lyr

    # boundaries on top, as outlines (added once, shown on every map)
    area_lyr = m.addDataFromPath(study_area)
    area_lyr.name = "Study area (1-mile buffer)"
    outline(area_lyr, [90, 90, 90], 1.5)
    city_lyr = m.addDataFromPath(city_fc)
    city_lyr.name = CITY_NAME + " city limits"
    outline(city_lyr, [0, 0, 0], 2.5)
    boundary_uris = [area_lyr.getDefinition("V3").uRI,
                     city_lyr.getDefinition("V3").uRI]

    # zoom out a little around the study area (same for every map)
    ext = frame.getLayerExtent(area_lyr, False, True)
    dx = (ext.XMax - ext.XMin) * 0.15      # 15% space around the buffer
    dy = (ext.YMax - ext.YMin) * 0.15
    sr = ext.spatialReference
    if sr is None:                         # inside Pro it can be empty
        sr = m.spatialReference            # so use the map's instead
    frame.camera.setExtent(arcpy.Extent(ext.XMin - dx, ext.YMin - dy,
                                        ext.XMax + dx, ext.YMax + dy,
                                        spatial_reference=sr))

    # one small test export, so ArcGIS builds the legend items first
    layout.exportToPNG(os.path.join(out_folder, "legend_check.png"),
                       resolution=50)

    exported = []
    for file_name, raster, lyrx, layer_name, title_text in map_list:
        # show only this map's raster
        show_uris = list(boundary_uris)
        for path, ras_lyr in raster_layers.items():
            ras_lyr.visible = (path == raster)
            if path == raster:
                show_uris.append(ras_lyr.getDefinition("V3").uRI)

        # title and legend (the layout itself is designed in ArcGIS Pro)
        if titles:
            titles[0].text = title_text
        tidy_legend(layout, m, show_uris)

        png = os.path.join(maps_folder, file_name + ".png")
        layout.exportToPNG(png, resolution=200)
        exported.append(png)
        msg("Exported " + file_name)

    remove_our_layers(m)          # leave the map clean for the next run
    return exported


# MAIN 
def main():
    msg("Land cover change for " + CITY_NAME.upper())
    try:
        # Spatial Analyst is needed for the raster tools
        if arcpy.CheckExtension("Spatial") == "Available":
            arcpy.CheckOutExtension("Spatial")
        else:
            raise RuntimeError("Spatial Analyst license is not available.")

        # 1. Download the Census city boundaries
        places_shp = download_data(CENSUS_URL, data_folder)

        # 2. Select the city and buffer it
        city_fc, study_area = make_study_area(places_shp)

        # 3. Check the NLCD files for each year
        nlcd_paths = []
        for year in YEARS:
            nlcd_paths.append(check_nlcd(year))
        arcpy.env.snapRaster = nlcd_paths[0]      # keep pixels lined up
        arcpy.env.cellSize = nlcd_paths[0]

        # 4. Clip to the study area and simplify the classes
        remap = build_remap()
        simple_paths = []
        for year, nlcd in zip(YEARS, nlcd_paths):
            clipped = arcpy.sa.ExtractByMask(nlcd, study_area)
            simple = arcpy.sa.Reclassify(clipped, "Value", remap, "NODATA")
            path = save_raster(simple, "lc_" + str(year) + "_simple.tif")
            simple_paths.append(path)
            msg("Simplified land cover for " + str(year))

        # 5. Find what changed (old x 10 + new, e.g. 21 = Farmland to Developed)
        lc_old = arcpy.sa.Raster(simple_paths[0])
        lc_new = arcpy.sa.Raster(simple_paths[1])
        change = lc_old * 10 + lc_new
        change_path = save_raster(change, "change.tif")

        # Only land that became developed (for Map 2)
        new_dev = arcpy.sa.Con((lc_old != 1) & (lc_new == 1), 1)
        new_dev_path = save_raster(new_dev, "new_development.tif")

        # Only pixels that changed, with their change code (for Map 4)
        changed = arcpy.sa.SetNull(lc_old == lc_new, change)
        changed_path = save_raster(changed, "change_only.tif")

        # 6. Acres, CSV and chart
        csv_path = os.path.join(out_folder, "change_results.csv")
        csv_path, farm_to_dev = calculate_change(change_path, csv_path)
        chart = make_chart(csv_path, os.path.join(maps_folder, "change_chart.png"))
        msg("Farmland that became developed: " + str(round(farm_to_dev)) + " acres")

        # 7. Make the maps: [file name, raster, layer file, legend name, title]
        period = str(YEARS[0]) + "-" + str(YEARS[1])
        map_list = [
            ["Map1_StudyArea", None, None, None,
             "Study Area: " + CITY_NAME + ", Iowa and 1-Mile Buffer"],
            ["Map2_NewDevelopment", new_dev_path, "new_development.lyrx",
             "New development", "New Development in " + CITY_NAME + ", " + period],
            ["Map3a_LandCover_" + str(YEARS[0]), simple_paths[0], "land_classes.lyrx",
             "Land cover", "Land Cover in " + CITY_NAME + ", " + str(YEARS[0])],
            ["Map3b_LandCover_" + str(YEARS[1]), simple_paths[1], "land_classes.lyrx",
             "Land cover", "Land Cover in " + CITY_NAME + ", " + str(YEARS[1])],
            ["Map4_TypeOfChange", changed_path, "change_types.lyrx",
             "Type of change", "Type of Land Cover Change, " + period],
        ]
        maps = make_maps(map_list, city_fc, study_area)
        msg("Made " + str(len(maps)) + " maps")

    except Exception as e:
        msg("ERROR: " + str(e))
        arcpy.AddError(str(e))
    finally:
        arcpy.CheckInExtension("Spatial")
        msg("Finished.")


if __name__ == "__main__":
    main()
