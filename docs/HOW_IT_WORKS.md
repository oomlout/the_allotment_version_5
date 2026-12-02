# How The Allotment works

The Allotment keeps the original post, called a **seed**, in a folder on the Studio computer. A **garden** is one account’s Git repository. The same published seed can appear on the account’s static website and supply different drafts for its social platforms.

The [Allotment repository](https://github.com/oomlout/the_allotment_version_5) contains Studio, the static site builder and the platform instructions. The [RoboClick repository](https://github.com/oomlout/oomlout_roboclick) contains the browser automation tools that click, type and attach files in a signed-in browser. The author reviews each prepared draft and submits it manually.

## Open Studio

On the Studio computer, run `setup.bat` once, then start `start_studio.bat`. Choose the garden when prompted. For oomlout, the namespace is `the_allotment` and the account is `oomlout_main`.

| Where you are | Address |
| --- | --- |
| On the Studio computer | [localhost:8879](http://localhost:8879/) |
| On the oomlout network | [allotment.bv:8879](http://allotment.bv:8879/) |

The server binds to `0.0.0.0`, which accepts connections on every IPv4 interface, including loopback. On the oomlout network, `allotment.bv` resolves to the Studio computer. On another installation, point that name in your LAN DNS at the computer running Studio. To diagnose a connection from a Windows client, run `Test-NetConnection allotment.bv -Port 8879` and check the resolved address and TCP result. Studio permits editing by anyone who can reach it, so keep access within your trusted network. If you change the port with `start_studio.bat --port <port>`, use the saved port in both addresses.

## Where a seed lives

| Location | What it contains |
| --- | --- |
| `.local/drafts/<namespace>/<user>/<seed-id>/` | Private working copy with text, attachments, crops and resources. Editing a published seed creates a local draft. |
| `garden/<namespace>/<user>/posts/YYYY/MM/DD/<seed-id>/` | Published local version. **Publish locally** puts the seed here. **Publish edits locally** updates it. |
| `.local/` | Studio settings, platform configuration, translation work, test evidence and manual posting reviews. |
| `website_static/dist/` | Complete static website from the latest export, with a feed, individual seed pages, tag pages and a Follow page. |

**Water seed** uses the seed to generate platform-specific text. **Sow seed** prepares selected destinations. For supported short posts, a local worker operates normal, signed-in Chrome on the Studio computer and leaves each composer open for your final review. Long-form editions provide copy and files for the platform’s editor. A local publication, a completed browser preparation, a confirmed social post and an uploaded website are separate events.

For the exact buttons and order, follow [Publish a post](POSTING.md).
