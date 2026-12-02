"""Satellite view of a construction site for the admin reviewer.

The backend only builds URLs; the admin's browser loads the image from Esri directly.
No HTTP call is made from here, so this needs no extra dependency and is testable offline.

Licensing: Esri World Imagery is fine for development/prototypes with attribution;
production use requires an ArcGIS account/API key (see docs/ARCHITECTURE.md, D6).
"""
from decimal import Decimal
from math import cos, radians
from urllib.parse import urlencode

METERS_PER_DEGREE_LAT = 111_320  # length of one degree of latitude, nearly constant
DEFAULT_RADIUS_M = 250           # 500 x 500 m around the site: the plot plus its neighbourhood
IMAGE_SIZE_PX = 800

ESRI_EXPORT_URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export"
ATTRIBUTION = "Tasvir: Esri, Maxar, Earthstar Geographics, GIS User Community"
IMAGERY_NOTE = ("Tasvir olingan sana noma'lum (oylar yoki yillar oldin bo'lishi mumkin): "
                "yangi boshlangan qurilish unda ko'rinmasligi mumkin.")


def bounding_box(lat: float, lon: float, radius_m: float) -> dict:
    """Square of 2*radius_m around the point, in degrees (WGS84)."""
    d_lat = radius_m / METERS_PER_DEGREE_LAT
    # A degree of longitude shrinks towards the poles: ~84 km at 41°N instead of ~111 km at the equator.
    d_lon = radius_m / (METERS_PER_DEGREE_LAT * cos(radians(lat)))
    return {
        "min_lon": round(lon - d_lon, 6), "min_lat": round(lat - d_lat, 6),
        "max_lon": round(lon + d_lon, 6), "max_lat": round(lat + d_lat, 6),
    }


def satellite_view(latitude: Decimal | float, longitude: Decimal | float, radius_m: float = DEFAULT_RADIUS_M) -> dict:
    lat, lon = float(latitude), float(longitude)
    box = bounding_box(lat, lon, radius_m)
    image_params = {
        "bbox": f"{box['min_lon']},{box['min_lat']},{box['max_lon']},{box['max_lat']}",
        "bboxSR": 4326,         # bbox is given in degrees (WGS84)
        "imageSR": 3857,        # render in Web Mercator, like every web map
        "size": f"{IMAGE_SIZE_PX},{IMAGE_SIZE_PX}",
        "format": "jpg",
        "f": "image",
    }
    return {
        "latitude": lat,
        "longitude": lon,
        "radius_m": radius_m,
        "bbox": box,
        "image_url": f"{ESRI_EXPORT_URL}?{urlencode(image_params)}",
        "map_url": f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=17/{lat}/{lon}",
        "attribution": ATTRIBUTION,
        "note": IMAGERY_NOTE,
    }
