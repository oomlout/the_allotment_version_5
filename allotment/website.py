from __future__ import annotations

from pathlib import Path
from datetime import datetime, timezone
from email.utils import format_datetime
from html import escape
from copy import deepcopy
import os
import re
import shutil
import tempfile
from urllib.parse import quote, urlparse
from xml.etree import ElementTree as ET
import zipfile

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .storage import inside, slug
from .images import display_file
from .follow_poster import write_follow_poster
from .tags import catalogue


def public_url(value):
    """Only clickable public web addresses belong in a static export."""
    return isinstance(value, str) and urlparse(value).scheme in {'http', 'https'} and bool(urlparse(value).netloc)


def follow_links(store, namespace, user, profile):
    accounts = store.settings(namespace, user).get('destinations', {})
    social = dict(profile.get('social', {}))
    # An explicit public-link preference wins over an older profile snapshot.
    # Never export browser URLs, channel targets, credentials or account evidence.
    for platform, account in accounts.items():
        if account.get('publish_profile_link') is False:
            social.pop(platform, None)
        elif account.get('publish_profile_link') and public_url(account.get('profile_url')):
            social[platform] = account['profile_url']
    logos = Path(__file__).parent / 'static' / 'platform-logos'
    links, seen = [], set()
    for platform, address in social.items():
        if not public_url(address) or address.rstrip('/') in seen:
            continue
        seen.add(address.rstrip('/'))
        logo = logos / f'{platform}.svg' if re.fullmatch(r'[a-z0-9_]+', platform) else None
        links.append({'id': platform, 'name': profile.get('social_names', {}).get(platform,
                      platform.replace('_', ' ').title()), 'url': address,
                      'address': re.sub(r'^https?://(?:www\.)?', '', address).rstrip('/'),
                      'logo': logo.name if logo and logo.is_file() else None})
    return sorted(links, key=lambda link: link['name'].casefold())


def date_label(value):
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00')).strftime('%d %b %Y').lstrip('0')
    except (ValueError, AttributeError):
        return str(value or '')[:10]


def theme_css(theme):
    # Put theme values in a stylesheet, rather than inline styles, so custom.css
    # can override every token. Accept only validated scalar CSS values.
    values = []
    for field, token in [('accent', 'accent'), ('background', 'background')]:
        if re.fullmatch(r'#[0-9a-fA-F]{6}', str(theme.get(field, ''))):
            values.append(f'--{token}: {theme[field]};')
    width = theme.get('width', 1120)
    if isinstance(width, int) and 480 <= width <= 1400:
        values.append(f'--feed-width: {width}px;')
    return ':root { ' + ' '.join(values) + ' }\n'


def build_guides(stage, env, common):
    output = stage / 'guides'
    output.mkdir()
    template = env.get_template('public_guide.html')
    for filename, title, summary in [
        ('index.html', 'How The Allotment works',
         'The Allotment keeps each original post in a local folder, builds a static website '
         'and prepares drafts for the social platforms where people follow you.'),
        ('posting.html', 'Publish a post',
         'A post starts as a seed in Studio. Publish it to your garden, then review and '
         'share its platform drafts from your own accounts.'),
    ]:
        html = template.render(**common, prefix='../', guide=filename, title=title, summary=summary)
        (output / filename).write_text(html, encoding='utf-8')


def publication_url(value):
    address = (value or '').strip()
    if not address:
        return ''
    parsed = urlparse(address)
    if (not public_url(address) or not parsed.hostname or parsed.username is not None
            or parsed.query or parsed.fragment or re.search(r'[\s\\]', address)):
        raise ValueError('Enter the public website URL, including https:// and its hosting folder.')
    return address.rstrip('/') + '/'


