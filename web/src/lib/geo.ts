// Places a latitude/longitude on the precomputed map (scripts/build_map.mjs): the Natural Earth 1
// projection (same polynomial as d3-geo's geoNaturalEarth1Raw) with the fitted scale and translate
// stored in geo.json as `proj`.
import geo from '#lib/geo.json';

export function projectLatLon(lat: number, lon: number): [number, number] {
  const l = (lon * Math.PI) / 180, p = (lat * Math.PI) / 180;
  const p2 = p * p, p4 = p2 * p2;
  const x = l * (0.8707 - 0.131979 * p2 + p4 * (-0.013791 + p4 * (0.003971 * p2 - 0.001529 * p4)));
  const y = p * (1.007226 + p2 * (0.015085 + p4 * (-0.044475 + 0.028874 * p2 - 0.005916 * p4)));
  return [geo.proj.tx + geo.proj.k * x, geo.proj.ty - geo.proj.k * y];
}
