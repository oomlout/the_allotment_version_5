# Seed formats

## Plant a seed

Give the seed a title and a short update. For longer pieces, choose **Prompt notes** to expand observations or **Full post** to adapt finished Markdown. You can load a Markdown file directly. Both inputs are saved locally. Only the selected one goes into the generation prompt. Save photos and videos under Media. Add printable models, 3MF files, CAD sources, PDFs and supporting ZIPs under **Model details and resource files**.

Under **Long-form source**, choose a **Model category** and then a **Subcategory**. For example, choosing **Tools** followed by **Organizers** saves `Tools / Organizers`. The MakerWorld listing starts with the seed’s category and can be edited separately. Studio reads the names and hierarchy from [makerworld_categories.yaml](../presets/makerworld_categories.yaml). To refresh the catalogue, check each branch of [MakerWorld’s category menu](https://makerworld.com/en/3d-models) and update its names, IDs and verification date in the YAML.

Local publication copies the seed and its source files into its garden repository. The static detail page displays the finished source article when Full post is selected. Prompt notes stay out of the static site.

## Water a seed

For an OOBB project, select **GitHub project**, enter its repository, and click **Auto-fill files**. On Windows, Studio searches C:\gh by Git origin, including renamed checkouts. When no match exists it creates a shallow clone under the seed’s Git-ignored `.project-checkouts/<owner>/<repo>/` directory. Auto-fill reuses and fast-forwards that clone on later requests. An existing checkout in C:\gh is read as it stands, including local build outputs. It imports the README context and reads `output/project_summary/plates.yaml` in catalogue order. Each indexed 3MF and the index become seed resources. Select **Include source STLs** for an offline package containing the indexed STL sources as well. Rerunning **Auto-fill files** replaces the harvested series and preserves separate uploads.

When `plates.yaml` includes a `makerworld` section, **Auto-fill files** also fills the seed title, prompt notes and model details. It uses the supplied design type, license, credits, remix URL, printer, nozzle, filament, print settings, assembly notes and hardware links. A supplied category selects its place in the picker. Each matching 3MF carries its own profile name and description into generation and the downloadable manifest. Run **Auto-fill files** again after a project rebuild to refresh imported values. Fields you edited or cleared keep your changes. Your full Markdown post and source mode are preserved.

MakerWorld and Patreon descriptions include **Print files and included parts** for the 3MF files selected in that edition. Each filename has its own plate list with the design name and printed-piece count. The downloadable ZIP keeps repository-relative paths, and the description and manifest point readers to the GitHub repository for current files.

On the seed page, open **Water seed**, choose the format and destinations, and select **Generate versions**. Short posts use the existing per-platform copy budgets. Long posts generate a Medium story and a regular Patreon creator post. Model listing with files generates MakerWorld listing copy. All formats requests both kinds of writing in one tagged response. The runner sends supplied resource filenames and model details to the generator. It does not inspect CAD geometry or upload project binaries to the chat.

Open **Platform drafts** and expand the platform you want. Save short copy at the top of the panel. Save an article or listing using its own button. Watering only the long formats preserves short edits, and watering only short formats preserves the articles. A source edit marks earlier editions for review.

| Destination | Short draft | Additional fields or handoff |
| --- | --- | --- |
| Twitter/X | Original short update, clipped at 280 | Optional seed media |
| Bluesky, Mastodon, Threads | Platform-specific text and optional media | Inline hashtags and links where appropriate |
| Instagram, Pixelfed | Image caption | Select seed media and use the configured crop |
| Facebook Page | Page update | Seed media and relevant project link |
| Discord, Telegram Channel, WhatsApp Channel | Channel message | Media and project link |
| Tumblr | Post body | Tags and media |
| Flickr | Photo description | Title, photo and tags |
| Reddit | Community post | Subreddit destination, headline, body and media |
| Printables | Community update | Media and model link |
| Medium | Short story version and title | Long story, title, Markdown body, topics and images |
| Patreon | Short introduction | Regular creator post, title, body, tags, images, attachments and creator-selected audience |
| MakerWorld | Community update | Separate model listing, title, description, cover, gallery, tags, print profile, models, supporting files, category, license and credits |

The short editor exposes only the native fields supported by the current recipe. Native fields outside a checked recipe can be completed in the destination's editor.

## Prepare an article or model listing

In **Sow → Articles and model listings**, copy the saved title and formatted body, open the destination, then paste into its title and body fields. The clipboard offers HTML and plain text. Review headings, links and lists after pasting. **Download files** gives you a ZIP with `post.md`, formatted `post.html`, a `manifest.json` of the selected fields, and the selected images and resources. The platform card also provides a standalone Markdown download.

- **Medium** — Open the story editor. Paste the title and formatted story body, insert the selected images where they belong, and review topics. The generator includes Studio’s AI drafting disclosure near the start. [Using the story editor](https://help.medium.com/hc/en-us/articles/215194537-Using-the-story-editor)
- **Patreon** — Open the creator dashboard, choose **Create → Post**, paste the update and attach its files. Choose audience and access in Patreon. Saving a Studio edition does not publish the creator page. [Create a Patreon post](https://support.patreon.com/hc/en-gb/articles/115004048046-Posting-to-your-Patreon) · [Post access](https://support.patreon.com/hc/en-us/articles/37807653033997-Setting-post-access-for-your-Patreon-audience) · [Supported attachments](https://support.patreon.com/hc/en-us/articles/204606055-What-file-formats-are-supported-for-posts)
- **MakerWorld** — Choose **Upload → Model**, use the selected cover and gallery, paste the description and upload the selected files into the matching model, profile or supporting-file slots. Check the category, print instructions, license and original/remix attribution. A 3MF may contain a model without a tested print profile. Confirm its contents before assigning it to a profile slot. The existing MakerWorld Sow checkbox prepares a community update. [MakerWorld guide](https://forum.bambulab.com/t/makerworld-guide-for-organizations-to-join/259781) · [Bambu Lab on attribution](https://blog.bambulab.com/makerworld-in-20-days/)

## Captured format

The existing 2.0 JSON keeps short copy in `posts`; `message` is the short body. Long output adds an `editions` object keyed by `medium`, `patreon` or `makerworld`. Each entry contains `title`, `post_long`, `tags`, `images` and `extra_files`. File references must belong to that seed. A long-only response has an empty `posts` object. The existing run ID, source revision, capture tags and publication checks still apply. Saved editions can also carry a cover and creator-supplied details.
