"""Curated events. Dates are the first trading day the market could react (US calendar).

The owner verified e1 to e8 (dates, notes) and their sources on 2026-11-28, and e9 to e11
(added 2026-11-29) on 2026-11-29. e12 and e13 (added 2026-11-29) are not yet verified.
"""
def src(outlet, title, url, date=None, checked=False):
    """A linked source for an event. `checked` is True only once a person has opened the link
    and confirmed it supports the event; the UI shows "not yet checked" otherwise. New sources
    stay unchecked until verified. Dates are only set when the URL or search result stated them."""
    return {"outlet": outlet, "title": title, "url": url, "date": date, "checked": checked}


SOURCES = {
    "e1": [
        src("BIS", "BIS Bulletin No 90 (early-August 2024 market volatility)", "https://www.bis.org/publ/bisbull90.pdf", checked=True),
        src("The Japan Times", "Nikkei plunge", "https://www.japantimes.co.jp/business/2024/08/05/markets/nikkei-plunge", "2024-08-05", checked=True),
        src("Fortune", "Japan carry trade, yen explainer", "https://fortune.com/2024/08/06/japan-carry-trade-yen-explainer-stock-market-wall-street/", "2024-08-06", checked=True),
        src("Foreign Policy", "How Japan's Yen Carry Trade Crashed Global Markets", "https://foreignpolicy.com/2024/08/08/japan-crash-yen-carry-trade-global-markets/", "2024-08-08", checked=True),
    ],
    "e2": [
        src("Fortune", "Trump's Liberation Day tariffs worse than expected, markets", "https://fortune.com/2025/04/03/trump-liberation-day-tariffs-worse-than-expected-markets", "2025-04-03", checked=True),
        src("ABC13", "US stocks suffer major losses in 1st trading session after Trump's new tariffs", "https://abc13.com/post/world-leaders-blast-trump-tariffs-markets-slump/16121694/", checked=True),
        src("Fortune Asia", "Massive global Trump tariff selloff continues as Asian and European markets drop for second day", "https://fortune.com/asia/2025/04/04/global-trump-tariff-selloff-asian-markets-us-dollar-drop-second-day/", "2025-04-04", checked=True),
    ],
    "e3": [
        src("Yahoo Finance UK", "Pound falls to 37-year low against dollar as mini-budget puts markets in spin", "https://uk.finance.yahoo.com/news/pound-falls-37-low-against-130631650.html", checked=True),
        src("Fortune", "Liz Truss, UK government, recession, spending, taxes, borrowing, pound, gilts", "https://fortune.com/2022/09/23/liz-truss-uk-government-recession-spending-taxes-borrowing-pound-gilts/", "2022-09-23", checked=True),
        src("Al Jazeera", "BoE says monitoring markets 'very closely' after pound plunges", "https://www.aljazeera.com/economy/2022/9/26/boe-says-monitoring-markets-very-closely-after-pound-plunges", "2022-09-26", checked=True),
        src("Wikipedia", "September 2022 United Kingdom mini-budget", "https://en.wikipedia.org/wiki/Truss%27s_mini-budget", checked=True),
    ],
    "e4": [
        src("CNBC", "Global markets roiled as Russia invades Ukraine", "https://www.cnbc.com/2022/02/24/global-markets-roiled-as-russia-invades-ukraine.html", "2022-02-24", checked=True),
        src("PBS NewsHour", "Russian attack on Ukraine rocks global markets and oil soars", "https://www.pbs.org/newshour/economy/russian-attack-on-ukraine-rocks-global-markets-and-oil-soars", checked=True),
        src("Al Jazeera", "Dow plunges more than 800 points as Russia attacks Ukraine", "https://www.aljazeera.com/economy/2022/2/24/dow-plunges-800-points-at-open-as-russia-attacks-ukraine", "2022-02-24", checked=True),
    ],
    "e5": [
        src("TechCrunch", "Asian stock markets fall as COVID-19 is declared a pandemic", "https://techcrunch.com/2020/03/11/asian-stock-markets-fall-as-covid-19-is-declared-a-pandemic", "2020-03-11", checked=True),
        src("UPI", "Dow plummets more than 1,400 points on coronavirus, oil concerns", "https://www.upi.com/Top_News/US/2020/03/11/Dow-plummets-more-than-1400-points-on-coronavirus-oil-concerns/4841583943955/", "2020-03-11", checked=True),
        src("CBS News", "Stocks plummet again as coronavirus fears intensify", "https://www.cbsnews.com/amp/news/stocks-plummet-again-coronavirus-fears-intensify-today-2020-03-12", "2020-03-12", checked=True),
    ],
    "e6": [
        src("Fortune", "Silicon Valley Bank seized by regulators", "https://fortune.com/2023/03/10/silicon-valley-bank-seized-regulators-bank-failure/", "2023-03-10", checked=True),
        src("CBC", "Silicon Valley Bank collapse marks 2nd biggest bank failure in U.S. history", "https://www.cbc.ca/lite/story/1.6775730", checked=True),
        src("RTHK", "Markets in turmoil as US closes Silicon Valley Bank", "https://news.rthk.hk/rthk/en/component/k2/1691461-20230311.htm", "2023-03-11", checked=True),
        src("Wikipedia", "Collapse of Silicon Valley Bank", "https://en.wikipedia.org/wiki/Silicon_Valley_Bank_collapse", checked=True),
    ],
    "e7": [
        src("CNBC", "Anthropic IPO takeaways: ANT debuts with $1.8 trillion market cap in landmark moment for AI", "https://www.cnbc.com/2026/11/19/anthropic-ipo-ant-live-updates.html", "2026-11-19", checked=True),
        src("Yahoo Finance", "Everything you need to know ahead of Anthropic's IPO", "https://finance.yahoo.com/technology/ai/article/anthropic-ipo-what-we-know-143321078.html", checked=True),
    ],
    "e8": [
        src("CNBC", "Jensen Huang reinstated as Nvidia CEO. Stock skyrockets 31%", "https://www.cnbc.com/2026/11/23/nvidia-jensen-huang-ceo.html", "2026-11-23", checked=True),
        src("PBS NewsHour", "Nvidia board unanimously reinstates Jensen Huang as CEO and chairman", "https://www.pbs.org/newshour/nation/nvidia-board-unanimously-reinstates-jensen-huang-as-ceo-and-chairman", checked=True),
        src("CBS News", "Nvidia reinstates Jensen Huang as CEO", "https://www.cbsnews.com/news/nvidia-reinstates-jensen-huang-ceo/", checked=True),
    ],
    # e9 to e11 were added 2026-11-29; the owner verified their dates, notes and links the same day.
    "e9": [
        src("Times of Israel", "Tel Aviv shares plunge amid fears of prolonged war", "https://www.timesofisrael.com/tel-aviv-shares-plunge-amid-fears-of-prolonged-war/", checked=True),
        src("Bloomberg", "Stocks sink across Mideast as Israel goes to war with Hamas", "https://www.bloomberg.com/news/articles/2023-10-08/mideast-stocks-drop-as-israel-declares-war-after-hamas-attack", "2023-10-08", checked=True),
        src("Globes", "Tel Aviv stocks fall steeply after delayed opening", "https://en.globes.co.il/en/article-1001459607", checked=True),
    ],
    "e10": [
        src("Invezz", "Turkey's markets plunge on the arrest of Erdogan's rival Ekrem Imamoglu, lira hits record low", "https://invezz.com/news/2025/03/19/turkeys-markets-plunge-on-the-arrest-of-erdogans-rival-ekrem-imamoglu-lira-hits-record-low/", "2025-03-19", checked=True),
        src("RTHK", "Turkish markets hit by arrest of Erdogan's rival", "https://news.rthk.hk/rthk/en/component/k2/1796448-20250319.htm", "2025-03-19", checked=True),
        src("AGBI", "Istanbul mayor Imamoglu arrest, Turkey markets crash", "https://agbi.com/markets/2025/03/istanbul-mayor-imamoglu-arrest-turkey-markets-crash", checked=True),
    ],
    "e11": [
        src("Al Jazeera", "Beijing crackdown sparks record slide in US-listed China stocks", "https://www.aljazeera.com/economy/2021/7/27/beijing-crackdown-sparks-record-slide-in-us-listed-china-stocks", "2021-07-27", checked=True),
        src("Fortune", "China's new edtech restrictions prove its regulatory crackdown has few limits", "https://fortune.com/2021/07/27/china-edtech-regulatory-crackdown-limits-investor-stocks-plunge/", "2021-07-27", checked=True),
        src("Daily Maverick", "China crackdown makes Hong Kong index world's biggest tech loser", "https://www.dailymaverick.co.za/article/2021-07-26-china-crackdown-makes-hong-kong-index-worlds-biggest-tech-loser.md", "2021-07-26", checked=True),
    ],
    # e12 and e13 were added 2026-11-29 by Claude from news searches. The owner has NOT verified their
    # dates, notes or links yet (checked stays False, so the UI shows "not yet checked").
    "e12": [
        src("CNN", "Stock markets plunge as massive tech sell-off wipes $2.5 trillion", "https://www.cnn.com/2026/11/05/investing/tech-heavy-nasdaq-plunges", "2026-11-05"),
        src("CNBC", "Nasdaq rebounds 1% following worst session in 18 months as traders snap up tech shares: Live updates", "https://www.cnbc.com/2026/11/05/stock-market-today-live-updates.html", "2026-11-06"),
    ],
    "e13": [
        src("Yahoo Finance (Reuters)", "The snowballing selloff in global markets", "https://sg.finance.yahoo.com/news/snowballing-selloff-global-markets-151205233.html"),
        src("Taipei Times", "TAIEX plunges amid AI concerns, suspected government intervention", "https://www.taipeitimes.com/News/biz/archives/2026/11/18/2003867918", "2026-11-18"),
        src("CNBC", "Global stocks rally as investors shrug off U.S. tariffs and AI jitters to 'fish for bargains'", "https://www.cnbc.com/2026/11/26/stock-markets-today-.html", "2026-11-26"),
    ],
}

