"""CRM-NEWSTYLE-CLIENT-001 — кабинет клиента в НОВОМ стиле (утверждённый прототип crm_proto_001).

Хирургически и ОБРАТИМО добавляет ОДИН блок <style id="ua-newstyle-client"> в конец <head> живой
video/kabinet.html — он перекрывает старую тёмную тему на новый кремово-бордовый стиль по ВСЕЙ странице
(шапка, автопоиск, оформление доставки, логистика, уведомления, диалоги). Разметка, язык (uk/ru/ka),
данные, оплаты, этапы, оформление заявки, автопоиск, рефералы, выход, «від лиця» — НЕ меняются
(только внешний вид). inverse() удаляет блок и возвращает страницу 1-в-1.
"""

TARGET = 'video/kabinet.html'
TARGETS = (TARGET,)
NEW = ()
DEPENDENCY_SHA256 = {}
MARKER = '<style id="ua-newstyle-client">'
ANCHOR = '</head>'
BLOCK = '<style id="ua-newstyle-client">/*newstyle-client-v2*/\n:root{--np:#f3eee4;--nc:#fbf8f2;--nc2:#f4efe6;--nl:#e7ddcb;--ni:#2a1f17;--nm:#8a7a66;--nb:#7c1e2e;--nb2:#9a3242;--ng:#c6951f;--ngr:#1f8f4e}\nhtml,body{background:var(--np)!important;color:var(--ni)!important}\n.cab,.cab h1,.cab h2,.cab h3,.cab h4{color:var(--ni)!important}\n.cab a{color:var(--nb)!important}\n/* header */\n.site-header,.ua-cab-head,.header-main,.header-contacts,.lang-toggle,.ua-sm-drawer{background:#fff!important;color:var(--ni)!important;border-color:var(--nl)!important}\n.ua-cab-head b,.ua-cab-head .brand,.site-header b,.site-header a,.header-main a,.brand-copy b{color:var(--ni)!important}\n.ua-cab-head small,.brand-copy small{color:var(--nm)!important}\n.brand-mark{background:var(--nb)!important;color:#fff!important}\n.ua-cab-back,.ua-hnav a,.ua-hnav-home,.ua-hnav-back{color:var(--nb)!important;border-color:var(--nl)!important;background:#f6ecec!important}\n/* generic surfaces/text by family */\n[class^="mr-"],[class*=" mr-"],[class^="lgx"],[class*=" lgx"],[class^="ua-sm-"],[class*=" ua-sm-"],[class^="cnf"],[class*=" cnf"],[class^="uap-"],[class*=" uap-"]{color:var(--ni)!important;border-color:var(--nl)!important}\n.mr-g,.mr-wide,.mr-ai,.mr-photo,.mr-cty,.mr-grid,.mr-msg,.cnf,.cnf-cap,.uap-pop,.lgx,.lgx-a,.lgx-b,.lgx-c,.lgx-i,.lgx-n,.lgx-x,.ua-sm-drawer,.ua-sm-sub,.ua-sm-btn{background:var(--nc)!important}\n.mr-lbl,.mr-hint,.mr-gt,.ua-sm-n,.mr-issued,.mr-ctys,.mr-tg,.cnf-cap{color:var(--nm)!important}\n.mr-g small,.lgx small,.ua-sm-sub small,.cab-me span{color:var(--nm)!important}\n/* selected / accent pills */\n.on,.ua-sm-on,.mr-cty.on,.pill.on{background:var(--nb)!important;border-color:var(--nb)!important;color:#fff!important}\n.ua-sm-flag{background:var(--nc2)!important}\n/* form controls */\ninput,select,textarea,.mr-g input,.mr-g select,.mr-g textarea{background:#fff!important;color:var(--ni)!important;border-color:var(--nl)!important}\noption{background:#fff!important;color:var(--ni)!important}\n/* buttons: plain dark buttons → light card (gold/burgundy action links keep their own colour) */\nbutton{background:var(--nc)!important;color:var(--ni)!important;border:1px solid var(--nl)!important}\n.mr-grow,.mr-st,.ua-sm-btn{background:var(--nc)!important;color:var(--ni)!important}\nb.h,.cab .h,.h{color:var(--ni)!important}\n/* cabinet card family (logistics) */\n.cab-me,.cab-card,.cab-bid{background:var(--nc)!important;border:1px solid var(--nl)!important;color:var(--ni)!important;box-shadow:0 6px 18px rgba(120,30,46,.06)!important}\n.cab-in,.cab-title,.cab-bid .top{color:var(--ni)!important}\n.cab-tag{background:#fff!important;border:1px solid var(--nl)!important;color:var(--nm)!important}\n.cab-h,.cab-sub,.cab-pay small,.cab-none,.cab-steps .todo{color:var(--nm)!important}\n.cab-chip.ok,.ok{background:#e3f4e9!important;color:#1f7a45!important;border:1px solid #b9e0c8!important}\n.cab-chip.wait,.wait{background:#f6ecd4!important;color:#946a12!important;border:1px solid #e3cd98!important}\n.cab-chip.bad,.bad{background:#f6e3e3!important;color:#9a2b2b!important;border:1px solid #e6c2c2!important}\n.cab-steps li{color:var(--ni)!important}\n.cab-steps li:before{background:var(--nl)!important}\n.cab-steps li:after{background:var(--nl)!important}\n.cab-steps .done:before{background:var(--ngr)!important}\n.cab-steps .current{color:var(--nb)!important}\n.cab-steps .current:before{background:var(--ng)!important;box-shadow:0 0 0 4px rgba(198,149,31,.22)!important}\n.cab-bar{background:#eee4d2!important}.cab-bar i{background:var(--ngr)!important}\n.cab-warn{background:#fbf2e0!important;border:1px solid #e3cd98!important;color:#946a12!important}\n.cab-usd{color:var(--ngr)!important}\n#cab-out{background:var(--nb)!important;color:#fff!important}\n/* keep the GPS/track blue button as accent but ensure readable (leave as is) */\n</style>'


def targets(root):
    return TARGETS


def is_page(name):
    return name.endswith('.html')


def transform(html):
    if MARKER in html:
        raise ValueError('NEWSTYLE_CLIENT_ALREADY_APPLIED')
    if html.count(ANCHOR) != 1:
        raise ValueError('NEWSTYLE_CLIENT_ANCHOR:%d' % html.count(ANCHOR))
    return html.replace(ANCHOR, BLOCK + ANCHOR, 1)


def inverse(html):
    if MARKER not in html:
        raise ValueError('NEWSTYLE_CLIENT_NOT_APPLIED')
    if html.count(BLOCK) != 1:
        raise ValueError('NEWSTYLE_CLIENT_INV_ANCHOR:%d' % html.count(BLOCK))
    return html.replace(BLOCK, '', 1)


def build(source, dependencies=None):
    """Apply the surgical style-injection to each target page; return {name: new_bytes}."""
    out = {}
    for name, data in source.items():
        text = data.decode('utf-8')
        out[name] = transform(text).encode('utf-8')
    return out
