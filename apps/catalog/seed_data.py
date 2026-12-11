# apps/catalog/seed_data.py

PACKAGE_TIERS = [
    # (tier_suffix, days, nights, price_multiplier, food_options, non_veg_extra, rating, years, months)
    ("Explorer Escape", 5, 4, 0.62, "VEG", 0, 4.3, 4, ["October", "November", "December", "January", "February", "March"]),
    ("Classic Family Tour", 6, 5, 0.80, "BOTH", 1500, 4.6, 7, ["November", "December", "January", "February", "April", "May"]),
    ("Signature Deluxe Retreat", 7, 8, 1.00, "BOTH", 2000, 4.8, 11, ["October", "November", "December", "January", "March", "May"]),
    ("Scenic Adventure Circuit", 6, 6, 0.88, "NON_VEG", 0, 4.5, 6, ["December", "January", "February", "April", "June"]),
    ("Royal Heritage Experience", 7, 7, 1.18, "BOTH", 2500, 4.9, 14, ["November", "December", "January", "February", "March"]),
]

DESTINATIONS_SEED = [
    {
        "name": "Kashmir",
        "slug": "kashmir",
        "state": "Jammu & Kashmir",
        "tagline": "Snow-draped valleys, shikara mornings, and alpine meadows.",
        "best_season": "December – March & May – August",
        "base_signature_price": 70000,
        "agencies": [
            ("Chinar Trails Kashmir", "chinar@agency.in", "+91-98101-11001"),
            ("Dal Heritage Voyages", "dalheritage@agency.in", "+91-98101-11002"),
            ("Gulmarg Snowline Tours", "gulmarg@agency.in", "+91-98101-11003"),
            ("Pahalgam Valley Expeditions", "pahalgam@agency.in", "+91-98101-11004"),
            ("Saffron Crown Travels", "saffroncrown@agency.in", "+91-98101-11005"),
        ],
        "spots": [
            "Srinagar Arrival & Dal Lake Shikara Ride",
            "Mughal Gardens (Nishat Bagh & Shalimar Bagh) & Hazratbal",
            "Gulmarg Gondola Phase 1 & 2 to Apharwat Peak",
            "Pahalgam Betaab Valley & Aru Valley Excursion",
            "Baisaran Meadow & Lidder River Walk",
            "Sonamarg Thajiwas Glacier & Sindh Valley",
            "Pampore Saffron Fields & Old Srinagar Spice Bazaar",
        ],
        "inns": ["Dal Lake Royal Houseboat", "Gulmarg Pine Crest Lodge", "Pahalgam Lidder River Inn"],
    },
    {
        "name": "Goa",
        "slug": "goa",
        "state": "Goa",
        "tagline": "Sunlit coastlines, Portuguese heritage quarters, and beach coves.",
        "best_season": "November – February",
        "base_signature_price": 46000,
        "agencies": [
            ("Konkan Breeze Holidays", "konkanbreeze@agency.in", "+91-98101-12001"),
            ("Mandovi Coast Getaways", "mandovicoast@agency.in", "+91-98101-12002"),
            ("Aguada Sun & Sand Tours", "aguadasun@agency.in", "+91-98101-12003"),
            ("Palolem Palm Retreats", "palolempalm@agency.in", "+91-98101-12004"),
            ("Fontainhas Heritage Trips", "fontainhas@agency.in", "+91-98101-12005"),
        ],
        "spots": [
            "Calangute & Baga Beach Sunset Promenade",
            "Fort Aguada, Chapora Fort & Vagator Cliffs",
            "Old Goa Basilica of Bom Jesus & Se Cathedral",
            "Fontainhas Latin Quarter Heritage Walk & Mandovi Cruise",
            "Palolem & Agonda Beach Kayaking",
            "Cabo de Rama Fort & South Goa Spice Plantation",
            "Anjuna Flea Market & Coastal Cafe Trail",
        ],
        "inns": ["Calangute Palm Courtyard", "Panaji Heritage Inn", "Palolem Cove Beach Cottages"],
    },
    {
        "name": "Manali",
        "slug": "manali",
        "state": "Himachal Pradesh",
        "tagline": "Cedar forests, high-altitude snow passes, and riverside cafes.",
        "best_season": "December – February & April – June",
        "base_signature_price": 52000,
        "agencies": [
            ("Beas Alpine Adventures", "beasalpine@agency.in", "+91-98101-13001"),
            ("Solang Summit Holidays", "solangsummit@agency.in", "+91-98101-13002"),
            ("Rohtang Ridge Expeditions", "rohtangridge@agency.in", "+91-98101-13003"),
            ("Cedar Grove Manali Tours", "cedargrove@agency.in", "+91-98101-13004"),
            ("Pir Panjal Trails", "pirpanjal@agency.in", "+91-98101-13005"),
        ],
        "spots": [
            "Hadimba Devi Temple & Cedar Van Vihar",
            "Solang Valley Snow Sports & Ropeway",
            "Atal Tunnel & Sissu Waterfall Excursion",
            "Rohtang Pass Snow Ridge Panorama",
            "Old Manali Cafes, Manu Temple & Beas River Trail",
            "Naggar Castle & Roerich Art Gallery",
            "Vashisht Hot Springs & Mall Road Departure Walk",
        ],
        "inns": ["Cedarwood Mountain Chalet", "Solang Snow View Inn", "Old Manali Orchard Stay"],
    },
    {
        "name": "Jaipur & Udaipur",
        "slug": "jaipur-udaipur",
        "state": "Rajasthan",
        "tagline": "Hilltop forts, mirror-walled palaces, and serene sunset lakes.",
        "best_season": "October – March",
        "base_signature_price": 58000,
        "agencies": [
            ("Mewar Royal Journeys", "mewarroyal@agency.in", "+91-98101-14001"),
            ("Pink City Heritage Tours", "pinkcity@agency.in", "+91-98101-14002"),
            ("Pichola Palace Voyages", "picholapalace@agency.in", "+91-98101-14003"),
            ("Aravalli Rajputana Travels", "aravalliraj@agency.in", "+91-98101-14004"),
            ("Amber Courtyard Holidays", "ambercourtyard@agency.in", "+91-98101-14005"),
        ],
        "spots": [
            "Amer Fort, Panna Meena Ka Kund & Jal Mahal",
            "Hawa Mahal, City Palace Jaipur & Jantar Mantar",
            "Nahargarh Fort Sunset & Chokhi Dhani Cultural Dinner",
            "Scenic Drive to Udaipur via Chittorgarh Fort",
            "Udaipur City Palace, Jagdish Temple & Lake Pichola Boat Ride",
            "Saheliyon Ki Bari, Fateh Sagar Lake & Bagore Ki Haveli",
            "Sajjangarh Monsoon Palace & Local Handicraft Markets",
        ],
        "inns": ["Pink City Heritage Haveli", "Pichola Lakeview Palace Inn", "Aravalli Courtyard Resort"],
    },
    {
        "name": "Kerala",
        "slug": "kerala",
        "state": "Kerala",
        "tagline": "Emerald tea hills, quiet palm backwaters, and spice-scented coasts.",
        "best_season": "September – March",
        "base_signature_price": 62000,
        "agencies": [
            ("Malabar Backwater Cruises", "malabar@agency.in", "+91-98101-15001"),
            ("Munnar Mist Escapes", "munnarmist@agency.in", "+91-98101-15002"),
            ("Vembanad Houseboat Co.", "vembanad@agency.in", "+91-98101-15003"),
            ("Travancore Spice Trails", "travancore@agency.in", "+91-98101-15004"),
            ("Periyar Green Voyages", "periyargreen@agency.in", "+91-98101-15005"),
        ],
        "spots": [
            "Fort Kochi Chinese Fishing Nets & Evening Kathakali Performance",
            "Munnar Tea Plantations & Eravikulam National Park",
            "Top Station, Mattupetty Dam & Tea Museum",
            "Thekkady Periyar Wildlife Lake & Spice Garden Tour",
            "Alleppey Backwater Luxury Houseboat Cruise",
            "Kumarakom Bird Sanctuary & Vembanad Lake Sunset",
            "Marari Beach Leisure & Kochi Spice Market",
        ],
        "inns": ["Fort Kochi Boutique Inn", "Munnar Misty Hills Resort", "Alleppey Heritage Houseboat"],
    },
    {
        "name": "Leh-Ladakh",
        "slug": "leh-ladakh",
        "state": "Ladakh",
        "tagline": "Cobalt high-altitude lakes, cold desert dunes, and cliffside monasteries.",
        "best_season": "May – September & Winter Chadar (Dec–Feb)",
        "base_signature_price": 76000,
        "agencies": [
            ("Khardung High-Pass Expeditions", "khardung@agency.in", "+91-98101-16001"),
            ("Pangong Blue Horizon Tours", "pangongblue@agency.in", "+91-98101-16002"),
            ("Nubra Dune Nomads", "nubradunes@agency.in", "+91-98101-16003"),
            ("Zanskar Summit Voyages", "zanskarsummit@agency.in", "+91-98101-16004"),
            ("Indus Monastery Trails", "indusmonastery@agency.in", "+91-98101-16005"),
        ],
        "spots": [
            "Leh Acclimatization, Shanti Stupa & Leh Palace",
            "Magnetic Hill, Hall of Fame & Indus-Zanskar Sangam",
            "Khardung La Pass to Nubra Valley & Hunder Sand Dunes",
            "Diskit Monastery & Turtuk Heritage Village",
            "Shyok Route Drive to Pangong Tso Lake",
            "Pangong Sunrise & Chang La Pass Return to Leh",
            "Thiksey Monastery, Hemis Monastery & Leh Main Bazaar",
        ],
        "inns": ["Leh Heritage Residency", "Hunder Valley Luxury Camp", "Pangong Lakeside Wooden Cottages"],
    },
    {
        "name": "Darjeeling & Gangtok",
        "slug": "darjeeling-gangtok",
        "state": "West Bengal & Sikkim",
        "tagline": "Kanchenjunga sunrises, heritage toy trains, and glacial mountain lakes.",
        "best_season": "October – December & March – May",
        "base_signature_price": 54000,
        "agencies": [
            ("Kanchenjunga Horizon Tours", "kanchenjunga@agency.in", "+91-98101-17001"),
            ("Teesta Mist Holidays", "teestamist@agency.in", "+91-98101-17002"),
            ("Himalayan ToyTrain Voyages", "toytrain@agency.in", "+91-98101-17003"),
            ("Nathula Alpine Trails", "nathula@agency.in", "+91-98101-17004"),
            ("Rumtek Cloud Retreats", "rumtekcloud@agency.in", "+91-98101-17005"),
        ],
        "spots": [
            "Darjeeling Mall Road & Himalayan Mountaineering Institute",
            "Tiger Hill Sunrise, Batasia Loop & Toy Train Joy Ride",
            "Happy Valley Tea Estate & Darjeeling Ropeway",
            "Scenic Teesta Drive to Gangtok & MG Marg Walk",
            "Tsomgo Glacial Lake & Baba Mandir Excursion",
            "Nathu La Pass Border Overlook & Rumtek Monastery",
            "Tashi Viewpoint, Enchey Monastery & Local Craft Market",
        ],
        "inns": ["Darjeeling Tea Estate Heritage Inn", "Gangtok Ridge Boutique Hotel", "MG Marg Mountain View Lodge"],
    },
    {
        "name": "Andaman Islands",
        "slug": "andaman-islands",
        "state": "Andaman & Nicobar Islands",
        "tagline": "Turquoise coral reefs, powdery white beaches, and island ferries.",
        "best_season": "November – April",
        "base_signature_price": 68000,
        "agencies": [
            ("Swaraj Coral Expeditions", "swarajcoral@agency.in", "+91-98101-18001"),
            ("Radhanagar Reef Holidays", "radhanagar@agency.in", "+91-98101-18002"),
            ("Emerald Archipelago Tours", "emeraldarch@agency.in", "+91-98101-18003"),
            ("Port Blair Island Voyages", "portblair@agency.in", "+91-98101-18004"),
            ("Neil Lagoon Escapes", "neillagoon@agency.in", "+91-98101-18005"),
        ],
        "spots": [
            "Port Blair Cellular Jail & Light and Sound Show",
            "Ross Island Heritage Ruins & North Bay Coral Reef",
            "Cruise to Havelock Island & Radhanagar Beach Sunset",
            "Elephant Beach Snorkeling & Scuba Diving Session",
            "Kalapathar Beach Sunrise & Ferry to Neil Island",
            "Neil Island Bharatpur Beach, Natural Bridge & Laxmanpur Sunset",
            "Chidiya Tapu Sunset Point & Port Blair Souvenir Walk",
        ],
        "inns": ["Port Blair Bay View Inn", "Havelock Reef Beach Resort", "Neil Island Lagoon Cottages"],
    },
    {
        "name": "Rishikesh",
        "slug": "rishikesh",
        "state": "Uttarakhand",
        "tagline": "Himalayan river rapids, forest waterfalls, and sacred Ganga ghats.",
        "best_season": "October – April",
        "base_signature_price": 38000,
        "agencies": [
            ("Ganga Rapids & Yoga Tours", "gangarapids@agency.in", "+91-98101-19001"),
            ("Tapovan Himalayan Retreats", "tapovan@agency.in", "+91-98101-19002"),
            ("Shivpuri Rafting Co.", "shivpuri@agency.in", "+91-98101-19003"),
            ("Garhwal Sacred Trails", "garhwal@agency.in", "+91-98101-19004"),
            ("Triveni Sanctuary Voyages", "triveni@agency.in", "+91-98101-19005"),
        ],
        "spots": [
            "Laxman Jhula, Ram Jhula & Parmarth Niketan Ganga Aarti",
            "Shivpuri to NIM Beach 16km Ganga White-Water Rafting",
            "The Beatles Ashram & Neergarh Waterfall Trek",
            "Kunjapuri Devi Sunrise Trek & Himalayan Panorama",
            "Neelkanth Mahadev Temple & Riverside Forest Trail",
            "Morning Yoga Session, Triveni Ghat & Devprayag Sangam Drive",
            "Tapovan Organic Cafes & Ganga Beach Relaxation",
        ],
        "inns": ["Tapovan Riverside Retreat", "Shivpuri Ganga Luxury Camp", "Swargashram Wellness Inn"],
    },
    {
        "name": "Varanasi",
        "slug": "varanasi",
        "state": "Uttar Pradesh",
        "tagline": "Timeless riverside ghats, sacred evening aarti, and ancient Sarnath.",
        "best_season": "October – March",
        "base_signature_price": 42000,
        "agencies": [
            ("Kashi Ghats Heritage Tours", "kashighats@agency.in", "+91-98101-20001"),
            ("Dashashwamedh Cultural Co.", "dashashwamedh@agency.in", "+91-98101-20002"),
            ("Sarnath Spiritual Voyages", "sarnath@agency.in", "+91-98101-20003"),
            ("Banaras Silk & Soul Trips", "banarassilk@agency.in", "+91-98101-20004"),
            ("Ganga Aarti Expeditions", "gangaaarti@agency.in", "+91-98101-20005"),
        ],
        "spots": [
            "Assi Ghat Arrival & Dashashwamedh Evening Ganga Aarti",
            "Sunrise Boat Ride Across 84 Ghats & Kashi Vishwanath Corridor",
            "Old City Heritage Alleyways & Banarasi Culinary Walk",
            "Sarnath Dhamek Stupa, Ashoka Pillar & Archaeological Museum",
            "Ramnagar Fort, Tulsi Manas Temple & Banarasi Silk Weavers Quarter",
            "BHU Vishwanath Temple, Bharat Kala Bhavan & Classical Music Evening",
            "Subah-e-Banaras Morning Chants & Farewell Ghat Cruise",
        ],
        "inns": ["Assi Ghat Heritage Inn", "Kashi Riverfront Haveli", "Cantonment Boutique Residency"],
    },
]


def build_itinerary(spots: list[str], inns: list[str], days: int, food_options: str) -> list[dict]:
    meal_label = (
        "Pure Veg Breakfast & Dinner"
        if food_options == "VEG"
        else "Non-Veg Regional Breakfast & Dinner"
        if food_options == "NON_VEG"
        else "Veg / Non-Veg Choice Breakfast & Dinner"
    )
    itinerary = []
    for idx in range(days):
        spot = spots[idx % len(spots)]
        inn = inns[idx % len(inns)] if idx < days - 1 else "Departure Transfer (No Night Stay)"
        itinerary.append(
            {
                "day": idx + 1,
                "title": f"Day {idx + 1}: {spot.split('&')[0].strip()}",
                "places_visited": [p.strip() for p in spot.split("&")],
                "inn_name": inn,
                "meals": "Breakfast Only" if idx == days - 1 else meal_label,
            }
        )
    return itinerary
