//! Pin a completed turn on its current worker and prepare the named fork for QCodex side questions.

use super::session_lifecycle::ThreadAttachPresentation;
use super::*;
use crate::app_server_session::ForkGoalContinuation;
use color_eyre::eyre::ensure;

pub(super) async fn save(
    app: &mut App,
    tui: &mut tui::Tui,
    app_server: &mut AppServerSession,
    parent: ThreadId,
    displayed_turn: Option<String>,
    name: String,
) -> Result<()> {
    ensure!(
        app.chat_widget.thread_id() == Some(parent)
            && !app.chat_widget.side_conversation_active()
            && !app.chat_widget.is_user_turn_pending_or_running()
            && !app.chat_widget.has_queued_follow_up_messages(),
        "Return to the parent chat and wait for its turn to finish."
    );
    ensure!(
        !app.threads.pending_server_profiles.contains_key(&parent),
        "Wait for the current permissions change to finish."
    );
    let page = app_server.thread_turns_page(parent, None, 1).await?;
    let turn = page
        .data
        .first()
        .filter(|turn| turn.status == TurnStatus::Completed);
    let Some(turn) = turn else {
        color_eyre::eyre::bail!("Complete a turn in this chat before saving a tip.");
    };
    ensure!(
        displayed_turn.as_ref().is_none_or(|id| *id == turn.id),
        "The displayed turn changed. Reopen the turn you want to save."
    );
    let profile = app.selected_server_profile(parent);
    let mut config = app.side_fork_config();
    config.daybreak_enabled = app.chat_widget.daybreak_enabled;
    let mut fork = app_server
        .fork_thread_at(
            &app.local_settings,
            config,
            app.chat_widget.fork_parent_permissions().as_ref(),
            parent,
            Some(turn.id.clone()),
            None,
            // A turn-bounded fork leaves the parent's active goal with the parent.
            ForkGoalContinuation::StartIfIdle,
            profile.as_ref(),
        )
        .await?;
    let id = fork.session.thread_id;
    ensure!(
        !fork.blocks_direct_input && id != parent && fork.session.forked_from_id == Some(parent),
        "The app server could not open an independent fork."
    );
    let copied = app_server.thread_turns_page(id, None, 1).await?;
    ensure!(
        copied
            .data
            .first()
            .is_some_and(|last| last.id == turn.id && last.status == TurnStatus::Completed),
        "The fork does not end at the selected turn."
    );
    app_server.thread_set_name(id, name.clone()).await?;
    fork.session.thread_name = Some(name.clone());
    app.retain_thread_subscriptions();
    app.replace_chat_widget_with_app_server_thread(
        tui,
        fork,
        ThreadAttachPresentation::SessionLineage,
        None,
    )
    .await?;
    ensure!(
        app.chat_widget.thread_id() == Some(id),
        "Open the named fork to continue."
    );
    if profile.is_some() {
        app.adopt_inherited_server_selection();
    }
    app.chat_widget.add_info_message(
        format!("Preparing saved tip “{name}”."),
        Some(format!(
            "After READY, ask /btw in this chat. Resume ID {id}."
        )),
    );
    app.chat_widget.expect_saved_tip_receipt();
    let prompt = format!(
        "QCodex saved tip v1 {id}\nKeep the preceding conversation as the starting point for side questions. Reply with only READY. Use no tools."
    );
    app.chat_widget
        .submit_user_message_as_plain_user_turn(prompt.into());
    Ok(())
}
