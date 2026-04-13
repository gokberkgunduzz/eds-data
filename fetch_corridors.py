#!/usr/bin/env python3
"""
Fetches all OHTS corridors from Turkey's Interior Ministry API.
Run via GitHub Actions weekly, or manually.
Output: corridors.json
"""
import urllib.request, urllib.parse, json, time, sys

BASE_URL = "https://www.icisleri.gov.tr/ISAYWebPart/PolGenControlPointV2"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
    "Accept": "application/json",
    "X-Requested-With": "XMLHttpRequest",
    "Referer": "https://www.icisleri.gov.tr/iller-arasi-radar-ve-kontrol-noktasi-uygulama-sayilari",
}
OUTPUT_FILE = "corridors.json"

def get(path, retries=3):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(BASE_URL + path, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=15) as r:
                return json.loads(r.read())
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
    return None

def create_route(fd, td, retries=3):
    data = urllib.parse.urlencode({
        "fromLatitude": str(fd['Latitude']), "fromLongitude": str(fd['Longitude']),
        "toLatitude": str(td['Latitude']), "toLongitude": str(td['Longitude']),
        "fromDistrictId": str(fd['Id']), "toDistrictId": str(td['Id']),
    }).encode()
    req = urllib.request.Request(
        BASE_URL + "/CreateRoute", data=data,
        headers={**HEADERS, "Content-Type": "application/x-www-form-urlencoded"},
        method="POST"
    )
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                result = json.loads(r.read())
            data_obj = result.get('data')
            if data_obj is None:
                return []
            return data_obj.get('SpeedTunnels', [])
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
    return []

def best_district(districts):
    priorities = ('merkez', 'i̇lkadım', 'altındağ', 'çankaya', 'şehitkamil',
                  'muratpaşa', 'haliliye', 'sur', 'akdeniz', 'adapazarı',
                  'seyhan', 'konak', 'antakya', 'fatih', 'karatay')
    for p in priorities:
        for d in districts:
            if d['Name'].lower() == p:
                return d
    return districts[0] if districts else None

# Step 1: Fetch all cities and districts
print("Fetching cities...", flush=True)
cities_raw = get("/GetCities")
if not cities_raw:
    print("ERROR: Could not fetch cities", file=sys.stderr)
    sys.exit(1)
cities = {c['Name']: c for c in cities_raw}
print(f"  {len(cities_raw)} cities")

print("Fetching districts...", flush=True)
all_districts = {}
for c in cities_raw:
    d = get(f"/GetDistricts?cityId={c['Id']}")
    if d:
        all_districts[c['Name']] = d
    time.sleep(0.1)
print(f"  Districts for {len(all_districts)} cities")

