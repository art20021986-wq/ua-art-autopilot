"""video/index.html: remove the stray Japan terms panel from the «5 кроків» block (HOME-JAPAN-SOON-001).

Owner, 2026-12-11: the home «5 steps» block must show all 8 countries nicely, with «coming soon» for every country
except Korea. Only Japan was out of line — it showed a prices/terms panel («Послуга 1 000 $», «≈ 6 міс.», …) together
with the «coming soon» note. This removes that one stray panel (data-hb-terms="japan") so Japan reads the same clean
«Незабаром…» card as the other six non-Korea countries. Korea's panel, the 8-country selector, every link and every
other byte stay. The panel must occur exactly once, otherwise nothing is changed. It does not touch JAPAN-LHD /
JAPAN-STOCK work in other files.
"""
# The stray Japan terms panel, byte for byte as live (ua-how block of video/index.html).
OLD = '<div class="hb-terms" data-hb-terms="japan" hidden><div><small data-uk="📄 Договір" data-ru="📄 Договор" data-ka="📄 ხელშეკრულება">📄 Договір</small> <b class="hb-yes" data-uk="Так" data-ru="Да" data-ka="დიახ">Так</b></div><div><small data-uk="💼 Послуга супроводу" data-ru="💼 Услуга сопровождения" data-ka="💼 თანხლების მომსახურება">💼 Послуга супроводу</small> <b data-uk="1 000 $" data-ru="1 000 $" data-ka="1 000 $">1 000 $</b> <em data-uk="авто до 15 000 $; дорожче — +100 $ за кожні наступні 10 000 $" data-ru="авто до 15 000 $; дороже — +100 $ за каждые следующие 10 000 $" data-ka="ავტომობილი 15 000 $-მდე; უფრო ძვირი — +100 $ ყოველ მომდევნო 10 000 $-ზე">авто до 15 000 $; дорожче — +100 $ за кожні наступні 10 000 $</em></div><div><small data-uk="💳 Передоплата" data-ru="💳 Предоплата" data-ka="💳 წინასწარი გადახდა">💳 Передоплата</small> <b data-uk="1 000 $" data-ru="1 000 $" data-ka="1 000 $">1 000 $</b></div><div><small data-uk="⏱ Термін доставки" data-ru="⏱ Срок доставки" data-ka="⏱ მიწოდების ვადა">⏱ Термін доставки</small> <b data-uk="≈ 6 міс." data-ru="≈ 6 мес." data-ka="≈ 6 თვე">≈ 6 міс.</b> <em data-uk="купівля → відправка 1 міс., пором 2 міс., Грузія 1 міс., до України 3 тиж." data-ru="покупка → отправка 1 мес., паром 2 мес., Грузия 1 мес., до Украины 3 нед." data-ka="შეძენა → გაგზავნა 1 თვე, ბორანი 2 თვე, საქართველო 1 თვე, უკრაინამდე 3 კვირა">купівля → відправка 1 міс., пором 2 міс., Грузія 1 міс., до України 3 тиж.</em></div></div>'

# Public proof after install: Korea's terms panel stays (Korea untouched);
# the Japan panel and its unique term are gone.
CHECK = 'data-hb-terms="korea"'
GONE = ('data-hb-terms="japan"',
        'купівля → відправка 1 міс., пором 2 міс., Грузія 1 міс., до України 3 тиж.')


def build(source):
    page = source.decode('utf-8')
    if page.count(OLD) != 1:
        raise ValueError('HOME_JAPAN_SOON_ANCHOR')
    page = page.replace(OLD, '', 1)
    return page.encode('utf-8')
