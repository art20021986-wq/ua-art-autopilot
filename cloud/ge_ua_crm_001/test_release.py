#!/usr/bin/env python3
"""GE-UA-CRM-001: the candidate on a copy of the live ua_order/host.py; the new files are the package's own."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder  # noqa: E402
import release_constants  # noqa: E402

FIX = HERE/'fixtures'


def source():
    return {candidate_builder.HOST: (FIX/'order_host.txt').read_bytes()}


class CandidateTests(unittest.TestCase):
    def test_candidate_is_four_new_files_and_one_isolated_mount(self):
        src = source()
        files = candidate_builder.build(src, {})
        self.assertEqual(set(files), {'ua_logistics.py', 'ua_logistics_web.py', 'video/logistika.html',
                                      'video/logistika_work.html', 'ua_order/host.py'})
        for name, local in (('ua_logistics.py', 'ua_logistics.py'), ('ua_logistics_web.py', 'ua_logistics_web.py'),
                            ('video/logistika.html', 'logistika.html'),
                            ('video/logistika_work.html', 'logistika_work.html')):
            self.assertEqual(files[name], (HERE/local).read_bytes())
        host = files['ua_order/host.py'].decode('utf-8')
        compile(host, 'host.py', 'exec')
        self.assertIn('ua_logistics_web.mount(application)', host)
        self.assertLess(host.index('ua_google_ads_oauth_web.mount'), host.index('ua_logistics_web.mount'))
        self.assertIn(candidate_builder.PATCH, host)  # right before the order feature is loaded
        self.assertEqual(candidate_builder.unhost(host).encode('utf-8'), src['ua_order/host.py'])  # nothing else

    def test_mount_is_isolated(self):
        self.assertIn('    except Exception as exc:\n'
                      "        log.error('Logistics cabinet unavailable (%s)', type(exc).__name__)\n",
                      candidate_builder.PATCH)

    def test_host_refuses_twice_and_a_file_without_the_anchor(self):
        once = candidate_builder.host(source()['ua_order/host.py'].decode('utf-8'))
        with self.assertRaisesRegex(ValueError, 'ALREADY_APPLIED'):
            candidate_builder.host(once)
        with self.assertRaisesRegex(ValueError, 'SHAPE'):
            candidate_builder.host('def mount_application(application):\n    loaded = current()\n')

    def test_health_checks_are_existing_public_urls(self):
        for url in release_constants.HEALTH_CHECKS:
            self.assertTrue(url.startswith('https://www.uaart.com.ua/video/'))


if __name__ == '__main__':
    unittest.main()
