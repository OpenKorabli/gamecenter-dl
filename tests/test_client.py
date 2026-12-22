import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from gamecenter_dl import Client, download

CAT = b'{"data":{"showcase":[{"instances":[{"application_id":"TEST","update_service_url":"https://test/"}]}]}}'
META = b"""<r><version>2</version><predefined_section><chain_id>x</chain_id>
<client_types default="sd"><client_type id="sd"><client_parts><client_part id="base"/>
</client_parts></client_type></client_types></predefined_section></r>"""
PATCH = b"""<patch><part>base</part><version_to>3</version_to><torrent><urls>
<url>https://cdn/a.torrent?q=1</url></urls></torrent><files><file>
<name>dir/a.zip</name><size>3</size></file></files></patch>"""
CHAIN = b"<r><patches_chain>" + PATCH * 2 + b"</patches_chain></r>"


class Tests(unittest.TestCase):
    def test_services(self):
        for backend, lang, key, publisher in [
            ("wgc", "EN", "wgc_publisher_id", "wargaming"),
            ("lgc", "RU", "gc_publisher_id", "lesta"),
            ("cn360", "ZH_CN", "wgc_publisher_id", "qihoo"),
        ]:
            with patch("gamecenter_dl.urlopen", side_effect=map(io.BytesIO, [CAT, META, CHAIN])) as get:
                result = Client(backend).manifest("test")
                self.assertEqual(len(result["patches"]), 2)
                self.assertEqual(result["patches"][0]["files"][0]["url"], "https://cdn/a.zip?q=1")
                params = parse_qs(urlsplit(get.call_args.args[0].full_url).query)
                self.assertEqual(params["lang"], [lang])
                self.assertEqual(params[key], [publisher])
                self.assertEqual(params["base_current_version"], ["0"])

    def test_download(self):
        item = dict(name="data", size=3, url="https://cdn/data")
        with tempfile.TemporaryDirectory() as folder, patch(
            "gamecenter_dl.urlopen", side_effect=[io.BytesIO(b"x"), io.BytesIO(b"abc")]
        ):
            with self.assertRaises(OSError):
                download(item, folder)
            self.assertFalse(list(Path(folder).iterdir()))
            self.assertEqual(download(item, folder).read_bytes(), b"abc")
            with self.assertRaises(FileExistsError):
                download(item, folder)
            with self.assertRaises(ValueError):
                download(dict(item, name="../escape"), folder)
