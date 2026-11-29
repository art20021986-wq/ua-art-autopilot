# KW-METRICS-20261129 — частотность запросов (Keyword Planner, только чтение)

Запрос сессии 44 (AUCTION-SEO-001): частотность ядра запросов из `cloud/auction_seo_001/plan.md` (раздел «Ядро запросов»:
16 uk + 15 ru, бренды K Car / Lotte / Glovis / Encar — в обоих языках). Пакет `cloud/kw_metrics_001`: на сервере по ключам
из /home/Carix/google_ads_api.json — токен, валюта аккаунта (googleAds:search) и KeywordPlanIdeaService
.GenerateKeywordHistoricalMetrics: Украина (geoTargetConstants/2804), Google Search, последние 12 полных месяцев,
отдельный запрос на язык (uk 1036, ru 1031) и на каждые ≤10 000 слов (задел для KOREA-KW-MILLION; до 20 000 слов за запуск).
Отчёт: средняя частотность, конкуренция и индекс, ставки верха страницы (грн), помесячно, близкие варианты Google.
Результат `cloud/kw_metrics_001/keywords-<день>.json`; после запуска `make_request.py publish <день>` копирует его в
`cloud/auction_seo_001/keywords.json` (запуск пишет только в свой пакет). Список запросов зашит в сам запрос (sha256).
Ничего не создаётся, не меняется и не тратится; mutate-вызовов нет. Если Basic access ещё не одобрен — в отчёте будет
ошибка Google по каждому языку. Тесты: 15.