def epi(place, lat, lon, checked=True):
    """Where an event happened, for the map's ripple. A place and its coordinates (degrees), drafted
    from the event itself; `checked` is True once the owner has confirmed it (the default, since all current ones are checked;
    pass checked=False for a new one)."""
    return {"place": place, "lat": lat, "lon": lon, "checked": checked}


# Drafted by Claude on 2026-11-29 from each event's title and sources; the owner checked them the same day.
# New epicentres should pass checked=False until the owner confirms them.
EPICENTRES = {
    "e1": epi("Tokyo, Japan (yen and Bank of Japan)", 35.68, 139.69),
    "e2": epi("Washington, DC, US", 38.90, -77.04),
    "e3": epi("London, UK", 51.51, -0.13),
    "e4": epi("Kyiv, Ukraine", 50.45, 30.52),
    "e5": epi("Geneva, Switzerland (WHO)", 46.20, 6.14),
    "e6": epi("Santa Clara, California, US (Silicon Valley Bank)", 37.35, -121.95),
    "e7": epi("New York, US (Nasdaq)", 40.76, -73.99),
    "e8": epi("Santa Clara, California, US (Nvidia)", 37.37, -121.96),
    "e9": epi("Southern Israel", 31.35, 34.45),
    "e10": epi("Istanbul, Turkey", 41.01, 28.98),
    "e11": epi("Beijing, China", 39.90, 116.40),
    "e12": epi("New York, US (Nasdaq)", 40.76, -73.99),
    "e13": epi("New York, US (US tech stocks)", 40.71, -74.01),
}

