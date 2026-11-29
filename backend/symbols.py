"""The 23 tracked countries and the US-listed ETF that represents each one.

Note: these ETFs trade during US market hours, so an Asian market's reaction
to an event can land on the same US trading day or the next one. Keep that in
mind when reading "event day" numbers for Asia-Pacific countries.
"""

# (country code, name, ETF)
COUNTRIES = [
    ("US", "United States", "SPY"),
    ("CA", "Canada", "EWC"),
    ("MX", "Mexico", "EWW"),
    ("BR", "Brazil", "EWZ"),
    ("GB", "United Kingdom", "EWU"),
    ("FR", "France", "EWQ"),
    ("ES", "Spain", "EWP"),
    ("NL", "Netherlands", "EWN"),
    ("DE", "Germany", "EWG"),
    ("CH", "Switzerland", "EWL"),
    ("IT", "Italy", "EWI"),
    ("SE", "Sweden", "EWD"),
    ("TR", "Turkey", "TUR"),
    ("IL", "Israel", "EIS"),
    ("SA", "Saudi Arabia", "KSA"),
    ("ZA", "South Africa", "EZA"),
    ("IN", "India", "INDA"),
    ("CN", "China", "FXI"),
    ("KR", "South Korea", "EWY"),
    ("JP", "Japan", "EWJ"),
    ("TW", "Taiwan", "EWT"),
    ("ID", "Indonesia", "EIDO"),
    ("AU", "Australia", "EWA"),
]

ETF_BY_COUNTRY = {code: etf for code, _, etf in COUNTRIES}
ALL_ETFS = [etf for _, _, etf in COUNTRIES]

# Currency per country: (ISO code, Yahoo symbol, quoted as local units per US dollar). The US has none (the
# dollar is the base). Five countries share the euro. Yahoo quotes EUR, GBP and AUD as dollars per unit and
# the rest as units per dollar; `inverted` marks those, and the app flips them so every series is dollars per
# unit of local currency: a rise always means the currency strengthened. SAR is pegged to the dollar, so its
# line is nearly flat (that is the information).
CURRENCIES = {
    "CA": ("CAD", "CAD=X", True), "MX": ("MXN", "MXN=X", True), "BR": ("BRL", "BRL=X", True),
    "GB": ("GBP", "GBPUSD=X", False), "FR": ("EUR", "EURUSD=X", False), "ES": ("EUR", "EURUSD=X", False),
    "NL": ("EUR", "EURUSD=X", False), "DE": ("EUR", "EURUSD=X", False), "IT": ("EUR", "EURUSD=X", False),
    "CH": ("CHF", "CHF=X", True), "SE": ("SEK", "SEK=X", True), "TR": ("TRY", "TRY=X", True),
    "IL": ("ILS", "ILS=X", True), "SA": ("SAR", "SAR=X", True), "ZA": ("ZAR", "ZAR=X", True),
    "IN": ("INR", "INR=X", True), "CN": ("CNY", "CNY=X", True), "KR": ("KRW", "KRW=X", True),
    "JP": ("JPY", "JPY=X", True), "TW": ("TWD", "TWD=X", True), "ID": ("IDR", "IDR=X", True),
    "AU": ("AUD", "AUDUSD=X", False),
}
CURRENCY_SYMBOLS = sorted({sym for _, sym, _ in CURRENCIES.values()})
