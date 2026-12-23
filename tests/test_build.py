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

    def test_three_articles_have_images_and_titles_are_escaped(self):
        post = {'title': '<script> & title', 'link': 'https://www.aiforswes.com/p/a',
                'date': '2026-10-12', 'image_url': 'https://example.com/cover.gif',
                'excerpt': '<b>Opening</b> & summary'}
        rendered = build.render_articles([post] * 5)
        self.assertEqual(rendered.count('<img '), 3)
        self.assertEqual(rendered.count('class="afse-article-link"'), 3)
        self.assertEqual(rendered.count('class="article-excerpt"'), 3)
        self.assertNotIn('<script>', rendered)
        self.assertIn('&lt;script&gt; &amp; title', rendered)
        self.assertIn('&lt;b&gt;Opening&lt;/b&gt; &amp; summary', rendered)

    def test_load_posts_caches_three_covers_and_prunes_stale_files(self):
        items = []
        for idx in range(1, 6):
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
            self.assertEqual(len(posts), 3)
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
            about = (root / 'about/index.html').read_text()
            self.assertFalse((root / 'now/index.html').exists())
            self.assertNotIn('{{', home)
            self.assertIn('content="0;url=/"', about)
            self.assertNotIn('href="/now/"', home)
            self.assertNotIn('href="/">Home</a>', home)
            self.assertIn('id="main"', home)
            self.assertIn('tabindex="-1"', home)
            self.assertIn('aria-label="Primary"', home)
            self.assertNotIn('aria-pressed', home)
            self.assertNotIn('target="_blank"', home)
            self.assertIn('media="(prefers-reduced-motion: reduce)"', home)
            self.assertIn('I see AI as the great accelerator, and research and development as the highest-impact application.', home)
            self.assertIn('Creating universally useful, accessible, and meaningful AI comes down to how many engineers can build with AI.', home)
            self.assertIn('If you want to get in touch, <a class="lb-link" href="mailto:logan@thorneloe.ai">send me an email</a>.', home)
            self.assertIn('class="hero-social" href="mailto:logan@thorneloe.ai" aria-label="Email"', home)
            self.assertNotIn('>Get in touch</a>', home)
            self.assertIn('href="https://pass.aiforswes.com/"', home)
            self.assertIn('href="https://learn.aiforswes.com/"', home)
            self.assertIn('href="https://skills.aiforswes.com/"', home)
            self.assertIn('href="https://thorneloe.ai/stockboy/"', home)
            self.assertIn('href="https://github.com/loganthorneloe/skills/tree/main/skills/rtg/research"', home)
            self.assertIn('href="https://thorneloe.ai/amazon-packer/"', home)
            self.assertIn('href="/ironwake/"', home)
            self.assertIn('href="https://x.com/i/lists/2129243696566575528"', home)
            self.assertLess(home.index('id="writing"'), home.index('id="resources"'))
            self.assertLess(home.index('id="resources"'), home.index('id="experience"'))
            self.assertLess(home.index('id="experience"'), home.index('id="community"'))
            self.assertLess(home.index('id="community"'), home.index('id="projects"'))
            self.assertIn('class="afse-bento"', home)
            self.assertIn('I explain what engineers should understand about AI.', home)
            self.assertIn('ATX on X', home)
            self.assertIn('Lime Connect Network', home)
            self.assertIn('<h2 id="experience-title">Work</h2>', home)
            self.assertIn('<h2 id="community-title">Community</h2>', home)
            self.assertNotIn('Engineering &amp; Research', home)
            self.assertIn('Research agents, knowledge systems, ML infra, research infra, developer experience', home)
            self.assertNotIn('Microsoft Cybersecurity', home)
            self.assertNotIn('Los Alamos National Laboratory', home)
            self.assertIn('AI Skill Tracker', home)
            self.assertEqual(home.count('class="article-image"'), 3)
            self.assertEqual(home.count('class="afse-article-link"'), 3)
            self.assertEqual(home.count('class="article-excerpt"'), 3)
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
