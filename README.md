# Aftershock Earth

Aftershock Earth (aftershock.earth) shows how the world's stock markets reacted to major world events. Pick an event, such as the COVID-19 pandemic declaration, Russia's invasion of Ukraine or the 2024 yen sell-off, and see how 23 countries' markets moved on the day and over the following day, week and month.

## What it shows

- **Events** with an earthquake-style magnitude: how unusual the day was across all 23 markets, on average.
- **A world map or tile grid** coloured by each country's move, either as a raw percent change or as how unusual it was compared with that country's normal daily swing.
- **A replay**: press play, or drag along the world trace, to step the map through every trading day of the month after the event.
- **Recovery**: each country's lowest close after the event and the first day it closed back above where it started.
- **Patterns**: every country against every event in one table, showing which markets are shaken most often and which tend to move together.
- **Currency**: for each country, how its currency moved against the dollar over the same windows.
- **A world "aftershock" trace**: the average size of the moves in the days around the event.
- **A country panel** with the move, a gauge of how unusual it was, the reaction over time, the companies that contributed most (from SEC Form N-PORT fund holdings), an AI-written note on why it may have moved, and the news sources for the event.

## How it works

Each country is represented by a US-listed country ETF (for example EWJ for Japan), using daily prices from 2019 onward. A move counts as unusual when it is large relative to that country's typical daily swing over the year before the event. Because these funds trade in US hours, Asian and European reactions can show up a day early or late, and the app says so.

The AI notes are generated ahead of time from the measured numbers and the event's source headlines only. Code checks reject any note with a number that is not in the evidence, a move described in the wrong direction, or a claimed cause with no cited source. Every note is labelled "likely cause", "possible cause" or "no clear cause".

The app is a Python (FastAPI) backend over a SQLite database locally and Firestore in the cloud, with a SvelteKit front end. The public site is a static export on Firebase Hosting; a GitHub Actions workflow to deploy it is written and waiting on setup.

## More

- [docs/RUNNING.md](docs/RUNNING.md): setup and commands
- [docs/PLAN.md](docs/PLAN.md): the plan to a public site
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DESIGN.md](docs/DESIGN.md), [docs/API.md](docs/API.md): how it is built
