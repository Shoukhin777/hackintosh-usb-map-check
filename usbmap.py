"""Reads a USB map kext (USBMap, USBToolBox, or one written by hand) and finds mistakes in it."""
import plistlib
import re
from pathlib import Path

LIMIT = 15
TYPES = {0: 'USB 2 Type-A', 1: 'Mini-AB', 2: 'ExpressCard', 3: 'USB 3 Type-A', 4: 'USB 3 Type-B', 5: 'USB 3 Micro-B', 6: 'USB 3 Micro-AB', 7: 'USB 3 Power-B', 8: 'Type-C, USB 2 only', 9: 'Type-C with switch', 10: 'Type-C without switch', 255: 'internal'}
MODEL = re.compile(r'(iMac|iMacPro|MacPro|Macmini|MacBook|MacBookAir|MacBookPro|Xserve|AppleTV)\d+,\d+$')
FAST = {3, 4, 5, 6, 7, 9, 10}


class Problem(ValueError):
    pass


def load(path):
    p = Path(path)
    if p.is_dir():
        for q in (p / 'Contents/Info.plist', p / 'Info.plist'):
            if q.is_file():
                p = q
                break
        else:
            raise Problem(f'{path} holds no Info.plist')
    try:
        with open(p, 'rb') as f:
            d = plistlib.load(f)
    except OSError as e:
        raise Problem(f'cannot read {p}: {e.strerror}')
    except Exception as e:
        raise Problem(f'{p} is not a readable plist file: {e}')
    if not isinstance(d, dict) or not isinstance(d.get('IOKitPersonalities'), dict) or not d['IOKitPersonalities']:
        raise Problem(f'{p} holds no IOKitPersonalities, so it is not a USB map')
    return d


def number(v):
    """Port numbers are 4 bytes, lowest first. Returns None for anything else."""
    return int.from_bytes(v, 'little') if isinstance(v, bytes) and len(v) == 4 else None


def speed(name):
    """'fast' for the USB 3 half of a socket, 'slow' for the USB 2 half, '' when the name does not tell."""
    u = name.upper()
    if re.match(r'(SS|PRT?S)', u):
        return 'fast'
    if re.match(r'(HS|USR|PRT?H)', u):
        return 'slow'
    return ''


def check(info, model=None):
    """Returns (controllers, findings). A finding is (level, where, text); levels are error, warning, note."""
    found, controllers = [], []
    for name, p in info['IOKitPersonalities'].items():
        add = lambda level, text, where=name: found.append((level, where, text))
        if not isinstance(p, dict):
            add('error', 'This entry is not a dictionary.')
            continue
        merge = p.get('IOProviderMergeProperties')
        ports = merge.get('ports') if isinstance(merge, dict) else None
        if not isinstance(ports, dict):
            add('error', 'No port list. This is the stand-in map of USBToolBox. Make your own map and use that instead.' if p.get('IOClass') == 'USBToolBox' else 'No port list (IOProviderMergeProperties > ports).')
            continue
        rows, used = [], {}
        for port, v in ports.items():
            v = v if isinstance(v, dict) else {}
            n = number(v.get('port', v.get('usb-port-number')))
            kind = v.get('UsbConnector', v.get('usb-port-type'))
            if isinstance(kind, bytes):
                kind = number(kind)
            rows.append((port, n, kind, str(v.get('#comment', v.get('Comment', '')))))
            if n is None:
                add('error', f'{port}: the port number must be 4 bytes of type Data, such as 01000000.')
            elif n == 0:
                add('error', f'{port}: port number 0 does not exist. Numbers start at 1.')
            elif n in used:
                add('error', f'{port} and {used[n]} both use port number {n}.')
            else:
                used[n] = port
            if kind not in TYPES:
                add('error', f'{port}: connector type {kind} does not exist. Use 0, 3, 8, 9, 10 or 255.')
            elif speed(port) == 'fast' and kind in (0, 8):
                add('warning', f'{port} is the USB 3 half of a socket, but its type is {kind} ({TYPES[kind]}).')
        if not rows:
            add('error', 'The port list is empty. Every socket on this controller would be dead.')
        if len(rows) > LIMIT:
            add('error', f'{len(rows)} ports. macOS uses only {LIMIT} on one controller, and it does not choose which. Leave out the ones that you never use.')
        count = number(merge.get('port-count'))
        top = max((r[1] for r in rows if r[1]), default=0)
        if count is None:
            add('error', 'port-count is missing or is not 4 bytes of type Data.')
        elif count < top:
            add('error', f'port-count is {count}, but the highest port number is {top}. The ports above {count} will not work.')
        elif count > top and top:
            add('note', f'port-count is {count}, the highest port number is {top}. That is harmless.')
        fast = [r for r in rows if speed(r[0]) == 'fast']
        slow = [r for r in rows if speed(r[0]) == 'slow']
        if fast and not slow:
            add('warning', 'Only USB 3 halves are in the list. Mice, keyboards and older sticks need the USB 2 half of each socket.')
        kind = p.get('IOClass')
        if kind == 'AppleUSBMergeNub':
            add('warning', 'IOClass AppleUSBMergeNub is the old name. From macOS 10.15 use AppleUSBHostMergeProperties, or sleep can fail.')
        if kind in ('AppleUSBHostMergeProperties', 'AppleUSBMergeNub'):
            m = p.get('model')
            if not m:
                add('warning', 'No model name. The map may also be applied to other Mac models.')
            elif not MODEL.match(str(m)):
                add('error', f'"{m}" is not a Mac model name.')
            elif model and m != model:
                add('error', f'The map is for {m}, but your config says {model}. macOS will ignore the map.')
        elif kind == 'USBToolBox':
            add('note', 'This map needs USBToolBox.kext next to it, loaded before it.')
        else:
            add('warning', f'Unknown IOClass: {kind}.')
        if not any(k in p for k in ('IOPathMatch', 'IONameMatch', 'IOPCIPrimaryMatch', 'IOPCIMatch', 'locationID', 'IOParentMatch', 'IOPropertyMatch')):
            add('warning', 'Nothing says which controller this entry belongs to (IOPathMatch, IONameMatch or IOPCIPrimaryMatch).')
        controllers.append((name, sorted(rows, key=lambda r: (r[1] is None, r[1]))))
    if controllers and not any(r[2] == 255 for _, rows in controllers for r in rows):
        found.append(('note', 'all', 'No port is marked as internal (255). If this PC has Bluetooth or a webcam inside, mark their ports as internal, or sleep can fail.'))
    return controllers, found


def config_model(path):
    """The model name from an OpenCore config.plist."""
    try:
        with open(path, 'rb') as f:
            return plistlib.load(f)['PlatformInfo']['Generic']['SystemProductName']
    except OSError as e:
        raise Problem(f'cannot read {path}: {e.strerror}')
    except Exception:
        raise Problem(f'{path} holds no PlatformInfo > Generic > SystemProductName')
