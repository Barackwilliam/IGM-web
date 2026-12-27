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
PRODUCTS = [
    ("Asha Fashion", "khanga", "Kitenge & khanga", "Khanga doti moja",
     "Khanga ya pamba, doti nzima. Rangi haichuji ukiifua kwa maji baridi.", 1,
     [("", "Nyekundu", 18000, 24), ("", "Bluu", 18000, 15)]),
    ("Asha Fashion", "handbag", "Handbags", "Mkoba wa ngozi bandia",
     "Mkoba wa mkononi wenye mifuko miwili ndani na zipu imara.", 1,
     [("", "Nyekundu", 45000, 8)]),
    ("Asha Fashion", "tshirt", "Men's clothes", "T-shirt ya pamba",
     "T-shirt ya pamba asilimia 100, nyepesi na inafaa kwa joto.", 1,
     [("M", "", 15000, 20), ("L", "", 15000, 12), ("XL", "", 17000, 6)]),
    ("Asha Fashion", "sneakers", "Men's shoes", "Raba za kutembea",
     "Raba nyepesi zenye soli laini, kwa matembezi na mazoezi.", 1,
     [("41", "", 55000, 5), ("42", "", 55000, 7), ("43", "", 55000, 3)]),
    ("Kariakoo Electronics", "phone", "Smartphones", "Simu janja 128GB",
     "Skrini ya inchi 6.5, kamera ya 50MP na betri ya kukaa siku nzima. Warranty mwaka mmoja.", 1,
     [("", "Nyeusi", 385000, 9), ("", "Bluu", 385000, 4)]),
    ("Kariakoo Electronics", "earphones", "Speakers & earphones", "Earphone za Bluetooth",
     "Zinakaa na chaji saa 5, na boksi lake linazichaji mara tatu zaidi.", 1,
     [("", "Nyeupe", 35000, 30)]),
    ("Kariakoo Electronics", "tv", "TVs", "TV ya inchi 43",
     "Smart TV ya inchi 43 yenye king'amuzi ndani na HDMI mbili.", 1,
     [("", "", 620000, 3)]),
    ("Kariakoo Electronics", "charger", "Chargers & cables", "Chaja ya Type-C 25W",
     "Inachaji haraka. Waya wake una urefu wa mita moja.", 1,
     [("", "", 12000, 60)]),
    ("Kariakoo Electronics", "lamp", "Solar & power", "Taa ya sola ya mezani",
     "Inachajiwa na jua au umeme. Inawaka saa 8 ikiwa imejaa chaji.", 1,
     [("", "", 28000, 18)]),
    ("Mwanza Jumla", "rice", "Rice, flour & grains", "Mchele wa Mbeya kilo 25",
     "Mchele safi usio na mawe, mfuko wa kilo 25. Bei ya jumla.", 5,
     [("Kilo 25", "", 68000, 120)]),
    ("Mwanza Jumla", "pots", "Cookware", "Seti ya sufuria",
     "Sufuria mbili zenye mifuniko, zinafaa kwa gesi na mkaa. Bei ya jumla.", 3,
     [("", "", 42000, 40)]),
]  # fmt: skip
WAITING_PRODUCT = (
    "Mwanza Jumla", "soap", "Soap & hygiene", "Sabuni ya maji ya mikono",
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
}
COMMISSION_PERCENT = 5
