# Tools

Scripts for working on Embiggen and Scape Text. Run them from the repo's folder. They aren't part of the website or the Android apps.

| Script | What it does |
|---|---|
| `tools/claude/images.py` | Draws all the icons, link previews and store banners. To change one, edit the script and run it again |
| `tools/claude/check.py` | Checks both apps in a phone-sized Chrome: big mode, back button, settings, offline use, icons, link previews. Run it before every pull request |
| `tools/claude/build_android.py` | Builds both Android apps with the steps from `build-apk.yml`, unsigned, to try a workflow change before a release |

Each script says at the top what it needs to run.

## Pictures made by `images.py`

The same files for Embiggen (`icons/`) and Scape Text (`rs/icons/`):

| File | Used for |
|---|---|
| `icon.svg` | The icon itself, full size |
| `icon-512.png`, `icon-192.png` | Installed web app. The Android build makes its launcher icons from the 512 one, which is also the icon for Google Play |
| `icon-maskable-512.png` | Installed web app, on phones that cut icons to a shape |
| `icon-monochrome-512.png` | Android's themed icons |
| `apple-touch-icon.png` | iPhone and iPad home screen |
| `favicon.svg`, `favicon-48.png` | Browser tab: a single letter, as three are too small there |

And the wide pictures:

| File | Used for |
|---|---|
| `og-image.png`, `rs/og-image.png` | Preview when someone shares a link |
| `store/*-feature-graphic.png` | The banner at the top of a Google Play listing |
| `store/github-social-preview.png` | Preview when someone shares the repo. Upload it on GitHub under Settings > General > Social preview |
