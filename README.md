# Pinata (fork)

A light frontend for Pinterest, with JavaScript only for idea pin videos and for loading more pins as you scroll (everything works without it): search, open pins, profiles and boards, follow them by RSS and save bookmarks, all without loading anything from Pinterest in your browser.

This is darlopvil's fork of [Pinata by gigirassy](https://codeberg.org/gigirassy/pinata), with its own features and fixes, listed below. Issues and suggestions are welcome in this repository.

## What it does

- **No JavaScript needed (two small exceptions, below, both optional), no database.** A single Go binary in a Docker image of a few megabytes; settings and bookmarks live in the browser, in an encrypted cookie.
- **Pinterest never sees the browser.** The server fetches searches, pins and images; pages load nothing from other sites.
- Search, pin pages, profiles and boards, videos, RSS feeds, bookmarks, reverse image search and an optional [image proxy backend](https://codeberg.org/gigirassy/image-proxy) to recompress images.

## Compared to the original

### New features

- **Pin pages** at `/pin/{id}`, also in Pinterest's `<slug>--<id>` form, with title, description, source link, pinner, board, date and saves. Search results link to them too: logged-out searches return pin IDs Pinterest won't resolve, so their cards carry the pin's data in a signed link.
- **Profiles and boards** at their Pinterest paths (`/<user>/`, `/<user>/<board>/`): a profile's boards with their covers and its pins (quick saves outside any board included), both paginated, and a board's pins, page by page. Without an account Pinterest serves boards only in part (24 pins of a 460-pin board, in one measurement), and Pinata says how many it shows; with the optional account (below), close to the whole board. Pin pages link to the pinner's profile and to the board.
- **More like this** on pin pages opened by their Pinterest ID (Pinterest links, short links), with further pages: the pins Pinterest relates to that one. Pins opened from search results, boards or other related pins don't get them: Pinterest only gives related pins for a pin's numeric ID, and those pins only come with opaque ones.
- **RSS feeds** of searches and boards, to follow them from a feed reader: an RSS link next to their title, also announced to readers in the page, at the same address plus `?format=rss`. A feed is the first page of results; it comes from the same cache as the page and asks readers to check hourly, so following a search costs Pinterest a few requests an hour at most. Entries link to the instance's pin pages, with the instance's thumbnail.
- **Short links** (`pin.it/<code>`) at `/pin.it/<code>`: Pinata follows the link once as Firefox does (`pin.it`, then Pinterest's shortener: measured), caches where it leads for good and opens that pin, board or profile, without the tracking parameters Pinterest adds (`invite_code`, `sender`). Pinterest links pasted in the search box, short or full and from any Pinterest domain, open here too.
- **Save buttons that don't reload the page**, on cards, pin pages and searches. The heart saves the pin, and the homepage shows saved pins as thumbnails that open their pin page.
- **Settings page** behind a gear icon on every page: accent color, image size, reverse search engine, Animate GIFs, and bookmark export and import. Saving goes back to the page you came from.
- **Reverse image search** with Yandex (default), Google Lens, Bing, SauceNAO or TinEye, instead of TinEye only.
- **Video pins play** on their pin page, through the instance, with nothing downloaded until you press play and nothing playing by itself. Search results only mark them with a ▶ badge, so they stay as fast as before. Regular video pins play as MP4 with no JavaScript; idea pins only exist as HLS with separate audio, so they play through hls.js (see below).
- **More pins as you scroll** in searches, boards, related pins and profile pins: when "Next page" comes near, the next page loads by itself below, as on Pinterest. Without JavaScript it stays a link.
- **Animated GIFs** in search results, or still images if you prefer (Animate GIFs: never).
- **Downloaded images are named after the pin**, instead of `image_proxy`, and pin pages have a **Download** button next to "Full size".
- **Lighter thumbnails**, resized from Pinterest's own JPEG variants instead of the full originals: on 10 test results, 148 KB instead of 20.1 MB with GIFs shown still.
- **Talks to Pinterest like a logged-out browser**: each page loads as Firefox loads it, and asks Pinterest only for what that page asks for, with the same options, headers and cookies (see below). With the HTTP sidecar, the requests also carry Firefox's TLS and HTTP/2 fingerprint and go over kept-open connections, as a browser's do.
- **Optional throwaway account**, used only where a visitor can't go on: whole boards, and the next pages of searches and related pins. If Pinterest stops serving the instance logged out (403), the account stands in for the visitor until Pinterest serves it again, so the instance keeps working (see Pinterest account).
- **Fewer requests to Pinterest when it fails**: a failure is remembered for a while and answered from memory (a missing pin or profile for 10 minutes, a refusal for a minute, a server error for 30 seconds), and a rate limit pauses every request for as long as Pinterest asks.
- **Health check** at `/healthz` for uptime monitors: the instance, the account, the sidecar, and what Pinterest's latest answers said (rate-limited, blocked, taken for a bot), without asking Pinterest anything.
- **Optional disk cache**: images are kept until a size cap, search pages, profiles, boards, related pins and feeds for 15 minutes, pins for an hour and short links for good, so reloads, going back, feed readers and other devices don't ask Pinterest again.
- **Image placeholders**: real alt text and each pin's dominant color while images load.
- **Error pages** that say what happened: Pinterest rate-limiting the instance, Pinterest errors, pins and profiles that don't exist, no results, unknown pages.
- A favicon.

### Bug fixes

Security:

- Any website could wipe your bookmarks or reset your settings with a hidden form or a plain link. Cross-site requests are now blocked, and only POST changes anything.
- The instance could be used to redirect visitors to any other site, through a form parameter (open redirect).
- No Content-Security-Policy or other security headers; cookies were set without `Secure`, and settings cookies without `HttpOnly`.

Behavior:

- A Pinterest error, rate limiting included, showed as an empty results page, so a blocked instance looked like a search with no results.
- A result without an image showed the previous result's image.
- Pages appeared unstyled for a second or two after "Next page" in Firefox.
- Searches longer than 21 characters in Chinese, Japanese or Korean bounced back to the homepage: the length limit counted bytes, not characters.
- The 30th bookmark was silently lost: the cookie outgrew what browsers accept.
- HEIC images failed to show in search results.
- Unknown pages answered with the homepage instead of a 404.
- The homepage claimed no data reaches Pinterest and that the instance owner can never see what you view. It now explains what actually happens (see Privacy).
- Firefox warned about an unsupported CSS property on every page.

## How to run

### Docker Compose (recommended)

- Clone this repo: `git clone https://github.com/darlopvil/pinata-fork.git pinata && cd pinata`
- Copy the example: `cp compose.example.yml compose.yml`. `compose.yml` is git-ignored, so your settings and key never get committed.
- Set `PINATA_BOOKMARK_KEY` (see below).
- The HTTP sidecar (see below) is recommended: keep the `pinata-sidecar` service and `PINATA_HTTP_SIDECAR`.
- The image proxy is optional: remove the `pinata-proxy` service and `PINATA_IMAGE_BACKEND` to fetch images directly.
- `docker compose up -d --build`
- To update: `git pull && docker compose up -d --build`

### Go

Requires Go 1.26 or newer. Pinata listens on port 8080.

- `go build -trimpath -ldflags="-s -w" -o pinata ./main.go`
- `export PINATA_BOOKMARK_KEY=$(head -c 32 /dev/urandom | base64)`
- `./pinata`

## Configuration

| Variable | What it does |
| --- | --- |
| `PINATA_BOOKMARK_KEY` | 32 random bytes in base64: `head -c 32 /dev/urandom \| base64`. Enables bookmarks and signs pin links. Without it, bookmarks are off and pin links stop working whenever the server restarts. Changing it invalidates existing bookmarks and pin links. |
| `PINATA_IMAGE_BACKEND` | Base URL of an image proxy backend, e.g. `http://pinata-proxy:8081`. Empty: images are fetched directly. |
| `PINATA_DISABLE_REVERSE` | `1`, `true` or `yes` hides reverse image search. |
| `PINATA_CACHE_DIR` | Directory for the disk cache, e.g. a mounted volume at `/cache`. Empty: no cache, nothing is written to disk. |
| `PINATA_CACHE_IMAGES_MB` | Size cap of the image cache, in MB (default 1024). The least recently used images go first. |
| `PINATA_CACHE_API_MB` | Size cap of the cache of search pages, profiles, boards and pins, in MB (default 64). |
| `PINATA_HTTP_SIDECAR` | URL of the HTTP sidecar's `/fetch`, e.g. `http://pinata-sidecar:35358/fetch` (see HTTP sidecar). Empty: Pinata talks to Pinterest itself. |
| `PINATA_ACCEPT_LANGUAGE` | The `Accept-Language` Pinata sends, as a Firefox in the instance's language would, e.g. `es-ES,es;q=0.9,en-US;q=0.8,en;q=0.7` (default `en-US,en;q=0.9`). |
| `PINATA_PINTEREST_SESSION`, `PINATA_PINTEREST_CSRF` | The `_pinterest_sess` and `csrftoken` cookies of an optional throwaway account, used for boards and for the next pages of searches and related pins (see Pinterest account). Empty: no account. |

### Monitoring

`/healthz` answers in plain text, without asking Pinterest anything:

```
pinata: ok
account: on
pinterest: ok
sidecar: ok
```

- `account`: `none` without an account; `on` while it logs in; `off` once Pinterest stopped taking it (set new cookies and restart).
- `pinterest`: what Pinterest's latest answers said of the instance: `blocked` while Pinterest refuses the logged-out visitor (a 403, as when it stops serving an address logged out; the account, if there is one, stands in for it meanwhile), `rate-limited` when it was a 429, `flagged-as-bot` when Pinterest's latest page or answer took the instance for a bot (every one says so, in `client_context.is_bot`), and `ok` otherwise. It reflects real traffic, so a monitor that also opens a search now and then keeps it current.
- `sidecar`: `none` without the HTTP sidecar; `ok` while its latest request worked; `failing` when it didn't answer or couldn't reach Pinterest.

### HTTP sidecar (recommended)

On its own, Pinata talks to Pinterest with Go's TLS handshake over HTTP/1.1, which no browser has, whatever User-Agent it sends. Pinterest can tell, and it has stopped serving instances' addresses without an account after weeks of requests like that. `sidecar/` is a small service built on [curl_cffi](https://github.com/lexiforest/curl_cffi) that sends the same requests, with the headers Pinata chooses and in its order, using Firefox's TLS and HTTP/2 fingerprint, and asks for compressed responses as the browser does. Every request to Pinterest's own hosts goes through it (its API and its short links, with an account or without); images and videos still come from the CDN directly. It only fetches `https://*.pinterest.com` and `https://pin.it` (`ALLOWED_HOSTS`), so it can't be used as an open proxy, and it publishes no port. Its image has a Docker health check on its `/health`, which asks Pinterest nothing: whether its requests to Pinterest work is what Pinata's `/healthz` says.

Like a browser, it keeps its connections to Pinterest open and sends the next requests over them, instead of connecting anew for each one (a TLS handshake each time, slower, and unlike any browser). The logged-out visitor and the account are kept apart, as two browsers: each has its own connections (up to `MAX_SESSIONS`, 4 by default, when requests come at once), and the sidecar keeps no cookies: Pinata sends each browser's own. To see where the time goes, set `LOG_TIMING=1` on the sidecar: it logs one line per request with its status, size, whether the connection was new, the time to the first byte and the total, without what was asked for (no query, no path beyond the API resource's name).

`compose.example.yml` includes it and turns it on with `PINATA_HTTP_SIDECAR=http://pinata-sidecar:35358/fetch`. Whatever goes out through the sidecar leaves from the sidecar's network, not Pinata's.

Browser fingerprints age. To move to a newer profile:

1. Bump `curl_cffi` in `sidecar/Dockerfile` and rebuild the sidecar.
2. List its Firefox profiles:
   `docker run --rm pinata-sidecar python -c "from curl_cffi.requests import BrowserType; print([b.value for b in BrowserType if 'firefox' in b.value])"`
3. Set `IMPERSONATE` to the newest one, and `browserUserAgent` in `main.go` to a matching Firefox version.
4. Compare the JA4 that the profile shows with your browser's:
   `docker exec pinata-sidecar python -c "from curl_cffi import requests; print(requests.get('https://tls.browserleaks.com/json', impersonate='firefox160').text)"`
   (with your profile), and https://tls.browserleaks.com/json in Firefox.

### Behind a reverse proxy

- Pass `X-Forwarded-Proto: https`, so cookies get the `Secure` flag. Nginx Proxy Manager and most proxies do this by default.
- Responses that set the bookmarks cookie stay under 4 KB of headers, the default upstream buffer of nginx (`proxy_buffer_size`), so no proxy tuning is needed.

## Talking to Pinterest like a browser

A logged-out visitor can't move around Pinterest: a sign-in dialog covers every page, so each page they see is a page load. Pinterest renders the pin, board or profile into the HTML, with the data in a JSON script, and the page asks for little more: a search's results, the first related pins, a profile's next boards. Pinata does the same, as measured in Firefox 162:

- Each Pinata page loads the matching Pinterest page, with Firefox's headers for a page load, and reads the data from it: one request for a pin, a board (its pins too, without an account) or a profile (its boards and pins too). Searches load their page and then ask for the results, as the page does. Pin pages come in two forms, depending on the experiment group Pinterest puts the visitor in: with the pin as a `PinResource` response, or as GraphQL answers (`v3GetPinQueryv2`); Pinata reads both.
- The requests a page makes go with the web app's options, in its order, and its headers: `x-app-version` (taken from the pages), `x-pinterest-source-url`, trace IDs, `Sec-Fetch-*` and the rest, in Firefox's order when the HTTP sidecar sends them.
- Cookies come and go as in a browser: Pinterest's responses set them (`csrftoken`, `_pinterest_sess`, `_routing_id`...) and every request carries those for its host. Without them, Pinata first loads Pinterest's home page, as a visit would.
- Pinterest answers `www.pinterest.com` with a redirect to the country's domain (`es.pinterest.com` from Spain); Pinata follows it once and then goes there directly.

A visitor gets no further than that: a sign-in dialog covers the rest. With the optional account (below), Pinata goes on as a logged-in user does, without page loads: the next pages of a search (from the visitor's bookmark: measured to work) and of related pins, and boards, with the web app's options and the headers measured logged in. Like any browser's, the account's session starts with a page load: the home page, when it has no cookies from one (they last a day). Without one, those next pages are still asked for logged out, which no logged-out browser can do, and so are a profile's next pins, which logged-in profiles don't show.

When Pinterest refuses or fails a request, asking again at once changes nothing, and it is the requests Pinterest counts when it rate-limits or blocks an address. So Pinata remembers each failure and answers the same request with it, without asking Pinterest: a pin or profile that doesn't exist, and any 404, for 10 minutes (Pinterest answers a missing pin's or profile's page with 200, without its data, and says so inside: measured), a refusal (403) for a minute, a failure of Pinterest's (5xx) for 30 seconds. A rate limit (429) holds every request to Pinterest for as long as it says (`Retry-After`, up to 10 minutes), or a minute.

## JavaScript

Everything in Pinata works without JavaScript. Two short scripts make some pages better, both served by the instance and labelled for GNU LibreJS:

- **Idea pin videos.** Pinterest keeps those only as HLS with the audio in a separate stream, which browsers can't play from a plain `<video>`. Their pin pages load [hls.js](https://github.com/video-dev/hls.js) (Apache-2.0, `static/hls.min.js`, version 1.7.3 from npm) and a script of Pinata's (`static/video.js`, Apache-2.0). With JavaScript off, the video shows its poster and a note.
- **More pins as you scroll** (`static/scroll.js`, ISC). Under a grid of pins with a "Next page" link, it fetches that page from the instance when the link comes within three screens once you scroll, and adds its pins below, as a grid of their own (in the same grid, every pin would move as its columns rebalance). Pinterest gets the same requests as from clicking the link, and only once you scroll toward it (a page you don't scroll asks for nothing more): each of its answers takes from under a second to about four (measured: logged in, the first one after a while), and this way most of that wait passes while you're still looking at the pins above. If a page fails, the link is left for you to follow. A profile's boards keep their link.

The Content-Security-Policy allows only the instance's own script files, never inline scripts, and lets them ask the instance only.

## Pinterest account (optional)

Without an account, Pinterest serves some of its pages only in part. A frontend that works in parts isn't the goal, so an instance can give Pinata a throwaway account. It's used only where a visitor can't go on: boards, and the next pages of searches and of related pins (and in the visitor's place while Pinterest refuses it, below). Pins, profiles, and the first page of a search and of a pin's related pins stay logged out, so Pinterest sees a search tied to the account only from its second page.

Measured on a 460-pin board: 24 pins logged out, 411 with an account. Board pins then come with their Pinterest ID, so their pin pages also get "More like this".

- Create a throwaway account, log in with a browser, and copy two of its cookies for pinterest.com: `_pinterest_sess` and `csrftoken`.
- Set them as `PINATA_PINTEREST_SESSION` and `PINATA_PINTEREST_CSRF`, in an env file only the instance can read.
- If the session stops working (it expired, or Pinterest banned the account), Pinata goes on logged out and logs it once: set new cookies and restart.

If Pinterest refuses the logged-out visitor (a 403, as when it stopped serving an instance's address logged out), the account also stands in for it, as a logged-in user moves around the site, with the web app's options measured logged in: pins (`PinResource`), the first page of searches (as typed in the search box) and profiles (the user and its boards; logged-in profiles show no loose pins: Pinterest answers that request with 403, measured). Every 10 minutes the next request tries the visitor again, and as soon as Pinterest serves it, the account goes back to what only a user can do. Meanwhile `/healthz` says `pinterest: blocked`, and the instance keeps working.

What it costs: the boards, and the next pages of searches and related pins, opened through the instance are tied to that account, and Pinterest may ban it; while Pinterest refuses the visitor, so is everything else.

## Privacy

Pinterest only talks to the server running Pinata. That server does see the searches and pins requested through it, like any proxy: use an instance you trust, or host your own. Pinata doesn't log requests (only startup messages, failures talking to Pinterest, when the account starts or stops standing in for the visitor, and cache hit counts), and neither does the sidecar unless `LOG_TIMING=1`, which logs one line per request without what was asked for; bookmarks are encrypted with the instance's key and kept in your browser. Without the disk cache it writes nothing to disk. With it, the server keeps images it has served, and for a short while the search pages and pins it fetched; file names are hashes, so they don't show what was searched, but the cached pages themselves contain the results. With the optional account, Pinterest sees the boards, and the next pages of searches and related pins, opened through the instance tied to that account. The instance also asks crawlers to stay away (`robots.txt`): every page they followed would be a request to Pinterest, counting toward the rate limit that blocks the instance for everyone.

## License

[ISC](LICENSE), as the original Pinata. Copyright of the original code belongs to its author; the fork's changes are under the same license.
