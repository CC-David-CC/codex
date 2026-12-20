//! Status text and, for reasoning, the source line that can still extend it.

use std::borrow::Cow;

use codex_utils_cli::sanitize_terminal_text;

#[derive(Clone, Debug, PartialEq, Eq)]
pub(crate) struct StatusHeader {
    pub(crate) text: String,
    source: Option<ReasoningLine>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
struct ReasoningLine {
    item_id: Option<String>,
    part: usize,
    start: usize,
}

impl From<String> for StatusHeader {
    fn from(text: String) -> Self {
        Self {
            text: single_line(text.into()).into_owned(),
            source: None,
        }
    }
}

impl StatusHeader {
    pub(crate) fn from_summary(item_id: Option<&str>, part: usize, summary: &str) -> Option<Self> {
        let mut start = summary.len();
        summary.split_inclusive('\n').rev().find_map(|line| {
            start -= line.len();
            Some(Self {
                text: heading_text(line)?.into_owned(),
                source: Some(ReasoningLine {
                    item_id: item_id.map(str::to_owned),
                    part,
                    start,
                }),
            })
        })
    }

    pub(super) fn is_reasoning(&self) -> bool {
        self.source.is_some()
    }

    /// Read through the end of this line even when a chunk contains the next one too.
    pub(super) fn extend(&mut self, item_id: Option<&str>, part: usize, summary: &str) {
        if let Some(line) = &self.source
            && line.item_id.as_deref() == item_id
            && line.part == part
            && let Some((prefix, tail)) = summary.split_at_checked(line.start)
            && (prefix.is_empty() || prefix.ends_with('\n'))
            && let Some(text) = tail.lines().next().and_then(heading_text)
            && let Some(suffix) = text.strip_prefix(self.text.as_str())
        {
            self.text.push_str(suffix);
        }
    }
}

// The shimmer measures each grapheme directly, before Ratatui can filter controls.
// Normalize only the displayed label. Reasoning offsets refer to the original summary.
fn single_line(text: Cow<'_, str>) -> Cow<'_, str> {
    let text = sanitize_terminal_text(text);
    if text.contains(['\n', '\t']) {
        return text.replace(['\n', '\t'], " ").into();
    }
    text
}

fn heading_text(raw: &str) -> Option<Cow<'_, str>> {
    let line = raw.trim().trim_start_matches('#').trim();
    if matches!(line, "" | "*" | "<" | "<!" | "<!-") || line.starts_with("<!--") {
        return None;
    }
    let label = if let Some(stripped) = line.strip_prefix("**") {
        match stripped.split_once("**")? {
            ("", "") => return None,
            (bold, "") => bold.into(),
            (bold, trailing) => format!("{bold}{trailing}").into(),
        }
    } else {
        line.into()
    };
    Some(single_line(label))
}

#[cfg(test)]
mod tests {
    use super::StatusHeader;

    #[test]
    fn reasoning_heading_keeps_its_source_when_display_controls_are_removed() {
        let summary = "Old line\n**Checking\t東京**";
        let mut header = StatusHeader::from_summary(Some("item"), 0, summary).unwrap();
        assert_eq!(header.text, "Checking 東京");
        let longer = format!("{summary}\t\u{1b}[32mfiles\u{1b}[0m");
        let extended = format!("{longer}\nNext");
        header.extend(Some("other"), 0, &extended);
        header.extend(Some("item"), 1, &extended);
        assert_eq!(header.text, "Checking 東京");
        header.extend(Some("item"), 0, &extended);
        assert_eq!(header.text, "Checking 東京 files");
        assert_eq!(
            header.text,
            StatusHeader::from_summary(Some("item"), 0, &longer)
                .unwrap()
                .text
        );
        assert!(extended.contains('\t'));
    }

    #[test]
    fn other_status_labels_also_stay_on_one_terminal_line() {
        let row = StatusHeader::from("Checking\tone\nfile\u{7f}…".to_string());
        assert_eq!(row.text, "Checking one file…");
        for code in (0..32).chain(127..=159) {
            let text = format!("one{}two", char::from(code));
            let row = StatusHeader::from(text);
            assert!(!row.text.contains(char::is_control), "control {code}");
        }
        let plain = "Café 👩🏽‍💻  你好";
        assert_eq!(StatusHeader::from(plain.to_owned()).text, plain);
    }
}
