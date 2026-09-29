"""
char_info.py — battle stats for every character, used by /dbattle.

Stat order (each value 0-3, shown as ●●● in the card):
    (Power, Speed, Durability, Technique, Instinct, Willpower, Presence)

Key = character ID in the database. To change a character, edit its tuple.
Characters not listed here fall back to an automatic rarity-based roll.
"""

STAT_ORDER = ("Power", "Speed", "Durability", "Technique", "Instinct", "Willpower", "Presence")

CHAR_STATS = {

    # ---------- ⟐ Novice (37) ----------
    "LKM115": (1, 1, 1, 1, 1, 2, 1),  # Sujin Kim
    "LKM118": (1, 1, 1, 1, 1, 2, 1),  # Yuri Park
    "LKM122": (2, 1, 2, 1, 1, 2, 1),  # Bongpal Choi
    "LKM124": (1, 2, 1, 2, 2, 2, 2),  # OG Crystal Choi
    "LKM126": (1, 1, 1, 1, 2, 2, 2),  # Shamen cheon
    "LKM127": (2, 1, 2, 1, 1, 1, 1),  # Gangman Landlord
    "LKM17": (2, 1, 3, 1, 1, 2, 1),  # Hyottoko
    "LKM18": (2, 1, 2, 2, 1, 2, 1),  # Akira Katsuzawa
    "LKM25": (2, 2, 1, 1, 1, 2, 1),  # Jason
    "LKM26": (2, 1, 2, 1, 1, 2, 1),  # bradd
    "LKM27": (2, 1, 2, 1, 1, 2, 1),  # Max Kang
    "LKM28": (2, 2, 2, 1, 1, 2, 1),  # Derrick Jo
    "LKM31": (2, 1, 1, 1, 1, 2, 1),  # Old face
    "LKM32": (2, 1, 2, 1, 1, 2, 1),  # Bakgu Noh
    "LKM33": (2, 1, 2, 1, 1, 1, 1),  # Jacky Lee
    "LKM34": (2, 2, 2, 1, 1, 2, 1),  # Duke Pyeongo
    "LKM35": (2, 1, 2, 1, 1, 2, 1),  # Darius hong
    "LKM36": (1, 2, 1, 2, 1, 2, 1),  # Cho Ma
    "LKM76": (2, 2, 2, 1, 2, 2, 1),  # Logan Lee
    "LKM77": (2, 1, 2, 1, 1, 2, 1),  # Steve Hong
    "LKM78": (2, 1, 2, 1, 1, 2, 1),  # Jin Jang
    "LKM81": (3, 1, 2, 1, 1, 2, 1),  # Gonda kenji
    "LKM82": (2, 2, 2, 2, 1, 2, 1),  # Takeshi Saejima
    "LKM83": (2, 2, 2, 2, 1, 2, 1),  # Madarame reiji
    "LKM84": (2, 2, 2, 1, 1, 2, 1),  # Kouji
    "LKM86": (2, 1, 2, 1, 1, 2, 1),  # Ethan Hwang
    "LKM87": (2, 2, 2, 1, 1, 2, 1),  # Taegon Wi
    "LKM88": (2, 1, 2, 1, 1, 2, 1),  # Hwang Ho
    "LKM90": (3, 1, 2, 1, 1, 2, 1),  # Wally Lee
    "LKM91": (2, 2, 1, 2, 1, 2, 1),  # Changyon Ji
    "LKM92": (2, 1, 2, 2, 1, 2, 1),  # Channing Choi
    "LKM93": (2, 1, 2, 1, 1, 2, 1),  # Youngcheol Kim
    "LKM94": (2, 1, 1, 1, 1, 2, 1),  # Han Sanghee
    "LKM95": (2, 1, 2, 1, 1, 2, 1),  # Alexander Hwang
    "LKM96": (2, 1, 2, 1, 1, 2, 1),  # Ryan
    "LKM97": (2, 2, 2, 1, 1, 2, 1),  # Eba
    "LKM98": (2, 1, 2, 1, 1, 2, 1),  # Enu

    # ---------- ⟒ Advanced (28) ----------
    "LKM103": (2, 2, 2, 2, 2, 2, 2),  # Sang baek
    "LKM104": (3, 1, 2, 2, 2, 2, 2),  # Jeongseok Hwang
    "LKM105": (2, 2, 2, 3, 2, 2, 1),  # Baekjin Hyeon
    "LKM106": (2, 3, 2, 2, 2, 2, 1),  # Hashik Song
    "LKM107": (3, 2, 2, 2, 2, 2, 1),  # Jaekwang Do
    "LKM117": (1, 2, 1, 2, 2, 2, 3),  # Joy Hong
    "LKM120": (1, 2, 2, 2, 2, 2, 2),  # Somi Park
    "LKM121": (2, 2, 1, 2, 2, 2, 2),  # Vivi Wang
    "LKM125": (2, 2, 2, 2, 2, 2, 2),  # Gayeol Bake
    "LKM15": (3, 2, 2, 2, 2, 2, 2),  # Jibeom Kwak
    "LKM16": (2, 3, 2, 2, 2, 2, 1),  # Jihan kwak
    "LKM23": (3, 2, 2, 2, 2, 2, 2),  # Taejin Cheon
    "LKM24": (2, 3, 2, 2, 3, 2, 1),  # Lightning choi
    "LKM29": (2, 2, 2, 2, 2, 2, 1),  # Lineman
    "LKM30": (2, 2, 2, 2, 2, 2, 2),  # Jace park
    "LKM37": (3, 2, 2, 2, 2, 2, 1),  # Kenta Megami
    "LKM38": (2, 2, 2, 3, 2, 2, 1),  # Hudson Ahn
    "LKM39": (3, 2, 2, 2, 2, 2, 2),  # Logan Lee
    "LKM40": (2, 3, 2, 3, 2, 2, 2),  # Jay Hong
    "LKM41": (2, 2, 2, 2, 2, 2, 1),  # Jiho park
    "LKM67": (2, 3, 2, 3, 2, 2, 2),  # Warren Chae
    "LKM68": (2, 2, 2, 2, 2, 2, 2),  # Jerry Kwon
    "LKM69": (2, 2, 2, 2, 2, 2, 1),  # Yuganag Ha
    "LKM70": (3, 2, 2, 3, 2, 2, 2),  # Genzo Yamazaki
    "LKM71": (3, 1, 3, 2, 1, 3, 1),  # Mandeok Bang
    "LKM72": (2, 3, 2, 3, 3, 2, 1),  # Jay Hong
    "LKM73": (3, 2, 2, 2, 2, 2, 2),  # Seokudu Wang
    "LKM89": (2, 3, 2, 3, 2, 2, 1),  # Xiaolung

    # ---------- ✥ Pinnacle (37) ----------
    "LKM03": (3, 2, 3, 3, 3, 3, 2),  # Jinyoung Park
    "LKM09": (3, 2, 2, 3, 2, 2, 2),  # Tom Lee
    "LKM10": (3, 2, 3, 3, 2, 3, 2),  # Jageyona Na
    "LKM100": (3, 2, 3, 3, 3, 2, 2),  # Baekgeon Ryu
    "LKM101": (3, 3, 2, 3, 3, 2, 2),  # Jaun Ryu
    "LKM102": (3, 2, 3, 3, 2, 3, 2),  # Mugak wang
    "LKM114": (2, 3, 2, 3, 3, 2, 3),  # Eunha Lee
    "LKM116": (3, 3, 2, 3, 3, 2, 2),  # Mitsuki Soma
    "LKM12": (3, 3, 2, 3, 3, 3, 3),  # johan Seong
    "LKM13": (3, 2, 3, 3, 3, 3, 3),  # Gapryon kim
    "LKM14": (3, 2, 3, 3, 3, 3, 2),  # Charles Choi
    "LKM21": (3, 2, 3, 2, 2, 2, 2),  # Sinu Han
    "LKM22": (3, 2, 3, 3, 2, 3, 2),  # Gongseob Ji
    "LKM42": (2, 2, 2, 3, 3, 3, 3),  # Samuel seo
    "LKM43": (2, 3, 2, 3, 3, 2, 3),  # Elli Jang
    "LKM44": (3, 2, 3, 3, 2, 2, 2),  # Changsu Oh
    "LKM45": (3, 3, 3, 3, 2, 3, 2),  # Jin rang
    "LKM46": (3, 3, 2, 3, 3, 2, 2),  # Taesoma
    "LKM47": (3, 2, 2, 3, 3, 2, 3),  # Eugene
    "LKM48": (3, 3, 2, 3, 2, 2, 2),  # Yuseong
    "LKM49": (3, 2, 3, 3, 3, 3, 3),  # Zack Lee
    "LKM50": (3, 2, 3, 3, 2, 3, 2),  # Vasco
    "LKM51": (3, 2, 3, 2, 3, 3, 2),  # Vin Jin
    "LKM52": (3, 3, 2, 3, 2, 3, 2),  # Jageyona Na
    "LKM53": (3, 2, 3, 3, 2, 2, 2),  # Yujae Seon
    "LKM54": (3, 3, 2, 3, 2, 2, 2),  # Jichang Kwak
    "LKM55": (3, 2, 3, 3, 2, 3, 2),  # Pacheon Jo
    "LKM56": (3, 2, 3, 2, 2, 3, 2),  # Bakeho Kwon
    "LKM57": (3, 2, 3, 3, 2, 2, 2),  # Bangho Lee
    "LKM58": (3, 3, 2, 3, 3, 2, 2),  # Sasaki Musashi
    "LKM59": (3, 2, 3, 3, 2, 3, 2),  # Brekdeckk
    "LKM60": (3, 3, 2, 3, 2, 2, 2),  # Olly wang
    "LKM62": (3, 2, 3, 3, 3, 3, 2),  # Kuroda Ryuhei
    "LKM64": (3, 2, 3, 3, 2, 3, 2),  # Seonji Yuk
    "LKM74": (3, 3, 3, 3, 2, 3, 2),  # Takuma Arashimay
    "LKM75": (3, 2, 3, 3, 3, 3, 2),  # Shogen Megami
    "LKM85": (2, 2, 2, 3, 3, 3, 3),  # Kingmaker J

    # ---------- ✵ Transcended (21) ----------
    "LKM02": (3, 3, 3, 3, 3, 2, 3),  # kitae kim
    "LKM04": (3, 3, 3, 3, 3, 3, 2),  # Jin Mujin
    "LKM05": (3, 3, 3, 3, 3, 3, 3),  # SB Daniel Park
    "LKM108": (3, 2, 3, 3, 3, 3, 3),  # Seonui Park
    "LKM109": (3, 3, 2, 3, 3, 3, 3),  # SB Crystal Choi
    "LKM11": (3, 3, 3, 3, 3, 2, 3),  # James lee
    "LKM110": (2, 2, 2, 3, 3, 3, 3),  # Marry Kim
    "LKM111": (2, 3, 2, 3, 3, 2, 3),  # Yewool Ha
    "LKM112": (2, 3, 2, 3, 3, 3, 3),  # Zoe Park
    "LKM113": (2, 3, 2, 3, 3, 2, 3),  # Mira Kim
    "LKM119": (3, 3, 2, 3, 3, 3, 3),  # Rei Yamazaki
    "LKM123": (2, 3, 2, 3, 3, 3, 2),  # Stalker Lady
    "LKM19": (3, 3, 3, 3, 3, 2, 3),  # Shintaro Yamazaki
    "LKM20": (3, 3, 3, 3, 3, 3, 3),  # Gun Park
    "LKM61": (3, 3, 3, 3, 3, 3, 3),  # Goo Kim
    "LKM63": (3, 3, 3, 3, 3, 3, 2),  # Shingen Yamazaki
    "LKM65": (2, 3, 2, 3, 3, 3, 3),  # Manager kim
    "LKM66": (2, 3, 2, 3, 3, 3, 3),  # Sophia Alexander
    "LKM79": (3, 3, 3, 3, 3, 3, 2),  # Doo Lee
    "LKM80": (2, 3, 2, 3, 3, 3, 3),  # Yenna Jang
    "LKM99": (3, 3, 2, 3, 3, 3, 3),  # Miss Kim
}


def get_char_stats(char_id):
    """Returns the 7-value tuple for a character ID, or None if it isn't listed."""
    return CHAR_STATS.get(str(char_id).upper())
