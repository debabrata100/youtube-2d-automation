"""Data for the Earth-lighting engine (run once; outputs are git-ignored).
Downloads (GitHub, allowed from the cloud workspace) into ../data:
  - timezone-boundary-builder 'timezones-with-oceans-now' (ODbL, (c) OpenStreetMap contributors)
  - Natural Earth 10m: time zones, admin-0 countries, geographic lines (public domain)
  - NASA city lights (earth_lights_2048.png via the three.js repo; NASA Earth Observatory, public domain)
The day map is NASA Blue Marble (assets/nasa/lv3/world.topo.bathy.200412.3x5400x2700.jpg) copied to ./day.jpg.
Writes: data/zoneidx.npy (zone index raster 8192x4096), data/zones.json ([tzid, hours after the first 2027 midnight]),
        citypts.json (brightest city points per zone), islands.json (outlines used in close-ups)."""
import json, os, subprocess, numpy as np, cv2, cairocffi as cairo
from zoneinfo import ZoneInfo
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(HERE, 'data'); os.makedirs(DATA, exist_ok=True)
NE = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/'


def get(url, name):
    p = os.path.join(DATA, name)
    if not os.path.exists(p): subprocess.run(['curl', '-sL', '-o', p, url], check=True)
    return p


def download():
    for e in ('shp', 'shx', 'dbf', 'prj'):
        get(NE + f'10m_cultural/ne_10m_admin_0_countries.{e}', f'ne_10m_admin_0_countries.{e}')
    for e in ('shp', 'shx', 'dbf'):
        get(NE + f'10m_physical/ne_10m_geographic_lines.{e}', f'ne_10m_geographic_lines.{e}')
    get('https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/textures/planets/earth_lights_2048.png', 'earth_lights_2048.png')
    z = get('https://github.com/evansiroky/timezone-boundary-builder/releases/latest/download/timezones-with-oceans-now.geojson.zip', 'tz.zip')
    if not os.path.exists(os.path.join(DATA, 'combined-with-oceans-now.json')):
        subprocess.run(['unzip', '-o', '-q', z, '-d', DATA], check=True)


def zones(W=8192, H=4096, year=2027):
    g = json.load(open(os.path.join(DATA, 'combined-with-oceans-now.json')))
    first = datetime(year - 1, 12, 31, 10, 0, tzinfo=timezone.utc)
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); cr = cairo.Context(surf); cr.set_antialias(cairo.ANTIALIAS_NONE)
    cr.set_source_rgb(0, 0, 0); cr.paint(); cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    out = []
    for i, f in enumerate(g['features']):
        tz = f['properties']['tzid']
        t = datetime(year, 1, 1, tzinfo=ZoneInfo(tz)).astimezone(timezone.utc)
        out.append([tz, (t - first).total_seconds() / 3600])
        geom = f['geometry']; polys = geom['coordinates'] if geom['type'] == 'MultiPolygon' else [geom['coordinates']]
        cr.set_source_rgb((i + 1) / 255, 0, 0)
        for poly in polys:
            for ring in poly:
                for k, (lo, la) in enumerate(ring): (cr.move_to if k == 0 else cr.line_to)((lo + 180) / 360 * W, (90 - la) / 180 * H)
                cr.close_path()
            cr.fill()
    a = np.frombuffer(surf.get_data(), np.uint8).reshape(H, W, 4)[:, :, 2].copy()
    # Samoa shares its current rules with Tonga, so the "now" data merges them: split it out (needed for the 2011 story)
    import shapefile
    from shapely.geometry import shape
    r = shapefile.Reader(os.path.join(DATA, 'ne_10m_admin_0_countries'))
    sam = [shape(s.__geo_interface__) for s, rec in zip(r.shapes(), r.records()) if rec.as_dict()['ADMIN'] == 'Samoa'][0].buffer(0.35)
    ms = cairo.ImageSurface(cairo.FORMAT_A8, W, H); mc = cairo.Context(ms)
    for p in ([sam] if sam.geom_type == 'Polygon' else list(sam.geoms)):
        for k, (lo, la) in enumerate(p.exterior.coords): (mc.move_to if k == 0 else mc.line_to)((lo + 180) / 360 * W, (90 - la) / 180 * H)
        mc.close_path()
    mc.fill(); ms.flush()
    m = np.frombuffer(ms.get_data(), np.uint8).reshape(H, ms.get_stride())[:, :W] > 127
    tong = [i + 1 for i, (t, h) in enumerate(out) if t == 'Pacific/Tongatapu'][0]
    out.append(['Pacific/Apia', out[tong - 1][1]]); a[m & (a == tong)] = len(out)
    np.save(os.path.join(DATA, 'zoneidx.npy'), a); json.dump(out, open(os.path.join(DATA, 'zones.json'), 'w'))


def extras():
    import shapefile
    from shapely.geometry import shape
    LT = cv2.imread(os.path.join(DATA, 'earth_lights_2048.png'), cv2.IMREAD_GRAYSCALE).astype(np.float32); H, W = LT.shape
    Z = cv2.resize(np.load(os.path.join(DATA, 'zoneidx.npy')), (W, H), interpolation=cv2.INTER_NEAREST)
    pk = (LT >= cv2.dilate(LT, np.ones((9, 9), np.uint8))) & (LT > 110)
    ys, xs = np.nonzero(pk); vals = LT[ys, xs]; zs = Z[ys, xs]; pts = {}
    for z in np.unique(zs):
        m = zs == z; o = np.argsort(-vals[m])[:14]
        pts[int(z)] = [[float(90 - (ys[m][i] + .5) / H * 180), float((xs[m][i] + .5) / W * 360 - 180), float(vals[m][i] / 255)] for i in o]
    json.dump(pts, open(os.path.join(HERE, 'citypts.json'), 'w'))
    r = shapefile.Reader(os.path.join(DATA, 'ne_10m_admin_0_countries')); isl = {}
    for s, rec in zip(r.shapes(), r.records()):
        n = rec.as_dict()['ADMIN']
        if n in ('Samoa', 'American Samoa', 'Kiribati', 'United States Minor Outlying Islands', 'New Zealand', 'Japan', 'Tonga'):
            g = shape(s.__geo_interface__); isl[n] = [[list(map(list, p.exterior.coords))] for p in ([g] if g.geom_type == 'Polygon' else list(g.geoms))]
    json.dump(isl, open(os.path.join(HERE, 'islands.json'), 'w'))


if __name__ == '__main__':
    download(); zones(); extras(); print('ok')
