"""Curated events. Dates are the first trading day the market could react (US calendar).

TODO: verify every date and summary against primary sources before publishing.
"""
def src(outlet, title, url, date=None):
    """A linked source for an event. `checked` stays False until a person has opened the link
    and confirmed it supports the event; the UI shows that state. Dates are only set when the
    URL or search result stated them."""
    return {"outlet": outlet, "title": title, "url": url, "date": date, "checked": False}


SOURCES = {
    "e1": [
        src("BIS", "BIS Bulletin No 90 (early-August 2024 market volatility)", "https://www.bis.org/publ/bisbull90.pdf"),
        src("The Japan Times", "Nikkei plunge", "https://www.japantimes.co.jp/business/2024/08/05/markets/nikkei-plunge", "2024-08-05"),
        src("Fortune", "Japan carry trade, yen explainer", "https://fortune.com/2024/08/06/japan-carry-trade-yen-explainer-stock-market-wall-street/", "2024-08-06"),
        src("Foreign Policy", "How Japan's Yen Carry Trade Crashed Global Markets", "https://foreignpolicy.com/2024/08/08/japan-crash-yen-carry-trade-global-markets/", "2024-08-08"),
    ],
    "e2": [
        src("Fortune", "Trump's Liberation Day tariffs worse than expected, markets", "https://fortune.com/2025/04/03/trump-liberation-day-tariffs-worse-than-expected-markets", "2025-04-03"),
        src("ABC13", "US stocks suffer major losses in 1st trading session after Trump's new tariffs", "https://abc13.com/post/world-leaders-blast-trump-tariffs-markets-slump/16121694/"),
        src("Fortune Asia", "Massive global Trump tariff selloff continues as Asian and European markets drop for second day", "https://fortune.com/asia/2025/04/04/global-trump-tariff-selloff-asian-markets-us-dollar-drop-second-day/", "2025-04-04"),
    ],
    "e3": [
        src("Yahoo Finance UK", "Pound falls to 37-year low against dollar as mini-budget puts markets in spin", "https://uk.finance.yahoo.com/news/pound-falls-37-low-against-130631650.html"),
        src("Fortune", "Liz Truss, UK government, recession, spending, taxes, borrowing, pound, gilts", "https://fortune.com/2022/09/23/liz-truss-uk-government-recession-spending-taxes-borrowing-pound-gilts/", "2022-09-23"),
        src("Al Jazeera", "BoE says monitoring markets 'very closely' after pound plunges", "https://www.aljazeera.com/economy/2022/9/26/boe-says-monitoring-markets-very-closely-after-pound-plunges", "2022-09-26"),
        src("Wikipedia", "September 2022 United Kingdom mini-budget", "https://en.wikipedia.org/wiki/Truss%27s_mini-budget"),
    ],
    "e4": [
        src("CNBC", "Global markets roiled as Russia invades Ukraine", "https://www.cnbc.com/2022/02/24/global-markets-roiled-as-russia-invades-ukraine.html", "2022-02-24"),
        src("PBS NewsHour", "Russian attack on Ukraine rocks global markets and oil soars", "https://www.pbs.org/newshour/economy/russian-attack-on-ukraine-rocks-global-markets-and-oil-soars"),
        src("Al Jazeera", "Dow plunges more than 800 points as Russia attacks Ukraine", "https://www.aljazeera.com/economy/2022/2/24/dow-plunges-800-points-at-open-as-russia-attacks-ukraine", "2022-02-24"),
    ],
    "e5": [
        src("TechCrunch", "Asian stock markets fall as COVID-19 is declared a pandemic", "https://techcrunch.com/2020/03/11/asian-stock-markets-fall-as-covid-19-is-declared-a-pandemic", "2020-03-11"),
        src("UPI", "Dow plummets more than 1,400 points on coronavirus, oil concerns", "https://www.upi.com/Top_News/US/2020/03/11/Dow-plummets-more-than-1400-points-on-coronavirus-oil-concerns/4841583943955/", "2020-03-11"),
        src("CBS News", "Stocks plummet again as coronavirus fears intensify", "https://www.cbsnews.com/amp/news/stocks-plummet-again-coronavirus-fears-intensify-today-2020-03-12", "2020-03-12"),
    ],
    "e6": [
        src("Fortune", "Silicon Valley Bank seized by regulators", "https://fortune.com/2023/03/10/silicon-valley-bank-seized-regulators-bank-failure/", "2023-03-10"),
        src("CBC", "Silicon Valley Bank collapse marks 2nd biggest bank failure in U.S. history", "https://www.cbc.ca/lite/story/1.6775730"),
        src("RTHK", "Markets in turmoil as US closes Silicon Valley Bank", "https://news.rthk.hk/rthk/en/component/k2/1691461-20230311.htm", "2023-03-11"),
        src("Wikipedia", "Collapse of Silicon Valley Bank", "https://en.wikipedia.org/wiki/Silicon_Valley_Bank_collapse"),
    ],
    "e7": [
        src("CNBC", "Anthropic IPO takeaways: ANT debuts with $1.8 trillion market cap in landmark moment for AI", "https://www.cnbc.com/2026/11/19/anthropic-ipo-ant-live-updates.html", "2026-11-19"),
        src("Yahoo Finance", "Everything you need to know ahead of Anthropic's IPO", "https://finance.yahoo.com/technology/ai/article/anthropic-ipo-what-we-know-143321078.html"),
    ],
    "e8": [
        src("CNBC", "Jensen Huang reinstated as Nvidia CEO. Stock skyrockets 31%", "https://www.cnbc.com/2026/11/23/nvidia-jensen-huang-ceo.html", "2026-11-23"),
        src("PBS NewsHour", "Nvidia board unanimously reinstates Jensen Huang as CEO and chairman", "https://www.pbs.org/newshour/nation/nvidia-board-unanimously-reinstates-jensen-huang-as-ceo-and-chairman"),
        src("CBS News", "Nvidia reinstates Jensen Huang as CEO", "https://www.cbsnews.com/news/nvidia-reinstates-jensen-huang-ceo/"),
    ],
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
    {"id": "e8", "date": "2026-11-23", "cat": "Markets", "title": "Nvidia reinstates Jensen Huang as CEO",
     "note": "Huang resigned on 2026-11-12; the board reinstated him on 2026-11-23. Nvidia's own shares rose about 31% that day. The country figures show how markets moved, not why."},
    {"id": "e7", "date": "2026-11-19", "cat": "Markets", "title": "Anthropic shares begin trading on Nasdaq",
     "note": "Priced on 2026-11-18; first trade on 2026-11-19 under the ticker ANT. The numbers show how markets moved around that day; they do not show that the listing caused the moves."},
]
# Note: the tariffs were announced after the close on 2025-04-02, so the first
# trading reaction is 2025-04-03. The mock used the announcement date; the real
# app should use the first trading day.
