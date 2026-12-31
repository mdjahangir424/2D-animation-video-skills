"""Fifty working-people characters: fishing, weaving, garment and poor families and trades.

Each row builds on one of the original body types, so poses, walking, acting and
lip-sync behave exactly as they do for that type; only looks and voice differ.
Row: (preset id, Bangla label, base preset, look).
"""

_FAIR, _WHEAT, _TAN, _DEEP = "#E6B08A", "#D49A70", "#BD825A", "#A66F4C"
_PATCH = ("#8C6A4F", "#56708A")


def _man(shirt, skin=_TAN, **look):
    return dict({"shirt": shirt, "pants": "#3B4A57", "hair": "#221B19", "hair_style": "short",
                 "head": 0.115, "skin": skin}, **look)


def _village_man(shirt, lungi, skin=_TAN, **look):
    return _man(shirt, skin, lungi=lungi, barefoot=True, **look)


def _saree(blouse, saree, border, skin=_WHEAT, **look):
    return dict({"shirt": blouse, "pants": border, "hair": "#1C1416", "hair_style": "bun", "head": 0.115,
                 "skin": skin, "saree": saree, "border": border, "ghomta": True, "barefoot": True}, **look)


def _kameez(shirt, pants, skin=_WHEAT, **look):
    return dict({"shirt": shirt, "pants": pants, "hair": "#1C1416", "hair_style": "long", "head": 0.115,
                 "skin": skin}, **look)


def _child(shirt, pants, hair_style="short", skin=_WHEAT, **look):
    return dict({"shirt": shirt, "pants": pants, "hair": "#241A16", "hair_style": hair_style,
                 "head": 0.14, "skin": skin}, **look)


def _old(look):
    return dict(look, hair="#CFCBC6", head=0.117, old=True)