EVENTS = [
    {"id": "e5", "date": "2020-03-11", "cat": "Shocks",  "title": "WHO calls COVID-19 a pandemic"},
    {"id": "e4", "date": "2022-02-24", "cat": "Shocks",  "title": "Russia invades Ukraine"},
    {"id": "e3", "date": "2022-09-23", "cat": "Policy",  "title": "UK mini-budget shocks markets"},
    {"id": "e6", "date": "2023-03-10", "cat": "Markets", "title": "Silicon Valley Bank is closed"},
    {"id": "e1", "date": "2024-08-05", "cat": "Markets", "title": "Global sell-off as the yen surges",
     "note": "Taiwan and Korea show the most unusual moves on the day; Japan's US-listed ETF had already fallen on Jul 31 to Aug 2."},
    {"id": "e2", "date": "2025-04-03", "cat": "Policy",  "title": "US announces sweeping tariffs",
     "note": "Announced after the US close on 2025-04-02; the first trading reaction is 2025-04-03."},
    {"id": "e13", "date": "2026-11-20", "cat": "Markets", "title": "AI sell-off deepens: Taiwan and the US fall sharply",
     "note": "Reuters-reported coverage describes a 17% weekly plunge in Taiwan's market and nearly $9 trillion off world stocks since August. Few articles cover this exact day. On 2026-11-20 the US fund (SPY) fell about 3.6% and Taiwan's (EWT) about 10.9%; both rose on 2026-11-23, the day Nvidia reinstated Jensen Huang (e8). The country figures show how markets moved, not why."},
    {"id": "e12", "date": "2026-11-05", "cat": "Markets", "title": "Tech sell-off wipes $2.5 trillion off stocks",
     "note": "CNN put the one-day loss at $2.5 trillion; CNBC called it the Nasdaq's worst session in 18 months and linked it to worries about data center construction. The Nasdaq rebounded on 2026-11-06. The country figures show how markets moved, not why."},
    {"id": "e8", "date": "2026-11-23", "cat": "Markets", "title": "Nvidia reinstates Jensen Huang as CEO",
     "note": "Huang resigned on 2026-11-12; the board reinstated him on 2026-11-23. Nvidia's own shares rose about 31% that day. This was a rebound: on 2026-11-20 the US fund (SPY) had fallen about 3.6% and Taiwan's (EWT) about 10.9%, so part of the 11-23 rise retraces that fall. The country figures show how markets moved, not why."},
    {"id": "e7", "date": "2026-11-19", "cat": "Markets", "title": "Anthropic shares begin trading on Nasdaq",
     "note": "Priced on 2026-11-18; first trade on 2026-11-19 under the ticker ANT. The numbers show how markets moved around that day; they do not show that the listing caused the moves."},
    {"id": "e11", "date": "2021-07-26", "cat": "Policy", "title": "China's tutoring crackdown hits its stocks",
     "note": "Beijing banned for-profit tutoring on the weekend of 2021-07-24; the first trading reaction is Monday 2021-07-26. A leaked memo had already hit stocks on Friday 2021-07-23."},
    {"id": "e9", "date": "2023-10-09", "cat": "Shocks", "title": "Hamas attacks Israel",
     "note": "The attack was on Saturday 2023-10-07. Tel Aviv traded on Sunday 2023-10-08; Israel's US-listed ETF first trades on Monday 2023-10-09."},
    {"id": "e10", "date": "2025-03-19", "cat": "Policy", "title": "Turkey detains Istanbul's mayor",
     "note": "Ekrem Imamoglu, Erdogan's main rival, was detained on the morning of 2025-03-19; Turkish stocks and the lira fell the same day."},
]
# Note: the tariffs were announced after the close on 2025-04-02, so the first
# trading reaction is 2025-04-03. The mock used the announcement date; the real
# app should use the first trading day.
