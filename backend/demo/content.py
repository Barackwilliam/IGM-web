"""Data ya kubuni ya maonyesho. Hakuna mtu, simu wala duka halisi."""

# (simu, jina, role)
PEOPLE = [
    ("0700000001", "Admin wa IGM", "admin"),
    ("0700000002", "Staff wa IGM", "staff"),
    ("0700000011", "Asha Juma", "seller"),
    ("0700000012", "Peter Mushi", "seller"),
    ("0700000013", "Rehema Ally", "seller"),
    ("0700000014", "Hamisi Kato", "seller"),
    ("0700000025", "Neema Paulo", "customer"),
]

# (simu ya mwenye duka, jina, aina, mkoa, latitude, longitude)
SHOPS = [
    ("0700000011", "Asha Fashion", "retail", "dar_es_salaam", "-6.816100", "39.280300"),
    ("0700000012", "Kariakoo Electronics", "retail", "dar_es_salaam", "-6.819700", "39.274500"),
    ("0700000013", "Mwanza Jumla", "wholesale", "mwanza", "-2.516400", "32.901700"),
]
WAITING_SHOP = ("0700000014", "Kato Hardware", "retail", "arusha", None, None)

# (duka, picha, category, jina, maelezo, kiwango cha chini, [(size, rangi, bei, stock)])
# Picha ni za Pexels (leseni ya bure, hata kibiashara). Jina likibaki, kubadilisha picha kunatosha.
PRODUCTS = [
    ("Mwanza Jumla", ["rice"], "Rice, flour & grains", "Mchele wa Mbeya kilo 25",
     "Mchele safi usio na mawe, mfuko wa kilo 25. Bei ya jumla.", 5,
     [("Kilo 25", "", 68000, 120)]),
    ("Mwanza Jumla", ["tools"], "Tools", "Seti ya zana za fundi",
     "Nyundo, koleo, spana, bisibisi na futi. Zinafaa kwa duka la vifaa au fundi. Bei ya jumla.", 3,
     [("", "", 58000, 35)]),
    ("Kariakoo Electronics", ["charger"], "Chargers & cables", "Chaja ya Type-C 25W",
     "Inachaji haraka. Waya wake una urefu wa mita moja.", 1,
     [("", "", 12000, 60)]),
    ("Kariakoo Electronics", ["lamp"], "Bulbs & lighting", "Taa ya mezani ya kusomea",
     "Shingo yake inakunjwa upande wowote. Inatumia balbu ya kawaida ya E27.", 1,
     [("", "", 48000, 18)]),
    ("Asha Fashion", ["tshirt"], "Men's clothes", "T-shirt ya pamba",
     "T-shirt ya pamba asilimia 100, nyepesi na inafaa kwa joto.", 1,
     [("M", "", 15000, 20), ("L", "", 15000, 12), ("XL", "", 17000, 6)]),
    ("Asha Fashion", ["lotion"], "Skin care", "Losheni ya mwili 200 ml",
     "Losheni nyepesi isiyo na harufu kali, kwa ngozi kavu.", 1,
     [("200 ml", "", 9500, 45)]),
    ("Asha Fashion", ["clutch"], "Handbags", "Pochi ndogo ya ngozi",
     "Pochi ndogo yenye mkanda mrefu unaotoka. Inatosha simu, pesa na funguo.", 1,
     [("", "Kahawia", 38000, 11)]),
    ("Kariakoo Electronics", ["tv"], "TVs", "TV ya inchi 43",
     "Smart TV ya inchi 43 yenye king'amuzi ndani na HDMI mbili.", 1,
     [("", "", 620000, 3)]),
    ("Mwanza Jumla", ["blender"], "Kitchen appliances", "Blenda ya lita 1.5",
     "Jagi la kioo, visu vya chuma na kasi mbili. Bei ya jumla.", 4,
     [("", "", 46000, 32)]),
    ("Asha Fashion", ["serum"], "Skin care", "Mafuta ya uso ya asili 30 ml",
     "Mafuta mepesi ya kupaka usiku. Tone tatu zinatosha uso mzima.", 1,
     [("30 ml", "", 22000, 26)]),
    ("Kariakoo Electronics", ["watch"], "Men's watches", "Saa ya mkono ya chuma",
     "Mkanda wa chuma, haiingizi maji ya mvua. Inakuja na boksi lake.", 1,
     [("", "Nyeusi", 85000, 7)]),
    ("Mwanza Jumla", ["pots"], "Cookware", "Seti ya sufuria",
     "Sufuria na vikaango vya chuma cha pua vyenye mifuniko, kwa gesi na umeme. Bei ya jumla.", 3,
     [("", "", 142000, 40)]),
    ("Asha Fashion", ["kitenge"], "Kitenge & khanga", "Kitenge yadi 6",
     "Kitenge cha pamba, yadi sita. Chagua rangi, tutakutumia picha kabla ya kufunga.", 1,
     [("", "Kijani", 32000, 14), ("", "Njano", 32000, 9)]),
    ("Asha Fashion", ["sneakers"], "Men's shoes", "Raba za kutembea",
     "Raba nyepesi zenye soli laini, kwa matembezi ya kila siku.", 1,
     [("41", "", 55000, 5), ("42", "", 55000, 7), ("43", "", 55000, 3)]),
    ("Kariakoo Electronics", ["laptop"], "Laptops", "Laptop ya inchi 14, 8GB / 256GB SSD",
     "Nyepesi, betri ya saa 8. Inafaa kwa ofisi na chuo. Warranty mwaka mmoja.", 1,
     [("", "", 1150000, 4)]),
    ("Kariakoo Electronics", ["earphones", "earphones-2"], "Speakers & earphones",
     "Earphone za Bluetooth",
     "Zinakaa na chaji saa 5, na boksi lake linazichaji mara tatu zaidi.", 1,
     [("", "Nyeusi", 35000, 30), ("", "Bluu", 35000, 12)]),
    ("Asha Fashion", ["handbag"], "Handbags", "Mkoba wa ngozi bandia",
     "Mkoba wa mkononi wenye mifuko miwili ndani na zipu imara.", 1,
     [("", "Kahawia", 65000, 8)]),
    ("Kariakoo Electronics", ["phone"], "Smartphones", "Simu janja 128GB",
     "Skrini ya inchi 6.5, kamera ya 50MP na betri ya kukaa siku nzima. Warranty mwaka mmoja.", 1,
     [("", "Nyeusi", 385000, 9), ("", "Bluu", 385000, 4)]),
    ("Asha Fashion", ["khanga"], "Kitenge & khanga", "Khanga doti moja",
     "Khanga ya pamba, doti nzima. Rangi haichuji ukiifua kwa maji baridi.", 1,
     [("", "Nyekundu", 18000, 24), ("", "Bluu", 18000, 15)]),
    ("Asha Fashion", ["dress"], "Women's clothes", "Gauni la kitenge",
     "Gauni la kitenge lenye mabega wazi na mkanda. Limeshonwa hapa hapa Dar es Salaam.", 1,
     [("S", "", 75000, 4), ("M", "", 75000, 6), ("L", "", 78000, 3)]),
]  # fmt: skip
COMPLAINT = "Niliagiza namba 42 lakini nimeletewa 39."
SHOP_ANSWER = "Samahani. Tunaweza kukutumia namba 42 kesho."
# Zilikuwemo kwenye maonyesho ya kwanza; hazina picha halisi, kwa hiyo zinafichwa.
RETIRED_PRODUCTS = ["Taa ya sola ya mezani"]
WAITING_PRODUCT = (
    "Mwanza Jumla", ["soap"], "Soap & hygiene", "Sabuni ya maji ya mikono",
    "Chupa ya mililita 500 yenye pampu. Bei ya jumla.", 12, [("500 ml", "", 3500, 200)],
)  # fmt: skip

