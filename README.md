# Archivist API Examples

Code examples and usage patterns for the [Archivist AI](https://myarchivist.ai) public REST API.

## Getting Started

1. Create an API key at [app.myarchivist.ai/profile?section=dev](https://app.myarchivist.ai/profile?section=dev)
2. Set your key as an environment variable:
   ```bash
   export ARCHIVIST_API_KEY="your-api-key-here"
   ```
3. Browse the examples below or explore the [full API reference](https://developers.myarchivist.ai/api-reference)

## Examples

| Example | Language | Description |
|---------|----------|-------------|
| [quickstart.py](examples/python/quickstart.py) | Python | List campaigns, characters, and sessions |
| [quickstart.ts](examples/typescript/quickstart.ts) | TypeScript | Same flow using fetch |
| [quests.py](examples/python/quests.py) | Python | Create and manage quests; edit a progress entry without losing its session |
| [properties.py](examples/python/properties.py) | Python | Read and partially update structured Properties (including connection add/remove) |
| [character_arc.py](examples/python/character_arc.py) | Python | List pending Character Arc changes, fix a facet, approve or decline a run |
| [beats.py](examples/python/beats.py) | Python | Fetch nested session beat hierarchy |
| [entities.py](examples/python/entities.py) | Python | Unified compendium entity picker |
| [moments.py](examples/python/moments.py) | Python | Moment list filters and fields=card |
| [journals.py](examples/python/journals.py) | Python | List journal entries with pagination and fields=card; Markdown export and `content_format="markdown"` create |
| [ask.py](examples/python/ask.py) | Python | Ask quota plus RAG chat over campaign knowledge |
| [search.py](examples/python/search.py) | Python | Unified campaign search (`GET /v1/campaigns/{id}/search`) |
| [pagination.py](examples/python/pagination.py) | Python | Iterate standard and entities list envelopes |
| [images.py](examples/python/images.py) | Python | Image quota, AI generation, and direct upload init |
| [maps.py](examples/python/maps.py) | Python | List location maps, save authenticated PNG exports, and upload and attach a map image |
| [error_handling.py](examples/python/error_handling.py) | Python | Retry logic, rate limits, error parsing |
| [types.ts](examples/typescript/types.ts) | TypeScript | Importable response type definitions |
| [curl/basics.sh](examples/curl/basics.sh) | cURL | Common operations as shell commands |

## Creature records

Creatures use the Character resource with `type: "Creature"`; there is no separate
Creature CRUD endpoint. List only Creatures with `character_type=Creature`, and
combine it with `search` to search within that subtype before pagination:

```bash
curl -H "x-api-key: $ARCHIVIST_API_KEY" \
  "https://api.myarchivist.ai/v1/characters?campaign_id=$CAMPAIGN_ID&character_type=Creature&search=owlbear"
```

Use `POST /v1/characters` with `"type": "Creature"` to create one, and the
ordinary `/v1/characters/{id}` routes to read, update, or delete it. Links and
image uploads continue to use the canonical `Character` entity type and ID.

## Location maps

Use a deployment that includes the Maps API and a campaign owner's API key.
If the key has explicit scopes, map reads
accept `read:maps`, `read:locations`, `worlds_read`, or `worlds_write`.
Map writes accept `write:maps`, `write:locations`, or `worlds_write`.

```bash
python3 -m pip install -r examples/python/requirements.txt
python3 examples/python/maps.py list "$CAMPAIGN_ID" --location-id "$LOCATION_ID"
python3 examples/python/maps.py export "$MAP_ID" table-map.png
python3 examples/python/maps.py export "$MAP_ID" base-map.png --base-only
```

The export example reads metadata from `GET /v1/maps/{map_id}` and saves PNG
bytes from `GET /v1/maps/{map_id}/image`. The returned PNG can be smaller than
the source. Read `X-Map-Width`, `X-Map-Height`, and `X-Map-Revision` for the
exported result. The API renders each export on demand and returns
`Cache-Control: private, no-store`.

The script defaults to the public perspective with fog. `--base-only` omits
pins, paths, regions, labels, and the grid. Public and named-player views can
reject a hidden map subject and omit overlays linked to hidden locations. Use
`GET /v1/maps/perspectives?campaign_id={campaign_id}` to look up a linked
player ID, then pass `--visibility player --player-id "$PLAYER_ID"`. The GM
perspective can include private material. Before sharing an export, check the
saved PNG. A copy already shared elsewhere keeps the pixels it was exported
with even if Archivist permissions change.

To select individual layers, pass query parameters directly:

```bash
curl --fail --silent --show-error --get \
  -H "x-api-key: $ARCHIVIST_API_KEY" \
  --data-urlencode "visibility=public" \
  --data-urlencode "pins=labels" \
  --data-urlencode "grid=true" \
  --data-urlencode "max_side=2048" \
  --output table-map.png \
  "${ARCHIVIST_API_BASE:-https://api.myarchivist.ai}/v1/maps/$MAP_ID/image"
```

Use the `upload` command to create or replace an image only when you intend to
write to that campaign:

```bash
python3 examples/python/maps.py upload "$CAMPAIGN_ID" "$LOCATION_ID" encounter.png \
  --name "The Ferry" --external-key "example:map:ferry"
```

The command reserves an upload slot with `POST /v1/maps/upload`, sends the
image with all returned headers to the signed storage URL, then attaches it
with `POST /v1/maps`. The API determines the actual format and pixel
dimensions from the stored image. Upload the same byte length you supplied
when reserving the slot. Reuse the same external key for the same source map.
If the result of an attach is unclear, read the map by
`external_key` before retrying. For a targeted update, send
`PATCH /v1/maps/{map_id}` with the current `expected_revision` and read again
if the API returns `409`.

Set `ARCHIVIST_API_BASE` to use another deployment of the maps API.

## API Base URL

```
https://api.myarchivist.ai
```

Use `x-api-key` for API keys and `Authorization: Bearer <access_token>` for
OAuth access tokens. These examples use an API key.

## Response envelopes

Most list endpoints return the **standard pagination envelope**:

```json
{ "data": [...], "total": 42, "page": 1, "size": 20, "pages": 3 }
```

Use `page` and `size` query parameters to paginate. Examples: `/v1/characters`, `/v1/moments`, `/v1/journals`.

**`GET /v1/entities`** uses a different envelope suited to pickers:

```json
{ "results": [...], "hasMore": true, "page": 1, "pages": 5, "total": 42 }
```

Use `page` and `limit` (not `size`) to paginate. Each result includes `id`, `name`, `type`, and `image`.

**Session beats** — `GET /v1/beats?session_id={id}` returns a paginated flat list of beats linked to that session. Add `include_hierarchy=true` for a nested JSON array (not paginated); each node includes a `children` array and `linkedEntities` ID lists.

**Sessions** — Game sessions are system-managed on the developer API. Use `GET /v1/sessions` to list and `PATCH` or `PUT /v1/sessions/{id}` to update metadata (`title`, `summary`, `session_date`, `image`). There is no `POST` or `DELETE /v1/sessions` for API keys or agent OAuth; session create/delete is reserved for first-party product clients.

**Campaign search** — `GET /v1/campaigns/{id}/search?q=` returns grouped hits (max 10 per type). Optional `types` is a comma list of `characters`, `factions`, `locations`, `items`, `sessions`, `recaps`, `quests`, `journals`.

**`fields=card`** on `GET /v1/characters`, `GET /v1/moments`, and `GET /v1/journals` returns lightweight list items for pickers and feeds instead of full summaries.

## Resources

- [API Reference](https://developers.myarchivist.ai/api-reference)
- [Guides & Concepts](https://developers.myarchivist.ai/docs)
- [MCP Server](https://developers.myarchivist.ai/mcp)
- [Interactive Playground](https://developers.myarchivist.ai/playground)
- [Changelog](CHANGELOG.md)

## License

MIT
