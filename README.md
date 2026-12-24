# DRJS PhotoSim for the Canon EOS 6D

PhotoSim is a Magic Lantern module for the original Canon EOS 6D. You wind through a strip of film canisters, press SET, and the camera shoots with that film's look in User Def. 3.

> **Beta, looking for testers.** PhotoSim is unofficial software for one camera, the EOS 6D on firmware 1.1.6. Version 0.86 has only run in an emulator. On a real 6D, only one film from an earlier version (Portrait 400) has been stored and used. Read [Before you install](#before-you-install) first. You use it at your own risk.

| Tri-Pan 400 | Portrait 400 |
| --- | --- |
| ![Tri-Pan 400 selected](images/tri-pan-400.png) | ![Portrait 400 selected](images/portrait-400.png) |
| **Velvet 50** | **K-Chrome 64** |
| ![Velvet 50 selected](images/velvet-50.png) | ![K-Chrome 64 selected](images/k-chrome-64.png) |

![Loading a film](images/loading.gif)

*These pictures come from the real module, run in an emulator. The sample photo shows the idea of each film. It is not a photo taken with the camera.*

## The films

Each film has its own tone curve and color table, stored in the camera as the custom style of User Def. 3, plus the Picture Style settings below. They affect JPEGs and the picture on the screen, not the data in your RAW files.

| Film | Based on* | Contrast | Sharpness | Saturation | Color tone | White balance shift |
| --- | --- | --- | --- | --- | --- | --- |
| Tri-Pan 400 | Monochrome | +2 | 4 | | | None |
| Portrait 400 | Faithful | +1 | 3 | -2 | +1 | Amber 1 |
| Velvet 50 | Standard | +2 | 4 | +3 | 0 | Blue 1, magenta 1 |
| K-Chrome 64 | Standard | +2 | 4 | +2 | -1 | Amber 1 |
| Stock | Standard | 0 | 3 | 0 | 0 | None |

\* Used if the film's `LOOK` file is missing or can't be stored. The film then uses only the settings in this table, without its own curve and colors. Normally Tri-Pan 400 is a color style whose table turns everything gray.

The looks were made by comparing with film manufacturers' published data sheets. They are approximations, not exact copies of a film.

## PhotoSim for two cameras

PhotoSim comes in two versions, for two different camera systems:

| Version | Camera | How it runs |
| --- | --- | --- |
| [PhotoSim for the Sony a7S](https://github.com/faradhim/photosim-a7s) | Sony a7S (ILCE-7S) | An app installed on the camera |
| [PhotoSim for the Canon EOS 6D](https://github.com/faradhim/photosim-6d) | Canon EOS 6D | A Magic Lantern module on the memory card |

The main components are the same: the four films plus Stock, the film strip screen, the loading animation and the sample photo. The part that applies each look is different, because each camera handles color in its own way. The same film can therefore look a little different on each camera.

The files are not interchangeable. This page is for the **Canon EOS 6D**. If you have the Sony a7S, go to [its own page](https://github.com/faradhim/photosim-a7s).

## Download and install

1. Get the card zip from the [Releases page](../../releases).
2. Follow the [install guide](INSTALL.md).

You need [Magic Lantern](https://www.magiclantern.fm/) on your memory card first.

## Supported cameras

| Camera | Firmware | Status |
| --- | --- | --- |
| Canon EOS 6D | 1.1.6 | Beta |
| Anything else, including the 6D Mark II | | **Not supported. Do not load the module.** The settings it changes have different addresses on other cameras. |

## Before you install

- **The settings stay after you turn the camera off.** Magic Lantern itself runs from the card, but PhotoSim changes settings that the camera remembers, just as Canon's own menu does.
- **It replaces what is in User Def. 3.** Write down your settings first. Loading Stock removes the film and sets User Def. 3 to Standard with neutral settings. It does not bring back your old ones.
- **It writes data that Canon's menus don't.** The curve and color table go where Canon's EOS Utility stores custom styles, using functions inside Canon's firmware 1.1.6. PhotoSim checks for that firmware first, checks the finished data before writing it, and reads it back afterwards. Removing a film with Stock has only been tested in an emulator.
- **Keep `STYLE3.BIN`.** PhotoSim saves what User Def. 3 held as `ML/DATA/PHOTOSIM/STYLE3.BIN` and uses it when you load Stock. Don't delete it while a film is loaded.
- **Don't use it if you put your own style in User Def. 3 with Canon's EOS Utility.** PhotoSim can switch that style off. Move it to User Def. 1 or 2 first.
- **White balance shift affects every style.** Some films set it, and Stock sets it to zero. If you use your own shift, write it down.
- **Everything else is left alone.** User Def. 1, User Def. 2 and Canon's own styles are not changed.
- **Risk.** Magic Lantern and its modules are not supported by Canon and could cause problems with your camera or your warranty. Don't try a beta just before a shoot you can't repeat.
- **Files on your card.** PhotoSim keeps a list of your shots and the film used in `ML/DATA/PHOTOSIM/SHOTS.CSV`. Nothing leaves the card.

## Known issues

- An older version tinted black and white JPEGs green. The likely cause is fixed, but that has not yet been confirmed on a camera.
- In versions up to 0.85, whatever was on the camera's screen, such as a photo in playback, showed through PhotoSim. Version 0.86 has a fix, but that has not yet been confirmed on a camera.
- Winding may look less smooth on the camera than in the pictures here.
- RAW files processed in the camera or in Canon's Digital Photo Professional may look different from the JPEGs, because part of the custom style's data isn't understood yet.
- `ML/DATA/PHOTOSIM/WRITE.TXT` says what happened each time a film was loaded. "Stored and checked" is the good result.

## Report a problem or a result

Open an [issue](../../issues) and choose the beta test report. "It works" reports are useful too.

## Source code and license

PhotoSim for the 6D is a Magic Lantern module, licensed under the [GNU General Public License](LICENSE), version 2 or later. The source is in the [source](source) folder, with build notes in [BUILD.txt](source/BUILD.txt).

The film files `LOOK1.BIN` to `LOOK4.BIN` in the card zip are data, not part of the module's source. They were made by changing a color table from Canon's firmware, and the GPL does not cover them.

The sample photo is not covered by the GPL.

## Credits

- [Magic Lantern](https://www.magiclantern.fm/) and its contributors, whose software makes this possible.
- Sample photo: photo by DRJs Photography, resized and re-colored to preview each film.
- Lettering drawn from the DejaVu fonts.

Details are in [THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt).

PhotoSim was written with an AI assistant. It is a separate project and is not part of Magic Lantern. Please report PhotoSim problems here, not to the Magic Lantern team.

PhotoSim is not affiliated with or endorsed by Canon, Magic Lantern or any film manufacturer.