# Step 2: Query all major routes
ROUTE_PAIRS = [
    ("İstanbul","Edirne"),("İstanbul","Bursa"),("İstanbul","İzmir"),("İstanbul","Ankara"),
    ("Bursa","Ankara"),("İzmir","Ankara"),("İzmir","Antalya"),("İzmir","Manisa"),
    ("Edirne","Çanakkale"),("Ankara","Konya"),("Ankara","Eskişehir"),("Ankara","Kayseri"),
    ("Ankara","Samsun"),("Ankara","Antalya"),("Konya","Antalya"),("Konya","Adana"),
    ("Konya","Afyonkarahisar"),("Afyonkarahisar","İzmir"),("Afyonkarahisar","Antalya"),
    ("Ankara","Kastamonu"),("Ankara","Bolu"),("Samsun","Trabzon"),("Trabzon","Rize"),
    ("Trabzon","Artvin"),("Samsun","Sinop"),("Samsun","Ordu"),("Ordu","Giresun"),
    ("Kastamonu","Sinop"),("Bolu","Düzce"),("Düzce","Sakarya"),("Sakarya","Kocaeli"),
    ("Kocaeli","İstanbul"),("Ankara","Kırıkkale"),("Kırıkkale","Çorum"),
    ("Kırıkkale","Yozgat"),("Kayseri","Sivas"),("Sivas","Erzincan"),
    ("Erzincan","Erzurum"),("Erzurum","Ağrı"),("Ağrı","Van"),
    ("Erzurum","Trabzon"),("Erzurum","Kars"),("Malatya","Elazığ"),
    ("Malatya","Adıyaman"),("Sivas","Malatya"),("Kayseri","Adana"),
    ("Adana","Mersin"),("Adana","Gaziantep"),("Adana","Osmaniye"),
    ("Gaziantep","Şanlıurfa"),("Gaziantep","Kahramanmaraş"),
    ("Şanlıurfa","Diyarbakır"),("Diyarbakır","Batman"),("Diyarbakır","Mardin"),
    ("Batman","Siirt"),("Van","Hakkari"),("Van","Muş"),("Muş","Bitlis"),
    ("Bitlis","Siirt"),("Antalya","Mersin"),("Antalya","Muğla"),
    ("Muğla","İzmir"),("Mersin","Hatay"),("Hatay","Gaziantep"),
    ("Yozgat","Sivas"),("Çorum","Samsun"),("Tokat","Samsun"),
    ("Tokat","Sivas"),("Amasya","Samsun"),("Amasya","Tokat"),
    ("Nevşehir","Kayseri"),("Nevşehir","Konya"),("Niğde","Adana"),
    ("Niğde","Konya"),("Aksaray","Konya"),("Aksaray","Nevşehir"),
    ("Karaman","Konya"),("Karaman","Adana"),("Kırşehir","Ankara"),
    ("Kırşehir","Kayseri"),("Çankırı","Ankara"),("Çankırı","Kastamonu"),
    ("Bartın","Kastamonu"),("Bartın","Zonguldak"),("Zonguldak","Bolu"),
    ("Bolu","Ankara"),("Eskişehir","Bursa"),("Eskişehir","Kütahya"),
    ("Kütahya","Bursa"),("Kütahya","Afyonkarahisar"),("Balıkesir","İzmir"),
    ("Balıkesir","Bursa"),("Balıkesir","Çanakkale"),("Tekirdağ","İstanbul"),
    ("Tekirdağ","Edirne"),("Bilecik","Eskişehir"),("Bilecik","Bursa"),
    ("Sakarya","Bolu"),("Karabük","Bolu"),("Karabük","Kastamonu"),
    ("Karabük","Zonguldak"),("Kastamonu","Çankırı"),("Gümüşhane","Trabzon"),
    ("Gümüşhane","Erzincan"),("Bayburt","Trabzon"),("Bayburt","Erzurum"),
    ("Ardahan","Kars"),("Iğdır","Ağrı"),("Tunceli","Elazığ"),
    ("Tunceli","Erzincan"),("Bingöl","Elazığ"),("Bingöl","Muş"),
    ("Şırnak","Mardin"),("Şırnak","Siirt"),("Adıyaman","Gaziantep"),
    ("Kilis","Gaziantep"),("Osmaniye","Kahramanmaraş"),("Isparta","Antalya"),
    ("Isparta","Afyonkarahisar"),("Isparta","Konya"),("Burdur","Antalya"),
    ("Burdur","Isparta"),("Denizli","İzmir"),("Denizli","Muğla"),
    ("Denizli","Afyonkarahisar"),("Uşak","İzmir"),("Uşak","Afyonkarahisar"),
    ("Aydın","İzmir"),("Aydın","Muğla"),("Yalova","İstanbul"),
    ("Yalova","Bursa"),("Düzce","Zonguldak"),("Düzce","Bolu"),
]

all_tunnels = {}
print(f"\nQuerying {len(ROUTE_PAIRS)} routes...", flush=True)
for i, (fn, tn) in enumerate(ROUTE_PAIRS):
    from_d = best_district(all_districts.get(fn, []))
    to_d = best_district(all_districts.get(tn, []))
    if not from_d or not to_d:
        continue
    tunnels = create_route(from_d, to_d)
    new = sum(1 for t in tunnels if t['id'] not in all_tunnels)
    for t in tunnels:
        all_tunnels[t['id']] = t
    if new:
        print(f"  [{i+1}/{len(ROUTE_PAIRS)}] {fn}→{tn}: +{new} new (total {len(all_tunnels)})", flush=True)
    time.sleep(0.25)

print(f"\nTotal: {len(all_tunnels)} corridors")

# Step 3: Convert and save
output = []
for t in sorted(all_tunnels.values(), key=lambda x: x['id']):
    output.append({
        "id": t['id'],
        "name": t['name'],
        "province": t.get('provinceName', ''),
        "district": t.get('districtName', ''),
        "speedLimit": t['speedLimit'],
        "lengthKm": t.get('length', 0),
        "entry": {"lat": t['startLatY'], "lng": t['startLonX']},
        "exit": {"lat": t['endLatY'], "lng": t['endLonX']},
    })

with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
    json.dump(output, f, ensure_ascii=False, separators=(',', ':'))

print(f"Saved {len(output)} corridors → {OUTPUT_FILE}")
