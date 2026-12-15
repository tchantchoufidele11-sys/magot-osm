#!/usr/bin/env python3
# OV-1 — source de la table Overture -> type équivalent du moteur Magot. Écrit fabrication/tab-overture.json.
# Le « type équivalent » est un type de la table Google du moteur gelé (R3B_G, R3B_G_LOCAL, R3B_G_COURANT, isLodging) :
# le moteur classe une fiche Overture exactement comme un lieu Google de ce type, sans nouvelle famille ni nouvel affichage.
# La fabrication ne garde que les catégories listées ici ; elle ne classe rien d'autre.
import json, re, sys
P = {}   # taxonomy.primary -> type équivalent
def put(g, s):
    for k in s.split(): P[k] = g
# --- restauration (famille restaurant / fast / pdj) : « basic_category » restaurant -> règle par_basic ci-dessous
put("fast_food_restaurant", "fast_food_restaurant friterie flatbread_shop")
put("food_court", "food_court"); put("sandwich_shop", "sandwich_shop delicatessen")
put("brunch_restaurant", "breakfast_and_brunch_restaurant"); put("diner", "diner"); put("bistro", "bistro brasserie")
put("restaurant", "tapas_bar fondue_restaurant sugar_shack")
# --- cafés, pâtisseries, glaces (cafe / boulangerie / glace)
put("cafe", "cafe bubble_tea_shop kombucha_bar milk_bar smoothie_juice_bar non_alcoholic_beverage_venue hong_kong_style_cafe")
put("coffee_shop", "coffee_shop coffee_roastery"); put("tea_house", "tea_room")
put("bakery", "bakery bagel_shop"); put("pastry_shop", "patisserie_cake_shop custom_cakes_shop cupcake_shop donut_shop pie_shop macaron_shop japanese_confectionery_shop indian_sweets_shop")
put("ice_cream_shop", "ice_cream_shop gelato_shop frozen_yogurt_shop shaved_ice_shop"); put("dessert_shop", "dessert_shop")
put("candy_store", "candy_store"); put("chocolate_shop", "chocolatier")
# --- bars
put("bar", "bar cocktail_bar sports_bar beer_bar sake_bar dive_bar bar_tabac hotel_bar speakeasy whiskey_bar tiki_bar piano_bar beach_bar champagne_bar vermouth_bar cidery")
put("pub", "pub irish_pub gastropub"); put("wine_bar", "wine_bar"); put("beer_garden", "beer_garden"); put("brewery", "brewery"); put("lounge_bar", "lounge")
put("night_club", "dance_club")
# --- culture, patrimoine
put("museum", "museum science_museum community_museum childrens_museum aviation_museum computer_museum sports_museum civilization_museum textile_museum design_museum decorative_arts_museum state_museum photography_museum costume_museum cartooning_museum military_museum national_museum")
put("history_museum", "history_museum"); put("art_museum", "art_museum modern_art_museum contemporary_art_museum asian_art_museum"); put("art_gallery", "art_gallery")
put("historical_place", "historic_site ruin"); put("historical_landmark", "historic_mission historic_tower lighthouse"); put("palace", "palace")
put("castle", "castle"); put("fortress", "fort"); put("monument", "monument memorial_site memorial_park sculpture_statue")
put("place_of_worship", "shrine pilgrimage_site shinto_shrine")
put("performing_arts_theater", "theatre_venue performing_arts_venue"); put("opera_house", "opera_and_ballet")
# --- nature
put("beach", "beach beach_resort"); put("park", "park"); put("national_park", "national_park nature_reserve"); put("state_park", "state_park")
put("garden", "garden"); put("botanical_garden", "botanical_garden"); put("plaza", "public_plaza"); put("marina", "marina")
put("hiking_area", "hiking_trail recreational_trail_or_path"); put("scenic_lookout", "scenic_viewpoint skyline")
put("mountain_peak", "mountain"); put("lake", "lake"); put("river", "river"); put("waterfall", "waterfall"); put("woods", "forest")
put("natural_feature", "cave canyon valley hill island land_feature")
# --- activités et loisirs
put("amusement_park", "amusement_park"); put("water_park", "water_park"); put("zoo", "zoo petting_zoo"); put("aquarium", "aquarium")
put("wildlife_park", "wildlife_sanctuary"); put("planetarium", "planetarium"); put("movie_theater", "movie_theater drive_in_theater"); put("casino", "casino")
put("spa", "hot_springs public_bath_house")
# --- commerces de découverte (souvenirs, artisanat, marchés locaux, produits du terroir)
put("souvenir_store", "souvenir_store duty_free_store"); put("gift_shop", "gift_shop atelier"); put("antique_store", "antique_store"); put("book_store", "bookstore used_bookstore")
put("market", "market public_market night_market flea_market holiday_market bazaar cheese_shop olive_oil_store")
put("farmers_market", "farmers_market honey_farm_shop pick_your_own_farm agritourism")
# --- tourisme sans famille dans le moteur gelé (décision de Loïc du 15 déc. 2026 : « il faut créer leurs catégories ») : types Google, familles à créer en OV-2.
#     Tant que le moteur ne les connaît pas, ces fiches sont dans la base mais n'apparaissent nulle part.
put("tour_agency", "tour_operator sightseeing_tour_agency boat_tour bus_tour food_tour historical_tour wine_tour architectural_tour walking_tour whale_watching_tour aerial_tour bike_tour art_tour hot_air_balloons_tour atv_rental_tour scooter_tour beer_tour")
put("ski_resort", "ski_resort ski_resort_area")
put("winery", "wine_tasting_room")   # décision du 15 déc. : domaines viticoles seulement avec visite ou dégustation. Overture ne le dit que pour « wine_tasting_room » ;
#                                    « winery » et « distillery » (sans preuve de visite) restent exclus. Les visites de caves sont dans tour_agency (wine_tour).
A_CREER = ["tour_agency", "ski_resort", "winery"]
# --- courses (supermarchés et supérettes)
put("grocery_store", "grocery_store organic_grocery_store superstore warehouse_club_store international_grocery_store asian_grocery_store")
put("convenience_store", "convenience_store")
# --- hébergement (jeu « heb ») : le champ « type » reprend le vocabulaire OSM du jeu heb existant (H1A_OSM_TUILE du moteur gelé) ;
#     "" = type non précisé (le moteur décide comme pour une fiche sans type : aucune tuile devinée par la fabrication)
H = {}
def heb(g, s):
    for k in s.split(): H[k] = g
