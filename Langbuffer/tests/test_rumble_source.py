import unittest
from unittest.mock import patch

from langbuffer.media_source import content_url, content_kind, content_platform
from langbuffer.source_extension.contracts import Kind, Platform
from langbuffer.source_extension.registry import normalize_url
from langbuffer.extended_sources import resolve_metadata, safe_error

PAGE = 'https://rumble.com/v7j6nhc-whiplash-announcement.html'
EMBED_ID = 'v6abcde'
PROBED = dict(height=720, width=1280, fps=30, vcodec='h264', acodec='aac')


def rumble_info(**values):
    """Forma que entrega yt-dlp: la página resuelve a otro ID de reproductor."""
    info = dict(id=EMBED_ID, webpage_url=PAGE, original_url=PAGE, live_status='not_live',
                is_live=False, duration=100,
                formats=[dict(url='https://cdn.invalid/timeline.mp4', protocol='https', ext='mp4',
                              height=180, acodec='none'),
                         dict(url='https://cdn.invalid/video.mp4', protocol='https', ext='mp4',
                              height=720, fps=30, tbr=2000)])
    info.update(values)
    return info


def hls():
    return [dict(url='https://cdn.invalid/live.m3u8', protocol='m3u8_native', ext='mp4',
                 vcodec='avc1', acodec='mp4a', height=720, fps=30)]


class RumbleLinkTests(unittest.TestCase):
    def test_page_and_embed_links(self):
        for value, expected in (
            (PAGE, PAGE),
            ('https://www.rumble.com/v7j6nhc-whiplash-announcement.html?e9s=src_v1_ucp', PAGE),
            ('https://rumble.com/v7j6nhc', 'https://rumble.com/v7j6nhc'),
            ('https://rumble.com/embed/v6AbCde/?pub=4', 'https://rumble.com/embed/v6abcde/'),
            ('https://rumble.com/embed/u3.v6abcde', 'https://rumble.com/embed/v6abcde/')):
            self.assertEqual(content_url(value), expected)
            self.assertEqual(content_kind(value), 'rumble')
            self.assertEqual(content_platform(value), 'rumble')
        self.assertEqual(normalize_url(PAGE).content_id, 'v7j6nhc')
        self.assertIs(normalize_url(PAGE).platform, Platform.RUMBLE)

    def test_rejects_non_video_pages_and_impostors(self):
        for value in ('https://rumble.com/videos?page=2', 'https://rumble.com/c/SomeChannel',
                      'https://rumble.com/user/someone', 'https://rumble.com/', 'http://rumble.com/v7j6nhc',
                      'https://rumble.com.evil.invalid/v7j6nhc', 'https://rumble.com/video',
                      'https://rumble.com/v7j6nhc/extra'):
            with self.assertRaises(ValueError, msg=value):
                content_url(value)


class RumbleResolutionTests(unittest.TestCase):
    def test_vod_uses_mp4_and_accepts_embed_identity_from_same_page(self):
        with patch('langbuffer.extended_sources.RangeSource') as source, \
                patch('langbuffer.extended_sources.RangeReader') as reader, \
                patch('langbuffer.extended_sources.inspect_av', return_value=dict(PROBED, duration=100)):
            reader.return_value.__enter__.return_value = object()
            selected = resolve_metadata(PAGE, rumble_info())
        self.assertEqual(selected['transport'], 'mp4_progressive')
        self.assertEqual(selected['media_kind'], 'video')
        self.assertEqual(selected['url'], 'https://cdn.invalid/video.mp4')
        self.assertEqual(selected['content_id'], 'v7j6nhc')
        self.assertEqual(selected['resolutions'], [720])
        source.assert_called_once()
        self.assertEqual(source.call_args.args[0], 'https://cdn.invalid/video.mp4')

    def test_live_requires_growing_hls(self):
        with patch('langbuffer.extended_sources.inspect_hls', return_value=(Kind.LIVE, PROBED)) as probe:
            selected = resolve_metadata(PAGE, rumble_info(live_status='is_live', is_live=True,
                                                          duration=None, formats=hls()))
        self.assertEqual(probe.call_args.kwargs['unverified'], 'rumble_state_unverified')
        self.assertEqual(selected['media_kind'], 'live')
        self.assertEqual(selected['transport'], 'hls_combined')

    def test_live_never_falls_back_to_file(self):
        with self.assertRaisesRegex(ValueError, 'no_supported_combined_format'):
            resolve_metadata(PAGE, rumble_info(live_status='is_live', is_live=True))

    def test_upcoming_stream_is_reported_before_probe(self):
        with patch('langbuffer.extended_sources.inspect_hls') as probe:
            with self.assertRaisesRegex(ValueError, 'source_scheduled'):
                resolve_metadata(PAGE, rumble_info(live_status='is_upcoming', formats=hls()))
            probe.assert_not_called()

    def test_different_page_is_rejected_before_network(self):
        other = 'https://rumble.com/v9zzzzz-other.html'
        for info in (rumble_info(webpage_url=other), rumble_info(webpage_url=None),
                     rumble_info(webpage_url='https://www.facebook.com/watch/?v=123')):
            with patch('langbuffer.extended_sources.inspect_hls') as probe, \
                    patch('langbuffer.extended_sources.RangeReader') as reader:
                with self.assertRaisesRegex(ValueError, 'content_identity_changed'):
                    resolve_metadata(PAGE, info)
                probe.assert_not_called()
                reader.assert_not_called()

    def test_state_error_is_public(self):
        self.assertEqual(safe_error(ValueError('rumble_state_unverified')), 'rumble_state_unverified')


if __name__ == '__main__':
    unittest.main()
