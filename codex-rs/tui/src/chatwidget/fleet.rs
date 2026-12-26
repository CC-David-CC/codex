//! The launcher handles WebOS requests. Only a foreground selection may initiate a paid step.
use super::*;
use crate::app_event::AppEvent;
use crate::slash_command::SlashCommand;
use serde_json::Value;
use serde_json::json;
use tokio::io::AsyncWriteExt;

impl ChatWidget {
    pub(super) fn fleet_command(&mut self, cmd: SlashCommand, args: &str) {
        self.fleet_action(json!({"op":cmd.command(),"args":args}));
    }

    pub(crate) fn fleet_action(&mut self, action: Value) {
        let (Some(thread_id), Some(helper)) = (
            self.thread_id(),
            std::env::var_os("QCODEX_PLACEMENT_HELPER"),
        ) else {
            self.add_error_message("Open a Qcodex chat first.".into());
            return;
        };
        if self.config.model_provider_id != "ncodex_webos"
            || std::env::var("QCODEX_LAUNCHER").as_deref() != Ok("qcodex")
        {
            self.add_error_message("Worker controls require Qcodex and WebOS.".into());
            return;
        }
        let op = action["op"].as_str().unwrap_or_default();
        let open_project = matches!(op, "team-basic-create" | "team-basic-open");
        if open_project || op == "team-basic-name" {
            if std::env::var_os("QCODEX_FLEET_REMOTE").is_some() {
                self.add_error_message("Open a local Qcodex session for this project.".into());
                return;
            }
            if !self.can_change_working_directory(thread_id) || !self.composer_is_empty() {
                self.add_error_message(
                    "Finish the current turn and save your draft before opening a project.".into(),
                );
                return;
            }
        }
        if op == "team-basic-name" {
            let tx = self.app_event_tx.clone();
            let view = CustomPromptView::new(
                "New project in ~/Projects".into(),
                "Enter a folder name, such as weather-app".into(),
                String::new(),
                None,
                Box::new(move |name| {
                    tx.send(AppEvent::FleetAction {
                        thread_id,
                        action: json!({"op":"team-basic-create","args":name.trim()}),
                    });
                }),
            );
            self.bottom_pane.show_text_prompt(view);
            self.request_redraw();
            return;
        }
        if let Some(model) = action["switch"].as_str() {
            if !Self::is_webos_worker(model)
                || !model.ends_with("-gpu")
                || self.is_user_turn_pending_or_running()
            {
                self.add_error_message("Wait for the current turn before switching GPUs.".into());
                return;
            }
            self.app_event_tx.send(AppEvent::UpdateModel(model.into()));
            return;
        }
        if let Some(draft) = action["draft"].as_str() {
            if self.bottom_pane.composer_text_with_pending().is_empty() {
                self.bottom_pane
                    .set_composer_text(draft.into(), Vec::new(), Vec::new());
                self.bottom_pane.set_composer_cursor(draft.len());
            } else {
                self.add_info_message(format!("Your draft is still here. Use {draft}"), None);
            }
            return;
        }
        let input = json!({
            "thread":thread_id.to_string(), "model":self.current_model(), "action":action,
            "project_ui": 1
        });
        let tx = self.app_event_tx.clone();
        let cwd = self.config.cwd.to_path_buf();
        if matches!(action["op"].as_str(), Some("ask" | "buy" | "warm" | "btw")) {
            self.add_info_message(
                "Requesting a worker. Check /jobs for submitted work.".into(),
                None,
            );
        }
        tokio::spawn(async move {
            let execute = async {
                let mut child = tokio::process::Command::new(helper)
                    .arg("fleet-ui")
                    .current_dir(cwd)
                    .kill_on_drop(true)
                    .stdin(std::process::Stdio::piped())
                    .stdout(std::process::Stdio::piped())
                    .stderr(std::process::Stdio::null())
                    .spawn()
                    .ok()?;
                let mut stdin = child.stdin.take()?;
                stdin.write_all(input.to_string().as_bytes()).await.ok()?;
                drop(stdin);
                let result = child.wait_with_output().await.ok()?;
                if !result.status.success() {
                    return None;
                }
                serde_json::from_slice::<Value>(&result.stdout).ok()
            };
            let mut view = execute.await.unwrap_or_else(
                || json!({"error":"Worker helper unavailable. Check /jobs before retrying."}),
            );
            // Only a foreground project selection can request a local directory change.
            if !open_project && let Some(fields) = view.as_object_mut() {
                fields.remove("basic_chat");
            }
            tx.send(AppEvent::FleetView { thread_id, view });
        });
    }

    pub(crate) fn fleet_view(&mut self, view: Value) {
        if let Some(error) = view["error"].as_str() {
            self.add_error_message(error.into());
            return;
        }
        if let (Some(thread_id), Some(body)) = (self.thread_id(), view["body"].as_str()) {
            self.app_event_tx.send(AppEvent::WebosGoalReceipt {
                thread_id,
                summary: body.into(),
            });
        }
        // Poll only the original run. A refresh cannot authorize another operation.
        if let (Some(thread_id), Some(run)) = (self.thread_id(), view["watch"].as_str()) {
            let tx = self.app_event_tx.clone();
            let action = json!({"op":"team-watch","run":run,"last":view["last"]});
            tokio::spawn(async move {
                tokio::time::sleep(std::time::Duration::from_secs(6)).await;
                tx.send(AppEvent::FleetAction { thread_id, action });
            });
        }
        let (Some(thread_id), Some(options)) = (self.thread_id(), view["options"].as_array())
        else {
            return;
        };
        let mut items = vec![SelectionItem {
            name: "Back to chat".into(),
            dismiss_on_select: true,
            ..Default::default()
        }];
        for option in options {
            let Some(name) = option["label"].as_str() else {
                continue;
            };
            let action = option["action"].clone();
            items.push(SelectionItem {
                name: name.into(),
                description: option["detail"].as_str().map(str::to_owned),
                is_disabled: action.is_null(),
                actions: vec![Box::new(move |tx| {
                    tx.send(AppEvent::FleetAction {
                        thread_id,
                        action: action.clone(),
                    })
                })],
                dismiss_on_select: true,
                ..Default::default()
            });
        }
        self.bottom_pane.show_selection_view(SelectionViewParams {
            title: view["title"].as_str().map(str::to_owned),
            subtitle: view["subtitle"].as_str().map(str::to_owned),
            footer_hint: Some(standard_popup_hint_line()),
            items,
            ..SelectionViewParams::confirmation()
        });
        self.request_redraw();
    }
}
