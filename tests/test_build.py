import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import build


class SiteBuildTests(unittest.TestCase):
    def test_feed_filters_invalid_links_and_sorts_unique_posts(self):
        def item(slug, day, title='Article'):
            return (f'<item><title>{title}</title><link>{slug}</link>'
                    f'<pubDate>Mon, {day:02} Oct 2026 12:00:00 GMT</pubDate></item>')
        xml = '<rss><channel>' + ''.join([
            item('https://www.aiforswes.com/p/old', 1),
            item('https://www.aiforswes.com/p/new', 12, 'AI &amp; systems'),
            item('https://www.aiforswes.com/p/new', 12),
            item('javascript:alert(1)', 13),
            item('https://example.com/p/not-newsletter', 13),
        ]) + '</channel></rss>'
        posts = build.parse_posts(xml)
        self.assertEqual([p['title'] for p in posts], ['AI & systems', 'Article'])

    def test_articles_render_scannable_qr_plates_and_escape_titles(self):
        post = {'title': '<script> & title', 'link': 'https://www.aiforswes.com/p/a',
                'date': '2026-10-12', 'image_url': 'https://example.com/cover.jpg'}
        rendered = build.render_articles([post] * 5)
        self.assertEqual(rendered.count('<img '), 0)
        self.assertEqual(rendered.count('class="article-link lb-tile"'), 5)
        self.assertEqual(rendered.count('class="article-qr"'), 5)
        self.assertEqual(rendered.count('class="article-qr-eye"'), 5)
        self.assertNotIn('<script>', rendered)
        self.assertIn('&lt;script&gt; &amp; title', rendered)

    def test_unavailable_feed_retains_cached_articles(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'data').mkdir()
            cached = [{'title': 'Cached article'}]
            (root / 'data/latest-articles.json').write_text(json.dumps(cached))
            with patch.object(build, 'fetch', side_effect=OSError('offline')):
                self.assertEqual(build.load_posts(root), cached)

    def test_offline_build_preserves_routes_and_project_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for folder in ['templates', 'data', 'static']:
                shutil.copytree(build.ROOT / folder, root / folder)
            with patch.object(build, 'fetch', side_effect=AssertionError('Network access')):
                build.build(root, offline=True, prebuilt_brand=True)
            home = (root / 'index.html').read_text()
            now = (root / 'now/index.html').read_text()
            about = (root / 'about/index.html').read_text()
            self.assertNotIn('{{', home + now)
            self.assertIn('https://thorneloe.ai/now/', now)
            self.assertIn('content="0;url=/now/"', about)
            for page in [home, now]:
                self.assertIn('href="/now/">Now</a>', page)
            self.assertIn('href="https://thorneloe.ai/jobs/"', home)
            self.assertIn('href="https://thorneloe.ai/stockboy/"', home)
            self.assertIn('href="https://thorneloe.ai/amazon-packer/"', home)
            self.assertLess(home.index('id="experience"'), home.index('id="writing"'))
            self.assertLess(home.index('id="writing"'), home.index('id="projects"'))
            self.assertIn('class="experience-list lb-rows"', home)
            self.assertIn('<article class="card lb-tile" data-tool="ml" data-colophon="Two-minute ML">', home)
            self.assertIn('href="/#projects"', now)
            self.assertIn('class="life-bg"', home)
            self.assertIn('class="life-toggle"', home)
            self.assertEqual(home.count('class="article-image"'), 0)
            self.assertEqual(home.count('class="article-link lb-tile"'), 5)
            self.assertEqual(home.count('class="article-qr"'), 5)
            self.assertGreaterEqual(home.count('class="micro-colophon"'), 9)


if __name__ == '__main__':
    unittest.main()
