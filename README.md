# osr2map

Find the osu! beatmaps your replays need but you don't have.

osr2map reads `.osr` replay files, compares each beatmap hash with your `Songs` folder,
and looks up the missing ones with the osu! API.

## Features

- Choose individual replays or a whole folder
- See artist, title and difficulty, and double-click to open the download page
- Save the list as a text file
- Export a `.osdb` collection for [CollectionManager](https://github.com/Piotrekol/CollectionManager)

## Build (Windows)

1. Install [Python](https://www.python.org/downloads/) with the `py` launcher.
2. Optional: put an `icon.ico` next to `build.bat`.
3. Run `build.bat`. The app is created at `dist\osr2map.exe`.

To run without building: `py osr2map.py`

## Setup

Create an OAuth application in your
[osu! account settings](https://osu.ppy.sh/home/account/edit) and enter its client ID
and secret in the app. They are saved **in plain text** in `%APPDATA%\osr2map.json`.

## Command line

Set `OSU_CLIENT_ID` and `OSU_CLIENT_SECRET`, then:

    py osr_hash.py SONGS_FOLDER replay.osr [more files or folders]

## Limitations

- Made for osu!stable's `Songs` folder, not osu!lazer.
- Maps that were updated or never uploaded cannot be found.
