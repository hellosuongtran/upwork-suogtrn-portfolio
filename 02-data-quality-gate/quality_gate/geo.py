import math

CITY_BBOX = (10.35, 11.20, 106.35, 107.05)

DISTRICTS = {
    "District 1": (10.7769, 106.7009),
    "District 3": (10.7843, 106.6844),
    "District 4": (10.7579, 106.7045),
    "District 5": (10.7540, 106.6634),
    "District 7": (10.7340, 106.7218),
    "District 10": (10.7746, 106.6679),
    "Binh Thanh": (10.8106, 106.7091),
    "Phu Nhuan": (10.7991, 106.6803),
    "Tan Binh": (10.8015, 106.6527),
    "Go Vap": (10.8387, 106.6653),
    "Thu Duc": (10.8494, 106.7537),
    "Binh Tan": (10.7653, 106.6036),
}


def haversine_km(lat1, lng1, lat2, lng2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def offset(lat, lng, km, bearing_deg):
    d = km / 6371.0
    b = math.radians(bearing_deg)
    p1, l1 = math.radians(lat), math.radians(lng)
    p2 = math.asin(math.sin(p1) * math.cos(d) + math.cos(p1) * math.sin(d) * math.cos(b))
    l2 = l1 + math.atan2(math.sin(b) * math.sin(d) * math.cos(p1), math.cos(d) - math.sin(p1) * math.sin(p2))
    return math.degrees(p2), math.degrees(l2)


def in_city(lat, lng):
    lo_lat, hi_lat, lo_lng, hi_lng = CITY_BBOX
    return lo_lat <= lat <= hi_lat and lo_lng <= lng <= hi_lng
