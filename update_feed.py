"""Update feed.xml (for RSS by Zapier -> YouTube Upload) and topic_history.json after GitHub Release upload."""
import argparse
import datetime
import email.utils
import json
import xml.etree.ElementTree as ET
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--repo", required=True, help="owner/repo")
    parser.add_argument("--tag", required=True, help="GitHub Release tag")
    args = parser.parse_args()

    run_dir = args.run_dir.resolve()
    plan = json.loads((run_dir / "plan.json").read_text(encoding="utf-8"))
    video_url = f"https://github.com/{args.repo}/releases/download/{args.tag}/final_video.mp4"
    thumb_url = f"https://github.com/{args.repo}/releases/download/{args.tag}/thumbnail.png"
    video_size = (run_dir / "final_video.mp4").stat().st_size

    ET.register_namespace("media", "http://search.yahoo.com/mrss/")
    feed_path = BASE_DIR / "feed.xml"
    if feed_path.exists():
        tree = ET.parse(feed_path)
        root = tree.getroot()
        channel = root.find("channel")
        assert channel is not None
    else:
        root = ET.Element("rss", {"version": "2.0", "xmlns:media": "http://search.yahoo.com/mrss/"})
        channel = ET.SubElement(root, "channel")
        ET.SubElement(channel, "title").text = "2D Imaan Daily Videos"
        ET.SubElement(channel, "link").text = f"https://github.com/{args.repo}"
        ET.SubElement(channel, "description").text = "Automated daily 16:9 Hindi 2D Islamic explainer videos"

    item = ET.Element("item")
    ET.SubElement(item, "title").text = plan["title"]
    ET.SubElement(item, "description").text = plan["description"]
    ET.SubElement(item, "link").text = thumb_url
    ET.SubElement(item, "guid", {"isPermaLink": "false"}).text = args.tag
    ET.SubElement(item, "pubDate").text = email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc))
    ET.SubElement(item, "enclosure", {"url": video_url, "length": str(video_size), "type": "video/mp4"})
    ET.SubElement(item, "media:thumbnail", {"url": thumb_url})

    # Insert newest item right after channel metadata
    insert_idx = 0
    for idx, child in enumerate(list(channel)):
        if child.tag in ("title", "link", "description"):
            insert_idx = idx + 1
    channel.insert(insert_idx, item)
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(feed_path, encoding="utf-8", xml_declaration=True)

    hist_path = BASE_DIR / "topic_history.json"
    history = json.loads(hist_path.read_text(encoding="utf-8"))
    history.setdefault("published_videos", []).append({
        "date": plan.get("date", args.tag),
        "topic": plan.get("topic", plan["title"]),
        "title": plan["title"],
        "release_tag": args.tag,
        "video_url": video_url,
        "thumbnail_url": thumb_url,
        "privacy_status": "public",
    })
    hist_path.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"FEED_UPDATED tag={args.tag} video={video_url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
