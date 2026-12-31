import base64
import gzip
import http.server
import subprocess
import threading
import unittest
from unittest import mock

import main
from hdhr_proxy import mxf, xmltv


class Epg123Tests(unittest.TestCase):
    def test_no_tuner_error_classified(self):
        with mock.patch.object(mxf, '_find_epg123_client', return_value='epg123Client.exe'), \
                mock.patch.object(mxf.subprocess, 'run', return_value=mock.Mock(
                    returncode=57005, stdout=b'There are no devices/tuners configured in the database store.')):
            with self.assertRaises(mxf.Epg123NoTunersError):
                mxf.import_and_map_mxf_with_epg123('guide.mxf')

    def test_other_error_classified(self):
        with mock.patch.object(mxf, '_find_epg123_client', return_value='epg123Client.exe'), \
                mock.patch.object(mxf.subprocess, 'run', return_value=mock.Mock(
                    returncode=1, stdout=b'Other failure')):
            with self.assertRaises(subprocess.CalledProcessError):
                mxf.import_and_map_mxf_with_epg123('guide.mxf')

    def test_no_fallback_or_reindex_without_tuners(self):
        with mock.patch.object(main, 'import_and_map_mxf_with_epg123',
                               side_effect=mxf.Epg123NoTunersError()), \
                mock.patch.object(main, 'import_mxf') as fallback, \
                mock.patch.object(main, 'run_wmc_post_import_tasks') as reindex:
            self.assertFalse(main._import_wmc_auto_match('guide.mxf'))
            fallback.assert_not_called()
            reindex.assert_not_called()

    def test_fallback_for_other_failures_and_success_reindex(self):
        for error in (None, FileNotFoundError(), subprocess.CalledProcessError(1, 'epg123')):
            with mock.patch.object(main, 'import_and_map_mxf_with_epg123',
                                   side_effect=error), \
                    mock.patch.object(main, 'import_mxf') as fallback, \
                    mock.patch.object(main, 'run_wmc_post_import_tasks') as reindex:
                self.assertTrue(main._import_wmc_auto_match('guide.mxf'))
                self.assertEqual(fallback.call_count, int(error is not None))
                reindex.assert_called_once_with()


class XmltvAuthTests(unittest.TestCase):
    def test_basic_challenge_and_gzip(self):
        token = 'Basic ' + base64.b64encode(b'fixture:pass word').decode('ascii')
        requests = []
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append(self.headers.get('Authorization'))
                if self.headers.get('Authorization') != token:
                    self.send_response(401)
                    self.send_header('WWW-Authenticate', 'Basic realm="fixture"')
                    self.end_headers()
                    return
                body = gzip.compress(b'<tv/>')
                self.send_response(200)
                self.send_header('Content-Encoding', 'gzip')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = 'http://fixture:pass%20word@127.0.0.1:{}/guide.xml?token=fixture'.format(server.server_port)
            with mock.patch('urllib.request.getproxies', return_value={}), \
                    self.assertLogs('hdhr_proxy.xmltv', level='INFO') as logs:
                result = xmltv.load_xmltv(None, url, {})
            self.assertEqual(result.raw_xml, '<tv/>')
            self.assertEqual(requests, [None, token])
            for value in ('fixture', 'pass%20word', 'token='):
                self.assertNotIn(value, result.source)
                self.assertNotIn(value, '\n'.join(logs.output))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(5)

    def test_plain_request_retains_no_auth_header(self):
        opener, request = xmltv._xmltv_request('https://example.invalid/guide.xml')
        self.assertIsNone(request.get_header('Authorization'))
        self.assertEqual(request.full_url, 'https://example.invalid/guide.xml')
