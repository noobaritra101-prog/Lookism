"""
char_info.py — battle stats for every character, used by /dbattle.

Stat order (each value 1-10, hidden from players - used only for the clash):
    (Power, Speed, Durability, Technique, Instinct, Willpower, Presence)

Key = character ID in the database. To change a character, edit its tuple.
Characters not listed here fall back to an automatic rarity-based roll.
"""

STAT_ORDER = ("Power", "Speed", "Durability", "Technique", "Instinct", "Willpower", "Presence")

CHAR_STATS = {

    # ---------- ⟐ Novice (37) ----------
    "LKM115": (1, 2, 3, 3, 3, 4, 1),  # Sujin Kim
    "LKM118": (2, 2, 1, 1, 2, 5, 3),  # Yuri Park
    "LKM122": (3, 1, 3, 1, 1, 4, 2),  # Bongpal Choi
    "LKM124": (1, 5, 2, 4, 4, 3, 4),  # OG Crystal Choi
    "LKM126": (2, 3, 3, 1, 3, 5, 3),  # Shamen cheon
    "LKM127": (4, 3, 5, 2, 2, 3, 3),  # Gangman Landlord
    "LKM17": (4, 3, 5, 1, 3, 4, 3),  # Hyottoko
    "LKM18": (4, 3, 4, 5, 1, 4, 3),  # Akira Katsuzawa
    "LKM25": (5, 3, 3, 1, 3, 4, 1),  # Jason
    "LKM26": (4, 2, 4, 2, 2, 4, 2),  # bradd
    "LKM27": (5, 2, 3, 3, 2, 5, 2),  # Max Kang
    "LKM28": (5, 4, 4, 2, 2, 4, 2),  # Derrick Jo
    "LKM31": (3, 3, 2, 2, 2, 3, 2),  # Old face
    "LKM32": (5, 2, 5, 1, 3, 3, 2),  # Bakgu Noh
    "LKM33": (4, 2, 4, 1, 1, 2, 1),  # Jacky Lee
    "LKM34": (5, 3, 4, 2, 3, 4, 3),  # Duke Pyeongo
    "LKM35": (4, 2, 4, 1, 1, 4, 2),  # Darius hong
    "LKM36": (3, 4, 2, 5, 2, 4, 1),  # Cho Ma
    "LKM76": (4, 4, 4, 2, 3, 3, 1),  # Logan Lee
    "LKM77": (5, 2, 3, 2, 1, 3, 3),  # Steve Hong
    "LKM78": (5, 1, 3, 3, 3, 3, 1),  # Jin Jang
    "LKM81": (6, 2, 5, 1, 2, 3, 1),  # Gonda kenji
    "LKM82": (5, 3, 4, 5, 3, 4, 1),  # Takeshi Saejima
    "LKM83": (3, 4, 3, 5, 2, 3, 2),  # Madarame reiji
    "LKM84": (4, 4, 4, 2, 3, 3, 1),  # Kouji
    "LKM86": (4, 3, 4, 3, 2, 4, 2),  # Ethan Hwang
    "LKM87": (5, 4, 4, 2, 3, 3, 3),  # Taegon Wi
    "LKM88": (4, 1, 4, 1, 2, 5, 3),  # Hwang Ho
    "LKM90": (5, 2, 3, 2, 2, 3, 2),  # Wally Lee
    "LKM91": (5, 3, 1, 5, 2, 4, 1),  # Changyon Ji
    "LKM92": (5, 3, 3, 4, 3, 4, 3),  # Channing Choi
    "LKM93": (4, 1, 5, 2, 2, 3, 2),  # Youngcheol Kim
    "LKM94": (4, 1, 1, 2, 2, 5, 1),  # Han Sanghee
    "LKM95": (3, 2, 5, 2, 1, 4, 2),  # Alexander Hwang
    "LKM96": (4, 2, 3, 1, 3, 4, 2),  # Ryan
    "LKM97": (5, 3, 4, 3, 2, 4, 1),  # Eba
    "LKM98": (4, 2, 5, 3, 3, 4, 3),  # Enu

    # ---------- ⟒ Advanced (28) ----------
    "LKM103": (4, 5, 6, 5, 4, 4, 6),  # Sang baek
    "LKM104": (6, 2, 6, 4, 4, 5, 6),  # Jeongseok Hwang
    "LKM105": (4, 4, 6, 7, 6, 4, 3),  # Baekjin Hyeon
    "LKM106": (5, 7, 5, 6, 5, 5, 2),  # Hashik Song
    "LKM107": (6, 5, 6, 5, 5, 5, 2),  # Jaekwang Do
    "LKM117": (2, 6, 3, 5, 4, 4, 6),  # Joy Hong
    "LKM120": (4, 4, 6, 5, 4, 4, 5),  # Somi Park
    "LKM121": (5, 6, 4, 4, 5, 6, 5),  # Vivi Wang
    "LKM125": (5, 6, 5, 6, 5, 6, 5),  # Gayeol Bake
    "LKM15": (7, 6, 5, 5, 4, 5, 5),  # Jibeom Kwak
    "LKM16": (8, 8, 5, 7, 6, 5, 4),  # Jihan kwak
    "LKM23": (7, 5, 5, 4, 5, 5, 5),  # Taejin Cheon
    "LKM24": (5, 7, 5, 5, 7, 5, 4),  # Lightning choi
    "LKM29": (4, 4, 4, 5, 6, 4, 4),  # Lineman
    "LKM30": (6, 6, 5, 5, 5, 4, 5),  # Jace park
    "LKM37": (8, 5, 4, 4, 6, 5, 3),  # Kenta Megami
    "LKM38": (6, 7, 5, 7, 7, 8, 4),  # Hudson Ahn
    "LKM39": (7, 6, 5, 6, 5, 5, 4),  # Logan Lee
    "LKM40": (4, 7, 5, 6, 6, 8, 5),  # Jay Hong
    "LKM41": (4, 5, 4, 5, 5, 4, 2),  # Jiho park
    "LKM67": (6, 7, 6, 7, 7, 8, 5),  # Warren Chae
    "LKM68": (7, 5, 6, 7, 6, 6, 4),  # Jerry Kwon
    "LKM69": (5, 4, 6, 6, 5, 4, 3),  # Yuganag Ha
    "LKM70": (6, 6, 5, 6, 5, 5, 5),  # Genzo Yamazaki
    "LKM71": (6, 3, 7, 5, 2, 7, 4),  # Mandeok Bang
    "LKM72": (4, 8, 4, 6, 7, 6, 6),  # Jay Hong
    "LKM73": (8, 5, 7, 8, 5, 6, 4),  # Seokudu Wang
    "LKM89": (8, 8, 5, 7, 6, 5, 5),  # Xiaolung

    # ---------- ✥ Pinnacle (37) ----------
    "LKM03": (9, 7, 8, 9, 8, 8, 7),  # Jinyoung Park
    "LKM09": (10, 9, 10, 9, 9, 9, 8),  # Tom Lee
    "LKM10": (8, 7, 8, 7, 7, 9, 6),  # Jageyona Na
    "LKM100": (9, 5, 9, 8, 8, 7, 5),  # Baekgeon Ryu
    "LKM101": (8, 7, 7, 8, 7, 5, 5),  # Jaun Ryu
    "LKM102": (8, 7, 8, 8, 6, 8, 7),  # Mugak wang
    "LKM114": (6, 8, 6, 9, 7, 5, 7),  # Eunha Lee
    "LKM116": (9, 7, 6, 8, 8, 5, 7),  # Mitsuki Soma
    "LKM12": (7, 9, 6, 8, 9, 8, 8),  # johan Seong
    "LKM13": (8, 6, 7, 8, 9, 9, 9),  # Gapryon kim
    "LKM14": (8, 8, 7, 9, 8, 8, 7),  # Charles Choi
    "LKM21": (8, 8, 8, 9, 5, 8, 5),  # Sinu Han
    "LKM22": (8, 8, 8, 8, 6, 9, 5),  # Gongseob Ji
    "LKM42": (8, 8, 5, 9, 9, 8, 8),  # Samuel seo
    "LKM43": (8, 7, 8, 8, 9, 9, 5),  # Elli Jang
    "LKM44": (7, 8, 7, 8, 8, 7, 6),  # Changsu Oh
    "LKM45": (8, 8, 9, 8, 6, 9, 5),  # Jin rang
    "LKM46": (7, 7, 9, 9, 7, 8, 7),  # Taesoma
    "LKM47": (8, 6, 6, 7, 8, 6, 9),  # Eugene
    "LKM48": (8, 7, 6, 7, 7, 7, 6),  # Yuseong
    "LKM49": (8, 7, 8, 8, 5, 7, 9),  # Zack Lee
    "LKM50": (8, 6, 9, 8, 6, 8, 5),  # Vasco
    "LKM51": (9, 5, 8, 5, 7, 7, 7),  # Vin Jin
    "LKM52": (9, 7, 7, 8, 6, 9, 6),  # Jageyona Na
    "LKM53": (7, 6, 8, 8, 7, 6, 5),  # Yujae Seon
    "LKM54": (8, 8, 6, 8, 8, 8, 8),  # Jichang Kwak
    "LKM55": (8, 9, 8, 9, 9, 8, 6),  # Pacheon Jo
    "LKM56": (7, 8, 7, 8, 8, 8, 6),  # Bakeho Kwon
    "LKM57": (8, 5, 7, 8, 5, 6, 6),  # Bangho Lee
    "LKM58": (8, 8, 6, 8, 8, 6, 5),  # Sasaki Musashi
    "LKM59": (8, 7, 7, 8, 5, 8, 6),  # Brekdeckk
    "LKM60": (9, 8, 7, 8, 6, 5, 6),  # Olly wang
    "LKM62": (7, 6, 8, 8, 8, 7, 6),  # Kuroda Ryuhei
    "LKM64": (8, 7, 9, 7, 7, 9, 6),  # Seonji Yuk
    "LKM74": (8, 9, 8, 9, 5, 9, 6),  # Takuma Arashimay
    "LKM75": (7, 6, 8, 7, 8, 8, 5),  # Shogen Megami
    "LKM85": (5, 7, 7, 9, 7, 7, 8),  # Kingmaker J

    # ---------- ✵ Transcended (21) ----------
    "LKM02": (9, 9, 9, 10, 9, 8, 10),  # kitae kim
    "LKM04": (9, 9, 9, 9, 9, 9, 8),  # Jin Mujin
    "LKM05": (10, 10, 9, 10, 10, 10, 10),  # SB Daniel Park
    "LKM108": (8, 8, 9, 10, 9, 9, 8),  # Seonui Park
    "LKM109": (10, 9, 7, 10, 10, 10, 9),  # SB Crystal Choi
    "LKM11": (10, 10, 10, 10, 10, 10, 10),  # James lee
    "LKM110": (8, 7, 6, 9, 9, 8, 9),  # Marry Kim
    "LKM111": (8, 8, 7, 8, 9, 7, 10),  # Yewool Ha
    "LKM112": (8, 10, 7, 10, 10, 9, 8),  # Zoe Park
    "LKM113": (7, 9, 6, 9, 8, 6, 9),  # Mira Kim
    "LKM119": (8, 9, 7, 10, 9, 10, 10),  # Rei Yamazaki
    "LKM123": (7, 9, 6, 9, 8, 9, 8),  # Stalker Lady
    "LKM19": (9, 9, 8, 8, 9, 8, 9),  # Shintaro Yamazaki
    "LKM20": (10, 10, 10, 10, 10, 10, 10),  # Gun Park
    "LKM61": (10, 10, 9, 10, 10, 9, 10),  # Goo Kim
    "LKM63": (10, 9, 9, 10, 10, 10, 10),  # Shingen Yamazaki
    "LKM65": (9, 9, 8, 9, 8, 8, 8),  # Manager kim
    "LKM66": (7, 9, 7, 10, 10, 8, 8),  # Sophia Alexander
    "LKM79": (10, 10, 10, 10, 10, 10, 10),  # Doo Lee (troll OP)
    "LKM80": (10, 10, 10, 10, 10, 10, 10),  # Yenna Jang (troll OP)
    "LKM99": (9, 9, 7, 9, 9, 10, 10),  # Miss Kim
}


def get_char_stats(char_id):
    """Returns the 7-value tuple for a character ID, or None if it isn't listed."""
    return CHAR_STATS.get(str(char_id).upper())
