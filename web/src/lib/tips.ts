// Hover-tip wording for key labels. Keep in step with docs/DESIGN.md section 4 (Metrics).
export const TIPS = {
  magnitude:
    'An earthquake-style score for the whole event: 3.6 + 1.5 × the average of how unusual each country\'s event-day move was (capped at 9.9). It is a made-up scale for comparing events, not a standard measure.',
  fell:
    'Countries whose ETF closed lower than its last close before the event, measured to the point on show (event day, +1 day, +1 week, +1 month, or the replay day).',
  fellList:
    'Countries whose ETF fell on the event day: the first close on or after the event date compared with the close before it.',
  largestFall:
    'The country with the biggest event-day percent drop. This is the raw size of the fall, not how unusual it was for that country; a calm market can have a small fall that is still unusual.',
  mostUnusual:
    'The country whose move is furthest from its own normal, in multiples of its typical daily swing. In "% move" mode this shows the biggest raw percent move instead.',
  upAfterMonth: 'Countries whose ETF closed at or above its pre-event close 22 trading days (about one month) later.',
  worldAftershock:
    'For each trading day, the average across countries of |that day\'s return ÷ the country\'s normal daily swing|. Higher means markets were more disturbed. It has no direction, so it is mirrored around the centre line.',
  normalSwing:
    'A country\'s normal daily swing is the standard deviation of its ETF\'s daily returns over the 252 trading days before the event. "2x a normal swing" means twice that.',
  windows:
    'How far after the event to measure. Each window compares that day\'s close with the last close before the event: event day = 1 trading day, +1 day = 2, +1 week = 6, +1 month = 22.',
  vsNormal:
    'Colours and numbers show the move divided by the country\'s normal daily swing (scaled by √days for longer windows), so a 2% fall in a calm market can outrank a 3% fall in a volatile one.',
  rawMove: 'Colours and numbers show the plain percent change in the country\'s ETF price.',
  howUnusual:
    'Move ÷ (normal daily swing × √trading days in the window). Under 1x is a normal day, 1 to 2x notable, 2 to 3x large, above 3x extreme. The sign (rose or fell) is shown by colour.',
  reaction:
    'Line: the percent move since the last close before the event, day by day (blue above that close, red below it; flat before the event). Bars underneath: each day\'s own return relative to the country\'s normal daily swing, from 10 trading days before to 30 after. The dashed line is the event day. Point at the chart to read any day.',
  recovery:
    'From the daily closes of the country\'s ETF, up to 30 trading days after the event. Lowest close: the biggest drop below the last close before the event. Back above: the first close at or above that pre-event close after having closed below it. It says nothing about why.',
  backAbove:
    'Of the countries whose ETF closed below its pre-event close at some point in the days shown, the median number of trading days from the event day to the first close back at or above it. Only up to 30 trading days are looked at, and countries that are not back yet are left out of the median.',
  replay:
    'Steps the map through every trading day after the event, colouring each country by its move since the last close before the event. Drag along the trace to pick a day yourself.',
  paths:
    'One line per country: the percent move of its ETF since the last close before the event, for up to 30 trading days. Every line starts at zero. Lines ending above zero are blue and below zero red; the selected country is white.',
  spread:
    'Each dot is a country, placed by the value on show (how unusual its move is, or its percent move). Dots that would overlap are stacked; only the left-to-right position carries meaning.',
  why:
    'Written only from the evidence shown (the move, the contributors and the source headlines). It is labelled likely cause, possible cause or no clear cause, and nothing is stated as a cause without evidence.',
  contributors:
    'Each holding\'s fund weight × its own price move over the selected window, in percentage points of the fund. Only holdings with price data are included and the list will not add up to the fund\'s move.',
  currency:
    'The country\'s currency against the US dollar over the same dates as the fund\'s windows. A rise means the currency strengthened. Currencies trade around the clock, so these are daily closes, not US-hours closes.',
  etf:
    'Countries are represented by a US-listed ETF that holds that market. It trades in US hours, so Asian and European reactions can land a day early or late.',
} as const;
