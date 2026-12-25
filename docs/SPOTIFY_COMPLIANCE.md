# Spotify compliance for self-hosters

This guide explains how Open Playlist Engine handles Spotify data and what you, as the
person running an instance, are responsible for under Spotify's
[Developer Terms](https://developer.spotify.com/terms) and
[Developer Policy](https://developer.spotify.com/policy). It reflects the Terms last
updated on 8 December 2026 and the Policy effective on 7 January 2027. Spotify can
change both at any time, so read the current versions yourself.

This page is not legal advice.

## Who is responsible

Open Playlist Engine is self-hosted software released under the [MIT licence](https://github.com/synctune-music/open-playlist-engine/blob/main/LICENSE).
The project does not run a hosted service, does not operate a Spotify developer app,
and never receives your Spotify data.

Every instance connects through a Spotify developer app that **you** register in the
[Spotify developer dashboard](https://developer.spotify.com/dashboard) with your own
client ID and secret. You are therefore the Spotify developer for your instance, and
the duties the Developer Terms place on developers fall on you, not on the project's
maintainers. This includes the end-user agreement and privacy policy duties in Terms
section V.11 and V.12 if anyone other than you uses your instance.

## What the app does by default

| Area | Default behavior | Setting |
|---|---|---|
| Snapshots containing Spotify data | Deleted 1 hour after creation | `OPE_SPOTIFY_SNAPSHOT_RETENTION_S=3600` |
| Snapshots containing Spotify data on shutdown | Deleted when the API or worker stops | `OPE_SPOTIFY_SNAPSHOT_DELETE_ON_SHUTDOWN=true` |
| Spotify-specific snapshot fields | `spotify_album_id` and `spotify_popularity` are never written to snapshots | none |
| Spotify playlist and track cache | Refetched and purged after 24 hours | `OPE_SPOTIFY_CACHE_TTL_S=86400` |
| Disconnecting a Spotify account | Its cached playlists and tracks are removed | none |

A snapshot counts as containing Spotify data when Spotify is one of its sources. The
worker checks retention every 5 minutes. Pending and running snapshots are never
deleted mid-creation; they are purged on the next check after they finish. Snapshots
from other providers keep their normal per-profile retention.

Older snapshot archives that still contain `spotify_album_id` or `spotify_popularity`
can be verified and restored. Those two fields are dropped when the archive is read.

Shutdown deletion runs during a graceful stop, such as `docker compose down` or
`docker compose stop`. A crash or forced kill skips it; the retention check removes
expired snapshots after the next start.

## Changing the defaults

Both snapshot settings are yours to change:

- `OPE_SPOTIFY_SNAPSHOT_RETENTION_S` accepts any positive number of seconds. There is
  no maximum.
- `OPE_SPOTIFY_SNAPSHOT_DELETE_ON_SHUTDOWN=false` keeps Spotify snapshots across
  restarts.

Spotify's Terms (section IV.3) allow only temporary storage of Spotify content. Keeping
Spotify snapshots longer, or across restarts, is your decision and your
responsibility. It is intended for self-hosters who use the app exclusively with their
own Spotify data. Do not raise these limits on an instance that stores other people's
data.

Cache deletion beyond the TTL, such as clearing the database or volumes, is also left
to you.

## Self-hoster duties

Before connecting Spotify, check that:

- [ ] You registered your own Spotify developer app and accepted Spotify's Developer
      Terms yourself.
- [ ] Your client secret stays in `.env` and is never committed or published
      (Terms Appendix A, Annex II).
- [ ] The instance is for private, personal, non-commercial use (Terms III.1.1,
      Policy III.10 and IV.2). Do not sell access, run ads, or offer it as a service.
- [ ] Anyone else using your instance has accepted an end-user agreement and privacy
      policy that meet Terms V.11 and V.12. If only you use it, this is moot.
- [ ] You keep the Spotify snapshot and cache defaults unless you are the only person
      whose data the instance stores.
- [ ] You do not feed Spotify content into a machine-learning or AI model
      (Terms IV.2.1, Policy III.14). The playlist generator only sends your own prompt
      and seed text to the model; keep it that way in any local changes.
- [ ] You do not use the app to inflate plays or follows (Policy II.2).
- [ ] You re-read Spotify's Terms and Policy after Spotify announces changes.

## Attribution check

Spotify Policy section II.4 and VI set display and branding rules. Check these when you
change the frontend or fork the project:

- [ ] Spotify playlists and tracks are clearly labelled as coming from Spotify, using
      the Spotify name or logo as Spotify's
      [branding guidelines](https://developer.spotify.com/documentation/design) allow.
- [ ] Spotify metadata and cover art link back to the matching playlist, album or
      track on Spotify.
- [ ] Spotify metadata and cover art are never offered as a standalone product or
      download outside the migration, export and snapshot workflows.
- [ ] Explicit-content markers from Spotify are shown unchanged.
- [ ] Your fork's name does not start with "Spot", does not use "Wrapped", and does not
      imply Spotify endorsement.
- [ ] The interface stays visually distinct from Spotify's own apps.

## Related guides

- [Connecting providers](CONNECTING_PROVIDERS.md#spotify-app-setup)
- [Library snapshots](SNAPSHOTS.md#retention-and-cleanup)
- [Configuration](CONFIGURATION.md)