def write_rss(stage, profile, posts, base):
    feed = ET.Element('rss', {'version': '2.0', 'xmlns:atom': 'http://www.w3.org/2005/Atom'})
    channel = ET.SubElement(feed, 'channel')
    ET.SubElement(channel, 'title').text = profile['display_name'] + ' · The Allotment'
    ET.SubElement(channel, 'link').text = base
    ET.SubElement(channel, 'description').text = profile.get('bio') or f"Posts from {profile['display_name']}"
    ET.SubElement(channel, 'atom:link', href=base + 'feed.xml', rel='self', type='application/rss+xml')
    for post in posts:
        item = ET.SubElement(channel, 'item')
        text = post.get('text') or ''
        title = (post.get('title') or '').strip() or ' '.join(text.split())
        ET.SubElement(item, 'title').text = title[:117].rstrip() + '…' if len(title) > 120 else title or 'Seed'
        ET.SubElement(item, 'link').text = base + f"p/{post['id']}/index.html"
        ET.SubElement(item, 'guid', isPermaLink='false').text = '/'.join(
            (profile['namespace'], profile['user'], post['id']))
        if post.get('published_at'):
            published = datetime.fromisoformat(post['published_at'].replace('Z', '+00:00'))
            ET.SubElement(item, 'pubDate').text = format_datetime(
                (published if published.tzinfo else published.replace(tzinfo=timezone.utc)).astimezone(timezone.utc),
                usegmt=True)
        description = '<p>' + '<br>'.join(escape(text).splitlines()) + '</p>'
        for media in post.get('attachments', []):
            if media.get('type') == 'image':
                path = media.get('preview') or f"{post['path']}/{display_file(media)}"
                description += f'<img src="{escape(base + quote(path))}" alt="{escape(media.get("alt") or "")}">'
            elif media.get('type') == 'video':
                path = f"{post['path']}/{media['file']}"
                url = base + quote(path)
                description += f'<p><a href="{escape(url)}">Watch video</a></p>'
                if item.find('enclosure') is None:
                    file = inside(stage, path)
                    mime = {'.mov':'video/quicktime', '.webm':'video/webm', '.mp4':'video/mp4'}
                    ET.SubElement(item, 'enclosure', url=url, length=str(file.stat().st_size),
                                  type=mime[file.suffix.lower()])
        ET.SubElement(item, 'description').text = description
    ET.ElementTree(feed).write(stage / 'feed.xml', encoding='utf-8', xml_declaration=True)


def package_site(store, output, site_url=''):
    """Export the latest selected garden, with index.html at the ZIP root."""
    from .storage import lock
    export = store.root / 'website_static'
    export.mkdir(exist_ok=True)
    with lock(export / '.build.lock'):
        stage = Path(tempfile.mkdtemp(prefix='.export-', dir=export))
        archive = stage / 'the_allotment.zip'
        instructions = stage / 'uplaod_zip_to_hosting_and_unzip.txt'
        destination = inside(export, 'dist')
        try:
            shutil.copytree(output, stage / 'dist')
            with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as bundle:
                for file in sorted((stage / 'dist').rglob('*')):
                    if file.is_file():
                        bundle.write(file, file.relative_to(stage / 'dist').as_posix())
            hosting_folder = urlparse(site_url).path or '/allotment/'
            instructions.write_text(
                f"1. Open your web host's file manager and go to the public {hosting_folder} folder. Create it if needed.\n"
                "2. Upload the_allotment.zip to that folder and extract it there.\n"
                f"3. Check that {hosting_folder}index.html exists, then visit {site_url or hosting_folder}.\n"
                "\nTo preview the same site on your computer, open dist/index.html.\n",
                encoding='utf-8',
            )
            if destination.exists():
                shutil.rmtree(destination)
            (stage / 'dist').rename(destination)
            os.replace(archive, export / 'the_allotment.zip')
            os.replace(instructions, export / instructions.name)
        finally:
            shutil.rmtree(stage)
    return export / 'the_allotment.zip'


