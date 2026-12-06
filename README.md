# Giky media queue for Zellij

A terminal pane for creative operations teams reviewing existing image and video jobs. Feed it one saved task-list page from [Giky API](https://gikyapi.com/). It displays counts of queued, submitting, running, succeeded, failed and needs-review tasks. It keeps the last accepted snapshot visible if the next update is invalid.

Use Zellij 0.46.1, Python 3.10 or later, and the release WASM. Start an ordinary Zellij session. Then pipe a saved page into the pane from that session:

```sh
python3 summarize.py < saved-giky-task-page.json |
  zellij pipe --plugin file:/absolute/path/giky_zellij_media_queue.wasm --name giky-media-queue
```

The helper expects the documented `GET /v1/tasks` response with a `data` array and `next_cursor`. It sends only six counts and a pagination flag to the pane. A synthetic page with one queued, one succeeded and one needs-review job yields counts of 1 for each of those three states. The pane reports when the saved page has a later cursor. It does not infer overall job totals from a single page.

Task list export requires a server-side Giky API key in the caller's own workflow. See the [Giky API developer docs](https://gikyapi.com/docs/). The plugin and helper require no API key, execute no shell commands inside the pane, and make no network calls. Downloading the WASM and exporting a fresh task-list page are separate operations. Generating new media can consume prepaid credits.