# mkoa: (kutoka mkoa huohuo, kutoka mkoa mwingine)
DELIVERY = {
    "dar_es_salaam": (5000, 12000),
    "mwanza": (4000, 12000),
    "arusha": (4000, 12000),
    "dodoma": (4000, 10000),
    "mbeya": (4000, 14000),
}
ADDRESS = {
    "recipient": "Neema Paulo",
    "phone": "+255700000025",
    "region": "dar_es_salaam",
    "street": "Sinza, mtaa wa mfano",
    "landmark": "Karibu na kituo cha basi",
    "latitude": "-6.783000",
    "longitude": "39.223000",
}
# (siku zilizopita, bidhaa): mauzo ya nyuma, ili grafu na ripoti ziwe na kitu
HISTORY = [
    (52, "Khanga doti moja"),
    (45, "Losheni ya mwili 200 ml"),
    (38, "Pochi ndogo ya ngozi"),
    (33, "Raba za kutembea"),
    (27, "Earphone za Bluetooth"),
    (22, "Khanga doti moja"),
    (18, "Mafuta ya uso ya asili 30 ml"),
    (13, "T-shirt ya pamba"),
    (11, "Pochi ndogo ya ngozi"),
    (10, "Khanga doti moja"),
    (8, "Raba za kutembea"),
    (7, "Losheni ya mwili 200 ml"),
    (5, "Pochi ndogo ya ngozi"),
    (4, "Mafuta ya uso ya asili 30 ml"),
    (3, "Raba za kutembea"),
    (1, "Khanga doti moja"),
]
COMMISSION_PERCENT = 5
