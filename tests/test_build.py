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

    def test_all_five_articles_have_images_and_titles_are_escaped(self):
        post = {'title': '<script> & title', 'link': 'https://www.aiforswes.com/p/a',
                'date': '2026-10-12', 'image_url': 'https://example.com/cover.gif',
                'excerpt': '<b>Opening</b> & summary'}
        rendered = build.render_articles([post] * 5)
        self.assertEqual(rendered.count('<img '), 5)
        self.assertEqual(rendered.count('class="article-link lb-media-item"'), 5)
        self.assertEqual(rendered.count('class="article-excerpt lb-media-desc"'), 5)
        self.assertNotIn('<script>', rendered)
        self.assertIn('&lt;script&gt; &amp; title', rendered)
        self.assertIn('&lt;b&gt;Opening&lt;/b&gt; &amp; summary', rendered)

    def test_load_posts_caches_all_five_covers_and_prunes_stale_files(self):
        items = []
        for idx in range(1, 11):
            items.append(
                f'<item><title>Post {idx}</title>'
                f'<link>https://www.aiforswes.com/p/post-{idx}</link>'
                f'<pubDate>Mon, {idx:02} Oct 2026 12:00:00 GMT</pubDate>'
                f'<enclosure url="https://example.com/img-{idx}.gif" type="image/gif"/></item>'
            )
        xml = ('<rss><channel>' + ''.join(items) + '</channel></rss>').encode()

        def fake_fetch(url):
            if url == build.FEED_URL:
                return xml
            return b'GIF89a\x01\x00\x01\x00'

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            covers_dir = root / build.COVERS_DIR
            covers_dir.mkdir(parents=True)
            stale = covers_dir / 'stale-old-post.gif'
            stale.write_bytes(b'old')
            with patch.object(build, 'fetch', side_effect=fake_fetch):
                posts = build.load_posts(root)
            self.assertEqual(len(posts), 5)
            self.assertFalse(stale.exists())
            for post in posts:
                self.assertTrue(post['local_image'].startswith('/static/article-covers/'))
                self.assertTrue(post['local_image'].endswith('.gif'))
                self.assertTrue((root / post['local_image'].lstrip('/')).is_file())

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
            self.assertIn('href="/now/">Now</a>', home)
            self.assertIn('href="/now/" aria-current="page">Now</a>', now)
            for page in [home, now]:
                self.assertIn('id="main"', page)
                self.assertIn('tabindex="-1"', page)
                self.assertIn('aria-label="Primary"', page)
                self.assertNotIn('aria-pressed', page)
                self.assertNotIn('target="_blank"', page)
            self.assertIn('media="(prefers-reduced-motion: reduce)"', home)
            self.assertIn('href="https://pass.aiforswes.com/"', home)
            self.assertIn('href="https://learn.aiforswes.com/"', home)
            self.assertIn('href="https://learn.aiforswes.com/"', now)
            self.assertIn('href="https://skills.aiforswes.com/"', home)
            self.assertIn('href="https://thorneloe.ai/stockboy/"', home)
            self.assertIn('href="https://github.com/loganthorneloe/skills/tree/main/skills/rtg/research"', home)
            self.assertIn('href="https://thorneloe.ai/amazon-packer/"', home)
            self.assertIn('href="/ironwake/"', home)
            self.assertIn('href="https://x.com/i/lists/2129243696566575528"', home)
            self.assertLess(home.index('id="experience"'), home.index('id="resources"'))
            self.assertLess(home.index('id="resources"'), home.index('id="writing"'))
            self.assertLess(home.index('id="writing"'), home.index('id="projects"'))
            self.assertIn('class="experience-groups"', home)
            self.assertNotIn('experience-tags', home)
            self.assertNotIn('experience-period', home)
            self.assertIn('ATX on X', home)
            self.assertIn('Lime Connect Network', home)
            self.assertIn('AI Skill Tracker', home)
            self.assertNotIn('experience-host', home)
            self.assertIn('href="/#projects"', now)
            self.assertEqual(home.count('class="article-image lb-media-cover"'), 5)
            self.assertEqual(home.count('class="article-link lb-media-item"'), 5)
            self.assertEqual(home.count('class="article-excerpt lb-media-desc"'), 5)
            self.assertIn('href="https://www.aiforswes.com/archive"', home)


    def test_extract_first_gif_frame_handles_animated_and_static_gifs(self):
        header = b'GIF89a\x01\x00\x01\x00\x00\x00\x00'
        gce = b'\x21\xf9\x04\x00\x0a\x00\x00\x00'
        frame = b'\x2c\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02\x44\x01\x00'
        single = header + gce + frame + b'\x3b'
        animated = header + gce + frame + gce + frame + b'\x3b'
        self.assertIsNone(build.extract_first_gif_frame(single))
        extracted = build.extract_first_gif_frame(animated)
        self.assertEqual(extracted, single)


if __name__ == '__main__':
    unittest.main()
