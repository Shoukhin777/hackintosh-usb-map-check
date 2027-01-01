#!/usr/bin/env python3
"""Checks a Hackintosh USB map: port limit, port numbers, connector types and the Mac model it is made for."""
import argparse
import json
import sys
import usbmap as U


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('map', help='the map kext (USBMap.kext, UTBMap.kext) or its Info.plist')
    a.add_argument('--config', help='your OpenCore config.plist, to compare the Mac model')
    a.add_argument('--model', help='the Mac model, for example iMac20,1')
    a.add_argument('--json', action='store_true')
    o = a.parse_args(argv)
    try:
        model = o.model or (U.config_model(o.config) if o.config else None)
        controllers, found = U.check(U.load(o.map), model)
    except U.Problem as e:
        sys.exit(f'Error: {e}')
    bad = sum(level == 'error' for level, _, _ in found)
    if o.json:
        print(json.dumps({'controllers': {n: [dict(zip(('name', 'number', 'type', 'comment'), r)) for r in rows] for n, rows in controllers}, 'findings': [dict(zip(('level', 'where', 'text'), f)) for f in found]}, indent=2))
        return 1 if bad else 0
    for name, rows in controllers:
        print(f'{name}: {len(rows)} of {U.LIMIT} ports')
        for port, n, kind, comment in rows:
            print(f'  {port:6} number {str(n):4} {U.TYPES.get(kind, "type " + str(kind)):22} {comment}'.rstrip())
        print()
    for level, where, text in found:
        print(f'{level.upper():8}{where}: {text}')
    print(f'{bad} error{"" if bad == 1 else "s"}.' if bad else 'No errors.')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