heb("hotel", "hotel motel inn"); heb("hostel", "hostel"); heb("guest_house", "bed_and_breakfast guest_house country_house")
heb("chalet", "cottage cabin holiday_rental_home self_catering_accommodation lodge"); heb("apartment", "service_apartment")
heb("camp_site", "campground"); heb("caravan_site", "rv_park"); heb("alpine_hut", "mountain_hut"); heb("", "lodging resort holiday_park houseboat")
T = {"format": "magot-tab-overture/1",
     "_source": "OV-1 (décisions de Loïc et de GPT du 15 déc. 2026 : Explore orienté tourisme ; courses = supermarchés et supérettes ; vêtements, électronique, quincaillerie, etc. exclus). Types équivalents : table Google du moteur gelé f3d0f0a1….",
     "regle": "taxonomy.primary d'abord ; sinon par_basic ; sinon la fiche n'entre pas dans la base. Une fiche dont l'operating_status est permanently_closed est gardée comme preuve de fermeture.",
     "primaire": dict(sorted(P.items())),
     "par_basic": {"restaurant": "restaurant", "museum": "museum", "bar": "bar", "fast_food_restaurant": "fast_food_restaurant"},
     "heb_primaire": dict(sorted(H.items())), "heb_par_basic": {"hotel": "hotel", "lodging": "", "private_lodging": "", "bed_and_breakfast": "guest_house", "resort": "", "campground": "camp_site", "rv_park": "caravan_site", "inn": "hotel"},
     "a_creer_ov2": A_CREER, "hors_restaurant": ["restaurant_equipment_and_supply", "restaurant_wholesale", "restaurant_management"]}
json.dump(T, open(sys.argv[1] if len(sys.argv) > 1 else "fabrication/tab-overture.json", "w"), ensure_ascii=False, indent=1)
print(len(P), "catégories Explore/courses,", len(H), "catégories hébergement")
