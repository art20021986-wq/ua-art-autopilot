# JAPAN-SHEET-001 — японская машина по листу аукциона → черновик в CRM-боте (сессия 52)

Задача владельца 29.11 (tasks/JAPAN-SHEET-001.md). Пакет готов, НЕ установлен. Превью и установка — только по «можно»
координатора; установка — только после «Да» владельца на экраны (макет cloud/photos/52-JAPAN-SHEET-mockup.png).

## Что меняется (только CRM-бот)
- ua_new_car_bot.py (заменяется; на сервере 257b4380… = VIN-MVS-INSTALL-20261117): «Создать новое объявление» →
  «Откуда автомобиль?» 🇰🇷 Корея (как было: VIN) / 🇯🇵 Япония.
- Новые модули (каждый — одна ответственность):
  - ua_sheet_ai.py — один запрос к Claude (urllib, JSON-схема): лист + фото → поля, номер кузова, цвет по фото,
    доля нижней полосы продавца на каждом фото. Ключ — /home/Carix/anthropic_api.txt (не читается в логи).
  - ua_car_photo.py — обрезка нижней полосы (≤30 %), зеркало MIRROR=True (владелец 30.11 «да»); фото показываются в чате до сохранения.
  - ua_japan_draft.py — черновик: поля CRM (марка, модель, номер кузова/VIN, год, пробег, топливо, объём, КПП,
    привод, цвет) и прочие строки листа (→ описание карточки); обязательные графы REQUIRED (предложение владельцу).
  - ua_japan_card.py — сохранение только путями CRM: photo_card.create_card, ua_car_country.set_country(japan),
    db.update_card_field(condition_text), очередь фото cars_ui._v165_spool_enqueue/_v165_spool_drain.
  - ua_japan_bot.py — Telegram: альбом (4 с после последнего фото) → черновик с ❌ / ✏️ → «✅ Сохранить черновик» →
    уведомление владельцу и управляющему (ua_full_access) «🆕 Новое авто готово — укажите цену» с «💵 Указать цену»
    (car_setf:<id>:price_uah — ввод цены CRM). Публикация — своя кнопка CRM, автопубликации нет.
- cars_ui.py, photo_card.py, ai_filter.py и др. не меняются (в плане — защищённые).

## Проверки
Тесты 39/39 (test_sheet, test_japan_bot, test_japan_card, test_release, test_deployment). Локально: validate/compile/test
execution_contract — PASS, маршрут STANDARD. Превью (smoke в python3.10, запись файлов запрещена) сверяет на сервере
все используемые имена CRM, Pillow, Telegram (run_once user_id), черновик Nissan Note; crm.db не читает, ИИ не вызывает.
Проба JAPAN-SHEET-PROBE-20261129 отклонена автопилотом (CRITICAL_TEXT) — заменена этим превью (координатор, вариант 2).

## Запуск
python3 cloud/japan_sheet_001/make_release.py launch JAPAN-SHEET-PREFLIGHT-20261129   # по «можно» координатора
После превью и «Да» владельца: заполнить APPROVAL в make_release.py → make_release.py install → PR → launch.
