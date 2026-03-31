"""
sample_data.py — Realistic synthetic reviews for demo / offline testing.

Mirrors the structure produced by TrustpilotScraper for Best Buy reviews.
Used when the --demo flag is passed to main.py so you can verify the full
preprocessing → LLM analysis → storage pipeline without network access.
"""

SAMPLE_REVIEWS = [
    {
        "product_name": "Best Buy [DEMO DATA]",
        "product_url": "https://www.trustpilot.com/review/www.bestbuy.com",
        "source": "Trustpilot (demo)",
        "author": "Jessica M.",
        "rating": 5.0,
        "rating_label": "Excellent",
        "date": "2025-11-20",
        "title": "Fantastic in-store experience",
        "text": (
            "Visited the Best Buy on State Street to pick up a new laptop. "
            "The Geek Squad associate spent nearly 40 minutes with me comparing specs, "
            "helped me choose the right model, and even set up the Windows Hello "
            "fingerprint sensor before I left the store. No upselling, no pressure. "
            "Price-matched a competing retailer without me even asking. "
            "This is exactly what in-store retail should feel like."
        ),
        "verified_purchase": True,
        "helpful_votes": 34,
        "total_votes": 36,
        "playtime_at_review_hours": 0,
    },
    {
        "product_name": "Best Buy [DEMO DATA]",
        "product_url": "https://www.trustpilot.com/review/www.bestbuy.com",
        "source": "Trustpilot (demo)",
        "author": "Tom R.",
        "rating": 1.0,
        "rating_label": "Bad",
        "date": "2025-11-15",
        "title": "Ordered online, never received the item",
        "text": (
            "Ordered a 65-inch TV for Black Friday. "
            "Received a shipping confirmation, then silence. "
            "Three weeks later the order shows 'delivered' in the portal "
            "but no TV arrived. Customer service gave me seven different case numbers "
            "over five phone calls and still hasn't resolved it. "
            "Had to dispute the charge with my credit card company. "
            "Absolutely unacceptable for a $1,200 purchase."
        ),
        "verified_purchase": True,
        "helpful_votes": 112,
        "total_votes": 118,
        "playtime_at_review_hours": 0,
    },
    {
        "product_name": "Best Buy [DEMO DATA]",
        "product_url": "https://www.trustpilot.com/review/www.bestbuy.com",
        "source": "Trustpilot (demo)",
        "author": "Rachel K.",
        "rating": 4.0,
        "rating_label": "Great",
        "date": "2025-10-30",
        "title": "Great selection, occasional stock issues",
        "text": (
            "Best Buy remains my go-to for electronics because the staff know their products "
            "and the return policy is generous. "
            "I deducted one star because the website often shows items as in-stock "
            "but they're not actually available when you get to the store. "
            "This has happened to me three times now. "
            "The app really needs to sync inventory better with physical locations."
        ),
        "verified_purchase": True,
        "helpful_votes": 21,
        "total_votes": 23,
        "playtime_at_review_hours": 0,
    },
    {
        "product_name": "Best Buy [DEMO DATA]",
        "product_url": "https://www.trustpilot.com/review/www.bestbuy.com",
        "source": "Trustpilot (demo)",
        "author": "Michael D.",
        "rating": 5.0,
        "rating_label": "Excellent",
        "date": "2025-10-12",
        "title": "Geek Squad saved my data",
        "text": (
            "My laptop died the night before an important presentation. "
            "Walked into Best Buy at 7 PM, desperate. "
            "The Geek Squad team stayed an extra 30 minutes past their shift, "
            "recovered my files from the failing SSD, and transferred everything to a loaner USB. "
            "They refused a tip. That kind of service keeps loyal customers for life. "
            "I've now bought three laptops from Best Buy and will keep coming back."
        ),
        "verified_purchase": True,
        "helpful_votes": 58,
        "total_votes": 60,
        "playtime_at_review_hours": 0,
    },
    {
        "product_name": "Best Buy [DEMO DATA]",
        "product_url": "https://www.trustpilot.com/review/www.bestbuy.com",
        "source": "Trustpilot (demo)",
        "author": "Sandra L.",
        "rating": 2.0,
        "rating_label": "Poor",
        "date": "2025-09-28",
        "title": "Misleading sale pricing",
        "text": (
            "The TV I bought was advertised at a 40% discount. "
            "When I got home and checked the historical price, "
            "Best Buy had inflated the 'original price' by 60% the week before the sale. "
            "The actual discount was maybe 10% off what it had been selling for all year. "
            "This is misleading and honestly borders on deceptive advertising. "
            "I feel manipulated and won't be shopping here again anytime soon."
        ),
        "verified_purchase": True,
        "helpful_votes": 89,
        "total_votes": 97,
        "playtime_at_review_hours": 0,
    },
    {
        "product_name": "Best Buy [DEMO DATA]",
        "product_url": "https://www.trustpilot.com/review/www.bestbuy.com",
        "source": "Trustpilot (demo)",
        "author": "Carlos V.",
        "rating": 5.0,
        "rating_label": "Excellent",
        "date": "2025-09-10",
        "title": "Easy return, no questions asked",
        "text": (
            "Bought a soundbar that turned out to be incompatible with my TV. "
            "Returned it two weeks later with just the receipt and original packaging. "
            "The associate processed the refund in under five minutes, "
            "no questions, no lecture about the return policy. "
            "Got the full amount back on my card the same day. "
            "That kind of hassle-free experience is rare and really appreciated."
        ),
        "verified_purchase": True,
        "helpful_votes": 14,
        "total_votes": 14,
        "playtime_at_review_hours": 0,
    },
    {
        "product_name": "Best Buy [DEMO DATA]",
        "product_url": "https://www.trustpilot.com/review/www.bestbuy.com",
        "source": "Trustpilot (demo)",
        "author": "Priya S.",
        "rating": 3.0,
        "rating_label": "Average",
        "date": "2025-08-22",
        "title": "Mixed bag depending on the store",
        "text": (
            "My experiences at Best Buy are very inconsistent. "
            "The flagship downtown location has knowledgeable staff and great stock. "
            "The suburban location near me feels understaffed and disorganised. "
            "Online ordering is convenient but delivery estimates are often wrong. "
            "The TotalTech membership is good value if you buy a lot of electronics, "
            "but the Geek Squad pricing for basic repairs feels excessive."
        ),
        "verified_purchase": False,
        "helpful_votes": 7,
        "total_votes": 10,
        "playtime_at_review_hours": 0,
    },
    {
        "product_name": "Best Buy [DEMO DATA]",
        "product_url": "https://www.trustpilot.com/review/www.bestbuy.com",
        "source": "Trustpilot (demo)",
        "author": "David W.",
        "rating": 1.0,
        "rating_label": "Bad",
        "date": "2025-08-05",
        "title": "Extended warranty is a scam",
        "text": (
            "Bought the Geek Squad 3-year protection plan for my washing machine. "
            "When it broke down 18 months later, they told me the specific fault "
            "wasn't covered under 'normal wear and tear' — a clause buried in the fine print. "
            "The repair technician never showed for two scheduled appointments. "
            "Eventually got a partial refund on the plan itself after threatening small claims court. "
            "Save your money and skip the extended warranty."
        ),
        "verified_purchase": True,
        "helpful_votes": 203,
        "total_votes": 218,
        "playtime_at_review_hours": 0,
    },
    {
        "product_name": "Best Buy [DEMO DATA]",
        "product_url": "https://www.trustpilot.com/review/www.bestbuy.com",
        "source": "Trustpilot (demo)",
        "author": "Aisha T.",
        "rating": 5.0,
        "rating_label": "Excellent",
        "date": "2025-07-18",
        "title": "Curbside pickup was flawless",
        "text": (
            "Used the curbside pickup for a new iPad and Apple Pencil. "
            "The app was easy to navigate, the order was ready in under an hour, "
            "and the associate brought it to my car in less than two minutes. "
            "The whole experience from placing the order to driving away took about 90 minutes. "
            "Exactly what you want when you need something fast but hate crowded stores."
        ),
        "verified_purchase": True,
        "helpful_votes": 18,
        "total_votes": 19,
        "playtime_at_review_hours": 0,
    },
    {
        "product_name": "Best Buy [DEMO DATA]",
        "product_url": "https://www.trustpilot.com/review/www.bestbuy.com",
        "source": "Trustpilot (demo)",
        "author": "Nathan B.",
        "rating": 4.0,
        "rating_label": "Great",
        "date": "2025-07-01",
        "title": "Good prices, but pushy about memberships",
        "text": (
            "Competitive prices and a solid product range — Best Buy is still the best "
            "option for same-day electronics purchases in most US cities. "
            "My only complaint is that every checkout involves a pitch for TotalTech membership, "
            "Geek Squad plans, or a Best Buy credit card. "
            "Once I say no once, I shouldn't have to say it three more times. "
            "Train your checkout staff better and this would be a five-star experience."
        ),
        "verified_purchase": True,
        "helpful_votes": 31,
        "total_votes": 33,
        "playtime_at_review_hours": 0,
    },
]
