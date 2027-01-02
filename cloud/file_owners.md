# Чей файл (правило владельца 29.11, coordinator.md п.10)

У каждого установленного файла одна сессия-владелец. Чужая правка передаётся владельцу файла.

| Файл / область | Сессия-владелец |
|---|---|
| video/korea.html, video/japan.html, video/usa.html, video/order/lot-card.css, video/order/photo-strip.js | 40 |
| korea_auction/collect.py, public.py, names.py; japan_auction/*; lotte_auction/*, lotte_job.py | 40 |
| korea_auction/ticker.py; usa_auction/*, usa_ticker_job.py | 45 |
| ua_auction_login.py (форма «🔑 Доступ к аукционам») | 40 |
| ua_korea_login.py, общий ua-login.js, шапка/меню ☰, site_menu | 49 |
| ua_home_blocks.py, ua_own_strip.py, video/index.html | 50 |
| ua_auction_web.py, ua_lot_alerts*.py, ua_site_managers*.py, ua_work_tg.py, video/kabinet.html, team_bot.py (с 30.11), ua_kr_prices_bot.py, ua_service_prices.py | 51 |
| ВРЕМЕННАЯ ДЕЛЕГАЦИЯ (задача «Александр — админ-кабинет», координатор 10.12): ua_site_managers.py, ua_site_roles.py, ua_auction_web.py правит сессия «Сотрудники» (session_012KEXacB5Loj1Fx3wZxL6Ay). 51 простаивает с 07.12, ветка glf-install-launch эти файлы не трогает. После установки владение возвращается к 51. | «Сотрудники» (врем.) |
| ua_auction_clients_bot.py, ua_auction_clients_view.py, ua_menu_extra.py (BOT CRM: клиенты только с сайта по приглашению) | 54 (передано от 51 координатором 10.12; ветка 51 эти файлы не трогала) |
| cars_ui.py (CRM-бот, общий файл) | очередь: сначала 50 (кнопка «Фото главной»), затем 51 (оптовые клиенты, 3 кнопки); каждая сессия — только свой блок с маркером |
| ua_crm_orders.py, ua_review_link.py; cloud/gsc_report/*; SEO-посадочные | 44 |
| Google Ads (ads_*), ua_google_tag | 37 |
| cloud/growth_head_001/*, cloud/growth_leads_001/*, .claude/agents/head-of-growth.md | агент HEAD OF GROWTH (GROWTH-001) |
| cloud/carriers_list_002/*, рассылка Gmail | 42 |
| stranica.py, master_card.py, yadro.py (карточки авто, этапы/сроки; с 30.11) | 52 |
