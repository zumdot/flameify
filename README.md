<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/logo-white.png">
  <img src="assets/logo-black.png" alt="Flameify logo" width="96">
</picture>

# Flameify

### Your Spotify. Your Style.

<a href="https://zumdot.github.io/flameify/"><img src="assets/open-button.svg" alt="Open Flameify" width="320" height="72"></a>

[![Made for Spicetify](https://img.shields.io/badge/Made_for-Spicetify-1DB954?style=flat-square)](https://spicetify.app)
[![Spotify 1.2.92 · Windows](https://img.shields.io/badge/Spotify-1.2.92_%C2%B7_Windows-191414?style=flat-square)](#requirements)

</div>

## Screenshots

Pick your options on the left and try them in the Spotify mock-up next to them. Then download the theme and install it in the Spotify desktop app.

### Demonic

**In the editor:**

![The Demonic theme in the Flameify editor](assets/screenshot-editor.png)

**In Spotify:**

![The Demonic theme in the Spotify desktop app](assets/screenshot-spotify.png)

### Deepness Red

**In the editor:**

![The Deepness Red theme in the Flameify editor](assets/screenshot-editor-red.png)

**In Spotify:**

![The Deepness Red theme in the Spotify desktop app](assets/screenshot-spotify-red.png)

## Requirements

| You need | Details |
| --- | --- |
| **Spotify desktop for Windows** | Themes are written and tested for version 1.2.92. |
| **[Spicetify](https://spicetify.app)** | A current release (`spicetify update`). |
| **A current desktop browser** | To use the tool. It's tested in Chromium-based browsers (Chrome, Edge). Other modern browsers should work, with a few preview animations simplified. |

## Install a theme you made

**1. Download your theme.** In the tool, press **Download package**. You get `<ThemeName>.zip`.

**2. Find your Spicetify folder.**

```
spicetify path userdata
```

**3. Unzip the file into the `Themes` folder there,** so you have `Themes/<ThemeName>/color.ini`, `user.css` and `theme.js`.

**4. Apply it.**

```
spicetify config inject_css 1 replace_colors 1 inject_theme_js 1
spicetify config current_theme <ThemeName> color_scheme <ThemeName>
spicetify apply
```

The **Install steps** tab in the tool shows the same commands with your theme name filled in, ready to copy.

### Later on

| To… | Do this |
| --- | --- |
| **Keep working on a theme** | Click **Save theme** (or press Ctrl+S) in the tool. Your themes wait in the **Library**, ready to open and edit. |
| **Update a theme** | Download it again, replace `color.ini`, `user.css` and `theme.js`, and run `spicetify apply`. |
| **Go back to Spotify's normal look** | Run `spicetify restore`. |
| **Fix things after a Spotify update** | Run `spicetify backup apply`. |

## Privacy

- 🔒 **Everything happens in your browser.** Nothing you make is uploaded anywhere.
- 🔤 **The only outside request** is the Google Fonts stylesheet for the editor's font. If it is blocked, the tool still works with a system font.
- 🌐 **"Download the font"** (Layout › Type) is off by default. When you turn it on, the editor and your Spotify load the chosen font from Google Fonts.
- 🖼️ **Pictures and short videos you add stay on your computer.** They are put inside the downloaded files, so they are also inside any settings file or `.zip` you share.
- 💾 **The tool remembers a few things in your browser only:** that you accepted the notice, light or dark mode, and the themes you save to your **Library** (with their pictures and videos). They are never uploaded. Clearing your browser's site data removes them, so use **Save settings** for a copy you want to keep elsewhere.

## Troubleshooting

<details>
<summary><b>An option doesn't show up in Spotify.</b></summary>

The preview is a mock-up, and real Spotify can differ. Open the page that looks wrong and press **Ctrl+Alt+R**. This copies a diagnostic report you can share with whoever is helping you.
</details>

<details>
<summary><b>Ctrl+Alt+R does nothing.</b></summary>

`theme.js` isn't loading. Check that you ran `spicetify config ... inject_theme_js 1` and then `spicetify apply`.
</details>

<details>
<summary><b>The top bar arrangement isn't applied.</b></summary>

The theme checks for overlapping buttons and switches the arrangement off rather than break the bar. The report says why.
</details>

<details>
<summary><b>Spotify's "..." menu is gone (top left).</b></summary>

You picked **Flameify's own** window buttons (Layout > Top bar). Spotify draws its "..." menu together with its own buttons, so it hides too. Settings and Log out are still in your profile menu. To get the menu back, pick another window button style, download the theme again and run `spicetify apply`.
</details>

<details>
<summary><b>Spotify feels slower.</b></summary>

Large pictures, high-quality videos and heavy glass blur cost the most. Lower them, or use the Performance tab. Spotify won't always be as smooth as the preview.
</details>

## For developers

The whole tool is a single static file, `index.html`. There's no build step, no server and no dependencies to install. Open the sections below for details.

<details>
<summary><b>Publish your own copy on GitHub Pages</b></summary>

#### Using the GitHub website (no tools needed)

1. Create a new **public** repository on GitHub.
2. Choose **Add file → Upload files**. Upload `index.html`, `README.md`, `LICENSE` and `.nojekyll`, then commit.
   - `.nojekyll` is an empty file. It tells GitHub Pages to serve the files as they are. If your computer hides files that start with a dot, the site still works without it.
3. Go to **Settings → Pages**. Under **Build and deployment**, set **Source** to *Deploy from a branch*, **Branch** to `main` and the folder to `/ (root)`. Click **Save**.
4. After a minute or two the site is live at `https://<your-user>.github.io/<repo>/`.

#### Using git

```
git init
git add index.html README.md LICENSE .nojekyll .gitignore
git commit -m "Publish Flameify"
git branch -M main
git remote add origin https://github.com/<your-user>/<repo>.git
git push -u origin main
```

Then turn on Pages as in step 3 above.

#### Updating the site

Upload the new `index.html`, replacing the old one. GitHub Pages republishes it within a minute or two. Do a hard refresh (Ctrl+F5) if you still see the old version.

#### Notes

- **Hosting in a subfolder works.** The page uses no absolute paths and loads no other files from the site, so it runs the same at `/<repo>/` as at the root of a domain.
- **Other hosts work too.** The same single file runs on Netlify, Cloudflare Pages or Vercel with no settings.
- **Everything in the repository is public.** Anything you commit can be opened by URL on the published site, not just `index.html`. The included `.gitignore` keeps the local test environment, test screenshots and Python cache files out of the repository.
</details>

<details>
<summary><b>Project structure</b></summary>

```
index.html     The whole tool: page, styles and script. It also builds the theme files:
               color.ini, user.css, theme.js and the theme README.
README.md      This file.
LICENSE        The MIT License.
assets/        The logo and the "Open Flameify" button used in this README.
.nojekyll      Tells GitHub Pages to serve files as they are.
.gitignore     Keeps local test files out of the repository.
tests/         Automated checks that run the tool and its exported theme in a browser.
               They run against mock Spotify pages, not real Spotify.
```

Inside `index.html`, a comment titled **MAINTENANCE NOTES** lists the rules learned from earlier bugs. Read it before changing the exported `user.css` or `theme.js`.
</details>

<details>
<summary><b>Running the tests</b></summary>

The tests need Python 3 and Playwright:

```
pip install playwright
python -m playwright install chromium
python tests/check_export.py     # quick: the page loads, theme.js is valid
python tests/fuzz.py 100         # 100 random setting combinations
python tests/suite.py            # the main suite (a few minutes)
```

The `tests/` folder has more checks. All tests run against mock pages that imitate Spotify, not against real Spotify.
</details>

## Credits

The glass background technique and several selectors were learned from [Hazy by Astromations](https://github.com/Astromations/Hazy). Ideas for the floating player, lyrics, patterns, the beat pulse and the custom window buttons came from studying other community themes (Apple Music Liquid Glass, Harmonie, Serenade, Lucid, Monostar and Coverglass); Flameify's code for them is its own. Spicetify is a separate open-source project. Spotify is a trademark of Spotify AB.

## License

Flameify is released under the [MIT License](LICENSE). You may use, copy, change and share it, including in your own projects, as long as the license notice stays with the code.

Themes you make with Flameify are yours.
