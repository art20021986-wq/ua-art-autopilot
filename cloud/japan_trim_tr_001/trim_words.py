"""JAPAN-TRIM-TR-001: the trim of a Japan lot in the site's languages (owner 2026-11-29: an exact translation).

Usual trim words are translated into Ukrainian, Russian and Georgian; model and version names (Gran Sport, Rubicon, AMG)
stay in Latin letters, as the makers write them. A dictionary, longest match first; Latin letters and digits stay.
A trim with a Japanese word the dictionary does not know, or «grade unknown», gives None and the card shows no row
(no foreign script for the client). No network, no outside translation service.
"""
import re
import unicodedata

UNKNOWN = ('グレード不明', '不明')
# Model and version names: the same Latin words in every language.
NAMES = {
    'グランスポーツ': 'Gran Sport', 'グランツーリスモ': 'Gran Turismo', 'グラン': 'Gran', 'ルビコン': 'Rubicon',
    'サハラ': 'Sahara', 'オーバーランド': 'Overland', 'トレイルホーク': 'Trailhawk', 'ラレード': 'Laredo',
    'サミット': 'Summit', 'アバンギャルド': 'Avantgarde', 'エクスクルーシブ': 'Exclusive', 'シグネチャー': 'Signature',
    'アンリミテッド': 'Unlimited', 'コンペティション': 'Competition', 'インディビジュアル': 'Individual', 'ローンチエディション': 'Launch Edition',
    'ファーストエディション': 'First Edition', 'ライン': 'Line', 'プラス': 'Plus', 'スパイダー': 'Spider', 'タルガ': 'Targa',
}
# Usual words: (Ukrainian, Russian, Georgian).
WORDS = {
    'ベースグレード': ('базова комплектація', 'базовая комплектация', 'საბაზო კომპლექტაცია'),
    'ベース': ('базова', 'базовая', 'საბაზო'),
    'スタンダード': ('стандарт', 'стандарт', 'სტანდარტი'),
    'グレード': ('комплектація', 'комплектация', 'კომპლექტაცია'),
    'スポーツ': ('спорт', 'спорт', 'სპორტი'),
    'クーペ': ('купе', 'купе', 'კუპე'),
    'カブリオレ': ('кабріолет', 'кабриолет', 'კაბრიოლეტი'),
    'コンバーチブル': ('кабріолет', 'кабриолет', 'კაბრიოლეტი'),
    'ロードスター': ('родстер', 'родстер', 'როდსტერი'),
    'セダン': ('седан', 'седан', 'სედანი'),
    'ワゴン': ('універсал', 'универсал', 'უნივერსალი'),
    'ツーリング': ('універсал', 'универсал', 'უნივერსალი'),
    'ハッチバック': ('хетчбек', 'хэтчбек', 'ჰეჩბეკი'),
    'リミテッド': ('обмежена серія', 'ограниченная серия', 'შეზღუდული სერია'),
    'エディション': ('серія', 'серия', 'სერია'),
    'プレミアム': ('преміум', 'премиум', 'პრემიუმი'),
    'ラグジュアリー': ('люкс', 'люкс', 'ლუქსი'),
    'パッケージ': ('пакет', 'пакет', 'პაკეტი'),
    'ハイブリッド': ('гібрид', 'гибрид', 'ჰიბრიდი'),
    'ターボ': ('турбо', 'турбо', 'ტურბო'),
    'ディーゼル': ('дизель', 'дизель', 'დიზელი'),
    'ロングホイールベース': ('подовжена база', 'удлинённая база', 'წაგრძელებული ბაზა'),
    'ロング': ('подовжена', 'удлинённая', 'წაგრძელებული'),
    'ショート': ('коротка', 'короткая', 'მოკლე'),
    'カスタム': ('кастом', 'кастом', 'ქასთომი'),
    'スペシャル': ('спеціальна', 'специальная', 'სპეციალური'),
    'クラシック': ('класик', 'классик', 'კლასიკი'),
    'レザー': ('шкіра', 'кожа', 'ტყავი'),
    'サンルーフ': ('люк', 'люк', 'ლუქი'),
    'ブラック': ('чорна', 'чёрная', 'შავი'),
    'ホワイト': ('біла', 'белая', 'თეთრი'),
    'コンフォート': ('комфорт', 'комфорт', 'კომფორტი'),
    'エレガンス': ('елеганс', 'элеганс', 'ელეგანსი'),
    'デザイン': ('дизайн', 'дизайн', 'დიზაინი'),
    'パフォーマンス': ('перформанс', 'перформанс', 'პერფორმანსი'),
    'ドア': ('двері', 'двери', 'კარი'),
    '特別仕様車': ('спеціальна серія', 'специальная серия', 'სპეციალური სერია'),
    '限定車': ('обмежена серія', 'ограниченная серия', 'შეზღუდული სერია'),
    '限定': ('обмежена серія', 'ограниченная серия', 'შეზღუდული სერია'),
    '左ハンドル': ('ліве кермо', 'левый руль', 'მარცხენა საჭე'),
    '四駆': ('повний привід', 'полный привод', 'სრული წამყვანი'),
    '二駆': ('привід на одну вісь', 'привод на одну ось', 'ერთი წამყვანი ღერძი'),
}
JAPANESE = re.compile(r'[぀-ヿㇰ-ㇿ㐀-鿿]')
TABLE = {**{k: (v, v, v) for k, v in NAMES.items()}, **WORDS}
KEYS = sorted(TABLE, key=len, reverse=True)
SEPARATORS = {'・': ' ', '　': ' '}


def translate(trim):
    """(Ukrainian, Russian, Georgian) for the trim, or None when it says nothing the client can read."""
    text = unicodedata.normalize('NFKC', trim or '').strip()
    if not text or text in UNKNOWN:
        return None
    for mark, plain in SEPARATORS.items():
        text = text.replace(mark, plain)
    tokens = []  # (kind, (uk, ru, ka)): 'name', 'word' or 'text' (letters and digits that stay)
    i = 0
    while i < len(text):
        word = next((k for k in KEYS if text.startswith(k, i)), None)
        if word:
            tokens.append(('name' if word in NAMES else 'word', TABLE[word]))
            i += len(word)
        elif tokens and tokens[-1][0] == 'text':
            tokens[-1] = ('text', tuple(x + text[i] for x in tokens[-1][1]))
            i += 1
        else:
            tokens.append(('text', (text[i],) * 3))
            i += 1
    tokens = [(kind, value) for kind, value in tokens if kind != 'text' or value[0].strip()]
    parts = [[], [], []]
    for n, (kind, value) in enumerate(tokens):
        before = tokens[n - 1][0] if n else None
        # «Gran Sport, купе», «Турбо, гібрид»: a comma between two dictionary words when one of them is a usual word
        mark = ', ' if before and before != 'text' and kind != 'text' and 'word' in (before, kind) else ' '
        for k in range(3):
            parts[k].append((mark if n else '') + value[k].strip())
    result = tuple(tidy(''.join(p), k < 2) for k, p in enumerate(parts))
    if not result[0] or any(JAPANESE.search(r) for r in result):
        return None
    return result


def tidy(text, capital):
    """Single spaces; a capital first letter in Ukrainian and Russian (Georgian has no capitals)."""
    text = re.sub(r'\s+', ' ', text).strip()
    return text[:1].upper() + text[1:] if capital else text
