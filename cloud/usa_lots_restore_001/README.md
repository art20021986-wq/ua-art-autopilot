# USA-RESTORE — вернуть на сервер сборщик лотов США (IAAI)

- Что ставится (ровно то, что убрал USA-REMOVE 11.12, байт в байт как было последним):
  - `usa_auction/` — `__init__.py`, `fetch.py`, `job.py`, `pages.py`, `selection.py`, `views.py` (версия USA-LOTS-FIX6-INSTALL-20261128);
  - `usa_ticker_job.py` — запуск сборщика;
  - задача на сервере раз в час `python3.10 /home/Carix/usa_ticker_job.py` — создаётся, только если её нет; первый запуск через 2 минуты после установки, дальше каждый час в эту минуту.
- Папку `usa_auction_data/` и файлы лотов `video/usa/lots.json`, `feed.json`, `gallery/`, `lots/` пишет сам сборщик при первом запуске, не установка.
- Что НЕ возвращается (владелец убрал): `usa_costs.py`, `usa_tariffs_sync.py` и его задача, `video/usa/tariffs.json`, `video/usa/usa-calc.js`, блок лотов на `video/usa.html`. Страницы не меняются (usa.html остаётся как поставил AMC-CARDS), Корея, CRM и боты не трогаются.
- Превью отказывает, если на сервере уже есть `usa_auction/`, `usa_ticker_job.py`, `usa_auction_data/`, файлы лотов в `video/usa/` или задача США; при стопе автопилота (HALT) не запускается.
- Откат убирает только своё: файлы сборщика, его задачу и то, что сборщик записал (`video/usa/lots.json`, `feed.json`, `gallery/`, `lots/`, `usa_auction_data/`); папку `video/usa/` — только если её не было и она пуста. `video/usa.html` и всё остальное в `video/` не трогаются.
- Установка — через `make_release.py` (превью, затем установка) только после «да» владельца.
