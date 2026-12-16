import pathlib, struct, tempfile, unittest
from leveldb import live_layout, snappy
from export import parse_session, commands


def command(code, data):
    return struct.pack('<HB', len(data)+1, code) + data


def string(text, wide=False):
    data = text.encode('utf-16-le' if wide else 'utf-8')
    return struct.pack('<i', len(text)) + data + bytes(-len(data) % 4)


class ExportTests(unittest.TestCase):
    def test_snappy_literal_and_overlap(self):
        self.assertEqual(snappy(bytes([5,16])+b'hello'), b'hello')
        self.assertEqual(snappy(bytes([6,0])+b'a'+bytes([5,1])), b'aaaaaa')

    def test_bad_session(self):
        with self.assertRaisesRegex(ValueError, 'Truncated'):
            list(commands(b'SNSS\x03\0\0\0\x08\0'))

    def test_saved_navigation(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = pathlib.Path(tmp)/'Session_fake'
            nav = struct.pack('<iii', 0, 2, 0) + string('https://example.invalid') + string('Café', True)
            file.write_bytes(b'SNSS\x03\0\0\0' + command(0, struct.pack('<ii',1,2)) + command(6,nav))
            ds = parse_session(file)
            self.assertEqual(ds['tabs'][0]['title'], 'Café')
            self.assertEqual(ds['tabs'][0]['windowId'], ds['windows'][0]['id'])
            self.assertFalse(ds['diagnostics']['parseErrors'])

    def test_missing_live_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp)
            (folder/'CURRENT').write_text('MANIFEST-1')
            entry = bytes([7,0,3,1,0,0])
            (folder/'MANIFEST-1').write_bytes(struct.pack('<IHB',0,len(entry),1) + entry)
            with self.assertRaisesRegex(ValueError, 'missing live'):
                live_layout(folder)
            (folder/'000003.ldb').touch()
            self.assertEqual(live_layout(folder)[0], {3})


if __name__ == '__main__':
    unittest.main()