def build_site(store, namespace, user, overrides=None):
    """Emit a portable, relative-URL site. No Flask or JS is needed to host it."""
    repo = store.repo(namespace, user)
    profile = deepcopy(store.profile(namespace, user))
    site_url = publication_url(profile.get('site_url'))
    posts = deepcopy(store.posts(namespace, user))
    profile['website'] = profile.get('website') if public_url(profile.get('website')) else ''
    # A later site rebuild preserves each post's last successfully sown crop.
    from .lifecycle import revision
    saved_overrides={}
    current={post['id']:post for post in posts}
    for job in store.jobs(namespace,user):
        payload=job.get('destination_posts',{}).get('static')
        post=current.get(job['post']['id'])
        if payload and post and post['id'] not in saved_overrides and job['actions'].get('static',{}).get('status')=='succeeded' and job['revision']==revision(post):
            saved_overrides[post['id']]=payload
    overrides={**saved_overrides,**(overrides or {})}
    env = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"),
                      autoescape=select_autoescape(["html"]))
    from .editions import markdown
    env.filters["seed_markdown"] = markdown.render
    env.filters["date"] = date_label
    env.globals['display_file']=display_file
    template = env.get_template("public.html")
    output = inside(store.output, f"{slug(namespace)}/{slug(user)}")
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=f".{user}-", dir=output.parent))
    try:
        (stage / "assets").mkdir()
        if (output / 'summary.md').is_file():
            shutil.copy2(output / 'summary.md', stage / 'summary.md')
        shutil.copy2(Path(__file__).parent / "static" / "public.css", stage / "assets" / "style.css")
        (stage / 'assets' / 'theme.css').write_text(theme_css(profile.get('theme', {})), encoding='utf-8')
        (stage / "assets" / "custom.css").write_text(profile.get("theme", {}).get("custom_css", ""), encoding="utf-8")
        links = follow_links(store, namespace, user, profile)
        logo_source = Path(__file__).parent / 'static' / 'platform-logos'
        (stage / 'assets' / 'logos').mkdir()
        for name in {link['logo'] for link in links if link['logo']} | {'sources.json', 'simple-LICENSE.txt', 'dashboard-LICENSE.txt'}:
            shutil.copy2(logo_source / name, stage / 'assets' / 'logos' / name)
        for field in ["avatar", "banner"]:
            if profile.get(field):
                src = inside(repo, profile[field])
                dst = inside(stage, profile[field])
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        for post in posts:
            slug(post['id'])
            override=(overrides or {}).get(post['id'])
            source_path=override['path'] if override else post['path']
            if override:post['attachments']=deepcopy(override['attachments'])
            post["destinations"] = store.destination_states(namespace, user, post["id"])
            post['links'] = [link for link in post.get('links', []) if public_url(link.get('url'))]
            post['destinations'] = {name: receipt for name, receipt in post['destinations'].items()
                                    if public_url(receipt.get('url')) and not receipt.get('private_link')}
            for media in post.get("attachments", []):
                # Only the chosen presentation image is needed by the website.
                for filename in [display_file(media)]:
                    src = inside(repo, f"{source_path}/{filename}")
                    dst = inside(stage, f"{post['path']}/{filename}")
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                # Local responsive previews keep the feed light; original media
                # stays available on the detail page. Never alter garden assets.
                if media.get('type') == 'image':
                    from PIL import Image, ImageOps, UnidentifiedImageError
                    try:
                        with Image.open(src) as image:
                            if not getattr(image, 'is_animated', False):
                                preview = ImageOps.exif_transpose(image).convert('RGB')
                                preview.thumbnail((960, 960))
                                thumb = dst.with_name(dst.name + '.preview.webp')
                                preview.save(thumb, 'WEBP', quality=85)
                                media['preview'] = thumb.relative_to(stage).as_posix()
                    except (UnidentifiedImageError, OSError):
                        pass  # Preserve supported original media even without a preview.
        tag_list=catalogue(store,namespace,user)['tags']
        if site_url:
            write_rss(stage, profile, posts, site_url)
        common = {"profile": profile, "total": len(posts),'catalogue':tag_list, 'follow_links': links, 'has_feed': bool(site_url)}
        build_guides(stage, env, common)
        (stage / "index.html").write_text(template.render(**common, posts=posts, prefix="", single=False), encoding="utf-8")
        (stage / 'follow').mkdir()
        if site_url:
            avatar = inside(stage, profile['avatar']) if profile.get('avatar') else None
            write_follow_poster(stage / 'follow' / 'follow-poster.png', profile, links, site_url, avatar)
        (stage / 'follow' / 'index.html').write_text(env.get_template('public_follow.html').render(
            **common, prefix='../', follow=True), encoding='utf-8')
        for index, post in enumerate(posts):
            folder = stage / "p" / post["id"]
            folder.mkdir(parents=True)
            (folder / "index.html").write_text(template.render(**common, posts=[post], prefix="../../", single=True,
                newer=posts[index-1] if index else None, older=posts[index+1] if index+1<len(posts) else None), encoding="utf-8")
        for tag in tag_list:
            matching=[p for p in posts if tag['id'] in p.get('tags',[])]
            if not matching:continue
            folder=stage/'tags'/slug(tag['id']);folder.mkdir(parents=True)
            (folder/'index.html').write_text(template.render(**common,posts=matching,prefix='../../',single=False,tag=tag),encoding='utf-8')
        # Replace only this user's previously generated output after a complete build.
        if output.exists():
            shutil.rmtree(output)
        stage.rename(output)
    except Exception:
        if stage.exists():
            shutil.rmtree(stage)
        raise
    package_site(store, output, site_url)
    return output
