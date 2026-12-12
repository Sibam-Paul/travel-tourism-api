from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils.text import slugify

from apps.catalog.models import Agency, Destination, TourPackage

User = get_user_model()


def build_itinerary(stops: list[tuple[str, list[str], str, str]]) -> list[dict]:
    return [
        {
            "day": idx,
            "title": title,
            "places_visited": places,
            "inn_name": inn,
            "meals": meals,
        }
        for idx, (title, places, inn, meals) in enumerate(stops, start=1)
    ]


CATALOG_SEED = [
    {
        "destination": {
            "name": "Kashmir",
            "slug": "kashmir",
            "slug_aliases": ["jammu-kashmir"],
            "state": "Jammu & Kashmir",
            "tagline": "Snow-draped valleys, shikara mornings, and alpine meadows.",
            "description": "High-altitude valleys spanning Srinagar lakes, Gulmarg ski slopes, Pahalgam pine rivers, and remote Gurez passes.",
            "best_season": "December - March & May - August",
            "image_key": "kashmir",
        },
        "plans": [
            {
                "agency_name": "Chinar Trails Kashmir",
                "email": "chinar-kashmir@agency.in",
                "phone": "+91 94190 11201",
                "years_operating": 9,
                "rating": Decimal("4.4"),
                "title": "Dal Lake & Gulmarg Snow Circuit",
                "days": 5,
                "base_price": Decimal("43500"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["October", "November", "December", "January", "February", "March"],
                "inns_summary": "Dal Lake Heritage Houseboat • Gulmarg Pine Crest Lodge • Srinagar Boulevard Residency",
                "highlights": [
                    "Private sunrise shikara ride through Dal Lake floating vegetable markets",
                    "Mughal Gardens trail covering Nishat Bagh, Shalimar Bagh, and Pari Mahal",
                    "Gulmarg Gondola Phase 1 & 2 cable car ascent to Apharwat Ridge",
                    "Tangmarg winter cedar forest walk with Kahwa tasting",
                ],
                "itinerary": [
                    ("Srinagar Arrival & Floating Markets", ["Dal Lake", "Nehru Park", "Char Chinar"], "Dal Lake Heritage Houseboat", "Welcome Kahwa & Veg Dinner"),
                    ("Mughal Gardens & Old City Craft", ["Nishat Bagh", "Shalimar Bagh", "Chashme Shahi", "Pari Mahal"], "Dal Lake Heritage Houseboat", "Breakfast & Veg Dinner"),
                    ("Srinagar to Gulmarg Snow Bowl", ["Tangmarg", "Gulmarg Meadow", "St. Mary's Church"], "Gulmarg Pine Crest Lodge", "Breakfast & Veg Dinner"),
                    ("Apharwat Peak Gondola Day", ["Gulmarg Gondola Phase 1 & 2", "Apharwat Snow Point", "Maharani Temple"], "Srinagar Boulevard Residency", "Breakfast & Veg Dinner"),
                    ("Srinagar Artisans & Departure", ["Pampore Saffron Fields", "Lal Chowk Craft Emporium"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Gurez & Sonamarg Overland",
                "email": "gurez-overland@agency.in",
                "phone": "+91 94190 22408",
                "years_operating": 7,
                "rating": Decimal("4.7"),
                "title": "Sonamarg, Gurez Valley & Doodhpathri Expedition",
                "days": 6,
                "base_price": Decimal("54000"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1800"),
                "months": ["May", "June", "July", "August", "September", "October"],
                "inns_summary": "Sonamarg Glacier Camp • Dawar Kishanganga Wooden Cottages • Nigeen Cove Boutique Stay",
                "highlights": [
                    "Thajiwas Glacier pony and foot trail along Sindh River",
                    "High-altitude 4x4 crossing over Razdan Pass (11,672 ft) into Gurez",
                    "Habba Khatoon Peak sunrise and Tulail Valley log-cabin villages",
                    "Doodhpathri alpine pasture picnic by Shaliganga stream",
                ],
                "itinerary": [
                    ("Srinagar to Sonamarg Alpine Drive", ["Sindh Valley", "Sonamarg Meadow", "Zero Point Road"], "Sonamarg Glacier Camp", "Dinner"),
                    ("Thajiwas Glacier & Baltal Trail", ["Thajiwas Glacier", "Nilagrad River"], "Sonamarg Glacier Camp", "Breakfast & Dinner"),
                    ("Razdan Pass Crossing to Gurez", ["Bandipora", "Wular Lake Viewpoint", "Razdan Pass", "Dawar"], "Dawar Kishanganga Wooden Cottages", "Breakfast & Wazwan Dinner"),
                    ("Tulail Valley & Habba Khatoon", ["Habba Khatoon Spring", "Chakwali", "Sheikhpora Village"], "Dawar Kishanganga Wooden Cottages", "Breakfast & Dinner"),
                    ("Return to Nigeen & Doodhpathri", ["Doodhpathri Meadows", "Shaliganga Stream"], "Nigeen Cove Boutique Stay", "Breakfast & Dinner"),
                    ("Nigeen Morning & Departure", ["Hazratbal Shrine", "Srinagar Airport Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Lidder & Yusmarg Retreats",
                "email": "lidder-retreats@agency.in",
                "phone": "+91 94190 33915",
                "years_operating": 11,
                "rating": Decimal("4.6"),
                "title": "Pahalgam, Aharbal Falls & Yusmarg Slow Valley",
                "days": 7,
                "base_price": Decimal("62500"),
                "food_options": "NON_VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["April", "May", "June", "September", "October", "November", "December"],
                "inns_summary": "Nigeen Lake Luxury Suite Boat • Pahalgam Lidder Chalets • Yusmarg Pinewood Cabins",
                "highlights": [
                    "Quiet Nigeen Lake heritage houseboat away from main tourist bustle",
                    "Aru Valley, Betaab Valley, and Chandanwari glacial river drives",
                    "Aharbal Niagara Waterfall gorge walk in South Kashmir",
                    "Yusmarg meadows and Nilnag forest lake trail",
                ],
                "itinerary": [
                    ("Quiet Arrival on Nigeen Lake", ["Nigeen Lake", "Hari Parbat Overlook"], "Nigeen Lake Luxury Suite Boat", "Traditional Wazwan Dinner"),
                    ("Drive to Pahalgam via Avantipora", ["Avantipora Temple Ruins", "Apple Orchards", "Lidder Riverfront"], "Pahalgam Lidder Chalets", "Breakfast & Dinner"),
                    ("Aru, Betaab & Chandanwari Circuit", ["Aru Valley", "Betaab Valley", "Chandanwari"], "Pahalgam Lidder Chalets", "Breakfast & Dinner"),
                    ("Baisaran Meadow & Pine Trail", ["Baisaran Valley", "Pahalgam Club Park"], "Pahalgam Lidder Chalets", "Breakfast & Dinner"),
                    ("Aharbal Waterfall Excursion", ["Aharbal Gorge", "Kungwattan Viewpoint"], "Yusmarg Pinewood Cabins", "Breakfast & Dinner"),
                    ("Yusmarg Meadows & Nilnag Lake", ["Nilnag Forest Lake", "Charar-i-Sharief", "Doodh Ganga"], "Nigeen Lake Luxury Suite Boat", "Breakfast & Farewell Dinner"),
                    ("Srinagar Departure", ["Old City Walnut Wood Carvers", "Airport Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Chinar Trails Kashmir",
                "email": "chinar-kashmir@agency.in",
                "phone": "+91 94190 11201",
                "years_operating": 9,
                "rating": Decimal("4.4"),
                "title": "Summer Tulip, Lolab & Alpine Meadows Escape",
                "days": 6,
                "base_price": Decimal("49000"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["May", "June", "July", "August"],
                "inns_summary": "Nigeen Boutique Garden Villa • Kupwara Lolab Eco-Cabins • Pahalgam Riverside Inn",
                "highlights": [
                    "Shikara lotus-bloom morning across quiet Nigeen channels",
                    "Offbeat Lolab Valley walnut groves and Bangus alpine meadows",
                    "Pahalgam Betaab Valley river picnic and Baisaran meadow trail",
                    "Guided Kashmiri walnut-wood and papier-mache artisan visit",
                ],
                "itinerary": [
                    ("Srinagar Summer Arrival & Nigeen", ["Nigeen Lake", "Chashme Shahi"], "Nigeen Boutique Garden Villa", "Welcome Kahwa & Veg Dinner"),
                    ("Drive North to Lolab Valley", ["Wular Lake Overlook", "Lolab Walnut Groves"], "Kupwara Lolab Eco-Cabins", "Breakfast & Veg Dinner"),
                    ("Bangus Meadow Day Excursion", ["Bangus Valley", "Reshwari Forest Stream"], "Kupwara Lolab Eco-Cabins", "Breakfast & Veg Dinner"),
                    ("Transfer to Pahalgam Pine Valley", ["Saffron Fields", "Lidder Riverfront"], "Pahalgam Riverside Inn", "Breakfast & Veg Dinner"),
                    ("Betaab Valley & Baisaran Trail", ["Betaab Valley", "Baisaran Meadow", "Aru Road"], "Nigeen Boutique Garden Villa", "Breakfast & Farewell Dinner"),
                    ("Srinagar Craft Walk & Departure", ["Old City Artisans", "Airport Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Gulmarg Snowline Tours",
                "email": "gulmarg@agency.in",
                "phone": "+91-98101-11003",
                "years_operating": 10,
                "rating": Decimal("4.8"),
                "title": "Gulmarg Ski Slopes, Drung Icefall & Sinthan Pass",
                "days": 5,
                "base_price": Decimal("47500"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1600"),
                "months": ["December", "January", "February", "March", "April"],
                "inns_summary": "Gulmarg Highlands Ski Chalet • Tangmarg Alpine Lodge • Daksum Forest Retreat",
                "highlights": [
                    "Beginner ski & sledge session on Gulmarg Phase-1 Kongdori snow bowls",
                    "Frozen Drung Waterfall & alpine pine trail near Tangmarg",
                    "Kokernag botanical springs and Sinthan Top snow-corridor drive",
                    "Evening Kashmiri Wazwan tasting with heated chalet stay",
                ],
                "itinerary": [
                    ("Srinagar Arrival to Tangmarg", ["Airport Pickup", "Tangmarg Pine Market"], "Tangmarg Alpine Lodge", "Welcome Kahwa & Dinner"),
                    ("Gulmarg Snow Slopes & Kongdori", ["Gulmarg Gondola Phase 1", "Kongdori Ski Bowl", "St. Mary's Church"], "Gulmarg Highlands Ski Chalet", "Breakfast & Dinner"),
                    ("Drung Frozen Waterfall & Meadow Walk", ["Drung Waterfall", "Baba Reshi Shrine", "Strawberry Valley"], "Gulmarg Highlands Ski Chalet", "Breakfast & Dinner"),
                    ("Kokernag Springs & Sinthan Pass", ["Achabal Garden", "Kokernag Springs", "Sinthan Top Viewpoint"], "Daksum Forest Retreat", "Breakfast & Wazwan Dinner"),
                    ("Return to Srinagar & Departure", ["Pampore Saffron Stop", "Srinagar Airport Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
    {
        "destination": {
            "name": "Goa",
            "slug": "goa",
            "slug_aliases": ["north-south-goa"],
            "state": "Goa",
            "tagline": "Portuguese heritage quarters, spice farms, and quiet Arabian Sea coves.",
            "description": "Coastal heritage spanning Panjim Latin quarters, South Goa palm coves, Western Ghats spice estates, and island estuaries.",
            "best_season": "November - March",
            "image_key": "goa",
        },
        "plans": [
            {
                "agency_name": "Fontainhas Heritage Walks",
                "email": "fontainhas-goa@agency.in",
                "phone": "+91 83224 10811",
                "years_operating": 8,
                "rating": Decimal("4.6"),
                "title": "Old Goa, Panjim & Divar Island Cultural Trail",
                "days": 5,
                "base_price": Decimal("26500"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1200"),
                "months": ["October", "November", "December", "January", "February", "March"],
                "inns_summary": "Fontainhas Portuguese Mansion • Mandovi Riverfront Boutique Villa",
                "highlights": [
                    "Guided evening architecture walk through Fontainhas Latin Quarter",
                    "Ferry crossing and cycling tour across quiet Divar Island villages",
                    "UNESCO churches of Old Goa and Reis Magos Fort",
                    "Ponda organic spice plantation lunch with Goan culinary session",
                ],
                "itinerary": [
                    ("Panjim Arrival & Fontainhas Walk", ["Fontainhas", "Sao Tome", "Altinho Hill"], "Fontainhas Portuguese Mansion", "Goan Welcome Dinner"),
                    ("Old Goa & Divar Island Ferry", ["Basilica of Bom Jesus", "Se Cathedral", "Divar Island"], "Fontainhas Portuguese Mansion", "Breakfast & Dinner"),
                    ("Ponda Spice Estate & Mangueshi", ["Savoi Spice Plantation", "Mangueshi Temple"], "Mandovi Riverfront Boutique Villa", "Breakfast & Plantation Lunch"),
                    ("Reis Magos & Aguada Coastline", ["Reis Magos Fort", "Sinquerim Ramparts", "Mandovi Sunset Cruise"], "Mandovi Riverfront Boutique Villa", "Breakfast & Dinner"),
                    ("Panjim Market & Departure", ["Mapusa Artisan Market", "Airport Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Canacona Quiet Coast",
                "email": "canacona-coast@agency.in",
                "phone": "+91 83226 44902",
                "years_operating": 6,
                "rating": Decimal("4.5"),
                "title": "South Goa Palolem, Agonda & Netravali Retreat",
                "days": 6,
                "base_price": Decimal("31000"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["November", "December", "January", "February", "March", "April"],
                "inns_summary": "Agonda Palm Cove Cottages • Palolem Eco-Huts • Netravali Forest Retreat",
                "highlights": [
                    "Unhurried beach stays along South Goa's turtle-nesting Agonda shoreline",
                    "Morning kayak through Talpona backwaters and Butterfly Beach boat cove",
                    "Cabo de Rama clifftop fort and Cola freshwater lagoon",
                    "Guided nature trail inside Netravali Wildlife Sanctuary",
                ],
                "itinerary": [
                    ("South Goa Arrival at Agonda", ["Agonda Beach", "Sunset Ridge"], "Agonda Palm Cove Cottages", "Sattvic Coastal Dinner"),
                    ("Cabo de Rama & Cola Lagoon", ["Cabo de Rama Fort", "Cola Beach Lagoon"], "Agonda Palm Cove Cottages", "Breakfast & Dinner"),
                    ("Palolem Bay & Butterfly Cove", ["Palolem Beach", "Butterfly Beach Boat Ride", "Honeymoon Cove"], "Palolem Eco-Huts", "Breakfast & Dinner"),
                    ("Talpona Kayak & Galgibaga", ["Talpona River Mangroves", "Galgibaga Shoreline"], "Palolem Eco-Huts", "Breakfast & Dinner"),
                    ("Netravali Sanctuary & Bubble Lake", ["Netravali Sanctuary", "Savari Waterfall", "Budbudyachi Tali"], "Netravali Forest Retreat", "Breakfast & Farm Dinner"),
                    ("Canacona Morning & Departure", ["Margao Heritage Square", "Airport Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Konkan Surf & Backwaters",
                "email": "konkan-surf@agency.in",
                "phone": "+91 83222 88519",
                "years_operating": 5,
                "rating": Decimal("4.4"),
                "title": "Morjim Surf, Chorao Mangroves & Dudhsagar Expedition",
                "days": 7,
                "base_price": Decimal("39500"),
                "food_options": "NON_VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["October", "November", "December", "January", "February"],
                "inns_summary": "Ashwem Surf Villa • Chorao Island Riverside Homestay • Mollem Forest Lodge",
                "highlights": [
                    "Two beginner-friendly morning surf coaching sessions at Ashwem Beach",
                    "Dawn birding canoe through Dr. Salim Ali Sanctuary on Chorao Island",
                    "4x4 jungle track safari to Dudhsagar Waterfall inside Bhagwan Mahavir Park",
                    "Chapora River sunset paddle and Arambol sweet-water lake walk",
                ],
                "itinerary": [
                    ("North Coast Arrival & Ashwem", ["Ashwem Beach", "Morjim Estuary"], "Ashwem Surf Villa", "Seafood Coastal Dinner"),
                    ("Morning Surf Session & Arambol", ["Ashwem Surf Break", "Arambol Sweet Lake", "Querim Beach"], "Ashwem Surf Villa", "Breakfast & Dinner"),
                    ("Second Surf Lesson & Chapora", ["Ashwem Reef", "Chapora Fort", "Siolim Backwaters"], "Ashwem Surf Villa", "Breakfast & Dinner"),
                    ("Chorao Island Mangrove Sanctuary", ["Dr. Salim Ali Bird Sanctuary", "Chorao Ferry Trails"], "Chorao Island Riverside Homestay", "Breakfast & Konkan Dinner"),
                    ("Drive Inland to Mollem Forest", ["Tambdi Surla 12th-Century Temple", "Mollem Buffer Zone"], "Mollem Forest Lodge", "Breakfast & Dinner"),
                    ("Dudhsagar Falls 4x4 Safari", ["Bhagwan Mahavir Sanctuary", "Dudhsagar Waterfall Pool"], "Mollem Forest Lodge", "Breakfast & Farewell BBQ"),
                    ("Return to Panjim & Departure", ["Dona Paula Overlook", "Airport Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Mandovi Coast Getaways",
                "email": "mandovicoast@agency.in",
                "phone": "+91-98101-12002",
                "years_operating": 8,
                "rating": Decimal("4.6"),
                "title": "Chorao Mangroves, Dudhsagar Falls & Spice Estate Trail",
                "days": 5,
                "base_price": Decimal("28500"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1200"),
                "months": ["October", "November", "December", "January", "February", "March"],
                "inns_summary": "Mandovi Riverfront Boutique Hotel • Mollem Jungle Eco-Villas • Dona Paula Bay Inn",
                "highlights": [
                    "Early-morning canoe safari inside Chorao's Salim Ali Bird Sanctuary",
                    "4x4 forest jeep expedition to Dudhsagar Waterfalls & Bhagwan Mahavir reserve",
                    "12th-century Tambdi Surla basalt temple and Ponda organic spice lunch",
                    "Sunset Mandovi river cruise and Aguada coastal lighthouse walk",
                ],
                "itinerary": [
                    ("Panaji Arrival & Mandovi Sunset Cruise", ["Miramar Promenade", "Mandovi River Cruise"], "Mandovi Riverfront Boutique Hotel", "Goan Welcome Dinner"),
                    ("Chorao Island Mangroves & Aguada", ["Salim Ali Bird Sanctuary", "Fort Aguada Lighthouse", "Reis Magos Fort"], "Mandovi Riverfront Boutique Hotel", "Breakfast & Dinner"),
                    ("Mollem Forest & Dudhsagar Jeep Safari", ["Bhagwan Mahavir Sanctuary", "Dudhsagar Waterfalls", "Devil's Canyon"], "Mollem Jungle Eco-Villas", "Breakfast & Forest Dinner"),
                    ("Tambdi Surla Temple & Ponda Spice Farm", ["Tambdi Surla Mahadev Temple", "Sahakari Spice Plantation", "Dona Paula Jetty"], "Dona Paula Bay Inn", "Breakfast, Spice Lunch & Dinner"),
                    ("Coastal Leisure & Airport Departure", ["Bambolim Cove Morning", "Airport Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Fontainhas Heritage Walks",
                "email": "fontainhas-goa@agency.in",
                "phone": "+91 83224 10811",
                "years_operating": 8,
                "rating": Decimal("4.6"),
                "title": "Monsoon Hinterland, Chorla Ghats & Waterfall Estates",
                "days": 5,
                "base_price": Decimal("24000"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1100"),
                "months": ["June", "July", "August", "September"],
                "inns_summary": "Chorla Mist Valley Eco-Lodge • Quepem Heritage Casa • Panjim Monsoon Residency",
                "highlights": [
                    "Rain-drenched Western Ghats forest trails and Twin Vajra Waterfalls in Chorla",
                    "Guided ancestral Indo-Portuguese mansion tour at Palacio do Deao in Quepem",
                    "Seasonal monsoon foraging walk and Saraswat rain-day kitchen lunch",
                    "Quiet misty ferry ride across Cumbarjua backwater canals",
                ],
                "itinerary": [
                    ("Panjim Arrival & Monsoon Riverwalk", ["Campal Promenade", "Fontainhas Rain Cafes"], "Panjim Monsoon Residency", "Warm Goan Caldo & Dinner"),
                    ("Ascend to Chorla Ghats Rainforest", ["Anjunem Dam Overlook", "Chorla Forest Trail"], "Chorla Mist Valley Eco-Lodge", "Breakfast & Dinner"),
                    ("Vajra Waterfalls & Nocturnal Frog Walk", ["Twin Vajra Falls", "Guided Amphibian Trail"], "Chorla Mist Valley Eco-Lodge", "Breakfast & Forest Dinner"),
                    ("Quepem Heritage Mansion & Rivona", ["Palacio do Deao", "Rivona Laterite Caves", "Salaulim Dam"], "Quepem Heritage Casa", "Breakfast, Mansion Lunch & Dinner"),
                    ("Cumbarjua Canal & Airport Drop", ["Cumbarjua Backwater Ferry", "Dabolim / Mopa Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
    {
        "destination": {
            "name": "Manali",
            "slug": "manali",
            "slug_aliases": ["manali-himachal"],
            "state": "Himachal Pradesh",
            "tagline": "Deodar mountain valleys, glacial passes, and riverside timber villages.",
            "description": "Kullu and Lahaul alpine corridors linking Old Manali cedar trails, Solang snow slopes, Sissu waterfalls, and Tirthan rivers.",
            "best_season": "March - June & December - February",
            "image_key": "manali",
        },
        "plans": [
            {
                "agency_name": "Beas Ridge Expeditions",
                "email": "beas-ridge@agency.in",
                "phone": "+91 98160 41102",
                "years_operating": 10,
                "rating": Decimal("4.5"),
                "title": "Old Manali, Solang Valley & Atal Tunnel Escape",
                "days": 5,
                "base_price": Decimal("24500"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["December", "January", "February", "March", "April", "May", "June"],
                "inns_summary": "Old Manali Cedar Loft • Solang Valley Alpine Chalet",
                "highlights": [
                    "Hadimba Devi cedar sanctuary and Old Manali Manu Temple heritage walk",
                    "Full day of snow activities and ropeway views at Solang Valley",
                    "Drive through the 9 km Atal Tunnel into North Portal snowfields",
                    "Jogini Waterfall trail and Vashisht natural hot-spring village",
                ],
                "itinerary": [
                    ("Manali Arrival & Cedar Trail", ["Hadimba Devi Temple", "Van Vihar", "Old Manali Bridge"], "Old Manali Cedar Loft", "Veg Himachali Dinner"),
                    ("Vashisht Springs & Jogini Falls", ["Vashisht Hot Springs", "Jogini Waterfall Hike"], "Old Manali Cedar Loft", "Breakfast & Dinner"),
                    ("Solang Valley Alpine Day", ["Solang Ropeway", "Anjani Mahadev Trail"], "Solang Valley Alpine Chalet", "Breakfast & Dinner"),
                    ("Atal Tunnel & Sissu Excursion", ["Atal Tunnel", "Sissu Lake", "Koksar Snow Viewpoint"], "Solang Valley Alpine Chalet", "Breakfast & Dinner"),
                    ("Mall Road & Departure", ["Tibetan Monastery", "Bhuntar / Volvo Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Lahaul & Sissu Overland",
                "email": "lahaul-overland@agency.in",
                "phone": "+91 98160 55218",
                "years_operating": 7,
                "rating": Decimal("4.7"),
                "title": "Sissu Waterfall, Jispa & Baralacha High-Pass",
                "days": 6,
                "base_price": Decimal("33500"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1400"),
                "months": ["May", "June", "July", "August", "September", "October"],
                "inns_summary": "Sissu Lakeview Timber Lodge • Jispa Bhaga River Camp • Naggar Castle Heritage Inn",
                "highlights": [
                    "Overnight immersion across the Pir Panjal range in Lahaul Valley",
                    "Keylong Kardang Monastery and Bhaga riverside glamping at Jispa",
                    "High-pass drive past Deepak Tal and Suraj Tal up to Baralacha La (16,040 ft)",
                    "Final night in historic Naggar overlooking Kullu orchards",
                ],
                "itinerary": [
                    ("Manali to Sissu Across Atal Tunnel", ["Atal Tunnel", "Sissu Waterfall", "Gondhla Fort"], "Sissu Lakeview Timber Lodge", "Dinner"),
                    ("Sissu to Keylong & Jispa", ["Tandi Confluence", "Kardang Monastery", "Jispa Riverbank"], "Jispa Bhaga River Camp", "Breakfast & Dinner"),
                    ("Baralacha La & Glacial Lakes", ["Deepak Tal", "Zing Zing Bar", "Suraj Tal", "Baralacha La"], "Jispa Bhaga River Camp", "Breakfast & Bonfire Dinner"),
                    ("Triloknath & Udaipur Valley Loop", ["Triloknath Temple", "Mrikula Devi Temple"], "Sissu Lakeview Timber Lodge", "Breakfast & Dinner"),
                    ("Return South to Naggar Heritage", ["Naggar Castle", "Nicholas Roerich Art Gallery"], "Naggar Castle Heritage Inn", "Breakfast & Siddu Dinner"),
                    ("Kullu Valley Departure", ["Jana Waterfall Drive", "Departure Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Tirthan & Sethan Slow Stays",
                "email": "tirthan-sethan@agency.in",
                "phone": "+91 98160 66390",
                "years_operating": 6,
                "rating": Decimal("4.8"),
                "title": "Sethan Village, Naggar Orchards & Tirthan River",
                "days": 7,
                "base_price": Decimal("41000"),
                "food_options": "NON_VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["March", "April", "May", "September", "October", "November"],
                "inns_summary": "Sethan Boutique Mudhouse • Naggar Orchard Villa • Tirthan Trout Riverside Cabins",
                "highlights": [
                    "Stay in Buddhist hamlet Sethan perched above Hampta forest curves",
                    "Guided forest hike toward Chhika meadows with mountain lunch",
                    "Two tranquil nights beside Tirthan River near Great Himalayan National Park",
                    "Jalori Pass ridge walk to Serolsar Alpine Lake",
                ],
                "itinerary": [
                    ("Ascend to Sethan Mountain Hamlet", ["Prini Switchbacks", "Sethan Dhauladhar Viewpoint"], "Sethan Boutique Mudhouse", "Tibetan Dinner"),
                    ("Hampta Forest Trail Day Hike", ["Jobra Pine Forest", "Chhika Meadow"], "Sethan Boutique Mudhouse", "Breakfast & Dinner"),
                    ("Naggar Art & Orchard Walk", ["Naggar Castle", "Tripura Sundari Temple", "Apple Orchards"], "Naggar Orchard Villa", "Breakfast & Dinner"),
                    ("Scenic Drive to Tirthan Valley", ["Aut Tunnel", "Larji Gorge", "Gushaini Riverbank"], "Tirthan Trout Riverside Cabins", "Breakfast & Trout Dinner"),
                    ("Great Himalayan National Park Gate Walk", ["GHNP Eco-Zone", "Rolla Trail Start", "Chhoie Waterfall"], "Tirthan Trout Riverside Cabins", "Breakfast & Dinner"),
                    ("Jalori Pass & Serolsar Lake", ["Jalori Pass", "Serolsar Lake Forest Hike", "Shoja Village"], "Tirthan Trout Riverside Cabins", "Breakfast & Farewell Dinner"),
                    ("Riverside Morning & Departure", ["Tirthan Valley Exit", "Bhuntar Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
    {
        "destination": {
            "name": "Jaipur & Udaipur",
            "slug": "jaipur-udaipur",
            "slug_aliases": ["rajasthan", "jaipur", "udaipur"],
            "state": "Rajasthan",
            "tagline": "Hilltop sandstone citadels, marble lakes, and desert craft traditions.",
            "description": "Royal Rajputana circuits pairing Jaipur forts and stepwells with Kumbhalgarh ramparts, Jawai leopard hills, and Udaipur lakes.",
            "best_season": "October - March",
            "image_key": "jaipur-udaipur",
        },
        "plans": [
            {
                "agency_name": "Aravalli Haveli Trails",
                "email": "aravalli-haveli@agency.in",
                "phone": "+91 98290 12004",
                "years_operating": 12,
                "rating": Decimal("4.6"),
                "title": "Pink City Forts, Stepwells & Lake Pichola",
                "days": 5,
                "base_price": Decimal("34000"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["October", "November", "December", "January", "February", "March"],
                "inns_summary": "Bani Park Heritage Haveli • Lake Pichola Courtyard Suites",
                "highlights": [
                    "Early-morning Amber Fort & Panna Meena ka Kund stepwell exploration",
                    "City Palace, Jantar Mantar observatory, and Hawa Mahal facade tour",
                    "Chittorgarh Fort en-route heritage stop between Jaipur and Udaipur",
                    "Sunset boat cruise past Jag Mandir on Lake Pichola",
                ],
                "itinerary": [
                    ("Jaipur Arrival & Old Bazaar Walk", ["Hawa Mahal", "Bapu Bazaar", "Albert Hall"], "Bani Park Heritage Haveli", "Rajasthani Thali Dinner"),
                    ("Amber Fort & Pink City Landmarks", ["Amber Fort", "Panna Meena Kund", "City Palace", "Jantar Mantar"], "Bani Park Heritage Haveli", "Breakfast & Dinner"),
                    ("Jaipur to Udaipur via Chittorgarh", ["Chittorgarh Vijay Stambh", "Padmini Palace"], "Lake Pichola Courtyard Suites", "Breakfast & Dinner"),
                    ("Udaipur Palaces & Pichola Cruise", ["Udaipur City Palace", "Jagdish Temple", "Bagore Ki Haveli", "Lake Pichola"], "Lake Pichola Courtyard Suites", "Breakfast & Dinner"),
                    ("Saheliyon Ki Bari & Departure", ["Saheliyon Ki Bari", "Fateh Sagar Drive", "Airport Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Mewar Craft & Kumbhalgarh",
                "email": "mewar-craft@agency.in",
                "phone": "+91 98290 23190",
                "years_operating": 8,
                "rating": Decimal("4.5"),
                "title": "Jaipur Artisans, Pushkar & Kumbhalgarh Circuit",
                "days": 6,
                "base_price": Decimal("44500"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1600"),
                "months": ["October", "November", "December", "January", "February", "March"],
                "inns_summary": "Johari Restoration Inn • Pushkar Rose Garden Camp • Kumbhalgarh Ridge Resort",
                "highlights": [
                    "Hands-on Bagru natural indigo block-printing workshop with master artisans",
                    "Pushkar Lake ghats and Savitri hilltop sunset ropeway",
                    "Walk along Kumbhalgarh's 36 km fortress wall and Ranakpur marble pillars",
                    "Udaipur Shilpgram craft village and Monsoon Palace ridge sunset",
                ],
                "itinerary": [
                    ("Jaipur Arrival & Block-Print Studio", ["Bagru Craft Village", "Nahargarh Fort Sunset"], "Johari Restoration Inn", "Dinner"),
                    ("Jaipur Craft Lanes to Pushkar", ["Anokhi Museum", "Pushkar Lake", "Brahma Temple"], "Pushkar Rose Garden Camp", "Breakfast & Camp Dinner"),
                    ("Pushkar to Kumbhalgarh Hills", ["Savitri Ridge", "Aravalli Scenic Highway"], "Kumbhalgarh Ridge Resort", "Breakfast & Dinner"),
                    ("Kumbhalgarh Fort & Ranakpur", ["Kumbhalgarh Fort Wall", "Ranakpur Jain Temple"], "Kumbhalgarh Ridge Resort", "Breakfast & Dinner"),
                    ("Udaipur Craft & Monsoon Palace", ["Shilpgram", "Sajjangarh Monsoon Palace", "Ambrai Ghat"], "Lakefront Heritage Inn", "Breakfast & Dinner"),
                    ("Udaipur Departure", ["Hathi Pol Miniature Art Lanes", "Airport Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Rajputana Leopard & Lakes",
                "email": "rajputana-safari@agency.in",
                "phone": "+91 98290 34512",
                "years_operating": 9,
                "rating": Decimal("4.8"),
                "title": "Jhalana Safari, Jawai Leopard Hills & Udaipur Palaces",
                "days": 7,
                "base_price": Decimal("58000"),
                "food_options": "NON_VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["November", "December", "January", "February", "March", "April"],
                "inns_summary": "Amer Hills Boutique Villa • Jawai Granite Boulder Camp • Fateh Sagar Lakefront Manor",
                "highlights": [
                    "Open-gypsy dawn leopard tracking inside Jaipur's Jhalana Reserve",
                    "Two wildlife drives across Jawai's prehistoric granite hills and Rabari villages",
                    "Badi Lake Bahubali Hill sunrise trek outside Udaipur",
                    "Private lakeside royal Mewari culinary tasting dinner",
                ],
                "itinerary": [
                    ("Jaipur Arrival & Jaigarh Cannon Fort", ["Jaigarh Fort", "Jal Mahal Promenade"], "Amer Hills Boutique Villa", "Laal Maas & Mewari Dinner"),
                    ("Jhalana Leopard Reserve & Old City", ["Jhalana Morning Safari", "Galtaji Monkey Temple"], "Amer Hills Boutique Villa", "Breakfast & Dinner"),
                    ("Drive Southwest to Jawai Hills", ["Pali Countryside", "Jawai Bandh Crocodile Reservoir"], "Jawai Granite Boulder Camp", "Breakfast & Bush Dinner"),
                    ("Jawai Granite Leopard Safaris", ["Morning Leopard Drive", "Rabari Shepherd Walk", "Evening Rock Drive"], "Jawai Granite Boulder Camp", "All Meals"),
                    ("Jawai to Udaipur via Ranakpur", ["Ranakpur Forest Pass", "Fateh Sagar Promenade"], "Fateh Sagar Lakefront Manor", "Breakfast & Dinner"),
                    ("Bahubali Hill & Udaipur Old Town", ["Badi Lake Sunrise", "City Palace", "Pichola Sunset Boat"], "Fateh Sagar Lakefront Manor", "Breakfast & Royal Dinner"),
                    ("Udaipur Departure", ["Vintage Car Museum", "Airport Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
    {
        "destination": {
            "name": "Kerala",
            "slug": "kerala",
            "slug_aliases": ["kerala-backwaters"],
            "state": "Kerala",
            "tagline": "Emerald tea slopes, palm-lined backwaters, and Malabar coastal cliffs.",
            "description": "Western Ghats mist plantations, spice wildlife reserves, Alleppey houseboat canals, and Arabian Sea cliff beaches.",
            "best_season": "September - March",
            "image_key": "kerala",
        },
        "plans": [
            {
                "agency_name": "Vembanad Kettlehouse Voyages",
                "email": "vembanad-kerala@agency.in",
                "phone": "+91 98470 11801",
                "years_operating": 11,
                "rating": Decimal("4.6"),
                "title": "Fort Kochi, Munnar Tea Estates & Alleppey Backwaters",
                "days": 5,
                "base_price": Decimal("32500"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["September", "October", "November", "December", "January", "February", "March"],
                "inns_summary": "Fort Kochi Colonial Bungalow • Munnar Mist Plantation Resort • Alleppey Private Kettuvallam",
                "highlights": [
                    "Fort Kochi Chinese fishing nets, Jew Town antiques, and Kathakali show",
                    "Eravikulam National Park Nilgiri tahr trail and Kolukkumalai tea tasting",
                    "Full-day cruise and overnight stay aboard an exclusive Alleppey houseboat",
                    "Authentic banana-leaf Kerala Sadya lunch cooked fresh onboard",
                ],
                "itinerary": [
                    ("Fort Kochi Heritage Arrival", ["Chinese Fishing Nets", "St. Francis Church", "Mattancherry Palace"], "Fort Kochi Colonial Bungalow", "Kerala Veg Dinner"),
                    ("Drive Up to Munnar Tea Hills", ["Cheeyappara Falls", "Lockhart Tea Museum"], "Munnar Mist Plantation Resort", "Breakfast & Dinner"),
                    ("Eravikulam & Top Station Views", ["Eravikulam National Park", "Mattupetty Dam", "Echo Point"], "Munnar Mist Plantation Resort", "Breakfast & Dinner"),
                    ("Alleppey Private Houseboat Cruise", ["Punnamada Canals", "Kuttanad Paddy Fields", "Vembanad Sunset"], "Alleppey Private Kettuvallam", "Breakfast, Sadya Lunch & Dinner"),
                    ("Disembark & Kochi Departure", ["Alleppey Coir Village", "Cochin Airport Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Periyar & Kumarakom Wilds",
                "email": "periyar-wilds@agency.in",
                "phone": "+91 98470 22714",
                "years_operating": 8,
                "rating": Decimal("4.7"),
                "title": "Thekkady Spice Hills, Gavi Forest & Kumarakom Birding",
                "days": 6,
                "base_price": Decimal("42000"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1500"),
                "months": ["October", "November", "December", "January", "February", "March", "April"],
                "inns_summary": "Thekkady Cardamom Estate Cottages • Kumarakom Lagoon Villas • Marari Fisherman Coast Resort",
                "highlights": [
                    "Periyar Tiger Reserve lake boat safari and cardamom estate guided walk",
                    "Full-day eco-jeep expedition into remote Gavi evergreen forests",
                    "Dawn birdwatching trail inside Kumarakom Sanctuary",
                    "Quiet palm-fringed beach finale at Mararikulam",
                ],
                "itinerary": [
                    ("Kochi to Thekkady Cardamom Hills", ["Idukki Spice Drive", "Kalaripayattu Martial Arts Show"], "Thekkady Cardamom Estate Cottages", "Dinner"),
                    ("Periyar Lake Safari & Spice Walk", ["Periyar Lake Boat Safari", "Abraham's Spice Garden"], "Thekkady Cardamom Estate Cottages", "Breakfast & Dinner"),
                    ("Gavi Evergreen Forest Expedition", ["Vandiperiyar", "Gavi Dam", "Sabari Viewpoint"], "Thekkady Cardamom Estate Cottages", "Breakfast, Forest Lunch & Dinner"),
                    ("Descend to Kumarakom Lagoons", ["Vembanad Lake Promenade", "Country Shikara Canal Ride"], "Kumarakom Lagoon Villas", "Breakfast & Dinner"),
                    ("Kumarakom Birding to Marari Beach", ["Kumarakom Bird Sanctuary", "Marari Beach Sunset"], "Marari Fisherman Coast Resort", "Breakfast & Coastal Dinner"),
                    ("Marari Morning & Kochi Drop", ["Village Fishermen Walk", "Cochin Airport Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Malabar Hills & Varkala Cliff",
                "email": "malabar-cliff@agency.in",
                "phone": "+91 98470 33920",
                "years_operating": 7,
                "rating": Decimal("4.5"),
                "title": "Vagamon Meadows, Munroe Canoes & Varkala Cliffs",
                "days": 7,
                "base_price": Decimal("49500"),
                "food_options": "NON_VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["September", "October", "November", "December", "January", "February"],
                "inns_summary": "Vagamon Pine Ridge Homestay • Munroe Island Canal Retreat • Varkala North Cliff Sea Suites",
                "highlights": [
                    "Mist-rolled Vagamon pine forests, Kurisumala hill, and Ulipooni meadows",
                    "Sunrise narrow-canoe glide under mangrove tunnels at Munroe Island",
                    "Jatayu Earth's Center hilltop sculpture park en route south",
                    "Two relaxing nights atop Varkala's red laterite sea cliffs",
                ],
                "itinerary": [
                    ("Kochi to Vagamon Highland Meadows", ["Vagamon Meadows", "Pine Forest Walk"], "Vagamon Pine Ridge Homestay", "Syrian Christian Dinner"),
                    ("Kurisumala & Thangalpara Ridges", ["Kurisumala Ashram", "Thangalpara", "Marmala Waterfall"], "Vagamon Pine Ridge Homestay", "Breakfast & Dinner"),
                    ("Drive to Munroe Island Backwaters", ["Ashtamudi Lake", "Village Coir Weaving"], "Munroe Island Canal Retreat", "Breakfast & Karimeen Dinner"),
                    ("Mangrove Tunnel Sunrise Canoe", ["Munroe Narrow Canals", "Kallada River Confluence"], "Munroe Island Canal Retreat", "Breakfast & Dinner"),
                    ("Jatayu Rock to Varkala Cliffs", ["Jatayu Earth's Center", "Varkala North Cliff"], "Varkala North Cliff Sea Suites", "Breakfast & Seafood Dinner"),
                    ("Kappil Backwater Strip & Black Beach", ["Kappil Beach & Lake", "Edava Shoreline", "Cliff Sunset"], "Varkala North Cliff Sea Suites", "Breakfast & Dinner"),
                    ("Trivandrum Departure", ["Anjengo Dutch Fort", "Trivandrum Airport Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
    {
        "destination": {
            "name": "Leh-Ladakh",
            "slug": "leh-ladakh",
            "slug_aliases": ["ladakh", "leh"],
            "state": "Ladakh",
            "tagline": "Trans-Himalayan passes, cobalt high-altitude lakes, and whitewashed monasteries.",
            "description": "High-altitude desert roads linking Indus Valley gompas, Nubra sand dunes, Pangong Tso, Tso Moriri, and Hanle dark-sky reserve.",
            "best_season": "May - September",
            "image_key": "leh-ladakh",
        },
        "plans": [
            {
                "agency_name": "Indus Monastery Circuit",
                "email": "indus-ladakh@agency.in",
                "phone": "+91 94191 10205",
                "years_operating": 10,
                "rating": Decimal("4.6"),
                "title": "Leh Heritage, Sham Valley & Pangong Tso",
                "days": 5,
                "base_price": Decimal("38500"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["May", "June", "July", "August", "September", "October"],
                "inns_summary": "Leh Changspa Ladakhi Manor • Pangong Spangmik Heated Tents",
                "highlights": [
                    "Proper Day-1 acclimatization with Shanti Stupa and Leh Palace sunset",
                    "Sham Valley monastic trail covering Alchi frescoes and Sangam confluence",
                    "Chang La Pass (17,590 ft) crossing to turquoise Pangong Lake",
                    "Thiksey morning prayer ceremony and Hemis Monastery museum",
                ],
                "itinerary": [
                    ("Leh Acclimatization & Old Town", ["Leh Market", "Leh Palace", "Shanti Stupa"], "Leh Changspa Ladakhi Manor", "Warm Ladakhi Veg Dinner"),
                    ("Sham Valley & Alchi Monasteries", ["Magnetic Hill", "Indus-Zanskar Sangam", "Alchi Monastery", "Likir"], "Leh Changspa Ladakhi Manor", "Breakfast & Dinner"),
                    ("Chang La to Pangong Tso", ["Chang La Pass", "Durbuk", "Pangong Spangmik Shore"], "Pangong Spangmik Heated Tents", "Breakfast & Dinner"),
                    ("Pangong Sunrise & Thiksey Return", ["Pangong Morning Light", "Thiksey Monastery", "Shey Palace"], "Leh Changspa Ladakhi Manor", "Breakfast & Dinner"),
                    ("Leh Airport Departure", ["Early Morning Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Nubra & Turtuk Silk Route",
                "email": "nubra-silkroute@agency.in",
                "phone": "+91 94191 21409",
                "years_operating": 8,
                "rating": Decimal("4.8"),
                "title": "Khardung La, Hunder Dunes, Turtuk Village & Pangong",
                "days": 6,
                "base_price": Decimal("48000"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1800"),
                "months": ["May", "June", "July", "August", "September"],
                "inns_summary": "Leh Apricot Orchard Hotel • Hunder Dune Boutique Camp • Turtuk Balti Heritage House • Pangong Merak Cottages",
                "highlights": [
                    "Cross Khardung La into Nubra Valley's Diskit Maitreya and Hunder dunes",
                    "Overnight in Balti apricot village Turtuk near the Shyok River border",
                    "Direct Shyok River canyon drive from Nubra straight to Pangong Merak",
                    "Quieter Merak shoreline stay away from Spangmik day-trippers",
                ],
                "itinerary": [
                    ("Leh Arrival & Acclimatization", ["Hall of Fame", "Shanti Stupa Sunset"], "Leh Apricot Orchard Hotel", "Dinner"),
                    ("Khardung La to Hunder Dunes", ["Khardung La Pass", "Diskit Monastery", "Hunder Sand Dunes"], "Hunder Dune Boutique Camp", "Breakfast & Dinner"),
                    ("Balti Heritage Day in Turtuk", ["Turtuk Village Walks", "Balti Museum", "Apricot Orchards", "Thang Zero Point"], "Turtuk Balti Heritage House", "Breakfast & Balti Dinner"),
                    ("Shyok Valley Drive to Pangong Merak", ["Agham-Shyok River Track", "Durbuk", "Merak Village"], "Pangong Merak Cottages", "Breakfast & Dinner"),
                    ("Merak to Leh via Hemis", ["Chang La", "Hemis Monastery", "Stok Palace Museum"], "Leh Apricot Orchard Hotel", "Breakfast & Farewell Dinner"),
                    ("Leh Departure", ["Airport Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Changthang & Hanle Dark Sky",
                "email": "changthang-hanle@agency.in",
                "phone": "+91 94191 32914",
                "years_operating": 6,
                "rating": Decimal("4.9"),
                "title": "Tso Moriri, Hanle Observatory & Umling La Expedition",
                "days": 7,
                "base_price": Decimal("64000"),
                "food_options": "NON_VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["June", "July", "August", "September"],
                "inns_summary": "Leh Tibetan Courtyard Inn • Korzok Lakeview Lodge • Hanle Stargazing Homestay • Nyoma River Camp",
                "highlights": [
                    "Remote Changthang plateau crossing with Kiang wild ass and nomad sightings",
                    "Two nights inside India's first Dark Sky Reserve at Hanle with telescope session",
                    "Expedition ascent to Umling La (19,024 ft) via Photi La",
                    "Tso Moriri alpine wetland and Puga geothermal hot springs",
                ],
                "itinerary": [
                    ("Leh Acclimatization & Briefing", ["Oxygen Check", "Leh Old Town Walk"], "Leh Tibetan Courtyard Inn", "Dinner"),
                    ("Indus Gorge to Tso Moriri", ["Chumathang Hot Springs", "Mahe Bridge", "Korzok Monastery"], "Korzok Lakeview Lodge", "Breakfast & Dinner"),
                    ("Tso Moriri to Hanle Dark Sky Reserve", ["Puga Valley", "Nyoma", "Hanle Monastery"], "Hanle Stargazing Homestay", "Breakfast & Dinner"),
                    ("Umling La Summit & Night Astrophotography", ["Photi La", "Umling La 19,024 ft", "Hanle Observatory"], "Hanle Stargazing Homestay", "Breakfast & Dinner"),
                    ("Hanle to Rezang La & Pangong", ["Tsaga La", "Rezang La Memorial", "Man Village"], "Nyoma River Camp", "Breakfast & Dinner"),
                    ("Tso Kar Salt Lake & Tanglang La to Leh", ["Tso Kar Wetland", "Tanglang La Pass"], "Leh Tibetan Courtyard Inn", "Breakfast & Farewell Dinner"),
                    ("Leh Departure", ["Airport Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Chinar Trails Kashmir",
                "email": "chinar-kashmir@agency.in",
                "phone": "+91 94190 11201",
                "years_operating": 9,
                "rating": Decimal("4.4"),
                "title": "Srinagar-Kargil-Leh Trans-Himalayan Overland",
                "days": 6,
                "base_price": Decimal("51500"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["June", "July", "August", "September"],
                "inns_summary": "Kargil Suru River Lodge • Lamayuru Moonland Inn • Leh Old Town Boutique Stay",
                "highlights": [
                    "Scenic Zoji La and Drass War Memorial mountain highway ascent",
                    "Lamayuru lunar-landscape monastery and Fotu La (13,478 ft) crossing",
                    "Alchi ancient murals and Indus-Zanskar river confluence",
                    "Pangong Tso day-and-night high-altitude lake extension from Leh",
                ],
                "itinerary": [
                    ("Srinagar to Kargil via Zoji La", ["Sonamarg", "Zoji La Pass", "Drass War Memorial"], "Kargil Suru River Lodge", "Veg Dinner"),
                    ("Kargil to Lamayuru Moonland", ["Mulbekh Maitreya", "Namika La", "Fotu La", "Lamayuru Monastery"], "Lamayuru Moonland Inn", "Breakfast & Veg Dinner"),
                    ("Lamayuru to Leh via Alchi", ["Alchi Monastery", "Indus-Zanskar Sangam", "Magnetic Hill"], "Leh Old Town Boutique Stay", "Breakfast & Veg Dinner"),
                    ("Leh Monasteries & Shanti Stupa", ["Thiksey Monastery", "Shey Palace", "Shanti Stupa"], "Leh Old Town Boutique Stay", "Breakfast & Veg Dinner"),
                    ("Chang La to Pangong Tso", ["Chang La Pass", "Pangong Spangmik Shore"], "Leh Old Town Boutique Stay", "Breakfast & Farewell Veg Dinner"),
                    ("Leh Airport Departure", ["Early Morning Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
    {
        "destination": {
            "name": "Darjeeling & Gangtok",
            "slug": "darjeeling-gangtok",
            "slug_aliases": ["darjeeling", "gangtok", "sikkim"],
            "state": "West Bengal & Sikkim",
            "tagline": "Misty first-flush tea slopes, monastery ridges, and Kanchenjunga sunrises.",
            "description": "Eastern Himalayan circuits linking Darjeeling colonial estates, Gangtok monasteries, Lachung snow valleys, and Old Silk Route passes.",
            "best_season": "March - May & October - December",
            "image_key": "darjeeling-gangtok",
        },
        "plans": [
            {
                "agency_name": "Kanchenjunga Tea & Monasteries",
                "email": "kanchenjunga-tea@agency.in",
                "phone": "+91 98320 11402",
                "years_operating": 11,
                "rating": Decimal("4.5"),
                "title": "Darjeeling Tea Gardens, Tiger Hill & Gangtok",
                "days": 5,
                "base_price": Decimal("28500"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["March", "April", "May", "October", "November", "December"],
                "inns_summary": "Darjeeling Heritage Estate Wing • Gangtok Ridge View Hotel",
                "highlights": [
                    "Tiger Hill dawn sunrise over Kanchenjunga and Batasia Loop toy-train ride",
                    "Happy Valley single-estate tea plucking and tasting walk",
                    "Scenic Teesta River gorge drive up to Gangtok",
                    "Rumtek Monastery, Namgyal Tibetology Institute, and MG Marg stroll",
                ],
                "itinerary": [
                    ("Bagdogra to Darjeeling Ridge", ["Kurseong Ascent", "Chowrasta Mall"], "Darjeeling Heritage Estate Wing", "Dinner"),
                    ("Tiger Hill, Toy Train & Tea Estate", ["Tiger Hill", "Ghoom Monastery", "Batasia Loop", "Happy Valley Tea Estate"], "Darjeeling Heritage Estate Wing", "Breakfast & Dinner"),
                    ("Teesta Gorge to Gangtok", ["Lovers Meet Viewpoint", "MG Marg Promenade"], "Gangtok Ridge View Hotel", "Breakfast & Dinner"),
                    ("Gangtok Monasteries & Ropeway", ["Rumtek Monastery", "Enchey Monastery", "Do Drul Chorten", "Gangtok Ropeway"], "Gangtok Ridge View Hotel", "Breakfast & Dinner"),
                    ("Gangtok to Bagdogra / NJP Drop", ["Teesta Valley Return"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "North Sikkim Alpine Valley",
                "email": "north-sikkim@agency.in",
                "phone": "+91 98320 22519",
                "years_operating": 8,
                "rating": Decimal("4.7"),
                "title": "Gangtok, Lachung, Yumthang Valley & Tsomgo Lake",
                "days": 6,
                "base_price": Decimal("39000"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1400"),
                "months": ["March", "April", "May", "October", "November"],
                "inns_summary": "Gangtok Himalayan Retreat • Lachung Riverfront Chalet • Kalimpong Pine Bungalow",
                "highlights": [
                    "Two-day North Sikkim alpine immersion in Lachung mountain village",
                    "Yumthang Valley of Flowers and Zero Point (Yumesamdong) snow plateau",
                    "High-altitude glacial Tsomgo Lake and Baba Mandir excursion",
                    "Final serene night in Kalimpong's orchid nurseries and Deolo ridge",
                ],
                "itinerary": [
                    ("Arrival & Drive to Gangtok", ["Teesta Highway", "Gangtok Permit Processing"], "Gangtok Himalayan Retreat", "Dinner"),
                    ("Gangtok to Lachung Waterfalls", ["Seven Sisters Waterfall", "Naga Falls", "Lachung Monastery"], "Lachung Riverfront Chalet", "Breakfast, Lunch & Dinner"),
                    ("Yumthang Valley & Zero Point", ["Shingba Rhododendron Sanctuary", "Yumthang Valley", "Zero Point"], "Gangtok Himalayan Retreat", "Breakfast & Dinner"),
                    ("Tsomgo Lake & Baba Mandir", ["Tsomgo Glacial Lake", "Baba Harbhajan Mandir"], "Gangtok Himalayan Retreat", "Breakfast & Dinner"),
                    ("Gangtok to Kalimpong Ridge", ["Deolo Hill", "Durpin Monastery", "Pine View Cactus Nursery"], "Kalimpong Pine Bungalow", "Breakfast & Dinner"),
                    ("Kalimpong to Bagdogra Drop", ["Coronation Bridge", "Airport / NJP Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Pelling & Old Silk Route",
                "email": "pelling-ridge@agency.in",
                "phone": "+91 98320 33804",
                "years_operating": 7,
                "rating": Decimal("4.6"),
                "title": "Kurseong, Pelling Skywalk, Ravangla & Zuluk Loops",
                "days": 7,
                "base_price": Decimal("46500"),
                "food_options": "NON_VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["February", "March", "April", "October", "November", "December"],
                "inns_summary": "Kurseong Tea Estate Villa • Pelling Kanchenjunga Lodge • Zuluk Silk Route Homestay",
                "highlights": [
                    "Heritage tea bungalow stay in mist-draped Kurseong away from crowds",
                    "Pemayangtse Monastery, Rabdentse royal ruins, and Chenrezig Glass Skywalk",
                    "Ravangla Buddha Park and Temi Tea Garden ridge drive",
                    "Drive up Zuluk's iconic 32 hairpin Zig-Zag loops to Lungthung sunrise",
                ],
                "itinerary": [
                    ("Bagdogra to Kurseong Estates", ["Makaibari Tea Estate", "Eagle's Crag"], "Kurseong Tea Estate Villa", "Estate Dinner"),
                    ("Kurseong to Pelling West Sikkim", ["Jorethang", "Rimbi Waterfall", "Khecheopalri Sacred Lake"], "Pelling Kanchenjunga Lodge", "Breakfast & Dinner"),
                    ("Pelling Heritage & Skywalk", ["Pemayangtse Monastery", "Rabdentse Ruins", "Chenrezig Glass Skywalk"], "Pelling Kanchenjunga Lodge", "Breakfast & Dinner"),
                    ("Ravangla & Temi Tea Crossing", ["Ravangla Buddha Park", "Temi Tea Garden", "Aritar Lake"], "Zuluk Silk Route Homestay", "Breakfast & Sikkimese Dinner"),
                    ("Zuluk 32 Hairpins & Nathang Valley", ["Thambi Viewpoint", "Lungthung", "Old Baba Mandir", "Kupup Lake"], "Zuluk Silk Route Homestay", "Breakfast & Dinner"),
                    ("Descend via Sillery Gaon", ["Rishikhola River", "Pedong Cross Hill"], "Kurseong Tea Estate Villa", "Breakfast & Dinner"),
                    ("Return to Bagdogra / NJP", ["Departure Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
    {
        "destination": {
            "name": "Andaman Islands",
            "slug": "andaman-islands",
            "slug_aliases": ["andaman", "andamans"],
            "state": "Andaman & Nicobar Islands",
            "tagline": "Coral reef lagoons, rainforest islands, and turquoise bays.",
            "description": "Bay of Bengal island circuits connecting Port Blair colonial history, Havelock white-sand shores, Neil coral reefs, and Baratang creeks.",
            "best_season": "November - May",
            "image_key": "andaman-islands",
        },
        "plans": [
            {
                "agency_name": "Radhanagar Reef Escapes",
                "email": "radhanagar-andaman@agency.in",
                "phone": "+91 94342 11092",
                "years_operating": 9,
                "rating": Decimal("4.5"),
                "title": "Port Blair Heritage & Havelock Radhanagar Escape",
                "days": 5,
                "base_price": Decimal("36500"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["November", "December", "January", "February", "March", "April", "May"],
                "inns_summary": "Port Blair Marina Bay Hotel • Havelock Govind Nagar Eco-Villas",
                "highlights": [
                    "Cellular Jail museum and evening Sound & Light chronicle",
                    "High-speed Makruzz catamaran crossing to Swaraj Dweep (Havelock)",
                    "Sunset afternoons at Radhanagar Beach and dawn light at Kalapathar",
                    "Guided shallow-reef snorkeling session at Elephant Beach",
                ],
                "itinerary": [
                    ("Port Blair Arrival & Cellular Jail", ["Cellular Jail", "Corbyn's Cove", "Light & Sound Show"], "Port Blair Marina Bay Hotel", "Veg Island Dinner"),
                    ("Ferry to Havelock & Radhanagar", ["Makruzz Ferry", "Radhanagar Beach Sunset"], "Havelock Govind Nagar Eco-Villas", "Breakfast & Dinner"),
                    ("Elephant Beach Coral Snorkel", ["Elephant Beach Speedboat", "Reef Snorkeling"], "Havelock Govind Nagar Eco-Villas", "Breakfast & Dinner"),
                    ("Kalapathar Sunrise & Return Ferry", ["Kalapathar Beach", "Return Ferry to Port Blair", "Aberdeen Bazaar"], "Port Blair Marina Bay Hotel", "Breakfast & Dinner"),
                    ("Port Blair Airport Drop", ["Samudrika Marine Museum", "Airport Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Neil & Elephant Reef Divers",
                "email": "neil-divers@agency.in",
                "phone": "+91 94342 22841",
                "years_operating": 7,
                "rating": Decimal("4.8"),
                "title": "Havelock Scuba, Neil Natural Bridge & Ross Island",
                "days": 6,
                "base_price": Decimal("46000"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1800"),
                "months": ["October", "November", "December", "January", "February", "March", "April"],
                "inns_summary": "Port Blair Seafront Residency • Havelock Dive Resort • Neil Island Laxmanpur Cabins",
                "highlights": [
                    "Instructor-led Discover Scuba Dive at Havelock Nemo Reef",
                    "Inter-island hop to Shaheed Dweep (Neil Island) coral formations",
                    "Low-tide reef walk to the Howrah Natural Bridge and Bharatpur lagoon",
                    "Ross Island overgrown colonial ruins and North Bay glass-bottom reef",
                ],
                "itinerary": [
                    ("Port Blair, Ross & North Bay", ["Ross Island Ruins", "North Bay Coral Reef"], "Port Blair Seafront Residency", "Dinner"),
                    ("Havelock Ferry & Radhanagar", ["Havelock Crossing", "Radhanagar Beach"], "Havelock Dive Resort", "Breakfast & Dinner"),
                    ("Nemo Reef Scuba Dive Day", ["Nemo Reef Shore Dive", "Govind Nagar Lagoon"], "Havelock Dive Resort", "Breakfast & Dinner"),
                    ("Ferry to Neil Island", ["Bharatpur Beach", "Laxmanpur Sunset Point"], "Neil Island Laxmanpur Cabins", "Breakfast & Dinner"),
                    ("Natural Bridge & Return to Port Blair", ["Howrah Natural Bridge", "Sitapur Beach", "Chidiya Tapu Sunset"], "Port Blair Seafront Residency", "Breakfast & Farewell Dinner"),
                    ("Port Blair Departure", ["Airport Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Baratang & Long Island Wilds",
                "email": "baratang-wilds@agency.in",
                "phone": "+91 94342 33716",
                "years_operating": 6,
                "rating": Decimal("4.6"),
                "title": "Baratang Caves, Long Island & Mangrove Kayaking",
                "days": 7,
                "base_price": Decimal("57500"),
                "food_options": "NON_VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["November", "December", "January", "February", "March"],
                "inns_summary": "Port Blair Boutique Bay Inn • Long Island Forest Eco-Huts • Havelock Lagoon Suites",
                "highlights": [
                    "Dawn forest convoy to Baratang mangrove speedboat creeks & Limestone Caves",
                    "Two off-grid nights on car-free Long Island with hike to Lalaji Bay",
                    "Merk Bay white-sandbar snorkeling excursion by wooden dinghy",
                    "Night bioluminescence mangrove kayaking in Havelock",
                ],
                "itinerary": [
                    ("Port Blair Arrival & Wandoor Coast", ["Wandoor Beach", "Anthropological Museum"], "Port Blair Boutique Bay Inn", "Seafood Dinner"),
                    ("Baratang Limestone Caves & Mud Volcano", ["Mangrove Creek Boat", "Limestone Caves", "Mud Volcano"], "Port Blair Boutique Bay Inn", "Breakfast & Dinner"),
                    ("Boat North to Car-Free Long Island", ["Yeratta Jetty", "Long Island Village Walk"], "Long Island Forest Eco-Huts", "Breakfast & Island Dinner"),
                    ("Lalaji Bay Hike & Merk Bay Sandbar", ["Lalaji Bay Trail", "Merk Bay Reef Snorkel"], "Long Island Forest Eco-Huts", "Breakfast, Picnic Lunch & Dinner"),
                    ("Boat Transfer to Havelock", ["Havelock Mangrove Creek", "Night Bioluminescence Kayak"], "Havelock Lagoon Suites", "Breakfast & Dinner"),
                    ("Radhanagar & Ferry to Port Blair", ["Radhanagar Morning Swim", "Port Blair Return"], "Port Blair Boutique Bay Inn", "Breakfast & Dinner"),
                    ("Port Blair Departure", ["Airport Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Emerald Archipelago Tours",
                "email": "emeraldarch@agency.in",
                "phone": "+91-98101-18003",
                "years_operating": 9,
                "rating": Decimal("4.7"),
                "title": "Ross Island, Jolly Buoy Coral Reef & Kalapathar Lagoon",
                "days": 6,
                "base_price": Decimal("41500"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1800"),
                "months": ["November", "December", "January", "February", "March", "April", "May"],
                "inns_summary": "Port Blair Sea-View Heritage Inn • Havelock Kalapathar Beach Villas • Wandoor Coastal Resort",
                "highlights": [
                    "Guided heritage walk across Ross Island banyan-wrapped colonial ruins",
                    "Glass-bottom coral viewing at Jolly Buoy Marine National Park",
                    "Private sunrise picnic at Kalapathar turquoise lagoon on Havelock",
                    "Chidiya Tapu sunset cliff trail and Port Blair harbor ferry crossings",
                ],
                "itinerary": [
                    ("Port Blair Arrival & Chidiya Tapu Sunset", ["Corbyn's Cove", "Chidiya Tapu Biological Park", "Munda Pahad Cliff"], "Port Blair Sea-View Heritage Inn", "Island Seafood / Veg Dinner"),
                    ("Ross Island Ruins & North Bay Reef", ["Netaji Subhas Chandra Bose Island", "North Bay Glass-Bottom Boat"], "Port Blair Sea-View Heritage Inn", "Breakfast & Dinner"),
                    ("Ferry to Havelock & Kalapathar Beach", ["Makruzz High-Speed Ferry", "Kalapathar Beach", "Vijaynagar Coast"], "Havelock Kalapathar Beach Villas", "Breakfast & Dinner"),
                    ("Havelock Mangrove Kayaking & Lagoon", ["Havelock Mangrove Creeks", "Govind Nagar Reef Snorkel"], "Havelock Kalapathar Beach Villas", "Breakfast & Dinner"),
                    ("Return to Wandoor & Jolly Buoy Reef", ["Wandoor Jetty", "Mahatma Gandhi Marine National Park", "Jolly Buoy Coral Reef"], "Wandoor Coastal Resort", "Breakfast & Farewell Dinner"),
                    ("Port Blair Souvenir Walk & Departure", ["Sagarika Emporium", "Veer Savarkar Airport Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
    {
        "destination": {
            "name": "Rishikesh",
            "slug": "rishikesh",
            "slug_aliases": ["rishikesh-uttarakhand"],
            "state": "Uttarakhand",
            "tagline": "Himalayan Ganga rapids, quiet yoga ghats, and Shivalik sal forests.",
            "description": "Ganga foothill journeys blending Tapovan wellness ashrams, Shivpuri white-water rafting, Tehri lake ridges, and Rajaji jungle safaris.",
            "best_season": "September - November & February - May",
            "image_key": "rishikesh",
        },
        "plans": [
            {
                "agency_name": "Ganga Ashram & Sattvic Retreat",
                "email": "ganga-sattvic@agency.in",
                "phone": "+91 94120 11805",
                "years_operating": 10,
                "rating": Decimal("4.7"),
                "title": "Tapovan Yoga, Neelkanth Forest & Devprayag Sangam",
                "days": 5,
                "base_price": Decimal("21500"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["February", "March", "April", "May", "September", "October", "November"],
                "inns_summary": "Tapovan Riverside Wellness Ashram • Phool Chatti Forest Retreat",
                "highlights": [
                    "Daily guided sunrise Hatha yoga and pranayama overlooking the Ganga",
                    "Triveni Ghat and Parmarth Niketan evening Ganga Aarti",
                    "Forest hike to Neelkanth Mahadev and Beatles Ashram murals",
                    "Day pilgrimage to Devprayag where Alaknanda and Bhagirathi unite",
                ],
                "itinerary": [
                    ("Rishikesh Arrival & Parmarth Aarti", ["Ram Jhula", "Parmarth Niketan Aarti"], "Tapovan Riverside Wellness Ashram", "Sattvic Veg Dinner"),
                    ("Morning Yoga, Beatles Ashram & Caves", ["Morning Yoga", "Chaurasi Kutia", "Vashishta Gufa"], "Tapovan Riverside Wellness Ashram", "Breakfast & Sattvic Dinner"),
                    ("Neelkanth Forest Trail & Phool Chatti", ["Neelkanth Mahadev", "Patna Waterfall"], "Phool Chatti Forest Retreat", "Breakfast & Dinner"),
                    ("Devprayag Confluence Excursion", ["Devprayag Sangam", "Raghunathji Temple"], "Phool Chatti Forest Retreat", "Breakfast & Dinner"),
                    ("Sunrise Meditation & Departure", ["Morning Sound Healing", "Dehradun / Haridwar Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Shivpuri Rapids & Tehri Camp",
                "email": "shivpuri-rapids@agency.in",
                "phone": "+91 94120 22731",
                "years_operating": 7,
                "rating": Decimal("4.6"),
                "title": "Grade-IV Ganga Rafting, Kunjapuri Sunrise & Tehri Lake",
                "days": 6,
                "base_price": Decimal("29500"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1200"),
                "months": ["February", "March", "April", "May", "October", "November"],
                "inns_summary": "Shivpuri Beachfront Safari Tents • Tehri Lakeview Cabins • Byasi Cliff Eco-Lodge",
                "highlights": [
                    "26 km Marine Drive to NIM Beach rafting run tackling Roller Coaster & Golf Course",
                    "Kunjapuri Temple ridge sunrise over Chaukhamba peaks and Neer Garh descent",
                    "Kayaking and jet-boat cruising on emerald Tehri Reservoir",
                    "Riverside cliff-jumping, zip-line, and acoustic campfires at Byasi",
                ],
                "itinerary": [
                    ("Shivpuri Riverside Camp Check-in", ["Shivpuri Sandbank", "Riverside Volleyball & Bonfire"], "Shivpuri Beachfront Safari Tents", "Dinner"),
                    ("16 km Shivpuri White-Water Rafting", ["Shivpuri Rapids", "Roller Coaster", "Body Surfing"], "Shivpuri Beachfront Safari Tents", "Breakfast, Lunch & Dinner"),
                    ("Kunjapuri Sunrise & Neer Waterfall", ["Kunjapuri Temple", "Neer Garh Waterfall Trail"], "Byasi Cliff Eco-Lodge", "Breakfast & Dinner"),
                    ("26 km Marine Drive Pro-Run", ["Marine Drive to NIM Beach", "Cliff Jump"], "Byasi Cliff Eco-Lodge", "Breakfast & Dinner"),
                    ("Tehri Lake Water Sports Overnight", ["Chamba Ridge", "Tehri Lake Boating & Kayaking"], "Tehri Lakeview Cabins", "Breakfast & Dinner"),
                    ("Return via Narendra Nagar & Drop", ["Rishikesh Valley Viewpoint", "Dehradun Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Garhwal Foothills & Rajaji Safari",
                "email": "garhwal-rajaji@agency.in",
                "phone": "+91 94120 33944",
                "years_operating": 8,
                "rating": Decimal("4.5"),
                "title": "Rajaji Elephant Reserve, Lansdowne Oaks & Rishikesh",
                "days": 7,
                "base_price": Decimal("37000"),
                "food_options": "NON_VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["November", "December", "January", "February", "March", "April"],
                "inns_summary": "Chilla Jungle Safari Lodge • Lansdowne Colonial Ridge Inn • Narendra Nagar Valley Suites",
                "highlights": [
                    "Two open-gypsy wildlife drives in Rajaji National Park Chilla range",
                    "Quiet Garhwal hill-station escape amidst oak and pine trails in Lansdowne",
                    "Tarkeshwar Mahadev sacred cedar grove and Bhulla Lake walk",
                    "Boutique hilltop valley stay overlooking Rishikesh ghats",
                ],
                "itinerary": [
                    ("Arrival at Chilla Forest Edge", ["Chilla Range Orientation", "Ganga Barrage Birding"], "Chilla Jungle Safari Lodge", "Garhwali Dinner"),
                    ("Rajaji Morning & Afternoon Safaris", ["Chilla Elephant Tracks", "Shivalik Sal Forest"], "Chilla Jungle Safari Lodge", "All Meals"),
                    ("Drive Up to Lansdowne Oak Ridge", ["Kotdwar Gorge", "St. John's Church", "Tip-in-Top Sunset"], "Lansdowne Colonial Ridge Inn", "Breakfast & Dinner"),
                    ("Tarkeshwar Cedars & Garhwal Museum", ["Tarkeshwar Mahadev", "Darwan Singh Museum", "Bhulla Tal"], "Lansdowne Colonial Ridge Inn", "Breakfast & Dinner"),
                    ("Descend to Narendra Nagar Ridge", ["Rishikesh View Ridge", "Laxman Jhula Cafes"], "Narendra Nagar Valley Suites", "Breakfast & Dinner"),
                    ("Rishikesh Heritage & Evening Aarti", ["Triveni Ghat Aarti", "Tapovan Artisan Market"], "Narendra Nagar Valley Suites", "Breakfast & Farewell Dinner"),
                    ("Dehradun Airport Departure", ["Jolly Grant Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
    {
        "destination": {
            "name": "Varanasi",
            "slug": "varanasi",
            "slug_aliases": ["kashi", "banaras"],
            "state": "Uttar Pradesh",
            "tagline": "Ancient sandstone riverfronts, dawn boat rides, and Banarasi loom quarters.",
            "description": "Sacred Gangetic circuits uniting Kashi's 84 ghats, Sarnath Buddhist heritage, Chunar terracotta forts, and Triveni Sangam.",
            "best_season": "October - March",
            "image_key": "varanasi",
        },
        "plans": [
            {
                "agency_name": "Kashi Ghats & Sarnath Heritage",
                "email": "kashi-ghats@agency.in",
                "phone": "+91 94152 11023",
                "years_operating": 12,
                "rating": Decimal("4.7"),
                "title": "Dashashwamedh Aarti, Sarnath Stupa & Banarasi Looms",
                "days": 5,
                "base_price": Decimal("22000"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["October", "November", "December", "January", "February", "March"],
                "inns_summary": "Assi Ghat Riverfront Haveli • Sarnath Quiet Courtyard Inn",
                "highlights": [
                    "Subah-e-Banaras sunrise rowboat across all southern and central ghats",
                    "Guided Kashi Vishwanath corridor, Sankat Mochan, and old galis breakfast walk",
                    "Handloom silk-weaver studio visit in Madanpura and Sarai Mohana",
                    "Full afternoon exploring Sarnath Dhamek Stupa and Ashokan Lion Museum",
                ],
                "itinerary": [
                    ("Kashi Arrival & Evening Ganga Aarti", ["Assi Ghat", "Dashashwamedh Ghat Aarti"], "Assi Ghat Riverfront Haveli", "Banarasi Veg Dinner"),
                    ("Sunrise Boat & Old City Culinary Walk", ["Manikarnika View", "Kashi Vishwanath Corridor", "Kachori Gali"], "Assi Ghat Riverfront Haveli", "Breakfast & Dinner"),
                    ("Banarasi Silk Looms & BHU Campus", ["Sarai Mohana Weavers", "Bharat Kala Bhavan", "New Vishwanath Temple"], "Sarnath Quiet Courtyard Inn", "Breakfast & Dinner"),
                    ("Sarnath Buddhist Heritage Day", ["Dhamek Stupa", "Chaukhandi Stupa", "Sarnath Archaeological Museum"], "Sarnath Quiet Courtyard Inn", "Breakfast & Dinner"),
                    ("Morning Ghats & Departure", ["Tulsi Manas Temple", "Varanasi Airport Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Vindhya Forts & Ganges Craft",
                "email": "vindhya-kashi@agency.in",
                "phone": "+91 94152 22810",
                "years_operating": 7,
                "rating": Decimal("4.5"),
                "title": "Varanasi Lanes, Ramnagar Fort & Chunar Clay Trail",
                "days": 6,
                "base_price": Decimal("30500"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1100"),
                "months": ["October", "November", "December", "January", "February", "March"],
                "inns_summary": "Chet Singh Ghat Heritage Mansion • Chunar Riverfront Bungalow",
                "highlights": [
                    "Cross-river boat excursion to 18th-century Ramnagar Fort and armory museum",
                    "Stay beside the Ganges at Chunar Fort with terracotta pottery workshop",
                    "Vindhyachal ridge and Lakhania Dari sandstone waterfall outing",
                    "Private Banarasi classical tabla & sitar baithak evening",
                ],
                "itinerary": [
                    ("Chet Singh Ghat Check-in & Baithak", ["Chet Singh Ghat", "Classical Music Baithak"], "Chet Singh Ghat Heritage Mansion", "Dinner"),
                    ("Dawn Boat & Ramnagar Fort", ["Southern Ghats Cruise", "Ramnagar Fort & Museum"], "Chet Singh Ghat Heritage Mansion", "Breakfast & Dinner"),
                    ("Kashi Old Quarters & Sarnath", ["Alamgir Mosque Overlook", "Sarnath Stupa"], "Chet Singh Ghat Heritage Mansion", "Breakfast & Dinner"),
                    ("Drive South to Chunar Fort", ["Chunar Sandstone Fort", "Terracotta Glazed Pottery Studio"], "Chunar Riverfront Bungalow", "Breakfast & Dinner"),
                    ("Vindhyachal & Lakhania Dari", ["Vindhyachal Temple", "Lakhania Dari Valley"], "Chunar Riverfront Bungalow", "Breakfast & Dinner"),
                    ("Return to Varanasi Airport", ["Departure Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Awadh to Kashi Spiritual Circuit",
                "email": "awadh-kashi@agency.in",
                "phone": "+91 94152 33982",
                "years_operating": 9,
                "rating": Decimal("4.6"),
                "title": "Varanasi, Prayagraj Triveni Sangam & Ayodhya Heritage",
                "days": 7,
                "base_price": Decimal("38500"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["October", "November", "December", "January", "February", "March"],
                "inns_summary": "Shivala Ghat Boutique Palace • Prayagraj Civil Lines Manor • Ayodhya Saryu Residency",
                "highlights": [
                    "Three-city sacred heritage corridor across Kashi, Prayagraj, and Ayodhya",
                    "Dawn boat pilgrimage to Triveni Sangam confluence in Prayagraj",
                    "Anand Bhawan heritage museum and Khusro Bagh Mughal sandstone tombs",
                    "Ayodhya Ram Janmabhoomi, Hanuman Garhi, and Saryu River evening Aarti",
                ],
                "itinerary": [
                    ("Varanasi Arrival & River Aarti", ["Shivala Ghat", "Dashashwamedh Aarti"], "Shivala Ghat Boutique Palace", "Pure Veg Dinner"),
                    ("Kashi Vishwanath & Sarnath", ["Sunrise Ghat Cruise", "Kashi Vishwanath", "Sarnath"], "Shivala Ghat Boutique Palace", "Breakfast & Dinner"),
                    ("Drive to Prayagraj", ["Sitamarhi En-Route Stop", "All Saints Cathedral"], "Prayagraj Civil Lines Manor", "Breakfast & Dinner"),
                    ("Triveni Sangam & Historic Prayagraj", ["Triveni Sangam Boat", "Anand Bhawan", "Khusro Bagh"], "Prayagraj Civil Lines Manor", "Breakfast & Dinner"),
                    ("Drive North to Ayodhya", ["Saryu Ghat Evening Aarti", "Ram Ki Paidi"], "Ayodhya Saryu Residency", "Breakfast & Dinner"),
                    ("Ayodhya Temples & Guptar Ghat", ["Ram Janmabhoomi", "Hanuman Garhi", "Kanak Bhawan", "Guptar Ghat"], "Ayodhya Saryu Residency", "Breakfast & Dinner"),
                    ("Departure via Ayodhya / Varanasi", ["Airport Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
    {
        "destination": {
            "name": "Meghalaya",
            "slug": "meghalaya",
            "slug_aliases": ["shillong-cherrapunji"],
            "state": "Meghalaya",
            "tagline": "Living root bridges, emerald canyon rivers, and cloud-wrapped Khasi plateaus.",
            "description": "Northeast limestone plateaus uniting Shillong pine hills, Sohra rainforest canyons, Dawki crystal waters, and Jaintia waterfalls.",
            "best_season": "October - May",
            "image_key": "meghalaya",
        },
        "plans": [
            {
                "agency_name": "Kanchenjunga Tea & Monasteries",
                "email": "kanchenjunga-tea@agency.in",
                "phone": "+91 98320 11402",
                "years_operating": 11,
                "rating": Decimal("4.5"),
                "title": "Shillong Pine Hills, Mawlynnong & Dawki Crystal River",
                "days": 5,
                "base_price": Decimal("31500"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["October", "November", "December", "January", "February", "March", "April"],
                "inns_summary": "Shillong Laitumkhrah Heritage Inn • Mawlynnong Bamboo Homestay • Shnongpdeng Riverside Camp",
                "highlights": [
                    "Glass-clear country boat ride on the Umngot River at Shnongpdeng",
                    "Walk through Mawlynnong bamboo skywalks and Riwai single-decker root bridge",
                    "Laitlum Grand Canyon misty cliff walk above East Khasi valleys",
                    "Umiam Lake sunset and Don Bosco Museum of Indigenous Cultures",
                ],
                "itinerary": [
                    ("Guwahati to Shillong via Umiam Lake", ["Umiam Lake Viewpoint", "Ward's Lake", "Police Bazar"], "Shillong Laitumkhrah Heritage Inn", "Khasi Veg Dinner"),
                    ("Laitlum Canyon & Mawphlang Grove", ["Laitlum Canyons", "Mawphlang Sacred Forest"], "Shillong Laitumkhrah Heritage Inn", "Breakfast & Dinner"),
                    ("Mawlynnong Village & Riwai Root Bridge", ["Riwai Living Root Bridge", "Mawlynnong Bamboo Skywalk"], "Mawlynnong Bamboo Homestay", "Breakfast & Village Dinner"),
                    ("Dawki & Shnongpdeng Umngot River", ["Umngot Crystal Boating", "Suspension Bridge Walk"], "Shnongpdeng Riverside Camp", "Breakfast & Campfire Dinner"),
                    ("Return to Guwahati Departure", ["Elephant Falls", "Guwahati Airport Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "North Sikkim Alpine Valley",
                "email": "north-sikkim@agency.in",
                "phone": "+91 98320 22519",
                "years_operating": 8,
                "rating": Decimal("4.7"),
                "title": "Sohra Double-Decker Root Bridge, Nongriat & Wei Sawdong",
                "days": 6,
                "base_price": Decimal("38000"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1400"),
                "months": ["October", "November", "December", "January", "February", "March", "April", "May"],
                "inns_summary": "Sohra Cliffside Stone Cottages • Tyrna Trailhead Eco-Lodge • Shillong Pine Boutique Hotel",
                "highlights": [
                    "Guided 3,500-step rainforest hike to Nongriat's Double-Decker Living Root Bridge",
                    "Rainbow Falls turquoise canyon pool swim beyond Nongriat village",
                    "Three-tiered Wei Sawdong waterfall and Nohkalikai plunge-pool overlook",
                    "Mawsmai limestone caves and Arwah fossil-embedded canyon trail",
                ],
                "itinerary": [
                    ("Guwahati to Sohra Plateau", ["Mawkdok Dympep Valley", "Nohkalikai Falls Viewpoint"], "Sohra Cliffside Stone Cottages", "Dinner"),
                    ("Nongriat Double-Decker & Rainbow Falls", ["Tyrna Trailhead", "Umshiang Double-Decker Bridge", "Rainbow Falls"], "Tyrna Trailhead Eco-Lodge", "Breakfast & Trail Dinner"),
                    ("Wei Sawdong & Limestone Caves", ["Wei Sawdong Falls", "Arwah Cave", "Seven Sisters Falls"], "Sohra Cliffside Stone Cottages", "Breakfast & Dinner"),
                    ("Mawlyngbna & Fossil Canyon", ["Mawlyngbna Split Rock", "Krem Puri Trail"], "Sohra Cliffside Stone Cottages", "Breakfast & Dinner"),
                    ("Return to Shillong & Music Cafes", ["Shillong Peak", "Don Bosco Museum", "Live Acoustic Evening"], "Shillong Pine Boutique Hotel", "Breakfast & Dinner"),
                    ("Shillong to Guwahati Drop", ["Umiam Morning Stop", "Airport Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Pelling & Old Silk Route",
                "email": "pelling-ridge@agency.in",
                "phone": "+91 98320 33804",
                "years_operating": 7,
                "rating": Decimal("4.6"),
                "title": "Jaintia Hills, Krang Suri, Kongthong Whistling Village & Bamboo Trail",
                "days": 7,
                "base_price": Decimal("44500"),
                "food_options": "NON_VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["November", "December", "January", "February", "March", "April"],
                "inns_summary": "Jowai Turquoise Lagoon Resort • Kongthong Travellers Nest • Nongjrong Cloud Homestay",
                "highlights": [
                    "Morning swim beneath cobalt-blue Krang Suri Falls and Phe Phe tiered cascades",
                    "Stay in Kongthong—the whistling village where every resident has a unique melody",
                    "Mawryngkhang bamboo sky-bridge trek perched across Khasi river gorges",
                    "Sunrise above a sea of clouds at Nongjrong ridge",
                ],
                "itinerary": [
                    ("Guwahati to Jowai Jaintia Hills", ["Thadlaskein Lake", "Nartiang Monoliths"], "Jowai Turquoise Lagoon Resort", "Jaintia Smoked Pork / Chicken Dinner"),
                    ("Krang Suri & Phe Phe Waterfalls", ["Krang Suri Falls", "Phe Phe Twin Cascades", "Amlarem"], "Jowai Turquoise Lagoon Resort", "Breakfast & Dinner"),
                    ("Drive to Kongthong Whistling Village", ["Smit Valley", "Kongthong Cultural Walk"], "Kongthong Travellers Nest", "Breakfast & Khasi Dinner"),
                    ("Mawryngkhang Bamboo Trail Adventure", ["Wahkhen Village", "Mawryngkhang Bamboo Skywalk"], "Kongthong Travellers Nest", "Breakfast & Dinner"),
                    ("Sohra Canyon & Nongjrong Ridge", ["Dainthlen Falls", "Nongjrong Cloud Viewpoint"], "Nongjrong Cloud Homestay", "Breakfast & Dinner"),
                    ("Nongjrong Cloud Sunrise to Shillong", ["Dawn Sea of Clouds", "Laitumkhrah Craft Stores"], "Shillong Pine Boutique Hotel", "Breakfast & Farewell Dinner"),
                    ("Guwahati Airport Departure", ["Departure Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
    {
        "destination": {
            "name": "Spiti Valley",
            "slug": "spiti-valley",
            "slug_aliases": ["kaza-spiti", "spiti"],
            "state": "Himachal Pradesh",
            "tagline": "Fossil-rich high plateaus, thousand-year cliff monasteries, and glacial crescent lakes.",
            "description": "Cold-desert trans-Himalayan circuits spanning Kinnaur apple valleys, Tabo mud murals, Key Monastery, Hikkim, and Chandratal Lake.",
            "best_season": "May - October & January - March (Snow Leopard)",
            "image_key": "spiti-valley",
        },
        "plans": [
            {
                "agency_name": "Beas Ridge Expeditions",
                "email": "beas-ridge@agency.in",
                "phone": "+91 98160 41102",
                "years_operating": 10,
                "rating": Decimal("4.5"),
                "title": "Shimla, Kinnaur, Tabo Caves & Kaza Acclimatization Loop",
                "days": 6,
                "base_price": Decimal("39500"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["May", "June", "July", "August", "September", "October"],
                "inns_summary": "Kalpa Kinner Kailash Inn • Tabo Mudhouse Retreat • Kaza Spiti Courtyard Hotel",
                "highlights": [
                    "Gradual Hindustan-Tibet highway ascent via Kinnaur for safer acclimatization",
                    "1,000-year-old Tabo Monastery clay murals and Dhankar cliffside citadel",
                    "Postcards from Hikkim (highest post office), Komic, and Langza Buddha statue",
                    "Key Monastery morning chants and Chicham suspension bridge canyon views",
                ],
                "itinerary": [
                    ("Shimla to Kalpa Kinnaur Orchards", ["Narkanda", "Sutlej Gorge", "Kalpa Suicide Point"], "Kalpa Kinner Kailash Inn", "Veg Himachali Dinner"),
                    ("Kalpa to Tabo via Nako Lake", ["Khab Sangam", "Nako Village & Lake", "Gue Mummy Shrine"], "Tabo Mudhouse Retreat", "Breakfast & Dinner"),
                    ("Tabo Caves, Dhankar & Kaza", ["Tabo Monastery", "Dhankar Cliff Monastery", "Kaza Market"], "Kaza Spiti Courtyard Hotel", "Breakfast & Dinner"),
                    ("High Villages: Langza, Hikkim & Komic", ["Langza Fossil Village", "Hikkim Post Office", "Komic Monastery"], "Kaza Spiti Courtyard Hotel", "Breakfast & Dinner"),
                    ("Key Monastery, Kibber & Chicham Bridge", ["Key Gompa", "Kibber", "Chicham Bridge"], "Kaza Spiti Courtyard Hotel", "Breakfast & Farewell Dinner"),
                    ("Return South to Sangla / Shimla Drop", ["Spiti-Kinnaur Scenic Return"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Lahaul & Sissu Overland",
                "email": "lahaul-overland@agency.in",
                "phone": "+91 98160 55218",
                "years_operating": 7,
                "rating": Decimal("4.7"),
                "title": "Manali, Kunzum Pass, Pin Valley & Chandratal Lake Overland",
                "days": 7,
                "base_price": Decimal("46000"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1600"),
                "months": ["June", "July", "August", "September"],
                "inns_summary": "Kaza Solar Eco-Lodge • Mudh Pin Valley Homestay • Chandratal Alpine Tents",
                "highlights": [
                    "4x4 crossing over Kunzum La (15,060 ft) via Batal and Losar",
                    "Overnight immersion in green Pin Valley National Park at Mudh village",
                    "Starlit camp beside crescent-shaped Chandratal Moon Lake (14,100 ft)",
                    "Key Monastery, Langza fossil trails, and Chicham gorge crossing",
                ],
                "itinerary": [
                    ("Manali to Kaza Across Kunzum Pass", ["Atal Tunnel", "Batal", "Kunzum La", "Losar"], "Kaza Solar Eco-Lodge", "Dinner"),
                    ("Key Monastery, Kibber & Chicham", ["Key Monastery", "Kibber Wildlife Ridge", "Chicham Bridge"], "Kaza Solar Eco-Lodge", "Breakfast & Dinner"),
                    ("Pin Valley National Park & Mudh", ["Kungri Monastery", "Mudh Last Village", "Pin River Trail"], "Mudh Pin Valley Homestay", "Breakfast & Spitian Dinner"),
                    ("Dhankar Lake Hike & Kaza Return", ["Dhankar Cliff", "Dhankar Alpine Lake Trek"], "Kaza Solar Eco-Lodge", "Breakfast & Dinner"),
                    ("Langza, Komic & Hikkim Plateau", ["Langza Buddha", "Komic", "Hikkim"], "Kaza Solar Eco-Lodge", "Breakfast & Dinner"),
                    ("Kaza to Chandratal Moon Lake Camp", ["Losar", "Kunzum Top", "Chandratal Lake Walk"], "Chandratal Alpine Tents", "Breakfast & Camp Dinner"),
                    ("Chandratal to Manali Drop", ["Chhatru", "Atal Tunnel", "Manali Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Tirthan & Sethan Slow Stays",
                "email": "tirthan-sethan@agency.in",
                "phone": "+91 98160 66390",
                "years_operating": 6,
                "rating": Decimal("4.8"),
                "title": "Winter White Spiti, Kibber Snow Leopard Tracking & Heated Homestays",
                "days": 6,
                "base_price": Decimal("54500"),
                "food_options": "NON_VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["January", "February", "March"],
                "inns_summary": "Kibber Heated Mud Homestay • Kaza Winter Tandoor Lodge • Kalpa Snow View Inn",
                "highlights": [
                    "Sub-zero winter wildlife expeditions with local Kibber spotters for Snow Leopard & Ibex",
                    "Traditional bukhari-heated Spitian mud homestays with warm butter tea",
                    "Frozen Spiti River landscapes and snow-draped Key Monastery",
                    "Small-group winter 4x4 support with oxygen cylinders and hot-water bags",
                ],
                "itinerary": [
                    ("Kalpa to Kaza Winter Highway", ["Frozen Sutlej Gorge", "Nako Snow Ridge", "Kaza"], "Kaza Winter Tandoor Lodge", "Hot Thukpa & Mutton Dinner"),
                    ("Ascend to Kibber Winter Base", ["Key Monastery in Snow", "Kibber Village Orientation"], "Kibber Heated Mud Homestay", "Breakfast & Homestay Dinner"),
                    ("Snow Leopard & Himalayan Ibex Tracking Day 1", ["Chicham Gorge Ridges", "Spotting Scope Vantage"], "Kibber Heated Mud Homestay", "All Hot Meals"),
                    ("Snow Leopard Tracking Day 2 & Langza", ["Tashigang Snow Trail", "Langza Winter Plateau"], "Kibber Heated Mud Homestay", "All Hot Meals"),
                    ("Kaza to Kalpa Snow Descent", ["Tabo Winter Stop", "Kinnaur Valley"], "Kalpa Snow View Inn", "Breakfast & Dinner"),
                    ("Kalpa to Shimla / Chandigarh Drop", ["Winter Mountain Return"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
    {
        "destination": {
            "name": "Coorg & Wayanad",
            "slug": "coorg-wayanad",
            "slug_aliases": ["coorg", "wayanad", "kodagu"],
            "state": "Karnataka & Kerala",
            "tagline": "Shade-grown coffee slopes, rainforest mist peaks, and prehistoric cave carvings.",
            "description": "Nilgiri biosphere highlands connecting Kodagu coffee estates, Abbey cascades, Wayanad spice hills, and Nagarhole-Kabini forests.",
            "best_season": "September - March",
            "image_key": "coorg-wayanad",
        },
        "plans": [
            {
                "agency_name": "Vembanad Kettlehouse Voyages",
                "email": "vembanad-kerala@agency.in",
                "phone": "+91 98470 11801",
                "years_operating": 11,
                "rating": Decimal("4.6"),
                "title": "Madikeri Coffee Estates, Dubare River & Talakaveri Mist",
                "days": 5,
                "base_price": Decimal("27500"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["October", "November", "December", "January", "February", "March"],
                "inns_summary": "Madikeri Heritage Coffee Bungalow • Virajpet Spice Estate Villas",
                "highlights": [
                    "Bean-to-cup Arabica coffee roasting and pepper-vine estate walk in Kodagu",
                    "Bylakuppe Namdroling Golden Temple Tibetan monastic complex",
                    "Talakaveri Brahmagiri hilltop clouds and Abbey Waterfall forest walk",
                    "Kaveri riverfront morning at Dubare and Raja's Seat sunset",
                ],
                "itinerary": [
                    ("Mysuru / Bengaluru to Madikeri", ["Bylakuppe Golden Temple", "Raja's Seat Sunset"], "Madikeri Heritage Coffee Bungalow", "Coorgi Veg Dinner"),
                    ("Coffee Plantation, Abbey & Mandalpatti", ["Estate Coffee Walk", "Abbey Falls", "Mandalpatti 4x4 Ridge"], "Madikeri Heritage Coffee Bungalow", "Breakfast & Dinner"),
                    ("Talakaveri & Bhagamandala Hills", ["Talakaveri Origin", "Bhagamandala Triveni", "Virajpet Drive"], "Virajpet Spice Estate Villas", "Breakfast & Dinner"),
                    ("Dubare Riverfront & Iruppu Falls", ["Kaveri River Crossing", "Iruppu Waterfall Forest Walk"], "Virajpet Spice Estate Villas", "Breakfast & Dinner"),
                    ("Spice Shopping & Departure", ["Madikeri Market", "Mysuru / Kannur Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Periyar & Kumarakom Wilds",
                "email": "periyar-wilds@agency.in",
                "phone": "+91 98470 22714",
                "years_operating": 8,
                "rating": Decimal("4.7"),
                "title": "Wayanad Edakkal Caves, Banasura Reservoir & Muthanga Safari",
                "days": 6,
                "base_price": Decimal("34000"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1400"),
                "months": ["September", "October", "November", "December", "January", "February", "March"],
                "inns_summary": "Vythiri Rainforest Treehouse Resort • Sulthan Bathery Spice Lodge",
                "highlights": [
                    "Prehistoric Neolithic petroglyphs inside hilltop Edakkal Caves",
                    "Dawn jeep wildlife safari in Wayanad Muthanga Elephant Reserve",
                    "Banasura Sagar earthen dam speed-boating and Meenmutty falls trail",
                    "Bamboo rafting and island walk at Kuruva Dweep on the Kabini River",
                ],
                "itinerary": [
                    ("Calicut / Mysuru to Vythiri Hills", ["Thamarassery Ghats", "Pookode Lake Walk"], "Vythiri Rainforest Treehouse Resort", "Malabar Dinner"),
                    ("Banasura Dam & Karlad Adventure", ["Banasura Sagar Dam", "Meenmutty Viewpoint"], "Vythiri Rainforest Treehouse Resort", "Breakfast & Dinner"),
                    ("Soochipara Falls & Tea Estates", ["Soochipara Waterfall", "900 Kandi Glass Bridge"], "Vythiri Rainforest Treehouse Resort", "Breakfast & Dinner"),
                    ("Edakkal Caves & Sulthan Bathery", ["Edakkal Neolithic Caves", "Jain Heritage Temple"], "Sulthan Bathery Spice Lodge", "Breakfast & Dinner"),
                    ("Muthanga Safari & Kuruva Island", ["Muthanga Morning Safari", "Kuruva Dweep River Islands"], "Sulthan Bathery Spice Lodge", "Breakfast & Farewell Dinner"),
                    ("Wayanad Departure", ["Lakkidi Viewpoint", "Calicut / Mysuru Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Malabar Hills & Varkala Cliff",
                "email": "malabar-cliff@agency.in",
                "phone": "+91 98470 33920",
                "years_operating": 7,
                "rating": Decimal("4.5"),
                "title": "Coorg to Wayanad Twin-Highland & Kabini Backwater Trail",
                "days": 7,
                "base_price": Decimal("42500"),
                "food_options": "NON_VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["November", "December", "January", "February"],
                "inns_summary": "Gonikoppal Planter's Estate • Kabini Backwater Bush Camp • Kalpetta Mist Villas",
                "highlights": [
                    "Seamless twin-state circuit combining Kodagu estates, Kabini wildlife, and Wayanad peaks",
                    "Boat and jeep safari along Nagarhole-Kabini backwaters",
                    "Guided Chembra Peak heart-shaped lake trail in Wayanad",
                    "Authentic Kodava Pandi Curry and Malabar coastal spice dinners",
                ],
                "itinerary": [
                    ("Arrival at Kodagu Planter Estate", ["Estate Pepper & Cardamom Trail"], "Gonikoppal Planter's Estate", "Kodava Dinner"),
                    ("Tadiandamol Foothills & Nalknad Palace", ["Nalknad Palace", "Chelavara Waterfall"], "Gonikoppal Planter's Estate", "Breakfast & Dinner"),
                    ("Drive to Kabini Backwater Edge", ["Nagarhole Buffer Drive", "Evening Boat Safari"], "Kabini Backwater Bush Camp", "All Meals"),
                    ("Kabini Morning Jeep Safari to Wayanad", ["Nagarhole Jeep Safari", "Cross into Wayanad"], "Kalpetta Mist Villas", "Breakfast & Dinner"),
                    ("Chembra Heart Lake Guided Trek", ["Chembra Peak Trail", "Tea Estate Sunset"], "Kalpetta Mist Villas", "Breakfast & Dinner"),
                    ("Banasura & Thirunelli Forest Temple", ["Thirunelli Ancient Temple", "Papanashini Stream"], "Kalpetta Mist Villas", "Breakfast & Farewell Dinner"),
                    ("Departure via Mysuru / Calicut", ["Departure Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
    {
        "destination": {
            "name": "Hampi & Gokarna",
            "slug": "hampi-gokarna",
            "slug_aliases": ["hampi", "gokarna"],
            "state": "Karnataka",
            "tagline": "Granite boulder empires, Tungabhadra coracles, and secluded Arabian Sea coves.",
            "description": "UNESCO Vijayanagara ruins paired with Badami rock-cut caves, Yana limestone spires, and Gokarna's cliff-linked coastline.",
            "best_season": "October - March",
            "image_key": "hampi-gokarna",
        },
        "plans": [
            {
                "agency_name": "Fontainhas Heritage Walks",
                "email": "fontainhas-goa@agency.in",
                "phone": "+91 83224 10811",
                "years_operating": 8,
                "rating": Decimal("4.6"),
                "title": "Hampi Stone Chariot, Anegundi Coracles & Badami Caves",
                "days": 5,
                "base_price": Decimal("29000"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1200"),
                "months": ["October", "November", "December", "January", "February"],
                "inns_summary": "Hampi Heritage Boulder Resort • Badami Red Sandstone Courtyard",
                "highlights": [
                    "Historian-led tour of Vittala Stone Chariot, Virupaksha Temple, and Royal Enclosure",
                    "Tungabhadra coracle boat crossing to ancient Anegundi banana-craft village",
                    "Sunrise hike atop Matanga Hill overlooking the granite valley",
                    "Chalukyan rock-cut caves of Badami and UNESCO Pattadakal shrines",
                ],
                "itinerary": [
                    ("Hampi Arrival & Hemakuta Sunset", ["Virupaksha Temple", "Hemakuta Hill Ruins"], "Hampi Heritage Boulder Resort", "Deccan Dinner"),
                    ("Vittala Temple & Royal Enclosure", ["Stone Chariot", "Musical Pillars", "Lotus Mahal", "Elephant Stables"], "Hampi Heritage Boulder Resort", "Breakfast & Dinner"),
                    ("Matanga Sunrise & Anegundi Coracles", ["Matanga Hill", "Tungabhadra Coracle", "Sanapur Lake"], "Hampi Heritage Boulder Resort", "Breakfast & Dinner"),
                    ("Drive to Badami, Aihole & Pattadakal", ["Badami Rock-Cut Caves", "Agastya Lake", "Pattadakal"], "Badami Red Sandstone Courtyard", "Breakfast & Dinner"),
                    ("Aihole & Hubballi / Goa Departure", ["Aihole Durga Temple", "Hubballi Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Canacona Quiet Coast",
                "email": "canacona-coast@agency.in",
                "phone": "+91 83226 44902",
                "years_operating": 6,
                "rating": Decimal("4.5"),
                "title": "Hampi Boulders, Yana Black Spires & Gokarna Five-Beach Trail",
                "days": 6,
                "base_price": Decimal("33500"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["November", "December", "January", "February", "March"],
                "inns_summary": "Anegundi Riverside Stone Cottages • Gokarna Kudle Cliff Retreat",
                "highlights": [
                    "Peaceful stay on the North Bank boulder-and-paddy side of Hampi",
                    "Forest walk to Yana's towering karst limestone rock formations",
                    "Guided coastal headland trek across Kudle, Om, Half Moon, and Paradise beaches",
                    "Mirjan moss-clad fort and sunset yoga on Kudle cliff",
                ],
                "itinerary": [
                    ("Hampi North Bank & Anjanadri", ["Anjanadri Hill Sunset", "Sanapur Boulder Lake"], "Anegundi Riverside Stone Cottages", "Veg Thali Dinner"),
                    ("Hampi UNESCO Core Circuit", ["Vittala Temple", "Hampi Bazaar", "Queen's Bath"], "Anegundi Riverside Stone Cottages", "Breakfast & Dinner"),
                    ("Drive West via Yana Caves to Gokarna", ["Yana Karst Spires", "Vibhooti Falls"], "Gokarna Kudle Cliff Retreat", "Breakfast & Coastal Veg Dinner"),
                    ("Gokarna Five-Beach Headland Trek", ["Kudle Beach", "Om Beach", "Half Moon", "Paradise Boat Return"], "Gokarna Kudle Cliff Retreat", "Breakfast & Dinner"),
                    ("Mirjan Fort & Mahabaleshwar Old Town", ["Mirjan Fort", "Gokarna Car Street", "Sunset Cliff Yoga"], "Gokarna Kudle Cliff Retreat", "Breakfast & Dinner"),
                    ("Gokarna to Goa / Hubballi Drop", ["Coastal Highway Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Konkan Surf & Backwaters",
                "email": "konkan-surf@agency.in",
                "phone": "+91 83222 88519",
                "years_operating": 5,
                "rating": Decimal("4.4"),
                "title": "Hampi Cycling, Dandeli Rapids, Honnavar Mangroves & Gokarna",
                "days": 7,
                "base_price": Decimal("41000"),
                "food_options": "NON_VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["October", "November", "December", "January", "February"],
                "inns_summary": "Hampi Cycling Lodge • Dandeli Kali River Camp • Kumta Beachfront Villas",
                "highlights": [
                    "Guided sunrise cycling tour linking Hampi's royal ruins and aqueducts",
                    "Kali River white-water rafting and hornbill birding in Dandeli forests",
                    "Sharavathi backwater boat cruise and Honnavar mangrove boardwalk",
                    "Coastal cliff surfing and seafood barbecue along Kumta & Om Beach",
                ],
                "itinerary": [
                    ("Hampi Arrival & Boulder Climb", ["Malyavanta Raghunatha Hill Sunset"], "Hampi Cycling Lodge", "Dinner"),
                    ("Hampi Ruins by Bicycle", ["Vittala Complex", "Royal Enclosure", "Underground Shiva Temple"], "Hampi Cycling Lodge", "Breakfast & Dinner"),
                    ("Drive to Dandeli Kali Forest", ["Syntheri Rocks", "Kali River Campfire"], "Dandeli Kali River Camp", "Breakfast & Forest Dinner"),
                    ("Kali River Rafting & Hornbill Walk", ["Kali River Rapids", "Timber Depot Birding"], "Dandeli Kali River Camp", "Breakfast & Dinner"),
                    ("Descend to Gokarna & Kumta Coast", ["Mirjan Fort", "Om Beach Sunset"], "Kumta Beachfront Villas", "Breakfast & Karwar Seafood Dinner"),
                    ("Honnavar Backwaters & Mangrove Walk", ["Sharavathi River Boat", "Kandla Mangrove Boardwalk", "Eco Beach"], "Kumta Beachfront Villas", "Breakfast & Beach BBQ"),
                    ("Departure via Goa / Hubballi", ["Coastal Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
    {
        "destination": {
            "name": "Rann of Kutch & Gir",
            "slug": "rann-of-kutch",
            "slug_aliases": ["kutch", "gujarat"],
            "state": "Gujarat",
            "tagline": "Endless white salt deserts, handloom craft villages, and Asiatic lion grasslands.",
            "description": "Western desert and savannah circuits spanning Dhordo White Rann, Dholavira Harappan ruins, Bhujodi weavers, and Sasan Gir forests.",
            "best_season": "November - March",
            "image_key": "rann-of-kutch",
        },
        "plans": [
            {
                "agency_name": "Aravalli Haveli Trails",
                "email": "aravalli-haveli@agency.in",
                "phone": "+91 98290 12004",
                "years_operating": 12,
                "rating": Decimal("4.6"),
                "title": "Bhuj Heritage, Dhordo White Rann & Kala Dungar Horizon",
                "days": 5,
                "base_price": Decimal("32000"),
                "food_options": "VEG",
                "non_veg_surcharge": Decimal("0"),
                "months": ["November", "December", "January", "February"],
                "inns_summary": "Bhuj Darbargadh Heritage Inn • Hodka Traditional Bhunga Resort",
                "highlights": [
                    "Sunset and moonlit walk across the shimmering Dhordo Great Rann salt flats",
                    "Stay in hand-painted mud-and-mirror Kutchi Bhunga cottages at Hodka",
                    "Kala Dungar panoramic desert ridge and Gandhi nu Gam artisan village",
                    "Aina Mahal, Prag Mahal, and Ajrakhpur natural block-printing studios",
                ],
                "itinerary": [
                    ("Bhuj Arrival & Royal Palaces", ["Aina Mahal", "Prag Mahal", "Hamirsar Lake"], "Bhuj Darbargadh Heritage Inn", "Kutchi Veg Thali Dinner"),
                    ("Ajrakhpur Craft to Hodka Bhungas", ["Ajrakhpur Block Printers", "Nirona Rogan Art"], "Hodka Traditional Bhunga Resort", "Breakfast & Folk Dinner"),
                    ("Kala Dungar & White Rann Sunset", ["Kala Dungar Ridge", "Dhordo White Rann Salt Flats"], "Hodka Traditional Bhunga Resort", "Breakfast & Dinner"),
                    ("Banni Grasslands & Bhujodi Weavers", ["Banni Craft Villages", "Bhujodi Handloom Park", "Smritivan"], "Bhuj Darbargadh Heritage Inn", "Breakfast & Dinner"),
                    ("Bhuj Departure", ["Local Bandhani Market", "Bhuj Airport / Rail Drop"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Mewar Craft & Kumbhalgarh",
                "email": "mewar-craft@agency.in",
                "phone": "+91 98290 23190",
                "years_operating": 8,
                "rating": Decimal("4.5"),
                "title": "Dholavira Road to Heaven, Mandvi Shipyards & White Rann",
                "days": 6,
                "base_price": Decimal("39500"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1500"),
                "months": ["November", "December", "January", "February"],
                "inns_summary": "Dholavira Rann Eco-Cottages • Dhordo Desert Pavilion • Mandvi Beach Heritage Bungalow",
                "highlights": [
                    "Drive the iconic 30 km Road to Heaven cutting straight across white salt pans",
                    "Guided archaeological tour of 4,500-year-old UNESCO Dholavira Harappan city",
                    "Mandvi 400-year-old wooden dhow shipyards and Vijay Vilas Palace beach",
                    "Kutch fossil park and sunset over both Eastern and Western Rann",
                ],
                "itinerary": [
                    ("Bhuj to Dholavira via Road to Heaven", ["Khavda", "Road to Heaven Causeway", "Fossil Park"], "Dholavira Rann Eco-Cottages", "Dinner"),
                    ("UNESCO Dholavira Harappan Ruins", ["Harappan Reservoirs", "Citadel Ruins", "Rann Sunset"], "Dholavira Rann Eco-Cottages", "Breakfast & Dinner"),
                    ("Dholavira to Dhordo Great Rann", ["Kala Dungar", "White Rann Moonlight Walk"], "Dhordo Desert Pavilion", "Breakfast & Cultural Dinner"),
                    ("Drive South to Mandvi Coast", ["Bhujodi Looms", "Vijay Vilas Palace", "Mandvi Beach"], "Mandvi Beach Heritage Bungalow", "Breakfast & Dinner"),
                    ("Mandvi Wooden Shipyards & Lakhpat", ["Rukmavati Wooden Dhow Yard", "Coastal Windmill Sunset"], "Mandvi Beach Heritage Bungalow", "Breakfast & Dinner"),
                    ("Mandvi to Bhuj Departure", ["Airport / Station Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
            {
                "agency_name": "Rajputana Leopard & Lakes",
                "email": "rajputana-safari@agency.in",
                "phone": "+91 98290 34512",
                "years_operating": 9,
                "rating": Decimal("4.8"),
                "title": "Little Rann Wild Ass, Sasan Gir Asiatic Lions & Somnath Coast",
                "days": 7,
                "base_price": Decimal("52000"),
                "food_options": "BOTH",
                "non_veg_surcharge": Decimal("1700"),
                "months": ["November", "December", "January", "February", "March"],
                "inns_summary": "Dasada Little Rann Safari Camp • Sasan Gir Mango Orchard Lodge • Diu Fort Seafront Inn",
                "highlights": [
                    "Open-jeep desert drives in Little Rann for Indian Wild Ass, flamingos, and desert fox",
                    "Two official forest zone safaris inside Sasan Gir for Asiatic Lions",
                    "Evening Aarti at seaside Somnath Jyotirlinga Temple",
                    "Coastal finale at Diu Portuguese Fort and Nagoa shoreline",
                ],
                "itinerary": [
                    ("Ahmedabad to Little Rann of Kutch", ["Modhera Sun Temple", "Rani ki Vav Stepwell"], "Dasada Little Rann Safari Camp", "Dinner"),
                    ("Little Rann Wildlife & Salt-Pan Safaris", ["Morning Desert Jeep Safari", "Salt Agariya Visit", "Flamingo Wetlands"], "Dasada Little Rann Safari Camp", "All Meals"),
                    ("Drive to Sasan Gir Lion Sanctuary", ["Junagadh Uparkot Fort", "Gir Orchard Check-in"], "Sasan Gir Mango Orchard Lodge", "Breakfast & Dinner"),
                    ("Two Sasan Gir Asiatic Lion Safaris", ["Morning Core Zone Safari", "Devalia / Afternoon Zone Drive"], "Sasan Gir Mango Orchard Lodge", "All Meals"),
                    ("Gir to Somnath & Diu Island", ["Somnath Temple Seafront", "Diu Causeway"], "Diu Fort Seafront Inn", "Breakfast & Coastal Dinner"),
                    ("Diu Portuguese Heritage & Cliffs", ["Diu Fort", "St. Paul's Church", "Naida Caves", "Chakratirth Sunset"], "Diu Fort Seafront Inn", "Breakfast & Farewell Dinner"),
                    ("Departure via Diu / Rajkot", ["Airport Transfer"], "Departure Transfer", "Breakfast"),
                ],
            },
        ],
    },
]


class Command(BaseCommand):
    help = "Seed 10 destinations with 3 genuinely distinct competing agencies & itineraries each."

    def add_arguments(self, parser):
        parser.add_argument(
            "--prune-stale",
            action="store_true",
            help="Delete unreferenced legacy @agency.in accounts/packages not in the differentiated catalog.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        prune_stale = options["prune_stale"]

        admin_user, created = User.objects.get_or_create(
            email="admin@bharatyatra.in",
            defaults={
                "full_name": "BharatYatra Platform Admin",
                "phone": "+91 98300 00001",
                "role": User.Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
                "is_active": True,
            },
        )
        if created:
            admin_user.set_password("Admin@Bharat2026!")
            admin_user.save(update_fields=["password"])

        active_agency_ids: set[int] = set()
        active_owner_ids: set[int] = set()
        active_package_ids: set[int] = set()
        dest_count = 0

        for entry in CATALOG_SEED:
            d_spec = entry["destination"]
            aliases = [d_spec["slug"], *d_spec.get("slug_aliases", [])]

            dest = Destination.objects.filter(
                Q(slug__in=aliases) | Q(name__iexact=d_spec["name"])
            ).first()

            if dest is None:
                dest = Destination.objects.create(
                    name=d_spec["name"],
                    slug=d_spec["slug"],
                    state=d_spec["state"],
                    tagline=d_spec["tagline"],
                    description=d_spec["description"],
                    best_season=d_spec["best_season"],
                    image_key=d_spec["image_key"],
                    is_active=True,
                )
            else:
                dest.name = d_spec["name"]
                dest.state = d_spec["state"]
                dest.tagline = d_spec["tagline"]
                dest.description = d_spec["description"]
                dest.best_season = d_spec["best_season"]
                if not dest.image_key:
                    dest.image_key = d_spec["image_key"]
                dest.is_active = True
                dest.save()
            dest_count += 1

            for plan in entry["plans"]:
                ag_slug = slugify(plan["agency_name"])
                seed_email = plan["email"].lower()

                agency = (
                    Agency.objects.select_related("owner")
                    .filter(
                        Q(slug=ag_slug)
                        | Q(name__iexact=plan["agency_name"])
                        | Q(contact_email__iexact=seed_email)
                        | Q(owner__email__iexact=seed_email)
                    )
                    .first()
                )

                if agency and agency.owner:
                    ag_user = agency.owner
                    ag_user.full_name = plan["agency_name"]
                    ag_user.phone = plan["phone"]
                    ag_user.role = User.Role.AGENCY
                    ag_user.is_active = True
                    ag_user.save(update_fields=["full_name", "phone", "role", "is_active"])
                    contact_email = ag_user.email
                else:
                    ag_user, user_created = User.objects.get_or_create(
                        email=seed_email,
                        defaults={
                            "full_name": plan["agency_name"],
                            "phone": plan["phone"],
                            "role": User.Role.AGENCY,
                            "is_active": True,
                        },
                    )
                    if user_created:
                        ag_user.set_password("Agency@Demo2026!")
                        ag_user.save(update_fields=["password"])
                    else:
                        ag_user.full_name = plan["agency_name"]
                        ag_user.phone = plan["phone"]
                        ag_user.role = User.Role.AGENCY
                        ag_user.is_active = True
                        ag_user.save(update_fields=["full_name", "phone", "role", "is_active"])
                    contact_email = ag_user.email

                if agency is None:
                    agency = Agency.objects.create(
                        destination=dest,
                        owner=ag_user,
                        name=plan["agency_name"],
                        slug=ag_slug,
                        rating=plan["rating"],
                        contact_email=contact_email,
                        phone=plan["phone"],
                        years_operating=plan["years_operating"],
                        is_active=True,
                    )
                else:
                    if not agency.destination_id:
                        agency.destination = dest
                    agency.owner = ag_user
                    agency.name = plan["agency_name"]
                    agency.slug = ag_slug
                    agency.rating = plan["rating"]
                    agency.contact_email = contact_email
                    agency.phone = plan["phone"]
                    agency.years_operating = plan["years_operating"]
                    agency.is_active = True
                    agency.save()
                    if agency.owner_id and not agency.owner.is_active:
                        agency.owner.is_active = True
                        agency.owner.save(update_fields=["is_active"])

                active_agency_ids.add(agency.id)
                active_owner_ids.add(ag_user.id)

                days = plan["days"]
                nights = days - 1
                itinerary_days = build_itinerary(plan["itinerary"])

                pkg, _ = TourPackage.objects.update_or_create(
                    agency=agency,
                    destination=dest,
                    title=plan["title"],
                    defaults={
                        "days": days,
                        "nights": nights,
                        "base_price_per_person": plan["base_price"],
                        "food_options": plan["food_options"],
                        "non_veg_surcharge_per_person": plan["non_veg_surcharge"],
                        "available_months": plan["months"],
                        "inns_summary": plan["inns_summary"],
                        "highlights": plan["highlights"],
                        "itinerary_days": itinerary_days,
                        "is_active": True,
                    },
                )
                active_package_ids.add(pkg.id)

        TourPackage.objects.filter(
            agency_id__in=active_agency_ids
        ).exclude(id__in=active_package_ids).update(is_active=False)

        # Deactivate old copy-paste @agency.in agencies/packages not in our 30 differentiated plans
        stale_agencies = Agency.objects.filter(
            Q(contact_email__iendswith="@agency.in") | Q(owner__email__iendswith="@agency.in")
        ).exclude(id__in=active_agency_ids)
        stale_agency_ids = list(stale_agencies.values_list("id", flat=True))

        stale_packages = TourPackage.objects.filter(
            agency_id__in=stale_agency_ids
        ).exclude(id__in=active_package_ids)
        deactivated_pkgs = stale_packages.update(is_active=False)
        stale_agencies.update(is_active=False)

        User.objects.filter(
            role=User.Role.AGENCY, email__iendswith="@agency.in"
        ).exclude(id__in=active_owner_ids).update(is_active=False)

        # Optional safe prune (respects models.PROTECT on Booking)
        pruned_agencies = 0
        if prune_stale and stale_agency_ids:
            from apps.bookings.models import Booking

            booking_fields = {f.name for f in Booking._meta.fields}
            stale_pkg_ids = list(
                TourPackage.objects.filter(agency_id__in=stale_agency_ids).values_list("id", flat=True)
            )
            protected_agency_ids: set[int] = set()
            if "agency" in booking_fields:
                protected_agency_ids.update(
                    Booking.objects.filter(agency_id__in=stale_agency_ids).values_list(
                        "agency_id", flat=True
                    )
                )
            if "package" in booking_fields and stale_pkg_ids:
                booked_pkg_ids = Booking.objects.filter(
                    package_id__in=stale_pkg_ids
                ).values_list("package_id", flat=True)
                protected_agency_ids.update(
                    TourPackage.objects.filter(id__in=booked_pkg_ids).values_list(
                        "agency_id", flat=True
                    )
                )

            deletable_agency_ids = [
                aid for aid in stale_agency_ids if aid not in protected_agency_ids
            ]
            if deletable_agency_ids:
                deletable_owner_ids = list(
                    Agency.objects.filter(
                        id__in=deletable_agency_ids, owner__isnull=False
                    ).values_list("owner_id", flat=True)
                )
                TourPackage.objects.filter(agency_id__in=deletable_agency_ids).delete()
                pruned_agencies, _ = Agency.objects.filter(id__in=deletable_agency_ids).delete()
                User.objects.filter(
                    id__in=deletable_owner_ids, role=User.Role.AGENCY
                ).delete()

        # Pre-commit integrity assertion: zero timeline overlaps & valid day/itinerary lengths
        from apps.catalog.validators import find_timeline_conflict

        for pkg in TourPackage.objects.filter(id__in=active_package_ids).select_related(
            "agency", "destination"
        ):
            if len(pkg.itinerary_days or []) != pkg.days:
                raise ValueError(
                    f"Itinerary mismatch on '{pkg.title}': days={pkg.days}, "
                    f"itinerary_days={len(pkg.itinerary_days or [])}"
                )
            conflict = find_timeline_conflict(
                agency_id=pkg.agency_id,
                destination_id=pkg.destination_id,
                available_months=pkg.available_months or [],
                exclude_package_id=pkg.pk,
            )
            if conflict:
                other, overlap = conflict
                raise ValueError(
                    f"Timeline overlap in seed: {pkg.agency.name} in {pkg.destination.name} "
                    f"('{pkg.title}' vs '{other.title}') on {overlap}"
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {dest_count} destinations, {len(active_agency_ids)} unique agencies, "
                f"and {len(active_package_ids)} distinct plans. "
                f"Deactivated {deactivated_pkgs} stale copy-paste packages"
                + (
                    f"; pruned {pruned_agencies} unreferenced stale agency rows."
                    if prune_stale
                    else "."
                )
            )
        )