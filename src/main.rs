use serde::Deserialize;
use zellij_tile::prelude::*;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Snapshot {
    queued: u32,
    submitting: u32,
    running: u32,
    succeeded: u32,
    failed: u32,
    needs_review: u32,
    more_pages: bool,
}

#[derive(Default)]
struct MediaQueue {
    snapshot: Option<Snapshot>,
    invalid_update: bool,
}

register_plugin!(MediaQueue);

impl ZellijPlugin for MediaQueue {
    fn pipe(&mut self, message: PipeMessage) -> bool {
        let PipeSource::Cli(_) = message.source else {
            return false;
        };
        if message.name != "giky-media-queue" || !message.is_private {
            return false;
        }
        let Some(payload) = message.payload.as_deref().filter(|input| !input.is_empty()) else {
            return false;
        };
        let snapshot = (payload.len() <= 1024)
            .then(|| serde_json::from_str::<Snapshot>(payload).ok())
            .flatten();
        self.invalid_update = snapshot.is_none();
        if let Some(snapshot) = snapshot {
            self.snapshot = Some(snapshot);
        }
        true
    }

    fn render(&mut self, rows: usize, cols: usize) {
        let mut lines = vec!["Giky API media queue".to_owned()];
        if let Some(snapshot) = &self.snapshot {
            lines.extend([
                format!(
                    "Queued {} | Submitting {} | Running {}",
                    snapshot.queued, snapshot.submitting, snapshot.running
                ),
                format!(
                    "Ready {} | Failed {} | Review {}",
                    snapshot.succeeded, snapshot.failed, snapshot.needs_review
                ),
                if snapshot.more_pages {
                    "Saved page only. More pages available.".to_owned()
                } else {
                    "Saved page only. No later cursor in the export.".to_owned()
                },
            ]);
        } else {
            lines.push("Awaiting an operator-provided status snapshot.".to_owned());
        }
        if self.invalid_update {
            lines.push("Invalid snapshot. Latest valid view retained.".to_owned());
        }
        for line in lines.into_iter().take(rows) {
            println!("{}", &line[..line.len().min(cols)]);
        }
    }
}
