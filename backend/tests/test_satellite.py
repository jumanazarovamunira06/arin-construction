"""sites.satellite: bounding-box math and the URLs given to the admin."""
from decimal import Decimal
from math import cos, radians
from urllib.parse import parse_qs, urlparse

import pytest

from sites.models import LAT_MAX, LAT_MIN, LON_MAX, LON_MIN
from sites.satellite import ESRI_EXPORT_URL, METERS_PER_DEGREE_LAT, bounding_box, satellite_view

YUNUSOBOD = (41.3645, 69.2887)


def test_latitude_half_side_is_250_m():
    box = bounding_box(*YUNUSOBOD, radius_m=250)
    assert box["max_lat"] - box["min_lat"] == pytest.approx(2 * 0.0022458, abs=1e-6)


def test_longitude_half_side_is_wider_in_degrees_because_of_latitude():
    box = bounding_box(*YUNUSOBOD, radius_m=250)
    expected = 2 * 250 / (METERS_PER_DEGREE_LAT * cos(radians(41.3645)))  # ≈ 0.005983°
    assert box["max_lon"] - box["min_lon"] == pytest.approx(expected, abs=1e-6)
    assert box["max_lon"] - box["min_lon"] > box["max_lat"] - box["min_lat"]


def test_box_is_square_on_the_ground():
    lat, lon = YUNUSOBOD
    box = bounding_box(lat, lon, radius_m=250)
    height_m = (box["max_lat"] - box["min_lat"]) * METERS_PER_DEGREE_LAT
    width_m = (box["max_lon"] - box["min_lon"]) * METERS_PER_DEGREE_LAT * cos(radians(lat))
    assert height_m == pytest.approx(500, abs=1)
    assert width_m == pytest.approx(500, abs=1)


def test_box_is_centered_on_the_site():
    lat, lon = YUNUSOBOD
    box = bounding_box(lat, lon, radius_m=250)
    assert (box["min_lat"] + box["max_lat"]) / 2 == pytest.approx(lat, abs=1e-6)
    assert (box["min_lon"] + box["max_lon"]) / 2 == pytest.approx(lon, abs=1e-6)


@pytest.mark.parametrize("lat, lon", [(LAT_MIN, LON_MIN), (LAT_MAX, LON_MAX), (LAT_MIN, LON_MAX), (LAT_MAX, LON_MIN)])
def test_works_at_uzbekistan_extremes(lat, lon):
    view = satellite_view(lat, lon)
    box = view["bbox"]
    assert box["min_lat"] < float(lat) < box["max_lat"]
    assert box["min_lon"] < float(lon) < box["max_lon"]


def test_accepts_decimal_from_the_model():
    view = satellite_view(Decimal("41.364500"), Decimal("69.288700"))
    assert view["latitude"] == 41.3645 and view["longitude"] == 69.2887


def test_image_url_has_expected_parameters():
    url = satellite_view(*YUNUSOBOD)["image_url"]
    parsed = urlparse(url)
    assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == ESRI_EXPORT_URL
    params = {k: v[0] for k, v in parse_qs(parsed.query).items()}
    box = bounding_box(*YUNUSOBOD, radius_m=250)
    assert params == {
        "bbox": f"{box['min_lon']},{box['min_lat']},{box['max_lon']},{box['max_lat']}",
        "bboxSR": "4326", "imageSR": "3857", "size": "800,800", "format": "jpg", "f": "image",
    }


def test_map_link_points_at_the_site():
    assert satellite_view(*YUNUSOBOD)["map_url"] == (
        "https://www.openstreetmap.org/?mlat=41.3645&mlon=69.2887#map=17/41.3645/69.2887")


def test_attribution_and_imagery_date_warning_are_included():
    view = satellite_view(*YUNUSOBOD)
    assert "Esri" in view["attribution"]
    assert "sana noma'lum" in view["note"]


def test_custom_radius():
    box = bounding_box(*YUNUSOBOD, radius_m=1000)
    assert (box["max_lat"] - box["min_lat"]) * METERS_PER_DEGREE_LAT == pytest.approx(2000, abs=1)
