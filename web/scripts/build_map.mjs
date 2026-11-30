// Precomputes SVG paths for the 23 tracked countries plus a "rest of world" layer.
// Source: world-atlas 110m countries. Projection: Natural Earth, fitted to 1000x520.
// Run: npm run map   (writes src/lib/geo.json)
import { readFileSync, writeFileSync } from 'node:fs';
import { geoNaturalEarth1, geoPath } from 'd3-geo';
import { feature } from 'topojson-client';

const W = 1000, H = 520;
// ISO 3166-1 numeric ids used by world-atlas
const IDS = {
  US: '840', CA: '124', MX: '484', BR: '076', GB: '826', FR: '250', ES: '724', NL: '528',
  DE: '276', CH: '756', IT: '380', SE: '752', TR: '792', IL: '376', SA: '682', ZA: '710',
  IN: '356', CN: '156', KR: '410', JP: '392', TW: '158', ID: '360', AU: '036'
};
const topo = JSON.parse(readFileSync('node_modules/world-atlas/countries-110m.json', 'utf8'));
const fc = feature(topo, topo.objects.countries);
const projection = geoNaturalEarth1().fitExtent([[2, 2], [W - 2, H - 2]], { type: 'Sphere' });
const path = geoPath(projection).digits(1);

const byId = new Map(fc.features.map((f) => [String(f.id).padStart(3, '0'), f]));
const tracked = new Set(Object.values(IDS));
// proj: the fitted scale and translate, so the app can place a latitude/longitude (an event's
// epicentre) with the same Natural Earth formula (projectLatLon in src/lib/geo.ts).
const out = { W, H, proj: { k: projection.scale(), tx: projection.translate()[0], ty: projection.translate()[1] }, c: {}, rest: '' };

for (const [cc, id] of Object.entries(IDS)) {
  const f = byId.get(id);
  if (!f) throw new Error('missing country ' + cc + ' (' + id + ')');
  // Zoom frame: bounds of the polygons that are at least 30% of the largest one,
  // so Hokkaido stays in view for Japan but Alaska does not stretch the US frame.
  const polys = f.geometry.type === 'MultiPolygon' ? f.geometry.coordinates : [f.geometry.coordinates];
  const parts = polys.map((coords) => {
    const g = { type: 'Polygon', coordinates: coords };
    return { g, area: path.area(g), b: path.bounds(g) };
  });
  const max = Math.max(...parts.map((p) => p.area));
  const keep = parts.filter((p) => p.area >= 0.3 * max);
  const bb = [
    Math.min(...keep.map((p) => p.b[0][0])), Math.min(...keep.map((p) => p.b[0][1])),
    Math.max(...keep.map((p) => p.b[1][0])), Math.max(...keep.map((p) => p.b[1][1]))
  ].map((v) => Math.round(v * 10) / 10);
  const cen = path.centroid({ type: 'Polygon', coordinates: parts.find((p) => p.area === max).g.coordinates })
    .map((v) => Math.round(v * 10) / 10);
  out.c[cc] = { d: path(f), bb, cen, name: f.properties.name };
}
out.rest = fc.features
  .filter((f) => !tracked.has(String(f.id).padStart(3, '0')) && String(f.id) !== '010')
  .map((f) => path(f)).filter(Boolean).join('');

writeFileSync('src/lib/geo.json', JSON.stringify(out));
console.log('wrote src/lib/geo.json,', (JSON.stringify(out).length / 1024).toFixed(0), 'KB');
console.log(Object.entries(out.c).map(([k, v]) => k + '=' + v.name).join(', '));
