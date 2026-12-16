# Optional PlantUML utility

Add `plantuml = "https://starlord.perdl.com:8445/mcp"` inside `[upstreams]` only after the direct service passes trusted HTTPS checks. The proxy publishes only `plantuml_validate` and `plantuml_render`; no PlantUML resources, prompts or other tools are mounted. The original MDR and Ecore configuration and evidence routes remain valid without this entry.

`plantuml_validate` checks one complete source. `plantuml_render` accepts `png`, `svg`, or `both`; `both` returns PNG then SVG image blocks and one structured manifest. Keep the original bytes and hashes when saving results. Do not convert SVG bytes to a text preview or encode image data twice.

`list_sources` remains limited to MDR and Ecore evidence authorities. `list_capabilities(source_id="plantuml")` reports the utility when configured. `health_check.utilities.plantuml` reports `available`, `degraded`, or `unavailable` when configured, separately from evidence readiness. The utility probe validates a synthetic diagram with a bounded call. Discovery alone does not prove the renderer is working.

Before rollout, check the direct PlantUML endpoint from the proxy host with normal certificate verification, then run `scripts/run-server.ksh --config config.toml --check` and `scripts/smoke.py https://starlord.perdl.com:8448/mcp --expect-plantuml` after an approved restart. If the utility fails, existing evidence routes should remain usable. To roll back, remove only the optional upstream entry, restart through the normal supervisor, and rerun the original checks and connector inventory refresh.
