"""What the telescope's own place and motion say about a pointing: how fast Earth's turning and its orbit move the
frequency of anything from that direction, and how far the pointing is from the belt of satellites that stand still
over the equator.

    python3 look/sky.py <right ascension, degrees> <declination, degrees> <MJD> <MHz> [<telescope number>]

A signal from far away is received by a telescope that turns with Earth and goes round the Sun with it, so its
frequency drifts, by about a tenth of a hertz a second at 1.6 GHz, unless its transmitter's own motion happens to
cancel that. A transmitter on the ground keeps its frequency, and so does a geostationary satellite, which stands
over one place on the equator: from a telescope such satellites lie along one line in the sky, the belt, and a strong
one is picked up some degrees off the beam.

This is plain spherical astronomy, good to a few hundredths of a degree and a few thousandths of a hertz a second:
the catalogue place is precessed to the day, sidereal time is the mean one, the Sun's place is the Astronomical
Almanac's low-precision one, and nutation, polar motion and the Moon's pull are left out.
"""
import json
import math
import sys

import numpy as np

C = 299792458.0  # metres a second
TURN = 7.292115e-5  # Earth's turning, radians a second
GM_SUN = 1.32712440018e20  # metres cubed a second squared
AU = 149597870700.0  # metres
BELT_M = 42164.17e3  # the radius of a geostationary orbit, metres
# Telescopes by the number a recording's header gives them: latitude and longitude in degrees, height in metres.
SITES = {6: {"name": "Green Bank Telescope", "lat": 38.433121, "lon": -79.839835, "height": 807.43}}


def site_xyz(site):
    """A telescope's place from Earth's centre, in metres, in the frame that turns with Earth."""
    a, f = 6378137.0, 1 / 298.257223563
    e2 = f * (2 - f)
    lat, lon = math.radians(site["lat"]), math.radians(site["lon"])
    n = a / math.sqrt(1 - e2 * math.sin(lat) ** 2)
    h = site["height"]
    return np.array([(n + h) * math.cos(lat) * math.cos(lon), (n + h) * math.cos(lat) * math.sin(lon),
                     (n * (1 - e2) + h) * math.sin(lat)])


def sidereal(mjd):
    """Greenwich mean sidereal time, in radians."""
    d = mjd - 51544.5
    t = d / 36525.0
    return math.radians((280.46061837 + 360.98564736629 * d + 0.000387933 * t * t - t**3 / 38710000.0) % 360.0)


def of_date(ra_deg, dec_deg, mjd):
    """A J2000 place precessed to the day: right ascension and declination in radians."""
    t = (mjd - 51544.5) / 36525.0
    zeta = math.radians((2306.2181 * t + 0.30188 * t * t + 0.017998 * t**3) / 3600.0)
    z = math.radians((2306.2181 * t + 1.09468 * t * t + 0.018203 * t**3) / 3600.0)
    theta = math.radians((2004.3109 * t - 0.42665 * t * t - 0.041833 * t**3) / 3600.0)
    a, d = math.radians(ra_deg), math.radians(dec_deg)
    x = math.cos(theta) * math.cos(d) * math.cos(a + zeta) - math.sin(theta) * math.sin(d)
    y = math.cos(d) * math.sin(a + zeta)
    north = math.sin(theta) * math.cos(d) * math.cos(a + zeta) + math.cos(theta) * math.sin(d)
    return math.atan2(y, x) + z, math.asin(north)


def unit(lon, lat):
    return np.array([math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)])


def toward_sun(mjd):
    """Earth's pull toward the Sun, metres a second squared, in the equator's frame of the day."""
    n = mjd - 51544.5
    g = math.radians(357.528 + 0.9856003 * n)
    lam = math.radians(280.460 + 0.9856474 * n + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))
    eps = math.radians(23.439 - 0.0000004 * n)
    r = (1.00014 - 0.01671 * math.cos(g) - 0.00014 * math.cos(2 * g)) * AU
    return GM_SUN / r**2 * np.array([math.cos(lam), math.cos(eps) * math.sin(lam), math.sin(eps) * math.sin(lam)])


def closing(ra_deg, dec_deg, mjd, site):
    """How fast the telescope's turning with Earth carries it toward a place in the sky, metres a second."""
    ra, dec = of_date(ra_deg, dec_deg, mjd)
    x, y, _z = site_xyz(site)
    return float(TURN * np.array([-y, x, 0.0]) @ unit(ra - sidereal(mjd), dec))


def drift(ra_deg, dec_deg, mjd, mhz, site):
    """The drift, in hertz a second, that the telescope's own motion gives a signal of a frequency from a place in
    the sky: Earth's turning, which pulls the telescope toward its axis, and Earth's fall toward the Sun."""
    ra, dec = of_date(ra_deg, dec_deg, mjd)
    x, y, _z = site_xyz(site)
    turning = -(TURN**2) * np.array([x, y, 0.0]) @ unit(ra - sidereal(mjd), dec)
    return float(mhz * 1e6 * (turning + toward_sun(mjd) @ unit(ra, dec)) / C)


def moved(ra_deg, dec_deg, mjd0, mjd, mhz, site):
    """How far, in hertz, the telescope's own motion has carried such a signal between two moments."""
    ra, dec = of_date(ra_deg, dec_deg, mjd0)
    orbit = float(toward_sun(mjd0) @ unit(ra, dec)) * (mjd - mjd0) * 86400.0
    return float(mhz * 1e6 * (closing(ra_deg, dec_deg, mjd, site) - closing(ra_deg, dec_deg, mjd0, site) + orbit) / C)


def belt(ra_deg, dec_deg, mjd, site):
    """How far a pointing is from the geostationary belt as the telescope sees it, in degrees, and the longitude the
    nearest point of the belt stands over, in degrees east: the belt's points above the telescope's horizon alone."""
    ra, dec = of_date(ra_deg, dec_deg, mjd)
    s = unit(ra - sidereal(mjd), dec)
    p = site_xyz(site)
    up = unit(math.radians(site["lon"]), math.radians(site["lat"]))
    lons = np.radians(np.arange(-180.0, 180.0, 0.01))
    to = np.stack([BELT_M * np.cos(lons), BELT_M * np.sin(lons), np.zeros_like(lons)], axis=1) - p
    to /= np.linalg.norm(to, axis=1)[:, None]
    seen = to @ up > 0
    apart = np.degrees(np.arccos(np.clip(to @ s, -1.0, 1.0)))
    apart[~seen] = np.inf
    k = int(np.argmin(apart))
    return float(apart[k]), float(np.degrees(lons[k]))


if __name__ == "__main__":
    ra_deg, dec_deg, mjd, mhz = (float(v) for v in sys.argv[1:5])
    site = SITES[int(sys.argv[5]) if len(sys.argv) > 5 else 6]
    apart, over = belt(ra_deg, dec_deg, mjd, site)
    print(json.dumps({"telescope": site["name"], "drift_hz_s": round(drift(ra_deg, dec_deg, mjd, mhz, site), 4),
                      "belt_degrees": round(apart, 2), "belt_over": round(over, 1)}))
