"""由 OpenStreetMap 廣域 JSON 和景點 XML 建立函館地圖圖層。"""
import argparse
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

BOUNDS = (140.545, 41.685, 141.226, 42.047)
ORIGIN = (140.932, 41.838)
COAST_START = 131209811
MOAT_RELATION = "2412805"
ROADS = {"motorway":16,"trunk":13,"primary":10,"secondary":8,"tertiary":7,
         "residential":5,"unclassified":5,"living_street":4,"service":3,"pedestrian":3.4,"footway":2,"path":1.6,"steps":1.5}


def tags(element):
    """把 OSM tag 元素整理成字典。"""
    return {t.attrib["k"]: t.attrib["v"] for t in element.findall("tag")}


def in_view(point):
    """限制圖層到函館觀光周邊。"""
    west, south, east, north = BOUNDS
    return west <= point[0] <= east and south <= point[1] <= north


def height(data):
    """優先保留建高及樓層，缺少欄位時用建築型態估算。"""
    meters = re.fullmatch(r"(\d+(?:\.\d+)?)(?:\s*m)?",data.get("height",""))
    levels = re.fullmatch(r"(\d+(?:\.\d+)?)",data.get("building:levels",""))
    if meters:
        return max(2.5,min(160,float(meters[1])))
    if levels:
        return max(2.5,min(140,float(levels[1]) * 3.15))
    return {"warehouse":9,"industrial":9,"shed":3,"garage":3,"apartments":11,"commercial":8}.get(data.get("building"),6.3)


def xml_features(path):
    """以 OSM 節點還原各條街道和建物輪廓，另保留五稜郭護城河的內外環。"""
    root = ET.parse(path).getroot()
    nodes = {node.attrib["id"]:[round(float(node.attrib["lon"]),6),round(float(node.attrib["lat"]),6)] for node in root.findall("node")}
    ways = {}
    for way in root.findall("way"):
        points = [nodes.get(nd.attrib["ref"]) for nd in way.findall("nd")]
        if len(points) > 1 and all(point is not None for point in points):
            ways[int(way.attrib["id"])] = (tags(way),points)
    relation = root.find(f"relation[@id='{MOAT_RELATION}']")
    members = [] if relation is None else [
        (int(item.attrib["ref"]),item.attrib.get("role"))
        for item in relation.findall("member") if item.attrib.get("type") == "way"]
    return ways,members


def coast_polygon(coastlines):
    """依共同端點由津輕海峽向東串接海岸，再沿北側視野外閉合陸地。"""
    first = coastlines[COAST_START]
    starts = {tuple(points[0]):points for points in coastlines.values() if points[0] != points[-1]}
    land = list(first)
    links = 1
    while (following := starts.get(tuple(land[-1]))) is not None:
        if links > len(coastlines):
            raise ValueError("海岸線產生迴圈，請核對 OSM。")
        land.extend(following[1:])
        links += 1
    if links < 20 or land[-1][1] < 42.12:
        raise ValueError("函館外海的連續海岸線缺少資料。")
    return [*land,[land[-1][0],42.34],[land[0][0],42.34]]


def convert(overview, xml_files, date):
    """產生廣域圖層與分離的建築資料。"""
    source = json.loads(overview.read_text(encoding="utf-8"))
    major = {entry["id"]:(entry.get("tags",{}),[
        [round(node["lon"],6),round(node["lat"],6)] for node in entry["geometry"]])
        for entry in source["elements"] if entry.get("type") == "way" and entry.get("geometry")}
    all_ways = dict(major)
    detail = set()
    moat = []
    for path in xml_files:
        ways,members = xml_features(path)
        all_ways.update(ways)
        detail.update(ways)
        if members:
            moat = members
    coast = {key:points for key,(data,points) in major.items() if data.get("natural") == "coastline"}
    land = coast_polygon(coast)
    layers = {
        "origin": ORIGIN, "bounds": BOUNDS, "snapshot": date,
        "osmBase": source.get("osm3s",{}).get("timestamp_osm_base"),
        "source": "https://wiki.openstreetmap.org/wiki/Overpass_API",
        "attribution":"© OpenStreetMap contributors","license":"ODbL-1.0",
        "land":land,"islands":[],"water":[],"waterAreas":[],"parks":[],"roads":[],"overviewRoads":[],
    }
    outer = [all_ways[key][1] for key,role in moat if role == "outer" and key in all_ways]
    holes = [all_ways[key][1] for key,role in moat if role == "inner" and key in all_ways]
    if not outer or not holes:
        raise ValueError("缺少五稜郭護城河的外環或內環。")
    layers["waterAreas"].extend({"outer":ring,"holes":holes} for ring in outer)
    structures = []
    moat_ids = {key for key,_ in moat}
    for key,(data,points) in all_ways.items():
        if key in moat_ids or not any(in_view(point) for point in points):
            continue
        closed = len(points) >= 4 and points[0] == points[-1]
        highway = data.get("highway")
        if closed and data.get("natural") == "coastline":
            layers["islands"].append(points)
        elif closed and data.get("natural") == "water":
            layers["water"].append(points)
        elif closed and (data.get("leisure") in {"park","garden"} or data.get("landuse") in {"forest","grass","recreation_ground"} or data.get("natural") == "wood"):
            layers["parks"].append(points)
        elif closed and key in detail and (data.get("building") not in (None,"no") or key == 585398984):
            structures.append([height(data),data.get("building","tower"),points])
        elif highway in ROADS and data.get("area") != "yes" and data.get("tunnel") not in {"yes","culvert"}:
            road = [ROADS[highway],data.get("bridge") not in (None,"no"),points]
            if key in detail:
                layers["roads"].append(road)
            if key in major and highway in {"motorway","trunk","primary","secondary"}:
                layers["overviewRoads"].append(road)
        elif closed and key in detail and data.get("man_made") == "bridge":
            layers["roads"].append([0,True,points])
    if len(structures) < 100 or len(layers["overviewRoads"]) < 50 or not layers["water"]:
        raise ValueError("圖層缺少函館建物、水域或廣域道路。")
    return layers, structures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir",required=True,type=Path,help="含 overview.json 與區域 XML 的目錄")
    parser.add_argument("--date",required=True,help="實際圖資擷取日期")
    parser.add_argument("--output-dir",type=Path,default=Path("data"))
    args = parser.parse_args()
    layers, structures = convert(args.source_dir/"overview.json",sorted(args.source_dir.glob("*.osm")),args.date)
    args.output_dir.mkdir(parents=True,exist_ok=True)
    for filename,contents in (("map.json",layers),("structures.json",structures)):
        (args.output_dir/filename).write_text(json.dumps(contents,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
    print(f"{len(layers['land'])} 海岸點 · {len(layers['overviewRoads'])} 廣域道路 · {len(structures)} 建築")

