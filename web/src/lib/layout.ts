// Tile-grid positions [column, row] for the 23 countries (14 columns), from the design mock.
export const TILE_POS: Record<string, [number, number]> = {
  CA: [1, 0], US: [1, 1], MX: [1, 2], BR: [2, 4],
  GB: [5, 1], FR: [5, 2], ES: [5, 3], NL: [6, 1], DE: [7, 1], CH: [6, 2], IT: [7, 2], SE: [7, 0],
  TR: [8, 2], IL: [8, 3], SA: [9, 3], ZA: [7, 5],
  IN: [10, 2], CN: [11, 1], KR: [12, 1], JP: [13, 1], TW: [12, 2], ID: [11, 4], AU: [13, 5]
};
export const SMALL_COUNTRIES = ['NL', 'CH', 'IL'];
