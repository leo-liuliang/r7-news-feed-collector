"""Standalone r7 collector. Paths are relative to this project."""
import argparse
import json
from pathlib import Path

from . import adapter
from .core import Client, Delivery
from .paths import project_root

PROJECT = 'r7'
ROOT = project_root()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--output", type=Path, default=Path("output"))
    parser.add_argument("--limit", type=int, default=25, help="Sample record limit; 0 = full configured scope")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--delay", type=float, default=0.6)
    args = parser.parse_args()
    if args.limit < 0 or args.delay < 0:
        parser.error("limit and delay must be non-negative")
    if args.config is None:
        local_config = ROOT / "config.json"
        args.config = local_config if local_config.is_file() else Path(__file__).with_name("default_config.json")
    else:
        args.config = args.config if args.config.is_absolute() else ROOT / args.config
    args.output = args.output if args.output.is_absolute() else ROOT / args.output
    config = json.loads(args.config.read_text(encoding="utf-8"))
    # Input file paths belong to the configuration, not the process working directory.
    if config.get("items_json"):
        value = Path(config["items_json"])
        config["items_json"] = str(value if value.is_absolute() else args.config.parent / value)
    if config.get("html_files"):
        config["html_files"] = {
            url: str(Path(value) if Path(value).is_absolute() else args.config.parent / value)
            for url, value in config["html_files"].items()
        }
    delivery = Delivery(args.output, PROJECT, list(adapter.REQUIRED), args.resume)
    client = Client(args.output, delay=args.delay)
    interrupted = False
    try:
        adapter.crawl(client, delivery, config, args.limit)
    except KeyboardInterrupt:
        delivery.fail("run", "Interrupted; saved records can be resumed")
        interrupted = True
    except Exception as exc:
        delivery.fail(config.get("url", PROJECT), exc)
    finally:
        client.close()
    report = delivery.finish(args.limit)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 130 if interrupted else (0 if report["status"] in {"sample_pass", "complete"} else 2)


if __name__ == "__main__":
    raise SystemExit(main())
