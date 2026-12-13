#!/usr/bin/env python3
"""List location maps, download a PNG, or upload and attach a local image."""

import argparse
import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import quote

import requests


API_BASE = os.environ.get("ARCHIVIST_API_BASE", "https://api.myarchivist.ai").rstrip("/")


def api_request(method, path, **kwargs):
    response = requests.request(
        method,
        f"{API_BASE}{path}",
        headers={"x-api-key": os.environ["ARCHIVIST_API_KEY"]},
        timeout=60,
        allow_redirects=False,
        **kwargs,
    )
    if 300 <= response.status_code < 400:
        raise RuntimeError(f"The API redirected {method} {path}. Check ARCHIVIST_API_BASE.")
    response.raise_for_status()
    return response


def export_map(args):
    map_path = f"/v1/maps/{quote(args.map_id, safe='')}"
    metadata = api_request("GET", map_path).json()
    options = {"visibility": args.visibility, "max_side": args.max_side}
    if args.player_id:
        options["player_id"] = args.player_id
    if not args.base_only:
        options.update(pins="labels", paths="true", regions="true", labels="true", grid="true")
    # Public and named-player exports have opaque fog by default.
    response = api_request("GET", f"{map_path}/image", params=options)
    if response.headers.get("Content-Type", "").split(";")[0] != "image/png":
        raise RuntimeError("The map export response was not a PNG.")
    args.output.write_bytes(response.content)
    print(f"{metadata['name']} source: {metadata['width']} × {metadata['height']} pixels")
    print(f"Saved {response.headers['X-Map-Width']} × {response.headers['X-Map-Height']} PNG "
          f"at revision {response.headers['X-Map-Revision']} to {args.output}")


def upload_map(args):
    content_type, _ = mimetypes.guess_type(args.file.name)
    if not content_type:
        raise RuntimeError("Give the image a filename extension such as .png or .jpg.")
    with args.file.open("rb") as image:
        slot = api_request(
            "POST",
            "/v1/maps/upload",
            json={
                "campaign_id": args.campaign_id,
                "content_type": content_type,
                "byte_size": os.fstat(image.fileno()).st_size,
            },
        ).json()
        # This request goes to object storage. Send only the headers supplied for the slot.
        try:
            uploaded = requests.put(
                slot["upload_url"], headers=slot["headers"], data=image,
                timeout=60, allow_redirects=False,
            )
        except requests.RequestException:
            raise RuntimeError("The upload request failed. Check the upload before retrying.") from None
        if not 200 <= uploaded.status_code < 300:
            raise RuntimeError(f"Object storage returned HTTP {uploaded.status_code}.")
    result = api_request(
        "POST",
        "/v1/maps",
        json={
            "campaign_id": args.campaign_id,
            "location_id": args.location_id,
            "name": args.name,
            "external_key": args.external_key,
            "image_url": slot["image_url"],
        },
    )
    metadata = result.json()
    print(json.dumps({key: metadata[key] for key in ("id", "width", "height", "revision")}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    listing = commands.add_parser("list", help="List a page of maps in a campaign")
    listing.add_argument("campaign_id")
    listing.add_argument("--location-id")
    listing.add_argument("--page", type=int, default=1)

    exporting = commands.add_parser("export", help="Save a map as a PNG")
    exporting.add_argument("map_id")
    exporting.add_argument("output", type=Path)
    exporting.add_argument("--base-only", action="store_true", help="Omit drawn layers and pins")
    exporting.add_argument("--visibility", choices=("public", "player", "gm"), default="public")
    exporting.add_argument("--player-id", help="Required with --visibility player")
    exporting.add_argument("--max-side", type=int, default=2048)

    uploading = commands.add_parser("upload", help="Upload and attach a new or replacement map image")
    uploading.add_argument("campaign_id")
    uploading.add_argument("location_id")
    uploading.add_argument("file", type=Path)
    uploading.add_argument("--name", required=True)
    uploading.add_argument("--external-key", required=True, help="Stable ID from the importing system")

    args = parser.parse_args()
    if args.command == "export" and (args.visibility == "player") != bool(args.player_id):
        parser.error("--player-id is required only with --visibility player")
    if not os.environ.get("ARCHIVIST_API_KEY"):
        parser.exit(1, "Set ARCHIVIST_API_KEY.\n")
    try:
        if args.command == "list":
            response = api_request(
                "GET", "/v1/maps",
                params={"campaign_id": args.campaign_id, "location_id": args.location_id, "page": args.page},
            )
            print(json.dumps(response.json(), indent=2))
        elif args.command == "export":
            export_map(args)
        else:
            upload_map(args)
    except (OSError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
