# Client video (owner 10.12): vertical phone format (like TikTok), one screen per slide, as the client sees it.
# Owner 10.12: ~1.5 min — short, clear, competent; confident announcer delivery. After the order — only the
# logistics cabinet. Flow (owner 10.12): payment → car accepted → container formation → port loading.
# Route number from day one, GPS from dispatch to Kyiv; no container number.
# Brand (owner 08.12): Carix LLC (Georgia) — logo only, the name is not spoken or written in the text.
THEME = 'carix'
VERTICAL = True
NATIVE = [7, 28, 29, 31]  # UA ART screens and the two-cabinet picture keep their own colours
TEMPO, PAUSE, LEAD, TAIL = 1.0, 0.3, 0.4, 0.6  # announcer: brisk and firm
SLIDES = [
 dict(kind='title', title='Ваш автомобиль из Грузии —', accent='под контролем',
      sub='Мультимодальная доставка авто из Грузии в Украину',
      say='Мультимодальная доставка авто из Грузии в Украину. Под контролем на каждом шаге.'),
 dict(img=[(28, 1)], chip='Вход', title='Личное приглашение',
      say='Личная ссылка — и вход через Гугл в два касания.'),
 dict(img=[(28, 2)], chip='Цена и срок', title='≈ 1 700 $ до Одессы',
      say='Около тысячи семисот долларов до Одессы, с брокером. Срок — от тринадцати до девятнадцати дней.'),
 dict(img=[(7, 0)], chip='Заявка', title='За пару минут',
      say='Заявка — за пару минут: вводите VIN, остальное заполнится само.'),
 dict(img=[(7, 2)], chip='С первого дня', title='Номер маршрута',
      say='С первого дня у вас номер маршрута. По нему вы отслеживаете авто от А до Я.'),
 dict(img=[(29, 1)], chip='Кабинет логистики', title='Вся доставка — здесь',
      say='Кабинет логистики: этапы, стоимость и маршрут онлайн.'),
 dict(img=[(3, 0, 'top')], chip='Маршрут', title='9 этапов',
      say='Девять этапов: из Грузии через Чёрное море до Одессы. Первый — приняли авто.'),
 dict(img=[(3, 0, 'bottom')], chip='Одесса', title='Таможня и выдача',
      say='В Одессе — таможня и выдача. В Киев доставим по согласованию.'),
 dict(img=[(9, 1)], chip='Оплата', title='Без скрытых доплат',
      say='Одна цена до Одессы. Без скрытых доплат.'),
 dict(img=[(10, 2)], chip='Шаг 1', title='Авто принято',
      say='После оплаты принимаем ваше авто: фото со всех сторон и видео — сразу вам в Telegram.'),
 dict(img=[(8, 2)], chip='Шаг 2', title='Формирование контейнера',
      say='Затем формируем контейнер — строго по очереди оплаты — и отправляем на загрузку в порт. GPS на машине — от отправки до Киева.'),
 dict(img=[(11, 1)], chip='Фото', title='На каждом этапе',
      say='Фото вашей машины на каждом этапе — сразу в Telegram.'),
 dict(img=[(31, 1)], chip='Кабинет', title='Всё — и в кабинете',
      say='Всё, что приходит в Telegram, дублируется в кабинете — с фото и видео. Можно и без Telegram.'),
 dict(img=[(19, 1)], chip='Киев', title='До вашего адреса',
      say='В Киев — автовозом или лафетом, прямо по вашему адресу.'),
 dict(img=[(20, 2)], chip='Финал', title='Разрешено к выдаче',
      say='Машина на месте — забираете после полной оплаты.'),
 dict(kind='title', title='Прозрачно. Быстро.', accent='Под контролем.',
      bullets=['Номер маршрута с первого дня', 'GPS до Киева', 'Фото на каждом этапе'],
      sub='Мультимодальная доставка авто из Грузии в Украину',
      say='Прозрачно. Быстро. Под контролем. Оставьте заявку сегодня.'),
]
