"""Auction cards: Japan without the auction house, makes and gearbox in words, phone cards and photo strip
(JAPAN-HOUSE-HIDE-001, AUCTION-NAMES-001, LOT-CARD-LANDSCAPE-001; owner «да» 2026-11-29)."""
PREVIEW_TASK = 'AUCTION-CARDS-PREFLIGHT-20261129-R4'  # R1 superseded (usa.html added); R2 HTTP_500 creating the PA task, nothing ran; R3 RESOURCE_BUSY on the R2 claim (reconciled, PR #2633)
INSTALL_TASK = 'AUCTION-CARDS-INSTALL-20261129'
PACKAGE = 'cloud/auction_cards_p1'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html',
                 'https://www.uaart.com.ua/video/japan.html', 'https://www.uaart.com.ua/video/usa.html')
