# Third-party notices

Garden is built from packages that are fetched, not copied, at the commits that [`package.lock`](package.lock) pins. Programs built from this repository contain them.

| Package | From | Licence |
|---|---|---|
| Plasma | [joe307bad/plasma](https://github.com/joe307bad/plasma) | MIT. Its plan editor is a port of [EasyMDE](https://github.com/Ionaru/easy-markdown-editor), also MIT |
| Sync | [joe307bad/blood, `sync/`](https://github.com/joe307bad/blood/tree/main/sync) | Apache-2.0. It is a port of parts of [PowerSync](https://github.com/powersync-ja); see its [`LICENSE`](https://github.com/joe307bad/blood/blob/main/sync/LICENSE) and [`NOTICE`](https://github.com/joe307bad/blood/blob/main/sync/NOTICE) |
| blood-web, for the site | [anomalyco/blood-web](https://github.com/anomalyco/blood-web) | MIT |
| Blood's standard packages | [anomalyco/blood](https://github.com/anomalyco/blood) | MIT |

The server's setup runs [Keycloak](https://www.keycloak.org), [PostgreSQL](https://www.postgresql.org) and [Caddy](https://caddyserver.com) in containers of their own, from their publishers' images.
