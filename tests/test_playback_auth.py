"""官方播放器请求补全；所有身份和链接均为离线测试数据。"""
import hashlib
import importlib.util
import threading
import traceback
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

spec = importlib.util.spec_from_file_location('playback_auth',
    Path(__file__).resolve().parents[1] / 'skills/zju-learnpilot/scripts/zju.py')
zju = importlib.util.module_from_spec(spec)
spec.loader.exec_module(zju)


class PlaybackAuth(unittest.TestCase):
    user = dict(id=123, tenant_id=112)

    def test_media_connection_errors_do_not_expose_authorization(self):
        client = zju.Zju.__new__(zju.Zju)
        client._tl = threading.local()
        client._tl.s = mock.Mock()
        url = 'https://resource.cmc.zju.edu.cn/video.mp4?auth_key=secret-key&t=secret-token'
        cases = [('GET', zju.requests.exceptions.SSLError),
                 ('GET', zju.requests.exceptions.ConnectTimeout),
                 ('GET', zju.requests.exceptions.ProxyError),
                 ('POST', zju.requests.ConnectionError)]
        for method, error in cases:
            with self.subTest(error=error.__name__), mock.patch.object(zju.time, 'sleep'):
                client.s.request.side_effect = error(f'failed at {url}')
                with self.assertRaises(zju.ZjuError) as caught:
                    client.req(method, url)
                rendered = ''.join(traceback.format_exception(caught.exception))
                self.assertNotIn('secret-key', rendered)
                self.assertNotIn('secret-token', rendered)
                self.assertIn('resource.cmc.zju.edu.cn/video.mp4', rendered)
                self.assertIn(error.__name__, rendered)

    def test_invalid_user_responses_are_reported_as_cli_errors(self):
        client = zju.Zju.__new__(zju.Zju)
        with mock.patch.object(client, 'ensure'), mock.patch.object(client, 'bearer'), \
                mock.patch.object(client, 'get'), mock.patch.object(client, 'json') as response:
            for data in ({}, {'params': None}, {'params': []}, None):
                response.return_value = data
                with self.subTest(data=data), self.assertRaisesRegex(zju.ZjuError, 'params'):
                    client.infosimple()
            response.return_value = {'params': self.user}
            self.assertEqual(client.infosimple(), self.user)

    def test_official_request_formula_and_query_refresh(self):
        for host in ('resource.cmc.zju.edu.cn', 'vod.cmc.zju.edu.cn'):
            original = f'https://{host}/play/test%20course.mp4?auth_key=fixture%2Bkey&t=expired&t=duplicate#part'
            signed = zju.classroom_playback_url(original, self.user, 1700000000)
            expected = hashlib.md5(b'/play/test%20course.mp41231121700000000', usedforsecurity=False).hexdigest()
            self.assertEqual(signed, f'https://{host}/play/test%20course.mp4?auth_key=fixture%2Bkey&t=123-1700000000-{expected}#part')
            self.assertEqual(len(parse_qs(urlsplit(signed).query)['t']), 1)
            refreshed = zju.classroom_playback_url(signed, self.user, 1700000001)
            self.assertNotEqual(signed, refreshed)
            validator = ('ETag', '"video-version"')
            self.assertEqual(zju.mp4_identity(signed, 2000, validator),
                             zju.mp4_identity(refreshed, 2000, validator))
            self.assertNotIn('1700000000', str(zju.mp4_identity(signed, 2000, validator)))

    def test_only_expected_hosts_receive_identity_and_bad_identity_fails(self):
        for host in ('example.com', 'resource.cmc.zju.edu.cn.example.com'):
            url = f'https://{host}/video.mp4?key=fixture'
            self.assertEqual(zju.classroom_playback_url(url, self.user, 1), url)
        for user in ({}, dict(id=True, tenant_id=112), dict(id=123, tenant_id=None),
                     dict(id='not-an-id', tenant_id=112)):
            with self.assertRaises(zju.ZjuError):
                zju.classroom_playback_url('https://resource.cmc.zju.edu.cn/video.mp4', user, 1)
        for url in ('http://resource.cmc.zju.edu.cn/video.mp4',
                    'https://user:password@resource.cmc.zju.edu.cn/video.mp4',
                    'https://resource.cmc.zju.edu.cn:444/video.mp4'):
            with self.assertRaises(zju.ZjuError):
                zju.classroom_playback_url(url, self.user, 1)

    def test_catalogue_signs_all_parts_once_and_keeps_missing_lessons(self):
        client = zju.Zju.__new__(zju.Zju)
        response = mock.Mock(ok=True, status_code=200)
        data = dict(success=True, result=dict(data=[
            dict(sub_id=10, content=dict(playback=dict(url=[
                'http://resource.cmc.zju.edu.cn/first.mp4',
                'https://resource.cmc.zju.edu.cn/second.mp4?key=fixture']))),
            dict(sub_id=11, content={}),
        ]))
        with mock.patch.object(client, 'ensure'), mock.patch.object(client, 'bearer', return_value={}), \
                mock.patch.object(client, 'get', return_value=response), \
                mock.patch.object(client, 'json', return_value=data), \
                mock.patch.object(client, 'infosimple', return_value=self.user) as identity, \
                mock.patch.object(zju.time, 'time', return_value=1700000000.9):
            result = client.video_catalogue(1)
            identity.assert_called_once_with()
            self.assertEqual(result[11], [])
            self.assertEqual([urlsplit(u).path for u in result[10]], ['/first.mp4', '/second.mp4'])
            self.assertTrue(all(parse_qs(urlsplit(u).query)['t'][0].startswith('123-1700000000-') for u in result[10]))
            self.assertEqual(parse_qs(urlsplit(result[10][1]).query)['key'], ['fixture'])
            # Empty catalogues and external fixtures do not need a user identity.
            data['result']['data'] = [dict(sub_id=10, content=dict(url='https://example.com/a.mp4'))]
            identity.reset_mock()
            self.assertEqual(client.video_catalogue(1), {10: ['https://example.com/a.mp4']})
            identity.assert_not_called()
            data['result']['data'] = []
            self.assertEqual(client.video_catalogue(1), {})
            identity.assert_not_called()
