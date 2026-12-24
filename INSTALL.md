# Install and use PhotoSim on the EOS 6D

For the original Canon EOS 6D on firmware **1.1.6** only. Read [Before you install](README.md#before-you-install) first.

## 1. Check your camera

1. Turn the mode dial to **P**. In Canon's menu, find **Firmware ver.** It must say **1.1.6**.
2. Check that Magic Lantern works: press the **trash** button. Its menu should open. If not, install [Magic Lantern](https://www.magiclantern.fm/) for the 6D first, following its own instructions.
3. Write down your **User Def. 3** Picture Style settings and your **white balance shift**. PhotoSim replaces them.

## 2. Copy the files

1. Download `PhotoSim-6D-0.86-beta-card.zip` from the [Releases page](../../releases) and unzip it on your computer.
2. Turn the camera off, take out the card and open it on your computer. Make a backup copy of its `ML` folder.
3. Copy `PHOTOSIM.MO` into the card's `ML/MODULES` folder.
4. Make a folder called `PHOTOSIM` inside the card's `ML/DATA` folder, if it isn't there. Copy all the `.BIN` files into it, and keep any `STYLE3.BIN` that is already there.
5. Eject the card properly and put it back in the camera.

**On a Mac, don't drag the whole `ML` folder onto the card.** Finder would replace the card's folder and remove Magic Lantern.

## 3. Turn the module on

1. Turn the camera on and press the **trash** button to open Magic Lantern's menu.
2. Go to the **Modules** tab, select **photosim** and press **SET**.
3. Turn the camera off and on. PhotoSim is now in the **Shoot** tab.

## 4. Use it

| Control | What it does |
| --- | --- |
| Left, Right or a dial | Winds to the next or previous film |
| SET | Loads the film, plays the animation and returns to shooting |
| Q or half-press the shutter | Loads the film without the animation |
| INFO | Shows the About page |
| Magic Lantern menu button | Leaves without changing anything |

The film, with its own tone curve and colors, stays in **User Def. 3** until you load another. After loading, `ML/DATA/PHOTOSIM/WRITE.TXT` on the card should say "stored and checked". PhotoSim can't change films while you record a movie.

## 5. Go back to normal

1. Open PhotoSim, wind to **Stock** and press **SET**. This removes the film from User Def. 3, selects Canon's Standard style, sets User Def. 3 to neutral settings and clears the white balance shift.
2. Enter the User Def. 3 settings and white balance shift you wrote down, if you had any.

## 6. Uninstall

1. Load **Stock** first, as above. Removing the files does not remove the film from the camera. `WRITE.TXT` should end with "Stock: original put back".
2. In Magic Lantern's **Modules** tab, turn **photosim** off, then turn the camera off.
3. On your computer, delete `ML/MODULES/PHOTOSIM.MO` and the folder `ML/DATA/PHOTOSIM`.

## If something goes wrong

| Problem | Try this |
| --- | --- |
| photosim isn't in the Modules tab | Check that `PHOTOSIM.MO` is in `ML/MODULES` |
| The module shows an error | Your Magic Lantern version may not fit. Report its build date and the error |
| The screen says "Photo art not found" | Copy all the `.BIN` files into `ML/DATA/PHOTOSIM` |
| JPEGs have a color tint in Tri-Pan 400 | Check **Toning effect** in the User Def. 3 settings, then report it |
| A film looks weak | Open `WRITE.TXT`. If it says "nothing written", the film's curve and colors weren't stored. Copy `PHOTOSIM.MO` and all the `.BIN` files again, from the same version. If that doesn't help, report it |
| Colors look wrong in every style | Load **Stock**, which clears the white balance shift |
| The camera freezes | Take the battery out, wait a few seconds and put it back. Please report it |

Report problems on the [Issues page](../../issues).