GROUPS = {
    "জেলে পরিবার": (
        ("jele_dada", "জেলে দাদা", "elder", _old(_village_man("#C9BFA8", "#4B5D6B", _DEEP, beard="#E2E0DC", gamcha="#B8572F"))),
        ("jele_dadi", "জেলে দাদি", "dadi", _old(_saree("#6E7F76", "#E9E4D8", "#2E5F78", _TAN))),
        ("jele_ma", "জেলে বউ", "bou", _saree("#1F7A70", "#2E9BB0", "#E3A32F", _TAN, bangles="#1F7A70")),
        ("jele_chele", "জেলের ছেলে", "rakhal", _child("#5E93A8", "#3A4652", skin=_TAN, lungi="#2F5E5A", barefoot=True)),
        ("jele_meye", "জেলের মেয়ে", "kishori", _child("#E0793E", "#2F5E6E", "braids", _TAN, ribbon="#D8343F", barefoot=True)),
        ("majhi", "মাঝি", "fisherman", _village_man("#8C3F3A", "#2D4A6E", _DEEP, gamcha="#E8C34A", hat="mathal")),
        ("net_mender", "জাল বুনিয়ে", "fisherman", _village_man("#D9D2BF", "#6B4E3D", _DEEP, gamcha="#3F7F62", beard="#2E2725")),
        ("shutki_worker", "শুঁটকি শ্রমিক", "bou", _saree("#8A4B6B", "#B7693B", "#4E2D45", _DEEP, patches=_PATCH)),
    ),
    "তাঁতি পরিবার": (
        ("tanti", "তাঁতি", "man", _village_man("#E8E1CF", "#7B2F4A", _WHEAT, gamcha="#2F7F8F")),
        ("tanti_bou", "তাঁতি বউ", "bou", _saree("#7A2E5C", "#C43E5A", "#F1C24B", bangles="#C0243C")),
        ("tanti_dada", "তাঁতি দাদা", "elder", _old(_village_man("#F0EBDD", "#5B5A78", _WHEAT, beard="#E6E6E6", glasses=True))),
        ("tanti_dadi", "তাঁতি দাদি", "dadi", _old(_saree("#A0785A", "#EFE7D2", "#8E2F3F", glasses=True))),
        ("tanti_chele", "তাঁতির ছেলে", "boy", _child("#E3B23C", "#4A3F63", barefoot=True)),
        ("tanti_meye", "তাঁতির মেয়ে", "kishori", _child("#B23A6B", "#5B3A70", "braids", ribbon="#F1C24B", barefoot=True)),
        ("dyer", "সুতা রং কারিগর", "man", _village_man("#3E6FA8", "#3B3F4A", gamcha="#C43E5A", apron="#5E3A7A")),
    ),
    "গার্মেন্টস কর্মী": (
        ("sewing_woman", "সেলাই অপারেটর (নারী)", "woman", _kameez("#3B82A0", "#2F3A56", cap="#E8D9B8", id_card=True, hair_style="ponytail")),
        ("sewing_man", "সেলাই অপারেটর (পুরুষ)", "man", _man("#5B7DB1", _WHEAT, id_card=True)),
        ("helper_woman", "হেল্পার (নারী)", "woman", _kameez("#C45C7A", "#4B3A5E", cap="#7FB6A4", id_card=True, hair_style="ponytail")),
        ("helper_man", "হেল্পার (পুরুষ)", "man", _man("#6E9B6A", _TAN, id_card=True)),
        ("cutting_master", "কাটিং মাস্টার", "man", _man("#D9D4C7", _WHEAT, apron="#2F5D7C", id_card=True, glasses=True)),
        ("iron_man", "আয়রন ম্যান", "man", _man("#B9C3CC", _TAN, gamcha="#C8402F", id_card=True)),
        ("quality_checker", "কোয়ালিটি চেকার", "teacher", _kameez("#4F8F7B", "#27364A", orna="#D7E8E1", id_card=True, glasses=True, hair_style="bun")),
        ("line_supervisor", "লাইন সুপারভাইজার", "man", _man("#EDEFF3", _FAIR, id_card=True, hair_style="side")),
        ("packing_woman", "প্যাকিং কর্মী", "woman", _kameez("#8E6BB0", "#34405C", cap="#F0B75A", apron="#4A6FA5", hair_style="ponytail")),
        ("loader", "লোডার", "farmer", _man("#C7623C", _DEEP, headband=True, gamcha="#E0A030")),
    ),
    "গার্মেন্টস পরিবার": (
        ("garment_ma", "গার্মেন্টস কর্মী মা", "woman", _kameez("#B9485E", "#3D3458", orna="#F2C14E", id_card=True, hair_style="bun")),
        ("garment_baba", "গার্মেন্টস কর্মী বাবা", "man", _man("#4C7A8C", _WHEAT, id_card=True, hair_style="side")),
        ("garment_chele", "তাদের ছেলে", "boy", _child("#3FA66B", "#34445E")),
        ("garment_meye", "তাদের মেয়ে", "girl", _child("#F08A5D", "#3E5A8A", "ponytail")),
        ("garment_dada", "তাদের দাদা", "elder", _old(_man("#D8CDB8", _TAN, beard="#E6E6E6", topi="#F4F1E8", lungi="#4F6B5A"))),
        ("garment_nani", "তাদের নানি", "dadi", _old(_saree("#7F8C9A", "#DCE3DA", "#6A4C7A", glasses=True))),
    ),
    "গরিব পরিবার": (
        ("poor_father", "গরিব বাবা", "farmer", _village_man("#A9A08C", "#55606B", _DEEP, gamcha="#9C4A3A", patches=_PATCH, beard="#332A27")),
        ("poor_mother", "গরিব মা", "bou", _saree("#7C6A62", "#A58A72", "#5E4A44", _TAN, patches=("#6F8076", "#8C5A48"))),
        ("poor_son", "গরিব ছেলে", "rakhal", _child("#9A8F7A", "#5B5750", skin=_DEEP, patches=_PATCH, barefoot=True)),
        ("poor_daughter", "গরিব মেয়ে", "kishori", _child("#B07A6A", "#5F6470", "braids", _TAN, patches=_PATCH, barefoot=True)),
        ("poor_grandfather", "গরিব দাদা", "elder", _old(_village_man("#B7AE9B", "#6A6358", _DEEP, beard="#DAD7D0", patches=_PATCH))),
        ("poor_grandmother", "গরিব দাদি", "dadi", _old(_saree("#8D8478", "#D8D1C0", "#77705F", _TAN, patches=_PATCH))),
        ("street_child", "পথশিশু", "boy", _child("#8E9AA0", "#4F4A45", skin=_DEEP, patches=_PATCH, barefoot=True, hair="#3A2A20")),
    ),
    "খেটে খাওয়া মানুষ": (
        ("rickshaw_puller", "রিকশাচালক", "farmer", _village_man("#4E8C6A", "#394B6A", _DEEP, gamcha="#D9472F", headband=True)),
        ("van_driver", "ভ্যানচালক", "man", _village_man("#C9A24A", "#4A5560", gamcha="#2F6FA8")),
        ("day_labourer", "দিনমজুর", "farmer", _village_man("#8F7B66", "#3F5148", _DEEP, gamcha="#C8402F", basket="#A9743F")),
        ("brick_breaker", "ইট ভাঙা শ্রমিক", "bou", _saree("#5F6E5A", "#B5523F", "#4A2F2A", _DEEP, patches=_PATCH, bangles="#B5523F")),
        ("porter", "কুলি", "man", _village_man("#B8402F", "#2F4A3E", _DEEP, gamcha="#F0C040", basket="#8C5F33")),
        ("construction_worker", "নির্মাণ শ্রমিক", "man", _man("#D9822B", _TAN, helmet="#F2C230")),
        ("potter", "কুমার", "man", _village_man("#C9774A", "#6B4A3A", _WHEAT, gamcha="#E8E1CF")),
        ("blacksmith", "কামার", "farmer", _village_man("#4A4F55", "#3A2F2C", _DEEP, apron="#6B4A32", headband=True, gamcha="#B8572F", beard="#2E2725")),
        ("cobbler", "মুচি", "elder", _man("#7A6A58", _TAN, apron="#4E3B2C", glasses=True, lungi="#44546A", barefoot=True)),
        ("housemaid", "গৃহকর্মী", "woman", _kameez("#6C8E9E", "#4A4258", _TAN, orna="#B58AA5", barefoot=True, hair_style="bun")),
        ("tea_seller", "চা-ওয়ালা", "man", _man("#2F8F8A", _WHEAT, apron="#A8432F", topi="#2F3A56", lungi="#5A4A6E")),
        ("street_vendor", "ফেরিওয়ালা", "man", _village_man("#E8B84A", "#356058", basket="#9C6B38", gamcha="#C43E3E")),
    ),
}

CAST = {key: (label, base, look) for rows in GROUPS.values() for key, label, base, look in rows}
BASES = {key: base for key, (_, base, _) in CAST.items()}
LOOKS = {key: look for key, (_, _, look) in CAST.items()}
LABELS = {key: label for key, (label, _, _) in CAST.items()}
