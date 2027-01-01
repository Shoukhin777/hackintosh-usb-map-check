# Hackintosh USB Map Check

Checks a Hackintosh USB map for the 15-port limit, port numbers used twice, wrong connector types, a wrong port count, and a map made for another Mac model.

**Created and owned by Shoukhin.** Python 3.10 or later, standard library only. Part of the [Hackintosh Guide](https://github.com/Shoukhin777/hackintosh-guide).

macOS uses at most 15 ports on one USB controller, and a USB 3 socket counts as two. A map tells macOS which ones to use. A wrong map means dead sockets, a lost installer stick, or a PC that does not sleep.

## Use it

    python tool.py UTBMap.kext
    python tool.py USBMap.kext --config EFI/OC/config.plist

With `--config` (or `--model iMac20,1`) it also compares the Mac model. macOS silently ignores a map that is made for another model.

## Example

    $ python tool.py examples/bad/USBMap.kext --model iMac20,1

    iMac19,1-XHC: 18 of 15 ports
      HS01   number 1    USB 3 Type-A           Front left
      HS02   number 2    USB 3 Type-A           Front right
      HS03   number 3    USB 3 Type-A           Back, top
      HS04   number 4    USB 3 Type-A           Back, top
      HS05   number 5    USB 3 Type-A           Back, middle
      HS06   number 6    USB 3 Type-A           Back, middle
      HS07   number 7    USB 2 Type-A           Header
      HS08   number 8    USB 2 Type-A           Header
      HS09   number 9    USB 2 Type-A           Back, bottom
      HS11   number 9    USB 2 Type-A           Header
      HS10   number 10   USB 2 Type-A           Back, bottom
      HS14   number 14   internal               Bluetooth
      SS01   number 17   USB 2 Type-A           Front left
      SS02   number 18   USB 3 Type-A           Front right
      SS03   number 19   USB 3 Type-A           Back, top
      SS04   number 20   USB 3 Type-A           Back, top
      SS05   number 21   USB 3 Type-A           Back, middle
      SS06   number 22   USB 3 Type-A           Back, middle

    WARNING iMac19,1-XHC: SS01 is the USB 3 half of a socket, but its type is 0 (USB 2 Type-A).
    ERROR   iMac19,1-XHC: HS11 and HS09 both use port number 9.
    ERROR   iMac19,1-XHC: 18 ports. macOS uses only 15 on one controller, and it does not choose which. Leave out the ones that you never use.
    ERROR   iMac19,1-XHC: port-count is 20, but the highest port number is 22. The ports above 20 will not work.
    ERROR   iMac19,1-XHC: The map is for iMac19,1, but your config says iMac20,1. macOS will ignore the map.
    4 errors.

`--json` gives the same as data. The exit code is 1 if there are errors.

## The connector types

| Number | Meaning |
| --- | --- |
| 0 | USB 2 Type-A |
| 3 | USB 3 Type-A, for both halves of the socket |
| 8 | Type-C that has only USB 2 |
| 9 | Type-C that keeps its port number when you turn the plug |
| 10 | Type-C that changes its port number when you turn the plug |
| 255 | Built in, such as Bluetooth or a webcam |

## Limits

It reads the map, not the PC. It cannot know whether port 3 really is the left front socket.

Apple allows macOS only on its own computers. Read the [notes about the license](https://github.com/Shoukhin777/hackintosh-guide/blob/main/docs/01-before-you-start.md#is-it-allowed) first.

## Tests

    python -m unittest -v

The tests run on Linux and Windows with Python 3.10 and 3.13.

## License

MIT. Apple, Mac and macOS are trademarks of Apple Inc. This project has nothing to do with Apple.
