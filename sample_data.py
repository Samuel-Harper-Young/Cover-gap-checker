"""Made-up clients for the demo. Never put real client data here."""

CLIENTS = {
    "Marigold Café": {
        "contact": "Alex",
        "business": "Café that owns its building and opens seven days a week",
        "renews_in": 24,  # days from today, so the demo never goes out of date
        "sum_insured": 750_000,
        "premium": 3_000,  # buildings cover, per year
        "last_year": {
            "rebuild_cost": 750_000, "turnover": 1_000_000, "payroll": 260_000, "staff": 8,
        },
        "documents": ["Fire risk assessment"],  # already received
        "reply": (
            "Hi, sorry for the delay. We had the building valued in October and it'd cost "
            "about £1m to rebuild. Turnover's £1.4m now, and we've taken on two more staff.\n\n"
            "Thanks,\nAlex"
        ),
    },
    "Juniper Books": {
        "contact": "Robin",
        "business": "Independent bookshop with a flat above the shop",
        "renews_in": 12,
        "sum_insured": 500_000,
        "premium": 1_700,
        "last_year": {
            "rebuild_cost": 500_000, "turnover": 450_000, "payroll": 120_000, "staff": 5,
        },
        "documents": [],
        "reply": "Turnover's about £620k now, and we've taken on two more staff.",
    },
    "Harbour Street Bakery": {
        "contact": "Priya",
        "business": "Bakery and shop with ovens running overnight",
        "renews_in": 38,
        "sum_insured": 850_000,
        "premium": 4_200,
        "last_year": {
            "rebuild_cost": 850_000, "turnover": 1_000_000, "payroll": 260_000, "staff": 8,
        },
        "documents": ["Confirmed claims experience", "Fire risk assessment"],
        "reply": (
            "Hi, the rebuild cost is somewhere between £900k and £1m I think. Turnover was "
            "£980k and payroll came to £255,000. Still 8 staff. No claims, apart from the leak "
            "in March.\n\nPriya"
        ),
    },
    "Fernway Florist": {
        "contact": "Morgan",
        "business": "Florist with a workshop behind the shop",
        "renews_in": 52,
        "sum_insured": 400_000,
        "premium": 1_300,
        "last_year": {
            "rebuild_cost": 380_000, "turnover": 405_000, "payroll": 92_000, "staff": 4,
        },
        "documents": ["Rebuild valuation", "Confirmed claims experience", "Fire risk assessment"],
        "reply": (
            "Morning. The surveyor puts the rebuild cost at £390,000. Turnover was £420k, "
            "payroll was £96,000 and we have 4 staff. No claims this year.\n\nMorgan"
        ),
    },
    "Old Mill Pottery": {
        "contact": "Jo",
        "business": "Pottery studio that runs evening classes",
        "renews_in": 75,
        "sum_insured": 620_000,
        "premium": 2_100,
        "last_year": {
            "rebuild_cost": 620_000, "turnover": 310_000, "payroll": 85_000, "staff": 3,
        },
        "documents": [],
        "reply": "",  # no reply yet
    },
}
