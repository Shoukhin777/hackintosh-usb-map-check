import contextlib, io, json, plistlib, tempfile, unittest
from pathlib import Path
import tool
import usbmap as U

GOOD, BAD = 'examples/good/USBMap.kext', 'examples/bad/USBMap.kext'


def run(*a):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = tool.main(list(a))
    return code, out.getvalue()


class Maps(unittest.TestCase):
    def setUp(self):
        self.info = U.load(GOOD)
        self.entry = next(iter(self.info['IOKitPersonalities'].values()))
        self.ports = self.entry['IOProviderMergeProperties']['ports']

    def texts(self, level, **k):
        return [t for x, _, t in U.check(self.info, **k)[1] if x == level]

    def test_good(self):
        self.assertEqual(U.check(self.info, 'iMac20,1')[1], [])
        self.assertEqual(len(U.check(self.info)[0][0][1]), 15)

    def test_sixteen_ports(self):
        self.ports['HS07'] = {'port': (7).to_bytes(4, 'little'), 'UsbConnector': 0}
        self.assertEqual(len(self.texts('error')), 1)
        self.assertIn('16 ports', self.texts('error')[0])

    def test_number_twice(self):
        self.ports['HS02']['port'] = self.ports['HS01']['port']
        self.assertIn('HS02 and HS01 both use port number 1.', self.texts('error'))

    def test_bad_number(self):
        for v in (b'\x01', 1, None, b''):
            self.ports['HS01']['port'] = v
            self.assertEqual(len(self.texts('error')), 1, v)
        self.ports['HS01']['port'] = bytes(4)
        self.assertIn('port number 0', self.texts('error')[0])

    def test_count_too_low(self):
        self.entry['IOProviderMergeProperties']['port-count'] = (14).to_bytes(4, 'little')
        self.assertIn('highest port number is 22', self.texts('error')[0])

    def test_types(self):
        self.ports['HS01']['UsbConnector'] = 11
        self.ports['SS02']['UsbConnector'] = 0
        self.assertIn('type 11', self.texts('error')[0])
        self.assertIn('SS02', self.texts('warning')[0])

    def test_newer_key_names(self):
        for p in self.ports.values():
            p['usb-port-number'] = p.pop('port')
            p['usb-port-type'] = p.pop('UsbConnector')
        self.assertEqual(U.check(self.info, 'iMac20,1')[1], [])

    def test_model(self):
        self.assertIn('ignore the map', self.texts('error', model='MacPro7,1')[0])
        self.entry['model'] = 'iMac'
        self.assertIn('not a Mac model', self.texts('error')[0])

    def test_class(self):
        self.entry['IOClass'] = 'AppleUSBMergeNub'
        self.assertIn('old name', self.texts('warning')[0])
        self.entry['IOClass'] = 'USBToolBox'
        del self.entry['model']
        self.assertEqual(self.texts('warning') + self.texts('error'), [])

    def test_only_fast_halves(self):
        for k in [k for k in self.ports if k.startswith('HS')]:
            del self.ports[k]
        self.assertIn('USB 2 half', self.texts('warning')[0])

    def test_empty(self):
        self.ports.clear()
        self.assertIn('empty', self.texts('error')[0])


class Commands(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual(run(GOOD)[0], 0)
        code, text = run(BAD, '--model', 'iMac20,1')
        self.assertEqual(code, 1)
        self.assertIn('4 errors.', text)
        self.assertEqual(len(json.loads(run(BAD, '--json')[1])['controllers']), 1)

    def test_config(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t, 'config.plist')
            p.write_bytes(plistlib.dumps({'PlatformInfo': {'Generic': {'SystemProductName': 'iMac20,1'}}}))
            self.assertEqual(run(GOOD, '--config', str(p))[0], 0)
            p.write_bytes(plistlib.dumps({}))
            with self.assertRaises(SystemExit):
                tool.main([GOOD, '--config', str(p)])

    def test_not_a_map(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t, 'Info.plist')
            for content in (b'nonsense', plistlib.dumps({'a': 1})):
                p.write_bytes(content)
                with self.assertRaises(SystemExit):
                    tool.main([str(p)])
            with self.assertRaises(SystemExit):
                tool.main([str(Path(t, 'none.kext'))])


if __name__ == '__main__':
    unittest.main()
