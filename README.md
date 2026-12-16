# The Allotment

The Allotment is a local post studio with a static website builder and roboclick workflows for preparing posts on other platforms. Write a post once, keep the original and its media in a folder you control, then **sow** versions of it wherever your audience prefers to follow.

[How The Allotment works](docs/HOW_IT_WORKS.md) · [Publish a post step by step](docs/POSTING.md)

Browse [oomlout’s published posts](https://oomlout.com/the_allotment/), [find a platform to follow](https://oomlout.com/the_allotment/follow/index.html), or [subscribe via RSS](https://oomlout.com/the_allotment/feed.xml).

A **seed** holds the source for a piece of work. Use **Plant seed** to add a title, short update, prompt notes or finished Markdown, images and project files. Use **Water seed** to generate platform drafts. Medium and Patreon have article editors; MakerWorld has a model listing with a cover, model files, print details and licensing. Open a platform card to edit its version before sowing. [Seed formats and platform fields](allotment/guides/SEED_FORMATS.md)

For an OOBB design, enter the GitHub URL and click **Auto-fill files**. Studio looks for a checkout in `C:\gh` and otherwise clones the repository into the seed’s Git-ignored `.project-checkouts/` folder. It copies the indexed print files into the seed’s `resources/` directory. File-upload descriptions link back to the repository and list the parts included in each selected 3MF.

The idea is simple: your work should have a home of its own. Someone can read it on your website, someone else can follow on Bluesky, and another person can keep up through a channel or community they already use. You keep the source, choose the destinations and make the final decision to publish.

> **AI-generated code — a starting point for your own AI.**
> This project was built with AI assistance. It is intended to be useful as it stands, and to give you a working codebase to point your own AI at and adapt. Expect rough edges, review changes and test them. Start your AI with [AGENTS.md](AGENTS.md) and the relevant guides below. Browser layouts change; platform recipes need maintenance.

![The static Allotment feed, showing oomlout's published posts with images and links](docs/images/static-feed.png)

The public site is plain HTML, CSS and media. The Studio runs on your computer. Social preparation uses your normal, signed-in Chrome window through the **oomlout roboclick** framework. **It leaves drafts ready for you: it does not click Post, Send, Share or Publish on a social platform.**

## Watch oomlout sow across platforms

Watch the full 12-minute oomlout run in two minutes at 6× speed. All 17 destinations appear in order, including page loads, typing, uploads and checks. The view stays on the Chrome window, with stage captions and private details masked. The worker checks the destination, fills the composer where available and leaves the final publishing click to the author.

[![Captioned time-lapse of oomlout preparing drafts across 17 live platform destinations](docs/media/roboclick-walkthrough.gif)](docs/media/roboclick-walkthrough.mp4)

[Watch the chaptered MP4](docs/media/roboclick-walkthrough.mp4) · [Watch as WebM](docs/media/roboclick-walkthrough.webm)

13 destinations reached a checked draft. Preparation stopped early on Facebook page, MakerWorld and WhatsApp channel. Patreon uses a manual creator-post workflow, so its chapter shows the inspection handoff. Nothing was submitted.

<details>
<summary>Chapter times</summary>

| Start | Platform | Result |
| --- | --- | --- |
| 0:00 | Bluesky | Draft ready |
| 0:08 | Discord | Draft ready |
| 0:14 | Facebook page | Facebook requested a Page identity switch |
| 0:20 | Flickr | Draft ready |
| 0:29 | Instagram | Draft ready |
| 0:38 | MakerWorld | File picker did not return control |
| 0:45 | Mastodon | Draft ready |
| 0:52 | Medium | Draft ready |
| 0:59 | Patreon | Manual creator post |
| 1:01 | Pixelfed | Draft ready |
| 1:09 | Printables | Draft ready |
| 1:14 | Reddit | Draft ready |
| 1:23 | Telegram channel | Draft ready |
| 1:30 | Threads | Draft ready |
| 1:36 | Tumblr | Draft ready |
| 1:43 | Twitter / X | Draft ready |
| 1:50 | WhatsApp channel | Channel search did not find oomlout |

</details>

## One post, separate destinations

| Stage | What happens |
| --- | --- |
| **Create** | Save private drafts with text, images or video, links and tags. Edit crops without overwriting originals. |
| **Publish locally** | Put the finished post in your selected garden repository. This does not submit anything to another platform or push Git. |
| **Sow** | Choose destinations, prepare their drafts, review them and submit manually. The website and Allotment summary are built as part of a launch. Git sync is a separate choice. |

The original post remains independent of any one platform. Each destination can use different text and an appropriate image crop. A static site gives readers a place to browse the work without needing an account on a social platform.

## Start the Studio

The desktop automation is designed for **Windows**, with **Python 3.11+**, **Git**, **Google Chrome** and **Tesseract OCR with English language data**. Chrome and Tesseract are separate applications; `setup.bat` installs the Python dependencies. You can create posts and build the website without running social automation.

From a local checkout, run:

```powershell
.\setup.bat
.\start_studio.bat
```

On the Studio computer, open [localhost:8879](http://localhost:8879/). On the oomlout network, open [allotment.bv:8879](http://allotment.bv:8879/). Studio listens on all IPv4 interfaces, so another device can connect using `http://<computer-ip>:8879` if the network and firewall allow it. Anyone who can reach Studio can access and change its data, so use it only on a trusted network. Choose a garden card when prompted. Studio works with one garden per launch and remembers the selection. Settings stores the port, Chrome and OCR options.

Setup creates two independent data repositories:

```text
garden/the_allotment/oomlout_main/
garden/the_allotment/allotment_main/
```

`the_allotment` is the namespace; `oomlout_main` and `allotment_main` are users within it. Other namespaces can have their own users without sharing paths. The tools repository and the garden repositories are separate Git repositories.

To select another garden or bind one explicitly:

```powershell
.\start_studio.bat --choose-garden
.\start_studio.bat --garden the_allotment/oomlout_main
```

`start_studio.bat --port 8879` sets and saves a port. Configure a garden's Git remote in Settings if you want to sync it. Public profile details and public follow links are distinct from the private browser configuration used to prepare drafts.

## Create a post

Open **Plant seed**, write the text and add images or video. Attach a GitHub repository or additional links; saving fetches their titles and descriptions for richer link cards. Add tags to describe and group your posts. Tag names use `lower_case_with_underscores`; the Tags page supports browsing, renaming, grouping and merging.

A field’s ✓ saves the draft locally. **Plant seed** opens its Studio page with local publication, platform drafts, sowing and inspection.

<details>
<summary>Screenshot: creating a post</summary>

![New post form with source text and an uploaded image in a disposable local garden](docs/images/create-post.png)

</details>

Uploading a still image opens an editor inside the post form. Each of the four crops—**1:1**, **4:5**, **16:9** and **9:16**—starts centred and has its own draggable framing. Rotate, flip or adjust brightness, contrast and saturation, then save one crop or all four. Original media is retained. Videos and animated images stay as original attachments.

**Add media** also accepts a ZIP containing image crops. Studio assigns the four crop versions by image dimensions, regardless of filenames. A supplied 4:3 image becomes the original. Saving preserves the supplied crops; each crop can be edited from its own source image. Missing ratios use centred framing from the original.

![Inline image editor with a draggable square crop, aspect-ratio tabs and quick adjustments](docs/images/image-editor.png)

Default framing is configurable per platform, with overrides for individual posts. The editor uses a locally pinned Cropper.js library; the [image editor guide](allotment/guides/IMAGE_EDITOR_GUIDE.md) covers its data format and maintenance.

## Adapt the text, then sow

A short update does not have to read the same everywhere. On the post page, **Water seed → Generate versions** can use roboclick to open ChatGPT, supply the post, images and complete platform instructions, capture tagged JSON and load the result into **Platform drafts**. You can also import the JSON yourself or edit each platform's text directly. Review it and click **Save platform text**. The original stays available, and source changes require another review.

This translation step is optional and **uses the external ChatGPT service**. Local storage and static publishing do not make external translation or social platforms offline. The browser automation itself follows deterministic actions rather than asking an AI to decide every click.

![A post page with local publication, translation and sowing controls; green checks record the user's posting confirmations](docs/images/studio-post.png)

To prepare social drafts:

1. Open **Sowing** and configure each destination, account identity and default crop. Sign in through normal Chrome.
2. Expand a card's **Test** section. Prepare the fixed text/image sample, review the unsent draft and explicitly mark a successful test as passed. Changed instructions invalidate that platform's test approval.
3. Publish your post locally, then open its **Sow seed** panel. Select individual destinations, **Active**, or **Unpublished**. Git sync is omitted from the select-all controls.
4. Click **Launch**. The visible countdowns give you time to choose the Chrome window and hand over control. Each platform gets a fresh tab; prepared drafts are left for your review.
5. Review and click the platform's final submission button yourself. Back in Studio, use **✓** to mark it posted or **✕** to reset it for another attempt. These decisions survive page reloads and app restarts; clicking a selected check again clears the confirmation.

A successful preparation is not proof of delivery. The checkmark records **your confirmation**, and a platform that needs testing remains unavailable until its test is approved.

Roboclick uses ordinary mouse and keyboard input, local screenshots, OCR, image matching and keyboard/clipboard capture. It does not need browser debugging or a browser driver for social preparation. Chrome is placed in the top-left quarter and returned to 100% zoom. Leave the mouse, keyboard and clipboard idle while it runs. Use **Stop** or **F8** to interrupt; focus and input guards stop unexpected interactions. WhatsApp allows only one active web tab, so review its existing draft before preparing another.

Recipes cover a growing range of platforms, but availability depends on their current calibration and your local test evidence. See the [platform repair guide](allotment/guides/AI_PLATFORM_GUIDE.md) and [preparation-only guide](allotment/guides/PREPARATION_ONLY_GUIDE.md).

### Upload a video

1. In **Plant seed**, choose **Add images or video**. MP4, MOV and WebM are accepted within the 250 MiB combined request limit. H.264 MP4 is a good starting point. Studio keeps the original file, including audio.
2. **Platform drafts** lets you choose one file per short post under the pencil icon. With one video and one image, video destinations default to the clip and image-only destinations use the image. The static page keeps both. Water seed gets the video filename only, so describe the action in your notes.
3. Publish locally, choose your approved destinations in **Sow seed** and click **Launch**. [Video destinations](allotment/plugins/video/destinations.yaml) use the clip automatically. MakerWorld uses its Community video picker and Instagram prepares a Reel. Review playback, caption and upload completion in each tab before submitting manually.

The optional Windows check `python tests/desktop_video_practice.py` uses FFmpeg to make a disposable clip from the bundled image. It exercises ordinary Chrome on localhost with submission traps, writes evidence under `.local/` and grants no platform approvals.

## Build and upload your static website

On Windows, double-click [make_all.bat](make_all.bat) to build the published seeds from `the_allotment/oomlout_main`. Explorer opens `website_static/` with the complete site in `dist/`, the upload archive `the_allotment.zip`, and `uplaod_zip_to_hosting_and_unzip.txt` beside it.

The **Website** tab creates a single feed, a full page for every published post, tag pages and a **Follow** page. Choose cards or a timeline, colours, spacing and width. Add Custom CSS to restyle it without editing the page templates.

![Website settings, a live preview and the Download website button](docs/images/website-export.png)

1. Open **Website** in Studio.
2. Choose your appearance and click **Save & build website**.
3. Click **Download website** to get **`the_allotment.zip`**.
4. Extract the ZIP's contents into the folder set in **Website → Public site URL for RSS and QR codes**. For oomlout, use `/the_allotment/`.
5. Visit the published site. The **RSS feed** link opens `feed.xml` for subscription in a feed reader.

You can also build from the checkout with the environment created by setup:

```powershell
.\.venv\Scripts\python.exe -m allotment build the_allotment oomlout_main
```

Each build produces:

| Path | Contents |
| --- | --- |
| `website_static/dist/` | Complete, ready-to-upload site: `index.html`, `p/`, `tags/`, `follow/`, assets and post media. |
| `website_static/the_allotment.zip` | Upload archive with `index.html` at its root—no enclosing `dist` folder. |
| `allotment_static/<namespace>/<user>/` | Garden-specific copy used by the Studio preview. |

The shared `website_static` export is the **most recently built or downloaded garden**. The garden-specific previews remain separate. The ZIP can be hosted at a domain root or another subfolder because its links are relative. It also opens locally from `dist/index.html`. Visitors need no Flask server, JavaScript, external font service or social login.

Only published content enters the feed. The builder uses small image previews where possible and retains full-size media on the post pages. It does not combine gardens or run an aggregator. To update the hosted site, build and upload a fresh export. Unpublishing locally does not remove a copy already uploaded to your host or posted elsewhere.

The default oomlout theme uses the OOBB teal, dark text and small yellow accents. Styles load in this order:

```text
assets/style.css    Base layout and design tokens
assets/theme.css    Generated profile settings
assets/custom.css   Your saved overrides, loaded last
```

Save overrides in Studio's **Custom CSS** field so they survive rebuilding. For example:

```css
:root {
  --accent: #00b1b7;
  --link: #00676b;
  --yellow: #fec601;
  --feed-width: 1120px;
  --radius: 8px;
}
```

See the [static website guide](website_static/README.md) for the full styling interface, templates and upload details.

## Let people follow where they feel comfortable

The **Follow** page links to your public profiles with platform logos and full addresses. Someone who prefers a messaging channel can use that; someone who prefers a social feed can follow there. The website remains a shared home for the original posts.

The page uses public profile links and the explicit public-link preferences in Sowing configuration. It does not turn private chat targets into public invitations. A disabled public-link preference hides that address from the export.

<details>
<summary>Screenshot: the public Follow page</summary>

![Follow page listing public social profiles and the oomlout WhatsApp channel](docs/images/follow.png)

</details>

## What lives where

```text
the_allotment_version_5/                 Tools checkout
├── README.md                           This introduction and setup guide
├── AGENTS.md                           Instructions for your coding AI
├── setup.bat                           Create Python environment and gardens
├── start_studio.bat                     Launch the local Flask Studio
├── allotment/                          Application source
│   ├── plugins/                        Platform workflow YAML
│   ├── platform_assets/                Platform screenshot references
│   ├── roboclick/                      Pinned oomlout roboclick framework
│   ├── preparation_actions/            Draft-preparation actions
│   ├── translation_actions/            Translation actions
│   ├── workflow_extensions/            Workflow extension data/code
│   ├── templates/                      Studio and public-site HTML
│   ├── static/                         CSS, scripts, logos and fixed sample
│   ├── presets/                        Account setup presets
│   └── guides/                         Workflow and maintenance instructions
├── garden/                             Independent public data repositories*
│   └── the_allotment/
│       ├── oomlout_main/
│       │   ├── profile.yaml            Public identity, links and theme
│       │   ├── profile/                Profile images, where configured
│       │   ├── tags.yaml               Tag catalogue, when created
│       │   ├── posts/YYYY/MM/DD/<id>/
│       │   │   ├── post.yaml           Published text, links and metadata
│       │   │   ├── media/              Attachments and saved crop versions
│       │   │   └── harvest/            Captured findings, when available
│       │   └── .allotment/queue/       Public launch snapshots and receipts
│       └── allotment_main/             Second garden, same data layout
├── .local/                             Private local state; ignored by Git
│   ├── drafts/<namespace>/<user>/      Unpublished posts and media
│   ├── accounts/                       Destination settings and approvals
│   ├── translations/                   Captured JSON and platform text
│   ├── job-runs/                       Local launch progress and evidence
│   ├── preparation-tests/              Draft-test payloads and evidence
│   ├── platform-tests/                 Bluesky test evidence
│   ├── roboclick-walkthrough/          Disposable desktop fixture evidence
│   ├── studio.yaml                    Garden selection and port
│   └── worker.yaml                    Desktop worker settings
├── website_static/
│   ├── README.md                       Static-site maintenance guide
│   ├── dist/                           Generated upload directory*
│   └── the_allotment.zip               Generated upload archive*
├── allotment_static/                   Per-garden generated previews*
├── docs/images/                        README screenshots
├── tools/                              Maintenance and migration utilities
└── tests/                              Automated checks and desktop fixtures
```

`*` Generated output and the entire `garden/` directory are ignored by the **tools repository**. Each garden has its own Git history. Keep `.local/` private and back it up separately if you want to retain drafts, translations, approvals and launch history. Never add it to a public garden. Some folders are created only when the corresponding feature is used. `.venv/`, build directories and caches are disposable local tooling output.

## Inspection and stored findings

The **Inspect** navigation tab is a list of profile links for quick manual checking. The separate **Inspect** panel on a post is for roboclick capture: first identify a manually submitted post, then collect the visible reactions and replies. That workflow starts with Bluesky and has its own testing and approval gates; other platforms need their own verified recipes. Findings go back beside the post, with screenshot and clipboard evidence kept in `.local/`.

See the [harvest workflow and handoff guide](allotment/guides/HARVEST_HANDOFF.md). User-confirmed posting, captured post IDs and harvested engagement are separate records.

## Point your AI at the project

Give your coding AI this repository, [AGENTS.md](AGENTS.md), and a concrete change to make. For example:

> Read AGENTS.md and the static website guide. Change the public site's layout while keeping relative links, the ZIP export and the original post folders intact. Check desktop and mobile layouts. Do not alter social-platform recipes or approvals.

Use the guide for the area being changed:

| Work | Starting point |
| --- | --- |
| Static website and theme | [Website guide](website_static/README.md) · `allotment/website.py` · `allotment/templates/public*.html` · `allotment/static/public.css` |
| Creation, crops, tags and links | [Image editor guide](allotment/guides/IMAGE_EDITOR_GUIDE.md) |
| Platform-specific translation | [Translation guide](allotment/guides/TRANSLATION_GUIDE.md) · [Complete prompt instructions](allotment/guides/PLATFORM_TRANSLATION_PROMPT.md) |
| Browser platform repair | [AI platform guide](allotment/guides/AI_PLATFORM_GUIDE.md) · [Preparation guide](allotment/guides/PREPARATION_ONLY_GUIDE.md) |
| Post IDs, replies and counts | [Harvest handoff](allotment/guides/HARVEST_HANDOFF.md) |

Prefer a platform's YAML and reference assets when repairing its UI workflow. A test pass belongs to the user and the checked recipe; an AI must not bypass that gate or click a final submission button. Ordinary sowing runs should remain deterministic, with no mid-run AI handoff.

Install test tools into the same environment, then run the checks appropriate to the change:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m pytest -q
```

Playwright is used for isolated local web-interface tests, not social-platform preparation. Native desktop fixtures use normal Chrome; arrange an idle desktop before running them. `tests/desktop_practice.py`, `tests/desktop_preparation_practice.py --prepare` and `tests/desktop_visual_practice.py` check the real input path against disposable pages. Their Post/Send/Enter traps must record **zero attempts**. Fixture success is not proof that a live platform works.

<details>
<summary>Legacy command-line workers</summary>

Earlier queue, bundle and receipt tools remain for compatibility, including `run_worker.bat`. Queue pages and deferred batch controls are not part of the current Studio flow. Launch from the post page for the immediate workflow described above. Old delivery receipts do not approve a new preparation recipe.

</details>

Screenshots show the November 2026 interface and public oomlout content. The creation and crop examples were captured in a disposable local garden; capturing this documentation did not submit any social posts.
