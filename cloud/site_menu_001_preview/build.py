"""Preview stand: live page + the menu module (CSS into <head>, block into the header) -> out/."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, sys.argv[1])
import ua_site_menu as m  # noqa: E402
import ua_korea_login as kl  # noqa: E402

for src in sorted((HERE / 'src').glob('*.html')):
    html = src.read_text(encoding='utf-8')
    out = m.apply(kl.apply(html), root=str(HERE / 'video'))
    out = out.replace('</head>', '<style id="ua-sm-css">' + m.CSS + '</style></head>', 1)
    (HERE / 'out' / src.name).write_text(out, encoding='utf-8')
    print(src.name, out.count(m.START), 'desktop-nav' in out)
