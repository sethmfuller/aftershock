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
