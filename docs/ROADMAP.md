# Roadmap

## v1 (this release)
- [x] All-India districts, taluks/tehsils and ~585k villages from LGD; world countries and provinces from Natural Earth; India outline from the Survey of India
- [x] Overlays: assembly and Lok Sabha constituencies, PIN code areas, police station limits (7 states), Bengaluru wards
- [x] Tap / locate → every jurisdiction for that spot (works at any zoom, even for hidden layers)
- [x] Search that outlines (village, taluk, district, constituency, PIN; "name, district" filter; Survey-of-India alternate spellings)
- [x] KML / GeoJSON download, share links, saved places, distance/area measure (acres + guntas), report-a-wrong-border link
- [x] Streets / satellite / borders-only base maps, PWA install
- [x] CI: build data → cache → GitHub Pages, monthly refresh, build report branch

## v1.1 (December 2026)
- [x] Sea borders: territorial sea, contiguous zone, EEZ, maritime boundary lines with treaty years, "whose waters is this?" on tap, high seas (#11)
- [x] Map views: roads with NH/SH numbers, railways and stations, rivers, lakes and tanks, on any base map (#12)
- [x] Terrain: hill shading, contour lines in metres, 3D tilt, height above sea level and sea depth on tap (#13)

## v1.2 (December 2026)
- [x] Railways worldwide: overview lines at every zoom, station names from zoom 7 by importance, station codes, tap and search stations
- [x] Airports worldwide (OurAirports): international/domestic, IATA/ICAO, runways, tap and search
- [x] Roads view shows every OpenStreetMap road class; "Add a missing road or place" opens an OpenStreetMap note
- [x] Postal codes outside India: nearest code from GeoNames (#14 continues for real postcode areas)

## v1.3 (December 2026): for travellers and explorers everywhere
- [x] Road warnings worldwide: roads and bridges under construction, fords, closed roads (#20)
- [x] Location codes: Plus Code, UTM/MGRS, DIGIPIN, degrees; search by any of them (#21)
- [x] SOS: GPS fix, the local emergency numbers (240 countries), a message to send (#22)
- [x] Parks, reserves and forests view; the sheet says when a spot is inside one (#23)
- [x] Trek planner: distance, climb, elevation profile, places along a route (#24)
- [x] Save an area for offline use (#25)
- [x] Spelling-tolerant search (#26)
- [x] Boundary history slider, worldwide from OpenHistoricalMap (#27)
- [ ] India's districts at each census, 1941–2001 (#28): India State Stories digitised them, but its site says "All rights reserved" and shares the files on request, and the GitHub copy states no licence. Waiting for permission before using them.

## v1.4 (December 2026): every ticket that open data allows
- [x] Gram panchayat borders (#1), wards for 23 cities (#4), villages for Himachal Pradesh, Mizoram, Sikkim and J&K, and a small part of Nagaland, Manipur and Meghalaya (#5 stays open for the rest)
- [x] Land-record links for 31 states and union territories (#7), districts worldwide (#9)
- [x] ZIP code areas in the USA (#14), house numbers, shops and a street-photo link (#16), saved places to and from a file (part of #10)
- [x] Search and shape files are gzipped at deploy time, which makes room under the 1 GB limit

## v1.5 (December 2026)
- [x] Names in the local language for Indian states, districts, taluks and villages, in the sheet and in search (#6)
- [x] Neighbourhoods and city districts worldwide (#15)

## v1.6 (December 2026)
- [x] Tabs (Explore, Directions, Layers, Measure, Saved) that stay on screen at any page zoom, screen size and in "desktop site"; draggable card; place chip; pin; larger text
- [x] Directions from A to B: drive, cycle, walk; other routes; turns; places on the way; links

## v1.7 (December 2026): Everyplace Maps
- [x] Search finds cities, temples, hills, waterfalls, dams and countries by any name (Sabarimala, Serbia, USA); fewer sound-alikes when the name was found
- [x] Map views: waterfalls and dams with the rivers; mountains, trails and camps; temples, forts and sights. Cards with how to get there and permission rules
- [x] Nearby tab in place of Measure (now in the ☰ menu); live location that follows you; roads hidden, shown or bold
- [x] Directions check the road for unfinished bridges, road works, fords and unpaved stretches
- [x] Countries of the world: facts and quiz

## v1.8 (December 2026): heights
- [x] 3D button: hills and buildings in 3D, buildings in the colour of their height with tags on the tallest roofs, tap for the height and floors
- [x] Land coloured by height with a legend that follows what is on screen; stretch for the hills; places to see in 3D; links that open in 3D
- [x] After each deploy a browser takes pictures of real places on the live site (`live-check` branch)
- [x] Found with those pictures: names in Arabic, Urdu, Persian and Hebrew were missing on the map; a tower mapped in parts is one building; a tap on a tower no longer opens an icon it hides; peaks have English names and the highest keeps its name
- [ ] Heights for buildings that OpenStreetMap has none for (most of India): needs an open height dataset small enough for the 1 GB site, or a tile server

## v1.9 (January 2027): the rest of the world catches up
- [x] Towns and municipalities of every country, with their borders, population and own-language names; counties where the district layer had larger regions or nothing
- [x] Parliament constituencies of 13 more countries (USA, UK, Canada, Australia, New Zealand, Ireland, Germany, France, Japan, Malaysia, South Korea, Singapore, Poland), state legislature districts in the USA, UK council wards, ZIP areas of 2020, postcode areas in the UK, Canada and Germany, found by the full postcode too (#14, #15)
- [x] About a place: the beginning of its Wikipedia article with a picture, in 45 languages, and facts from Wikidata (population, area, who governs, when founded, website …), for villages in India too
- [x] Local time, weather and air quality for any spot; what is near a spot; places with a Wikipedia article nearby
- [x] Landmarks worldwide in the search and on the map, by their names in many languages
- [x] Country cards: an article in 45 languages, time and weather in the capital, traffic side, emergency numbers, plugs and voltage, government, climate, people, economy, and more
- [x] The app opens only the border files that cover the place on screen
- [ ] More countries with constituencies, wards and postcode areas: needs open data for each (Nepal, Bangladesh, Pakistan, the Philippines, Mexico … for constituencies; maps of Hungary's and Bangladesh's on GitHub allow only non-commercial use; Belgium's postcode areas are being redrawn by its post office)

## v1.10 (January 2027): more on every card
- [x] Famous places of a country, a state, and a district of India, the best known first
- [x] Public holidays of the next months and the exchange rate with your own money, renewed at every deploy
- [x] The weather of the next six days; strong winds; waves, wind and water temperature at sea
- [x] Tides, at sea and on land beside it (a model of the oceans; the card says that it is not for navigation)
- [x] The map goes as near to a found place as it is large: a desert from far, a statue from close by
- [x] An article and the official website on every country's card
- [x] South Africa's wards of 2026, postcode areas of the Netherlands and Australia, Australia's state electoral divisions, American school districts, British police force areas
- [x] Postcode areas of France, Italy, Spain, Mexico, Switzerland, Norway and Finland
- [x] Where a state, a district or the whole country is a constituency, the card says so (49 countries)
- [x] The constituencies of Indonesia (84), Nigeria (360), Thailand (400, as in the election of 2026) and Kenya (290)
- [x] States and provinces of today with detailed borders in every country, each called what it is called there ("Regency or city", "Local authority")
- [x] Earthquakes near a place, strong sun, visa rules and travel advice, population estimates of 2025
- [x] Streets and addresses anywhere in the world, in the search box and in Directions
- [x] Every border in the world as KML or GeoJSON, not only India's
- [x] Land registers of other countries, and the permits of well-known treks and sights abroad
- [x] Photos taken around any spot, a link to its travel guide, and the climate through the year
- [x] Opening hours (open now?), phone, website, food and tickets of shops, hotels and sights, from OpenStreetMap
- [x] Embassies and consulates of your own country in every other one, with phone numbers, and theirs in yours; the nearest one on the SOS card abroad; the next change of the clocks
- [x] The map library comes from our own site, and a page that failed to load tries again by itself
- [x] The right country beside a border and in the smallest countries (Vatican City, Monaco, Gibraltar); all World Heritage sites that Wikidata places, and famous sights by the names people use (Mt Everest, Saint Basil's Cathedral); all 41 constituencies of Poland
- [x] Lists to browse: the states of every country, the districts of every state, the taluks of every district in India
- [x] The state of every county or district abroad in the search, and one answer where two sources disagree along a border
- [x] One row for one area, the larger region (Greater London, England), and the right country on coasts and atolls that the coarse outlines miss

## Next (each is a GitHub issue)
0. **An address server of our own** (Photon), if the public ones get too slow for the number of visitors
1. **Accounts and sync** (#10): needs the owner's Supabase project.
2. **Karnataka hoblis** (#2) and **census-year districts** (#28): need permission from K-GIS and India State Stories.
3. **Villages of Arunachal Pradesh, Meghalaya, Manipur and Nagaland** (#5): the open sources cover 0 to 24% of the land.
4. **Going live**: see [LAUNCH.md](LAUNCH.md).
